"""SQLite 连接与建表。

数据库文件路径可通过 TTBOX_DB_PATH 覆盖，默认 backend/data/ttbox.db。
使用 WAL 模式；代码片段量级不大，搜索用 LIKE 保证中英文都能子串匹配。
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "data" / "ttbox.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS snippets (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  title       TEXT    NOT NULL,
  language    TEXT    NOT NULL DEFAULT 'text',
  code        TEXT    NOT NULL DEFAULT '',
  description TEXT    NOT NULL DEFAULT '',
  tags        TEXT    NOT NULL DEFAULT '[]',
  favorite    INTEGER NOT NULL DEFAULT 0,
  created_at  TEXT    NOT NULL,
  updated_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_snippets_language ON snippets(language);
CREATE INDEX IF NOT EXISTS idx_snippets_updated ON snippets(updated_at DESC);

CREATE TABLE IF NOT EXISTS tool_visibility (
  tool_id    TEXT    PRIMARY KEY,
  visible    INTEGER NOT NULL DEFAULT 1,
  updated_at TEXT    NOT NULL
);
"""


def database_path() -> Path:
    override = os.getenv("TTBOX_DB_PATH")
    return Path(override) if override else DEFAULT_DB_PATH


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


@contextmanager
def get_connection():
    connection = connect()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with get_connection() as connection:
        connection.executescript(SCHEMA)
