"""简单 API Key 鉴权。

设置了 TTBOX_API_KEY 环境变量时，所有 /api 接口（健康检查除外）都要求
请求头 X-API-Key 与它一致；未设置时不校验，方便本地开发。
"""

from __future__ import annotations

import os
import secrets

from fastapi import Header, HTTPException


def require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> None:
    expected = os.getenv("TTBOX_API_KEY", "").strip()
    if not expected:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key, expected):
        raise HTTPException(
            status_code=401,
            detail="API Key 无效或缺失",
            headers={"WWW-Authenticate": "X-API-Key"},
        )
