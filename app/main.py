"""Ttbox 后端服务入口。

启动：
    uvicorn app.main:app --reload --port 8000

鉴权：
    - 读接口（代码库列表/详情/统计/健康检查）公开
    - 写接口（新增/修改/删除/导出、Live Photo 转码）需要管理员
    - 管理员通过 POST /api/auth/login 用密码换取 Bearer 令牌
"""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import require_owner
from app.db import init_db
from app.env import load_env
from app.routers.auth import router as auth_router
from app.routers.live_photo import router as live_photo_router
from app.routers.snippets import router as snippets_router
from app.routers.tools import router as tools_router

# 先加载项目根目录的 .env，再建表（幂等）
load_env()
init_db()

app = FastAPI(title="Ttbox Backend", version="0.4.0")

# 本地开发：允许前端 dev server / 打包页面直接调用
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Live-Photo-Id", "X-Video-Duration"],
)

app.include_router(auth_router, prefix="/api")
app.include_router(live_photo_router, prefix="/api", dependencies=[Depends(require_owner)])
app.include_router(snippets_router, prefix="/api")
app.include_router(tools_router, prefix="/api")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "ttbox-backend", "version": app.version}
