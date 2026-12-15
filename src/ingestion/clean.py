import json
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src import config

EXTRA_FIELDS = [
    "requirements_raw",
    "benefits_raw",
    "experience_raw",
    "job_expertise",
    "location_raw",
    "salary_raw",
]

USD_TO_VND_RATE = 25.4  # Tỷ giá quy đổi nhất quán với dữ liệu ITviec hiện có


def _to_str_list(value: Any) -> list[str]:
    """Chuyển đổi ndarray / tuple / None thành list[str] thuần của Python."""
    if value is None:
        return []
    if isinstance(value, np.ndarray):
        value = value.tolist()
    if isinstance(value, (list, tuple)):
        return [str(item).strip() for item in value if item is not None and str(item).strip()]
    text = str(value).strip()
    return [text] if text else []


def _clean_text(value: Any) -> str:
    """Làm sạch khoảng trắng thừa nhưng giữ nguyên ngắt dòng giữa các đoạn."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned


def _unpack_source_extra(df: pd.DataFrame) -> pd.DataFrame:
    """Bóc tách các trường quan trọng từ cột JSON 'source_extra' thành các cột riêng."""
    def parse_row(raw_json: Any) -> dict[str, str]:
        if not raw_json or not isinstance(raw_json, str):
            return {k: "" for k in EXTRA_FIELDS}
        try:
            data = json.loads(raw_json)
        except json.JSONDecodeError:
            return {k: "" for k in EXTRA_FIELDS}
        return {k: _clean_text(data.get(k, "")) for k in EXTRA_FIELDS}

    extracted = df["source_extra"].apply(parse_row).apply(pd.Series)
    return pd.concat([df, extracted], axis=1)


def _fix_salary_anomalies(df: pd.DataFrame) -> pd.DataFrame:
    """Sửa lỗi parser ở các tin non-fresher có salary_min < 5 triệu dựa vào salary_raw."""
    df = df.copy()
    mask_suspect = (df["salary_min"].notna()) & (df["salary_min"] < 5.0) & (df["seniority_level"] != "fresher")

    for idx in df[mask_suspect].index:
        raw = str(df.at[idx, "salary_raw"]).lower().replace(",", "")

        # Trường hợp 1: "tới 40 triệu" / "up to 30 triệu"
        match_vnd_upto = re.search(r"(?:tới|up to)\s*(\d+(?:\.\d+)?)\s*triệu", raw)
        if match_vnd_upto:
            df.at[idx, "salary_min"] = np.nan
            df.at[idx, "salary_max"] = float(match_vnd_upto.group(1))
            continue

        # Trường hợp 2: "up to 37000$ /year" -> quy đổi sang triệu VND / tháng
        match_usd_year = re.search(r"(?:up to|tới)?\s*(\d+(?:\.\d+)?)\s*\$\s*/\s*year", raw)
        if match_usd_year:
            annual_usd = float(match_usd_year.group(1))
            monthly_vnd_millions = round((annual_usd * USD_TO_VND_RATE / 1000.0) / 12.0, 1)
            df.at[idx, "salary_min"] = np.nan
            df.at[idx, "salary_max"] = monthly_vnd_millions
            continue

        # Các trường hợp không parse lại được -> đặt về NaN để không làm lệch thống kê
        df.at[idx, "salary_min"] = np.nan
        df.at[idx, "salary_max"] = np.nan

    return df


def clean_jobs_data(
    raw_dir: Path = config.RAW_DATA_DIR,
    output_path: Path | None = None,
) -> pd.DataFrame:
    """Đọc toàn bộ parquet trong raw_dir, làm sạch, hợp nhất và lưu ra processed."""
    parquet_files = sorted(raw_dir.glob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(f"Không tìm thấy file .parquet nào trong {raw_dir}")

    df = pd.concat([pd.read_parquet(f) for f in parquet_files], ignore_index=True)

    # 1. Bóc tách JSON source_extra
    df = _unpack_source_extra(df)

    # 2. Làm sạch các cột văn bản chính
    df["description_raw"] = df["description_raw"].apply(_clean_text)
    df["title"] = df["title"].apply(_clean_text)
    df["company_name"] = df["company_name"].apply(_clean_text)

    # 3. Chuẩn hóa kiểu list cho mảng locations và job_skills
    df["locations"] = df["locations"].apply(_to_str_list)
    df["job_skills"] = df["job_skills"].apply(_to_str_list)

    # 4. Sửa các bản ghi lương bị lỗi parser
    df = _fix_salary_anomalies(df)

    # 5. Khử trùng lặp nội bộ và chéo nguồn
    df = df.drop_duplicates(subset=["source", "job_id"], keep="first")
    df = df.drop_duplicates(subset=["company_name", "title"], keep="first")
    df = df.reset_index(drop=True)

    # 6. Lưu kết quả ra tầng processed
    if output_path is None:
        output_path = config.PROCESSED_DATA_DIR / "jobs_clean.parquet"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)

    return df


if __name__ == "__main__":
    cleaned_df = clean_jobs_data()
    print(f"Đã làm sạch và lưu {len(cleaned_df)} bản ghi vào {config.PROCESSED_DATA_DIR / 'jobs_clean.parquet'}")