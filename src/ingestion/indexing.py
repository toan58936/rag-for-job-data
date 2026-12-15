import pickle
import re
import time
import uuid
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from google import genai
from google.genai import types
from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from rank_bm25 import BM25Okapi

from src import config

COLLECTION_NAME = "job_chunks"
TOKEN_PATTERN = re.compile(
    r"\.?[a-zA-Z0-9À-ỹ]+(?:[+#./_-][a-zA-Z0-9À-ỹ+#]+)*|[a-zA-Z0-9À-ỹ][+#]{1,2}"
)


def tokenize_for_bm25(text: str) -> list[str]:
    """Tách từ tiếng Việt và thuật ngữ IT (giữ nguyên C++, C#, .NET, ETL/ELT...)."""
    if not text:
        return []
    return TOKEN_PATTERN.findall(text.lower())


def build_duckdb_index(
    clean_path: Path | None = None,
    duckdb_path: Path = config.DUCKDB_PATH,
) -> int:
    """Nạp bảng jobs_clean.parquet vào DuckDB phục vụ module analytics."""
    if clean_path is None:
        clean_path = config.PROCESSED_DATA_DIR / "jobs_clean.parquet"
    if not clean_path.exists():
        raise FileNotFoundError(f"Không tìm thấy {clean_path}. Hãy chạy clean.py trước.")

    duckdb_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(duckdb_path)) as con:
        con.execute(
            f"CREATE OR REPLACE TABLE jobs AS SELECT * FROM read_parquet('{clean_path.as_posix()}')"
        )
        row_count = con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    print(f"[DuckDB] Đã nạp {row_count} tin tuyển dụng vào {duckdb_path}")
    return int(row_count)


def build_bm25_index(
    chunks_path: Path | None = None,
    bm25_path: Path = config.BM25_PATH,
) -> int:
    """Xây dựng chỉ mục từ khóa BM25 từ job_chunks.parquet và lưu ra file pickle."""
    if chunks_path is None:
        chunks_path = config.PROCESSED_DATA_DIR / "job_chunks.parquet"
    if not chunks_path.exists():
        raise FileNotFoundError(f"Không tìm thấy {chunks_path}. Hãy chạy corpus_builder.py trước.")

    df_chunks = pd.read_parquet(chunks_path)
    records = _df_to_clean_records(df_chunks)
    tokenized_corpus = [tokenize_for_bm25(rec["text"]) for rec in records]

    bm25 = BM25Okapi(tokenized_corpus)
    bm25_path.parent.mkdir(parents=True, exist_ok=True)
    with open(bm25_path, "wb") as f:
        pickle.dump({"bm25": bm25, "chunks": records}, f)

    print(f"[BM25] Đã lập chỉ mục {len(records)} chunks vào {bm25_path}")
    return len(records)


def _df_to_clean_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Chuẩn hóa kiểu dữ liệu (ndarray -> list, NaN -> None) trước khi lưu trữ."""
    records: list[dict[str, Any]] = []
    for raw_rec in df.to_dict(orient="records"):
        clean_rec: dict[str, Any] = {}
        for k, v in raw_rec.items():
            if isinstance(v, np.ndarray):
                clean_rec[k] = v.tolist()
            elif isinstance(v, float) and np.isnan(v):
                clean_rec[k] = None
            else:
                clean_rec[k] = v
        records.append(clean_rec)
    return records


def _embed_batch(
    texts: list[str],
    model_name: str,
    gemini_client: genai.Client | None,
    openai_client: OpenAI | None,
) -> tuple[list[list[float]], str]:
    """Tạo vector cho một batch văn bản, tự động fallback nếu model cũ ngừng hỗ trợ."""
    if model_name.startswith("text-embedding-3") or openai_client is not None and gemini_client is None:
        if openai_client is None:
            raise ValueError("Thiếu OPENAI_API_KEY trong file .env để dùng model OpenAI.")
        resp = openai_client.embeddings.create(model=model_name, input=texts)
        return [item.embedding for item in resp.data], model_name

    if gemini_client is None:
        raise ValueError("Thiếu GEMINI_API_KEY trong file .env để tạo vector embedding.")

    try:
        return _gemini_embed_with_retry(gemini_client, model_name, texts), model_name
    except Exception as exc:
        if "404" in str(exc) and model_name == "text-embedding-004":
            fallback_model = "gemini-embedding-001"
            print(f"[Embedding] Model '{model_name}' không còn khả dụng, tự động chuyển sang '{fallback_model}'.")
            return _gemini_embed_with_retry(gemini_client, fallback_model, texts), fallback_model
        raise


RETRY_DELAY_PATTERN = re.compile(r"retry in ([\d.]+)s", re.IGNORECASE)


class DailyQuotaExceededError(RuntimeError):
    """Hết hạn mức request theo ngày của API Embedding (Free Tier)."""


def _point_id(chunk_id: str) -> str:
    """Tạo UUID cố định từ chunk_id để Qdrant tự nhận diện và tiếp nối checkpoint."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk_id))


def _get_existing_point_ids(client: QdrantClient, collection_name: str) -> set[str]:
    """Lấy toàn bộ point_id đã được lưu trong Qdrant (không tải vector/payload để tiết kiệm RAM)."""
    existing_ids: set[str] = set()
    offset = None
    while True:
        points, next_offset = client.scroll(
            collection_name=collection_name,
            limit=1000,
            offset=offset,
            with_payload=False,
            with_vectors=False,
        )
        for pt in points:
            existing_ids.add(str(pt.id))
        if next_offset is None:
            break
        offset = next_offset
    return existing_ids


