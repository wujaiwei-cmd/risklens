"""Test configuration: isolated SQLite database and local-only AI."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_TEMP_ROOT = Path(tempfile.mkdtemp(prefix="risklens-tests-"))
os.environ["RISKLENS_DATA_DIR"] = str(_TEMP_ROOT)
os.environ["RISKLENS_DB_PATH"] = str(_TEMP_ROOT / "test.db")
os.environ["RISKLENS_EXPORT_DIR"] = str(_TEMP_ROOT / "exports")
os.environ["RISKLENS_AUTO_SEED"] = "0"
os.environ["ANTHROPIC_API_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from backend import repository  # noqa: E402
from backend.database import init_db  # noqa: E402
from backend.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean_database(client):
    init_db()
    repository.purge_all()
    yield


def risk_payload(**overrides):
    payload = {
        "title_zh": "核心接口联调延后",
        "title_en": "Core API integration delayed",
        "description_zh": "支付接口仍有字段未确认，联调窗口顺延，可能压缩 UAT。",
        "description_en": "Two payment API fields remain unconfirmed, compressing UAT.",
        "category": "technical",
        "owner": "陈默 / Mo Chen",
        "status": "open",
        "likelihood": 4,
        "impact": 5,
        "mitigation_zh": "冻结接口契约，按日跟踪未决字段并保留回滚开关。",
        "mitigation_en": "Freeze the API contract, track open fields daily and keep a rollback switch.",
        "due_date": "2026-12-08",
        "tags": ["接口", "关键路径"],
    }
    payload.update(overrides)
    return payload