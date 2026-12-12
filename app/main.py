"""Ttbox 后端服务入口。

启动：
    uvicorn app.main:app --reload --port 8000

鉴权：
    设置 TTBOX_API_KEY 后，除 /api/health 外的接口都要求 X-API-Key 请求头。
"""

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import require_api_key
from app.db import init_db
from app.routers.live_photo import router as live_photo_router
from app.routers.snippets import router as snippets_router

# 启动时建表（幂等）
init_db()

app = FastAPI(title="Ttbox Backend", version="0.2.0")

# 本地开发：允许前端 dev server / 打包页面直接调用
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Live-Photo-Id", "X-Video-Duration"],
)

app.include_router(live_photo_router, prefix="/api", dependencies=[Depends(require_api_key)])
app.include_router(snippets_router, prefix="/api", dependencies=[Depends(require_api_key)])


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "ttbox-backend", "version": app.version}
