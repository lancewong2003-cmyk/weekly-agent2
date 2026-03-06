from __future__ import annotations

import sqlite3
from pathlib import Path

from config import settings


def get_connection() -> sqlite3.Connection:
    db_path = Path(settings.sqlite_path).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn
