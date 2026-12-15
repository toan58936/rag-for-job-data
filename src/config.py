import os
from pathlib import Path
from dotenv import load_dotenv

# Thư mục gốc dự án (E:\rag-job-data)
ROOT_DIR = Path(__file__).resolve().parent.parent

# Nạp .env ở gốc dự án; override=True để giá trị trong .env luôn thắng biến môi trường cũ
load_dotenv(ROOT_DIR / ".env", override=True)

# Các tầng dữ liệu theo chuẩn DAG
DATA_DIR = ROOT_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
STORES_DIR = DATA_DIR / "stores"

# Đường dẫn kho chỉ mục & prompt
DUCKDB_PATH = STORES_DIR / "jobs_market.duckdb"
QDRANT_PATH = STORES_DIR / "qdrant_local"
BM25_PATH = STORES_DIR / "bm25_index.pkl"
PROMPTS_DIR = ROOT_DIR / "src" / "prompts"

# Khóa API & cấu hình mô hình (đọc từ môi trường)
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-2.5-flash")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "text-embedding-004")
