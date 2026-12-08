"""生成 Live Photo 静帧所需的 EXIF（含 Apple MakerNote ContentIdentifier）。

iPhone 的 Live Photo 静帧在 EXIF 的 Apple MakerNote（0x927C）里，
用标签 0x0011 保存与 MOV 元数据一致的 asset identifier。
这里手工构造大端 TIFF（与 iPhone 原生 JPEG 一致），避免依赖 piexif 的固定小端输出。
"""

from __future__ import annotations

import struct
from datetime import datetime

# Apple MakerNote 固定前缀
APPLE_MAKERNOTE_PREFIX = b"Apple iOS\x00"

# TIFF 数据类型
TYPE_ASCII = 2
TYPE_SHORT = 3
TYPE_LONG = 4
TYPE_UNDEFINED = 7


def build_apple_makernote(content_id: str, version: bytes = b"16.0") -> bytes:
    """构造 Apple MakerNote：0x0001 版本 + 0x0011 ContentIdentifier。"""
    version_bytes = version[:4].ljust(4, b"\x00")
    content_bytes = content_id.encode("ascii") + b"\x00"

    entries = [
        (0x0001, TYPE_UNDEFINED, len(version_bytes), version_bytes),
        (0x0011, TYPE_ASCII, len(content_bytes), content_bytes),
    ]
    entries.sort(key=lambda item: item[0])

    header_size = len(APPLE_MAKERNOTE_PREFIX) + 2 + 12 * len(entries) + 4
    ifd = struct.pack(">H", len(entries))
    extra = b""
    for tag, type_id, count, value in entries:
        if len(value) <= 4:
            field = value.ljust(4, b"\x00")
        else:
            field = struct.pack(">I", header_size + len(extra))
            extra += value
            if len(extra) % 2:
                extra += b"\x00"
        ifd += struct.pack(">HHI", tag, type_id, count) + field
    ifd += struct.pack(">I", 0)

    return APPLE_MAKERNOTE_PREFIX + ifd + extra


def build_exif(
    content_id: str,
    width: int,
    height: int,
    taken_at: datetime | None = None,
) -> bytes:
    """返回可直接传给 PIL 的 EXIF 字节（含 "Exif\\0\\0" 头，大端 TIFF）。"""
    makernote = build_apple_makernote(content_id)
    timestamp = (taken_at or datetime.now()).strftime("%Y:%m:%d %H:%M:%S").encode("ascii") + b"\x00"

    tiff_header = b"MM\x00\x2a" + struct.pack(">I", 8)

    # IFD0：Orientation + ExifIFDPointer
    ifd0_offset = 8
    ifd0_size = 2 + 12 * 2 + 4
    exif_ifd_offset = ifd0_offset + ifd0_size

    exif_entries_count = 5
    exif_ifd_size = 2 + 12 * exif_entries_count + 4
    data_offset = exif_ifd_offset + exif_ifd_size

    dto_offset = data_offset
    makernote_offset = dto_offset + len(timestamp) + (len(timestamp) % 2)

    ifd0 = struct.pack(">H", 2)
    ifd0 += struct.pack(">HHI", 0x0112, TYPE_SHORT, 1) + struct.pack(">H", 1).ljust(4, b"\x00")
    ifd0 += struct.pack(">HHI", 0x8769, TYPE_LONG, 1) + struct.pack(">I", exif_ifd_offset)
    ifd0 += struct.pack(">I", 0)

    exif_ifd = struct.pack(">H", exif_entries_count)
    exif_ifd += struct.pack(">HHI", 0x9000, TYPE_UNDEFINED, 4) + b"0232"
    exif_ifd += struct.pack(">HHI", 0x9003, TYPE_ASCII, len(timestamp)) + struct.pack(">I", dto_offset)
    exif_ifd += (
        struct.pack(">HHI", 0x927C, TYPE_UNDEFINED, len(makernote))
        + struct.pack(">I", makernote_offset)
    )
    exif_ifd += struct.pack(">HHI", 0xA002, TYPE_LONG, 1) + struct.pack(">I", width)
    exif_ifd += struct.pack(">HHI", 0xA003, TYPE_LONG, 1) + struct.pack(">I", height)
    exif_ifd += struct.pack(">I", 0)

    data = timestamp
    if len(data) % 2:
        data += b"\x00"
    data += makernote

    return b"Exif\x00\x00" + tiff_header + ifd0 + exif_ifd + data
