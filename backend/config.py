"""Application configuration.

All settings are environment-driven so the app can move between machines
without code changes. A local ``.env`` file is loaded if present.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _path_from_env(name: str, default: Path) -> Path:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    path = Path(raw).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


DATA_DIR = _path_from_env("RISKLENS_DATA_DIR", PROJECT_ROOT / "data")
DB_PATH = _path_from_env("RISKLENS_DB_PATH", DATA_DIR / "risklens.db")
EXPORT_DIR = _path_from_env("RISKLENS_EXPORT_DIR", DATA_DIR / "exports")
FRONTEND_DIST = PROJECT_ROOT / "frontend" / "dist"

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5").strip()
CLAUDE_BASE_URL = os.getenv(
    "CLAUDE_BASE_URL", "https://api.anthropic.com"
).rstrip("/")
CLAUDE_TIMEOUT_SECONDS = float(os.getenv("CLAUDE_TIMEOUT_SECONDS", "45"))
CLAUDE_MAX_TOKENS = int(os.getenv("CLAUDE_MAX_TOKENS", "1600"))

MAX_UPLOAD_BYTES = int(float(os.getenv("RISKLENS_MAX_UPLOAD_MB", "8")) * 1024 * 1024)
MAX_IMPORT_ROWS = int(os.getenv("RISKLENS_MAX_IMPORT_ROWS", "500"))
AUTO_SEED_DEMO = os.getenv("RISKLENS_AUTO_SEED", "1").strip().lower() not in {
    "0",
    "false",
    "no",
}

APP_NAME = "RiskLens"
APP_VERSION = "1.0.0"


def ai_configured() -> bool:
    return bool(ANTHROPIC_API_KEY)


def public_settings() -> dict[str, object]:
    """Expose configuration that is safe to send to the browser."""
    return {
        "ai_configured": ai_configured(),
        "ai_model": CLAUDE_MODEL,
        "ai_base_url": CLAUDE_BASE_URL,
        "storage": "sqlite",
        "db_file": DB_PATH.name,
        "export_dir": "data/exports",
    }