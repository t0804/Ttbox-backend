"""鉴权：公开只读 + 管理员（密码登录 / API Key）写操作。

环境变量：
- TTBOX_ADMIN_PASSWORD_HASH：PBKDF2 哈希（推荐，公网必须用这个或明文密码）
- TTBOX_ADMIN_PASSWORD：明文密码（本地开发方便，不推荐公网）
- TTBOX_SESSION_SECRET：会话令牌签名密钥；未设置时退回 TTBOX_API_KEY，再退回进程随机值
- TTBOX_SESSION_TTL_HOURS：会话有效期，默认 168 小时
- TTBOX_API_KEY：可选的脚本/兼容密钥，同时具备 owner 权限

未配置任何密码/密钥时，写操作放行（方便本地开发）；公网部署必须配置。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from datetime import datetime, timezone

from fastapi import Depends, Header, HTTPException

_PBKDF2_ITERATIONS = 200_000
_EPHEMERAL_SECRET = secrets.token_bytes(32)


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name) or default).strip()


def auth_configured() -> bool:
    """是否配置了任何管理员凭据。"""
    return bool(
        _env("TTBOX_ADMIN_PASSWORD_HASH")
        or _env("TTBOX_ADMIN_PASSWORD")
        or _env("TTBOX_API_KEY")
    )


def hash_password(password: str) -> str:
    """生成可直接放进 TTBOX_ADMIN_PASSWORD_HASH 的哈希。"""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str) -> bool:
    stored = _env("TTBOX_ADMIN_PASSWORD_HASH")
    if stored:
        try:
            algorithm, iterations, salt_hex, digest_hex = stored.split("$")
            if algorithm != "pbkdf2_sha256":
                return False
            salt = bytes.fromhex(salt_hex)
            expected = bytes.fromhex(digest_hex)
            actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    plain = _env("TTBOX_ADMIN_PASSWORD")
    if plain:
        return hmac.compare_digest(password.encode("utf-8"), plain.encode("utf-8"))
    return False


def _session_secret() -> bytes:
    secret = _env("TTBOX_SESSION_SECRET")
    if secret:
        return secret.encode("utf-8")
    api_key = _env("TTBOX_API_KEY")
    if api_key:
        return api_key.encode("utf-8")
    return _EPHEMERAL_SECRET


def _ttl_seconds() -> int:
    try:
        hours = int(_env("TTBOX_SESSION_TTL_HOURS", "168"))
    except ValueError:
        hours = 168
    return max(1, hours) * 3600


def create_session_token() -> tuple[str, str]:
    """返回 (token, 过期时间 ISO 字符串)。"""
    expires_at = int(time.time()) + _ttl_seconds()
    payload = {"sub": "owner", "exp": expires_at}
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).rstrip(b"=")
    signature = hmac.new(_session_secret(), payload_b64, hashlib.sha256).digest()
    signature_b64 = base64.urlsafe_b64encode(signature).rstrip(b"=")
    token = f"{payload_b64.decode()}.{signature_b64.decode()}"
    expires_iso = datetime.fromtimestamp(expires_at, tz=timezone.utc).isoformat(timespec="seconds")
    return token, expires_iso


def verify_session_token(token: str) -> bool:
    try:
        payload_b64, signature_b64 = token.split(".", 1)
    except ValueError:
        return False
    try:
        expected = hmac.new(_session_secret(), payload_b64.encode("utf-8"), hashlib.sha256).digest()
        signature = base64.urlsafe_b64decode(signature_b64 + "=" * (-len(signature_b64) % 4))
        if not hmac.compare_digest(signature, expected):
            return False
        payload = json.loads(base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4)))
        return payload.get("sub") == "owner" and int(payload.get("exp", 0)) > int(time.time())
    except Exception:
        return False


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, value = authorization.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def _api_key_valid(x_api_key: str | None) -> bool:
    expected = _env("TTBOX_API_KEY")
    if not expected or not x_api_key:
        return False
    return hmac.compare_digest(x_api_key.encode("utf-8"), expected.encode("utf-8"))


def optional_owner(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> bool:
    """判断当前请求是否具备 owner 权限；未配置凭据时视为 owner（本地开发）。"""
    if not auth_configured():
        return True
    if _api_key_valid(x_api_key):
        return True
    token = _bearer_token(authorization)
    return bool(token and verify_session_token(token))


def require_owner(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    """写操作依赖：必须是 owner。"""
    if optional_owner(authorization, x_api_key):
        return
    raise HTTPException(
        status_code=401,
        detail="需要管理员登录",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_role(is_owner: bool = Depends(optional_owner)) -> str:
    return "owner" if is_owner else "guest"
