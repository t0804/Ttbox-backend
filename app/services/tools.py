"""工具箱插件的可见性存取逻辑（SQLite）。

插件目录（id/名称/图标等）由前端 `src/plugins/index.ts` 硬编码，
后端只保存被管理员隐藏的插件 id；没有记录的插件默认可见。
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.db import get_connection


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_hidden_tools() -> list[str]:
    """按 tool_id 排序返回被隐藏的插件 id。"""
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT tool_id FROM tool_visibility WHERE visible = 0 ORDER BY tool_id"
        ).fetchall()
    return [row["tool_id"] for row in rows]


def set_hidden_tools(hidden_tools: list[str]) -> list[str]:
    """整体覆盖隐藏列表，返回保存后的隐藏 id 列表。"""
    now = _now()
    with get_connection() as connection:
        connection.execute("DELETE FROM tool_visibility")
        rows = [(tool_id, 0, now) for tool_id in hidden_tools]
        if rows:
            connection.executemany(
                "INSERT INTO tool_visibility (tool_id, visible, updated_at) VALUES (?, ?, ?)",
                rows,
            )
    return sorted(hidden_tools)
