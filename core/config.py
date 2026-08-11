"""Personal AI OS — configuration loader."""
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
KB_DIR = DATA_DIR / "knowledge"
WORKSPACE_DIR = DATA_DIR / "workspace"
DB_PATH = DATA_DIR / "paios.db"
SESSION_FILE = BASE_DIR / "session.md"

for _d in (DATA_DIR, KB_DIR, WORKSPACE_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def get(key: str, default: str = "") -> str:
    return os.getenv(key, default)


OLLAMA_HOST = get("OLLAMA_HOST", "http://localhost:11434")
LLM_MODEL = get("LLM_MODEL", "llama3:latest")
EMBED_MODEL = get("EMBED_MODEL", "nomic-embed-text")
FALLBACK_MODE = get("LLM_FALLBACK_MODE", "lite")
APP_NAME = get("APP_NAME", "Personal AI OS")
ADMIN_PASSWORD = get("ADMIN_PASSWORD", "admin123")
MEDIUM_RISK_POLICY = get("MEDIUM_RISK_POLICY", "prompt")
