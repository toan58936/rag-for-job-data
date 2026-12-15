from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src import config

MAX_CHUNK_CHARS = 1800
CHUNK_OVERLAP_CHARS = 200


def _ensure_list(value: Any) -> list[str]:
    """Đảm bảo cột mảng đọc từ Parquet luôn là list[str] thuần của Python."""
    if value is None:
        return []
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        return [str(x).strip() for x in value if x is not None and str(x).strip()]
    text = str(value).strip()
    return [text] if text else []


def _safe_float(value: Any) -> float | None:
    """Chuyển NaN thành None để tương thích hoàn toàn với JSON/Qdrant payload."""
    if value is None or pd.isna(value):
        return None
    return float(value)


def _split_long_section(text: str, max_chars: int = MAX_CHUNK_CHARS, overlap: int = CHUNK_OVERLAP_CHARS) -> list[str]:
    """Chia nhỏ đoạn văn bản nếu vượt quá max_chars, ưu tiên cắt tại điểm xuống dòng."""
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    parts: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + max_chars, text_len)
        if end < text_len:
            newline_pos = text.rfind("\n", start + max_chars // 2, end)
            if newline_pos != -1:
                end = newline_pos
            else:
                space_pos = text.rfind(" ", start + max_chars // 2, end)
                if space_pos != -1:
                    end = space_pos

        chunk_body = text[start:end].strip()
        if chunk_body:
            parts.append(chunk_body)

        if end >= text_len:
            break
        start = max(end - overlap, start + 1)

    return parts


def _build_context_header(row: pd.Series, locations: list[str], skills: list[str]) -> str:
    """Tạo dòng ngữ cảnh tóm tắt gắn lên đầu mỗi chunk."""
    loc_str = ", ".join(locations) if locations else "Chưa rõ"
    skill_str = ", ".join(skills) if skills else "Không liệt kê"
    return (
        f"Vị trí: {row['title']} | Công ty: {row['company_name']} | "
        f"Vai trò: {row['job_role']} | Cấp bậc: {row['seniority_level']} | "
        f"Hình thức: {row['work_mode']} | Địa điểm: {loc_str} | Kỹ năng: {skill_str}"
    )


def build_job_corpus(
    clean_path: Path | None = None,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """Đọc jobs_clean.parquet và tạo tập chunks kèm metadata cho Qdrant & BM25."""
    if clean_path is None:
        clean_path = config.PROCESSED_DATA_DIR / "jobs_clean.parquet"
    if not clean_path.exists():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu sạch tại {clean_path}. Hãy chạy clean.py trước.")

    df = pd.read_parquet(clean_path)
    records: list[dict[str, Any]] = []

    for _, row in df.iterrows():
        locations = _ensure_list(row.get("locations"))
        skills = _ensure_list(row.get("job_skills"))
        header = _build_context_header(row, locations, skills)

        # Ghép địa chỉ cụ thể vào mục benefits nếu có để tăng độ phủ tìm kiếm địa điểm
        benefits_text = str(row.get("benefits_raw", "") or "").strip()
        location_raw = str(row.get("location_raw", "") or "").strip()
        if location_raw:
            benefits_text = f"{benefits_text}\nĐịa chỉ làm việc: {location_raw}".strip()

        sections = [
            ("description", str(row.get("description_raw", "") or "").strip()),
            ("requirements", str(row.get("requirements_raw", "") or "").strip()),
            ("benefits", benefits_text),
        ]

        base_metadata = {
            "job_id": str(row["job_id"]),
            "source": str(row["source"]),
            "title": str(row["title"]),
            "company_name": str(row["company_name"]),
            "job_role": str(row["job_role"]),
            "seniority_level": str(row["seniority_level"]),
            "work_mode": str(row["work_mode"]),
            "locations": locations,
            "job_skills": skills,
            "salary_status": str(row["salary_status"]),
            "salary_min": _safe_float(row.get("salary_min")),
            "salary_max": _safe_float(row.get("salary_max")),
            "salary_currency": str(row["salary_currency"]),
            "experience_raw": str(row.get("experience_raw", "") or ""),
            "posted_date": str(row.get("posted_date", "") or ""),
            "url": str(row["url"]),
        }

        for section_name, section_text in sections:
            sub_parts = _split_long_section(section_text)
            for part_idx, part_text in enumerate(sub_parts):
                chunk_id = f"{row['source']}_{row['job_id']}_{section_name}_{part_idx}"
                enriched_text = f"{header}\n[{section_name.upper()}]\n{part_text}"

                records.append(
                    {
                        "chunk_id": chunk_id,
                        "chunk_type": section_name,
                        "text": enriched_text,
                        **base_metadata,
                    }
                )

    corpus_df = pd.DataFrame(records)

    if output_path is None:
        output_path = config.PROCESSED_DATA_DIR / "job_chunks.parquet"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    corpus_df.to_parquet(output_path, index=False)

    return corpus_df


if __name__ == "__main__":
    chunks_df = build_job_corpus()
    print(f"Đã tạo {len(chunks_df)} chunks từ dữ liệu sạch và lưu vào {config.PROCESSED_DATA_DIR / 'job_chunks.parquet'}")