"""设置管理员密码：生成哈希并写入项目根目录的 .env。

用法（在 backend 根目录）：

    python scripts/set_password.py

脚本会：
1. 提示输入两次密码
2. 生成 PBKDF2 哈希，写入 .env 的 TTBOX_ADMIN_PASSWORD_HASH
3. 如果没有 TTBOX_SESSION_SECRET，自动生成一个
4. 提示重启 uvicorn

也支持非交互：python scripts/set_password.py --password 你的密码
"""

from __future__ import annotations

import argparse
import getpass
import os
import secrets
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app.auth import hash_password  # noqa: E402

ENV_FILE = BASE_DIR / ".env"
SECRET_KEY = "TTBOX_SESSION_SECRET"
HASH_KEY = "TTBOX_ADMIN_PASSWORD_HASH"
PLAIN_KEY = "TTBOX_ADMIN_PASSWORD"


def _read_env_lines() -> list[str]:
    if not ENV_FILE.exists():
        return []
    return ENV_FILE.read_text(encoding="utf-8").splitlines()


def _without_password_lines(lines: list[str]) -> list[str]:
    return [
        line
        for line in lines
        if not line.strip().startswith((f"{HASH_KEY}=", f"{PLAIN_KEY}="))
    ]


def _has_key(lines: list[str], key: str) -> bool:
    return any(line.strip().startswith(f"{key}=") for line in lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="设置 Ttbox 管理员密码")
    parser.add_argument("--password", help="直接指定密码（会留在命令历史里，不推荐）")
    args = parser.parse_args()

    password = args.password
    if not password:
        password = getpass.getpass("设置管理员密码: ")
        confirm = getpass.getpass("再输入一次: ")
        if password != confirm:
            print("两次输入不一致")
            return 1

    if len(password) < 4:
        print("密码至少 4 位")
        return 1

    lines = _without_password_lines(_read_env_lines())
    lines.append(f"{HASH_KEY}={hash_password(password)}")
    if not _has_key(lines, SECRET_KEY):
        lines.append(f"{SECRET_KEY}={secrets.token_urlsafe(48)}")

    ENV_FILE.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")

    print(f"已写入 {ENV_FILE}")
    print("请重启 uvicorn 后使用新密码登录 /admin")

    if os.getenv(HASH_KEY) or os.getenv(PLAIN_KEY):
        print()
        print("警告：当前终端里还设置了管理员密码环境变量，它会覆盖 .env。")
        print("请先执行：")
        print("  Remove-Item Env:TTBOX_ADMIN_PASSWORD_HASH -ErrorAction SilentlyContinue")
        print("  Remove-Item Env:TTBOX_ADMIN_PASSWORD -ErrorAction SilentlyContinue")
        print("或者直接新开一个终端再启动 uvicorn。")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
