"""视频处理：抽取静帧、截取片段并转成 QuickTime MOV。"""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path

import av
from PIL import Image


class VideoError(Exception):
    """视频无法处理时抛出。"""


def probe_video(path: str | Path) -> dict:
    """读取视频基本信息。"""
    with av.open(str(path)) as container:
        if not container.streams.video:
            raise VideoError("文件里没有视频流")
        stream = container.streams.video[0]
        duration = float(container.duration / av.time_base) if container.duration else 0.0
        fps = float(stream.average_rate) if stream.average_rate else 30.0
        return {
            "duration": duration,
            "width": stream.codec_context.width,
            "height": stream.codec_context.height,
            "fps": fps,
            "has_audio": bool(container.streams.audio),
            "codec": stream.codec_context.name,
        }


def extract_still(path: str | Path, time_sec: float, max_width: int = 1920) -> Image.Image:
    """在指定时间点抽取一帧，返回 RGB 的 PIL Image。"""
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        if time_sec > 0:
            container.seek(int(time_sec * av.time_base), backward=True)
        frame = None
        for candidate in container.decode(stream):
            if candidate.pts is None:
                continue
            frame = candidate
            if float(candidate.pts * candidate.time_base) >= time_sec:
                break
        if frame is None:
            raise VideoError("无法读取视频帧")

        image = frame.to_image().convert("RGB")
        if image.width > max_width:
            height = round(image.height * max_width / image.width)
            image = image.resize((max_width, height), Image.LANCZOS)
        return image


def transcode_live_video(
    src: str | Path,
    dst: str | Path,
    asset_id: str,
    start: float,
    duration: float,
    max_width: int = 1920,
) -> dict:
    """截取 [start, start+duration) 片段转成 H.264 MOV，并写入 Live Photo 元数据。"""
    start = max(0.0, start)
    duration = max(0.5, duration)

    with av.open(str(src)) as inp:
        if not inp.streams.video:
            raise VideoError("文件里没有视频流")
        in_stream = inp.streams.video[0]
        out_width, out_height = _fit_size(
            in_stream.codec_context.width, in_stream.codec_context.height, max_width
        )
        fps = in_stream.average_rate or Fraction(30, 1)
        if float(fps) <= 0:
            fps = Fraction(30, 1)

        out = av.open(
            str(dst),
            "w",
            format="mov",
            options={"movflags": "use_metadata_tags"},
        )
        try:
            # Live Photo 配对标识，必须与静帧 EXIF 里的 ContentIdentifier 一致
            out.metadata["com.apple.quicktime.content.identifier"] = asset_id
            out.metadata["com.apple.quicktime.software"] = "Ttbox"

            vstream = out.add_stream("libx264", rate=fps)
            vstream.width = out_width
            vstream.height = out_height
            vstream.pix_fmt = "yuv420p"
            vstream.options = {"crf": "23", "preset": "veryfast"}

            if start > 0:
                inp.seek(int(start * av.time_base), backward=True)

            end = start + duration
            frame_time_base = Fraction(1, 1) / fps
            index = 0
            for frame in inp.decode(in_stream):
                if frame.pts is None:
                    continue
                timestamp = float(frame.pts * frame.time_base)
                if timestamp < start - 0.05:
                    continue
                if timestamp > end:
                    break

                prepared = frame.reformat(width=out_width, height=out_height, format="yuv420p")
                prepared.pts = index
                prepared.time_base = frame_time_base
                for packet in vstream.encode(prepared):
                    out.mux(packet)
                index += 1

            for packet in vstream.encode():
                out.mux(packet)
        finally:
            out.close()

    return {
        "frames": index,
        "width": out_width,
        "height": out_height,
        "duration": float(index) / float(fps) if fps else duration,
        "fps": float(fps),
    }


def _fit_size(width: int, height: int, max_width: int) -> tuple[int, int]:
    """限制最大宽度，宽高保持偶数（H.264 需要）。"""
    if width > max_width:
        height = round(height * max_width / width)
        width = max_width
    width -= width % 2
    height -= height % 2
    return max(2, width), max(2, height)
