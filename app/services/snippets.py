"""代码片段的存取逻辑（SQLite）。"""

from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from app.db import get_connection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def clean_tags(tags: list[str] | None) -> list[str]:
    result: list[str] = []
    for raw in tags or []:
        tag = (raw or "").strip()
        if tag and len(tag) <= 50 and tag not in result:
            result.append(tag)
    return result[:20]


def _row_to_dict(row: Any) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "language": row["language"],
        "code": row["code"],
        "description": row["description"],
        "tags": json.loads(row["tags"] or "[]"),
        "favorite": bool(row["favorite"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def _filters(
    q: str, language: str, tag: str, favorite: bool | None
) -> tuple[str, list[Any]]:
    where: list[str] = []
    params: list[Any] = []

    if language:
        where.append("language = ?")
        params.append(language)

    if tag:
        where.append("EXISTS (SELECT 1 FROM json_each(tags) WHERE json_each.value = ?)")
        params.append(tag)

    if favorite:
        where.append("favorite = 1")

    if q:
        like = f"%{q}%"
        where.append("(title LIKE ? OR description LIKE ? OR code LIKE ? OR tags LIKE ?)")
        params.extend([like, like, like, like])

    return (" AND ".join(where) if where else "1=1"), params


def list_snippets(
    q: str = "",
    language: str = "",
    tag: str = "",
    favorite: bool | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[dict], int]:
    clause, params = _filters(q, language, tag, favorite)
    with get_connection() as connection:
        total = connection.execute(
            f"SELECT COUNT(*) AS count FROM snippets WHERE {clause}", params
        ).fetchone()["count"]
        rows = connection.execute(
            f"SELECT * FROM snippets WHERE {clause} "
            "ORDER BY favorite DESC, updated_at DESC, id DESC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
    return [_row_to_dict(row) for row in rows], total


def get_snippet(snippet_id: int) -> dict | None:
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM snippets WHERE id = ?", (snippet_id,)).fetchone()
    return _row_to_dict(row) if row else None


def create_snippet(payload: dict) -> dict:
    now = _now()
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO snippets (title, language, code, description, tags, favorite, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                payload["title"],
                payload["language"],
                payload["code"],
                payload["description"],
                json.dumps(clean_tags(payload.get("tags")), ensure_ascii=False),
                1 if payload.get("favorite") else 0,
                now,
                now,
            ),
        )
        row = connection.execute(
            "SELECT * FROM snippets WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return _row_to_dict(row)


def update_snippet(snippet_id: int, payload: dict) -> dict | None:
    with get_connection() as connection:
        row = connection.execute("SELECT id FROM snippets WHERE id = ?", (snippet_id,)).fetchone()
        if not row:
            return None
        connection.execute(
            "UPDATE snippets SET title = ?, language = ?, code = ?, description = ?, "
            "tags = ?, favorite = ?, updated_at = ? WHERE id = ?",
            (
                payload["title"],
                payload["language"],
                payload["code"],
                payload["description"],
                json.dumps(clean_tags(payload.get("tags")), ensure_ascii=False),
                1 if payload.get("favorite") else 0,
                _now(),
                snippet_id,
            ),
        )
        updated = connection.execute(
            "SELECT * FROM snippets WHERE id = ?", (snippet_id,)
        ).fetchone()
    return _row_to_dict(updated) if updated else None


def delete_snippet(snippet_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM snippets WHERE id = ?", (snippet_id,))
    return cursor.rowcount > 0


def get_meta() -> dict:
    with get_connection() as connection:
        total = connection.execute("SELECT COUNT(*) AS count FROM snippets").fetchone()["count"]
        favorites = connection.execute(
            "SELECT COUNT(*) AS count FROM snippets WHERE favorite = 1"
        ).fetchone()["count"]
        language_rows = connection.execute(
            "SELECT language, COUNT(*) AS count FROM snippets GROUP BY language ORDER BY count DESC"
        ).fetchall()
        tag_rows = connection.execute("SELECT tags FROM snippets").fetchall()

    tag_counter: Counter[str] = Counter()
    for row in tag_rows:
        for tag in json.loads(row["tags"] or "[]"):
            tag_counter[tag] += 1

    return {
        "total": total,
        "favorites": favorites,
        "languages": [{"name": row["language"], "count": row["count"]} for row in language_rows],
        "tags": [{"name": name, "count": count} for name, count in tag_counter.most_common(50)],
    }


def export_snippets() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM snippets ORDER BY favorite DESC, updated_at DESC, id DESC"
        ).fetchall()
    return [_row_to_dict(row) for row in rows]
