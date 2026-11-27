"""SQLite storage layer.

The database is deliberately plain SQLite + standard-library ``sqlite3`` so the
tool has no ORM migration machinery to maintain. The public repository functions
in ``repository.py`` isolate callers from SQL, making it possible to later swap
in another data source without touching API/report code.
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from . import config
from .domain import DEFAULT_SETTINGS, now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS risks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    risk_code TEXT UNIQUE,
    title_zh TEXT NOT NULL,
    title_en TEXT NOT NULL DEFAULT '',
    description_zh TEXT NOT NULL DEFAULT '',
    description_en TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'other',
    owner TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in_progress', 'closed')),
    likelihood INTEGER NOT NULL DEFAULT 3
        CHECK (likelihood BETWEEN 1 AND 5),
    impact INTEGER NOT NULL DEFAULT 3
        CHECK (impact BETWEEN 1 AND 5),
    score INTEGER NOT NULL DEFAULT 9,
    priority TEXT NOT NULL DEFAULT 'P3'
        CHECK (priority IN ('P1', 'P2', 'P3', 'P4')),
    mitigation_zh TEXT NOT NULL DEFAULT '',
    mitigation_en TEXT NOT NULL DEFAULT '',
    due_date TEXT,
    tags_json TEXT NOT NULL DEFAULT '[]',
    source TEXT NOT NULL DEFAULT 'manual',
    ai_summary_zh TEXT NOT NULL DEFAULT '',
    ai_summary_en TEXT NOT NULL DEFAULT '',
    ai_rationale_zh TEXT NOT NULL DEFAULT '',
    ai_rationale_en TEXT NOT NULL DEFAULT '',
    ai_analyzed_at TEXT,
    ai_model TEXT,
    closed_at TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_risks_status ON risks(status);
CREATE INDEX IF NOT EXISTS idx_risks_updated ON risks(updated_at DESC);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id TEXT,
    action TEXT NOT NULL,
    actor TEXT NOT NULL DEFAULT 'user',
    summary_zh TEXT NOT NULL DEFAULT '',
    summary_en TEXT NOT NULL DEFAULT '',
    before_json TEXT,
    after_json TEXT,
    metadata_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_entity
    ON audit_logs(entity_type, entity_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_audit_time ON audit_logs(timestamp DESC);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    report_code TEXT UNIQUE NOT NULL,
    generated_at TEXT NOT NULL,
    formats TEXT NOT NULL DEFAULT '',
    filters_json TEXT NOT NULL DEFAULT '{}',
    risk_count INTEGER NOT NULL DEFAULT 0,
    high_impact_count INTEGER NOT NULL DEFAULT 0,
    active_count INTEGER NOT NULL DEFAULT 0,
    closed_count INTEGER NOT NULL DEFAULT 0,
    summary_zh TEXT NOT NULL DEFAULT '',
    summary_en TEXT NOT NULL DEFAULT '',
    file_paths_json TEXT NOT NULL DEFAULT '{}',
    created_by TEXT NOT NULL DEFAULT 'user'
);

CREATE TABLE IF NOT EXISTS report_items (
    report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
    risk_id INTEGER NOT NULL,
    risk_code TEXT NOT NULL,
    title_zh TEXT NOT NULL,
    title_en TEXT NOT NULL DEFAULT '',
    revision INTEGER NOT NULL,
    status TEXT NOT NULL,
    impact INTEGER NOT NULL,
    score INTEGER NOT NULL,
    priority TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (report_id, risk_id)
);

CREATE INDEX IF NOT EXISTS idx_report_items_risk ON report_items(risk_id);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def ensure_directories() -> None:
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.EXPORT_DIR.mkdir(parents=True, exist_ok=True)


def connect() -> sqlite3.Connection:
    ensure_directories()
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    ensure_directories()
    with db() as conn:
        conn.executescript(SCHEMA)
        for key, value in DEFAULT_SETTINGS.items():
            conn.execute(
                "INSERT OR IGNORE INTO settings (key, value, updated_at) VALUES (?, ?, ?)",
                (key, value, now_iso()),
            )


def database_file() -> Path:
    return config.DB_PATH