def _gemini_embed_with_retry(
    gemini_client: genai.Client,
    model_name: str,
    texts: list[str],
    max_retries: int = 10,
) -> list[list[float]]:
    """Gọi Gemini embedding; tự chờ khi vượt quota phút (429), dừng ngay nếu hết quota ngày."""
    for attempt in range(max_retries + 1):
        try:
            resp = gemini_client.models.embed_content(
                model=model_name,
                contents=texts,
                config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
            )
            return [emb.values for emb in resp.embeddings]
        except Exception as exc:
            msg = str(exc)
            if "PerDay" in msg or "per day" in msg.lower():
                raise DailyQuotaExceededError(msg) from exc
            if ("429" not in msg and "RESOURCE_EXHAUSTED" not in msg) or attempt == max_retries:
                raise
            match = RETRY_DELAY_PATTERN.search(msg)
            wait = float(match.group(1)) + 2 if match else min(60, 10 * (attempt + 1))
            print(f"[Embedding] Vượt quota phút (429), chờ {wait:.0f}s rồi thử lại (lần {attempt + 1}/{max_retries})...")
            time.sleep(wait)
    raise RuntimeError("Không thể tạo embedding sau nhiều lần thử.")


def build_qdrant_index(
    chunks_path: Path | None = None,
    qdrant_path: Path = config.QDRANT_PATH,
    model_name: str = config.EMBEDDING_MODEL,
    batch_size: int = 20,
    sleep_seconds: float = 2.0,
    reset: bool = False,
) -> int:
    """Tạo vector embedding cho toàn bộ chunks và lưu vào Qdrant Local (hỗ trợ checkpoint/resume)."""
    if chunks_path is None:
        chunks_path = config.PROCESSED_DATA_DIR / "job_chunks.parquet"
    if not chunks_path.exists():
        raise FileNotFoundError(f"Không tìm thấy {chunks_path}. Hãy chạy corpus_builder.py trước.")

    gemini_client = genai.Client(api_key=config.GEMINI_API_KEY) if config.GEMINI_API_KEY else None
    openai_client = OpenAI(api_key=config.OPENAI_API_KEY) if config.OPENAI_API_KEY else None

    df_chunks = pd.read_parquet(chunks_path)
    records = _df_to_clean_records(df_chunks)
    total = len(records)
    active_model = model_name

    qdrant_path.mkdir(parents=True, exist_ok=True)
    client = QdrantClient(path=str(qdrant_path))
    try:
        if reset and client.collection_exists(COLLECTION_NAME):
            client.delete_collection(COLLECTION_NAME)

        collection_ready = client.collection_exists(COLLECTION_NAME)
        existing_ids = _get_existing_point_ids(client, COLLECTION_NAME) if collection_ready else set()
        pending_records = [r for r in records if _point_id(r["chunk_id"]) not in existing_ids]

        if not pending_records:
            print(f"[Qdrant] Đã đủ {len(existing_ids)}/{total} chunks trong {qdrant_path}, không cần tạo thêm.")
            return len(existing_ids)

        if existing_ids:
            print(
                f"[Qdrant] Tiếp nối checkpoint: đã có {len(existing_ids)}/{total} chunks, "
                f"còn lại {len(pending_records)} chunks."
            )

        saved_count = len(existing_ids)
        vector_dim: int | None = None

        for start in range(0, len(pending_records), batch_size):
            batch_records = pending_records[start : start + batch_size]
            batch_texts = [r["text"] for r in batch_records]
            try:
                vectors, active_model = _embed_batch(batch_texts, active_model, gemini_client, openai_client)
            except DailyQuotaExceededError:
                print(
                    f"[Qdrant][Tạm dừng] Đã đạt giới hạn ngày (PerDay) của API Embedding. "
                    f"Tiến độ đã được lưu an toàn: {saved_count}/{total} chunks trong {qdrant_path}. "
                    "Hãy chạy lại build_qdrant_index() khi quota reset để tiếp nối phần còn lại."
                )
                return saved_count

            if not collection_ready:
                vector_dim = len(vectors[0])
                client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(size=vector_dim, distance=Distance.COSINE),
                )
                collection_ready = True

            batch_points = [
                PointStruct(
                    id=_point_id(rec["chunk_id"]),
                    vector=vec,
                    payload=rec,
                )
                for rec, vec in zip(batch_records, vectors)
            ]
            client.upsert(collection_name=COLLECTION_NAME, points=batch_points)
            saved_count += len(batch_points)
            print(f"[Qdrant] Đã lưu {saved_count}/{total} chunks...")

            if start + batch_size < len(pending_records) and sleep_seconds > 0:
                time.sleep(sleep_seconds)
    finally:
        client.close()

    dim_info = f"dim={vector_dim}, " if vector_dim is not None else ""
    print(f"[Qdrant] Hoàn tất {saved_count}/{total} vectors ({dim_info}model={active_model}) tại {qdrant_path}")
    return saved_count


def run_full_indexing() -> None:
    """Chạy toàn bộ quy trình lập chỉ mục cho cả 3 kho lưu trữ."""
    build_duckdb_index()
    build_bm25_index()
    build_qdrant_index()


if __name__ == "__main__":
    run_full_indexing()