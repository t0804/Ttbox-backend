"""管理员登录接口：密码换会话令牌。"""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import auth_configured, create_session_token, get_role, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginPayload(BaseModel):
    password: str


@router.post("/login")
def login(payload: LoginPayload) -> dict:
    if not auth_configured():
        raise HTTPException(
            status_code=503,
            detail="后端未配置管理员密码（TTBOX_ADMIN_PASSWORD 或 TTBOX_ADMIN_PASSWORD_HASH）",
        )
    if not verify_password(payload.password):
        time.sleep(0.4)  # 简单减缓爆破
        raise HTTPException(status_code=401, detail="密码错误")

    token, expires_at = create_session_token()
    return {"token": token, "expires_at": expires_at, "role": "owner"}


@router.get("/me")
def me(role: str = Depends(get_role)) -> dict:
    return {"role": role, "configured": auth_configured()}


@router.post("/logout", status_code=204)
def logout() -> None:
    # 无状态令牌：客户端删除即可
    return None
