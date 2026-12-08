# Ttbox Backend

Ttbox 的 Python 后端服务，目前提供「视频转 iPhone Live Photo」能力。

## 功能

`POST /api/live-photo`：上传视频 + 选择静帧时间/片段时长 → 返回 ZIP，内含一对 Live Photo 文件：

- `IMG_xxx.JPG`：静帧，EXIF 的 Apple MakerNote（0x0011 ContentIdentifier）写入 asset identifier
- `IMG_xxx.MOV`：QuickTime 容器（`ftyp: qt  `），元数据 `com.apple.quicktime.content.identifier` 写入同一个 identifier

两个文件标识符一致，一起导入 iPhone 相册即可配对。

## 技术栈

- FastAPI + Uvicorn
- PyAV（自带 FFmpeg 库，无需另装 ffmpeg）
- Pillow（静帧 JPEG 与 EXIF 写入）

## 启动

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

接口文档：http://127.0.0.1:8000/docs

健康检查：

```powershell
curl http://127.0.0.1:8000/api/health
```

## 调用示例

```powershell
curl -F "file=@test.mp4" -F "time=3" -F "duration=3" -o live-photo.zip http://127.0.0.1:8000/api/live-photo
```

参数：

| 字段 | 类型 | 说明 |
|------|------|------|
| `file` | 文件 | 视频文件，≤ 500 MB |
| `time` | float | 静帧时间（秒），默认视频中点 |
| `duration` | float | 输出片段时长（0.5–15 秒），默认 3 |
| `max_width` | int | 输出最大宽度（240–3840），默认 1920 |

响应头 `X-Live-Photo-Id` 为本次生成的 asset identifier。

## 环境变量

- `TTBOX_WORK_DIR`：临时文件目录，默认系统临时目录
- 前端通过 `VITE_API_BASE` 指定后端地址（默认 `http://127.0.0.1:8000`）

## 已知限制

- 当前版本写入 ContentIdentifier，但尚未生成 `still-image-time` 元数据轨；需要在 iPhone 实机验证相册是否识别为实况照片
- 输出视频为无声 H.264（暂不保留音频）
- 依赖 PyAV 的 x264 编码器

## 目录

```
app/
├── main.py              # FastAPI 入口 + CORS
├── routers/live_photo.py# 上传、处理、打包 ZIP
└── services/
    ├── video.py         # 抽帧、转码 MOV、写 QuickTime 元数据
    └── exif.py          # Apple MakerNote / EXIF（大端 TIFF）
```
