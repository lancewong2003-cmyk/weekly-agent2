from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone


logger = logging.getLogger(__name__)


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            feishu_id TEXT NOT NULL UNIQUE,
            team TEXT
        );

        CREATE TABLE IF NOT EXISTS weekly_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL,
            week TEXT NOT NULL,
            raw_text TEXT NOT NULL,
            structured_text TEXT NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('pending', 'missing_info', 'complete')),
            created_at TEXT NOT NULL,
            FOREIGN KEY(employee_id) REFERENCES employees(id),
            UNIQUE(employee_id, week)
        );

        CREATE TABLE IF NOT EXISTS summary_dispatches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            week TEXT NOT NULL UNIQUE,
            status TEXT NOT NULL CHECK(status IN ('pending', 'sent', 'failed')),
            summary_text TEXT,
            sent_at TEXT
        );
        """
    )
    conn.commit()
    logger.info("Database tables initialized")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
