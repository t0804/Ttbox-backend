"""Ttbox 后端服务入口。

启动：
    uvicorn app.main:app --reload --port 8000
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.live_photo import router as live_photo_router

app = FastAPI(title="Ttbox Backend", version="0.1.0")

# 本地开发：允许前端 dev server / 打包页面直接调用
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition", "X-Live-Photo-Id", "X-Video-Duration"],
)

app.include_router(live_photo_router, prefix="/api")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "ttbox-backend"}
