"""Live Photo 生成接口：上传视频 → 返回 JPG + MOV 压缩包。"""

from __future__ import annotations

import os
import shutil
import tempfile
import uuid
import zipfile
from datetime import datetime
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response

from app.services.exif import build_exif
from app.services.video import VideoError, extract_still, probe_video, transcode_live_video

router = APIRouter(tags=["live-photo"])

MAX_UPLOAD_BYTES = 500 * 1024 * 1024  # 500 MB
MAX_CLIP_SECONDS = 15.0

ZIP_README = """Ttbox 生成的 Live Photo 配对文件

- IMG_*.JPG：静帧照片（EXIF 内写入 Apple ContentIdentifier）
- IMG_*.MOV：Live Photo 视频（QuickTime 元数据写入同一个 ContentIdentifier）

导入 iPhone：
1. 把这两个文件放在同一目录，保持文件名一致
2. 通过 AirDrop / 「文件」App 传到 iPhone
3. 在「照片」App 导入，或在「文件」里全选后共享 → 存储到照片

注意：两个文件必须一起导入，缺一不可。
"""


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

        jpg_path = work_dir / "still.jpg"
        image.save(
            jpg_path,
            "JPEG",
            quality=92,
            exif=build_exif(asset_id, image.width, image.height),
        )

        mov_path = work_dir / "video.mov"
        try:
            result = transcode_live_video(src_path, mov_path, asset_id, start, clip, max_width)
        except VideoError as exc:
            raise HTTPException(400, f"视频转码失败：{exc}") from exc
        except Exception as exc:  # PyAV/编码器异常
            raise HTTPException(500, f"视频转码失败：{exc}") from exc

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(jpg_path, f"IMG_{stamp}.JPG")
            archive.write(mov_path, f"IMG_{stamp}.MOV")
            archive.writestr("导入说明.txt", ZIP_README)
        payload = zip_buffer.getvalue()

        headers = {
            "Content-Disposition": f'attachment; filename="live-photo-{stamp}.zip"',
            "X-Live-Photo-Id": asset_id,
            "X-Video-Duration": f'{result["duration"]:.2f}',
        }
        return Response(content=payload, media_type="application/zip", headers=headers)
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
