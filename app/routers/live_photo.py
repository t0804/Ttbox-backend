"""Live Photo 生成接口：上传视频 → 返回单个 .livp（内含 HEIC + MOV）。"""

from __future__ import annotations

import os
import shutil
import tempfile
import uuid
import zipfile
from datetime import datetime
from pathlib import Path

import pillow_heif
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.services.exif import build_exif
from app.services.video import VideoError, extract_still, probe_video, transcode_live_video

# 让 Pillow 支持读写 HEIC
pillow_heif.register_heif_opener()

router = APIRouter(tags=["live-photo"])

MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
MAX_CLIP_SECONDS = 15.0


def _work_dir() -> Path:
    base = os.getenv("TTBOX_WORK_DIR")
    if base:
        path = Path(base)
        path.mkdir(parents=True, exist_ok=True)
        return path
    return Path(tempfile.mkdtemp(prefix="ttbox-live-photo-"))


@router.post("/live-photo")
def create_live_photo(
    file: UploadFile = File(...),
    time: float | None = Form(None),
    duration: float = Form(3.0),
    max_width: int = Form(1920),
) -> Response:
    if duration < 0.5 or duration > MAX_CLIP_SECONDS:
        raise HTTPException(400, f"视频时长需在 0.5 ~ {MAX_CLIP_SECONDS:g} 秒之间")
    if max_width < 240 or max_width > 3840:
        raise HTTPException(400, "max_width 需在 240 ~ 3840 之间")

    work_dir = _work_dir()
    src_path = work_dir / "input.bin"
    try:
        size = 0
        with src_path.open("wb") as target:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "文件超过 500 MB 限制")
                target.write(chunk)
        if size == 0:
            raise HTTPException(400, "上传文件为空")

        try:
            info = probe_video(src_path)
        except VideoError as exc:
            raise HTTPException(400, str(exc)) from exc

        video_duration = info["duration"]
        still_time = time if time is not None else video_duration / 2
        still_time = min(max(still_time, 0.0), max(video_duration - 0.05, 0.0))

        clip = min(duration, video_duration) if video_duration else duration
        start = min(max(still_time - clip / 2, 0.0), max(video_duration - clip, 0.0))

        asset_id = str(uuid.uuid4()).upper()

        try:
            image = extract_still(src_path, still_time, max_width)
        except VideoError as exc:
            raise HTTPException(400, f"抽帧失败：{exc}") from exc

        # 静帧：HEIC + Apple MakerNote 里的 ContentIdentifier
        heic_path = work_dir / "still.heic"
        image.save(
            heic_path,
            format="HEIF",
            quality=90,
            exif=build_exif(asset_id, image.width, image.height),
        )

        mov_path = work_dir / "video.mov"
        try:
            result = transcode_live_video(src_path, mov_path, asset_id, start, clip, max_width)
        except VideoError as exc:
            raise HTTPException(400, f"视频转码失败：{exc}") from exc
        except Exception as exc:  # PyAV/编码器异常
            raise HTTPException(500, f"视频转码失败：{exc}") from exc

        # .livp 是 Apple 的实况照片单文件封装：store-only ZIP，内含同名 HEIC + MOV
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        livp_path = work_dir / f"IMG_{stamp}.livp"
        with zipfile.ZipFile(livp_path, "w", zipfile.ZIP_STORED) as archive:
            archive.write(heic_path, f"IMG_{stamp}.HEIC")
            archive.write(mov_path, f"IMG_{stamp}.MOV")
        payload = livp_path.read_bytes()

        headers = {
            "Content-Disposition": f'attachment; filename="IMG_{stamp}.livp"',
            "X-Live-Photo-Id": asset_id,
            "X-Video-Duration": f'{result["duration"]:.2f}',
        }
        return Response(content=payload, media_type="application/octet-stream", headers=headers)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
