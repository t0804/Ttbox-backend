# AGENTS.md

> **Agent 指令**：开始对话时先读本文件。完成开发任务后，如有目录结构、构建命令、依赖、接口或已知限制变更，必须同步更新本文件。

## 项目定位

Ttbox 的 Python 后端服务，独立仓库、独立部署。前端仓库是 `Ttbox-web`（Vue + Electron + Web）。

目前提供「视频转 iPhone Live Photo」能力，输出单个 `.livp` 文件。

## 技术栈

- Python 3.12+、FastAPI、Uvicorn
- PyAV（自带 FFmpeg 库，包含 libx264，不需要系统 ffmpeg）
- Pillow + pillow-heif（HEIC 静帧与 EXIF 写入，wheel 自带 libheif）

## 目录结构

```
app/
├── main.py                  # FastAPI 入口、CORS、健康检查
├── routers/
│   └── live_photo.py        # POST /api/live-photo：上传、处理、打包 .livp
└── services/
    ├── video.py             # 探测、抽帧、转 MOV、写 QuickTime 元数据
    └── exif.py              # 大端 TIFF EXIF + Apple MakerNote（0x0011）
```

## 启动

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

接口文档：http://127.0.0.1:8000/docs

## 接口

`POST /api/live-photo`（multipart/form-data）

| 字段 | 类型 | 说明 |
|------|------|------|
| `file` | 文件 | 视频，≤ 500 MB |
| `time` | float | 静帧时间（秒），默认视频中点 |
| `duration` | float | 输出片段时长 0.5–15 秒，默认 3 |
| `max_width` | int | 输出最大宽度 240–3840，默认 1920 |

返回单个 `.livp`（Apple 实况照片封装，ZIP_STORED），内含 `IMG_*.HEIC` + `IMG_*.MOV`；响应头 `X-Live-Photo-Id` 是 asset identifier。

## Live Photo 实现要点

- 静帧：HEIC（pillow-heif），大端 TIFF EXIF，Apple MakerNote 前缀 `Apple iOS\0`，标签 `0x0011` 写 UUID 字符串
- 视频：QuickTime 容器（`ftyp: qt  `），`movflags=use_metadata_tags`，元数据键 `com.apple.quicktime.content.identifier` 写同一个 UUID
- 封装：`.livp` 是 store-only ZIP，两个文件同名，Photos 导入后按 identifier 自动配对
- Live Photo 本质上就是「静帧 + MOV」两个文件，任何工具都无法生成「单个 HEIC 包含视频」的文件；`.livp` 是苹果的单文件封装形式

## 已知限制（重要）

- **尚未生成 `still-image-time` 元数据轨**。当前版本只写 ContentIdentifier，需要在 iPhone 实机确认相册是否识别；若不识别，下一步要补 `mebx` 轨（PyAV 不支持，需要二进制级后处理）
- 输出视频为无声 H.264（未保留音频）
- 输入若带旋转元数据（手机竖拍），当前可能方向不正确
- 单次处理同步阻塞，未做任务队列

## 环境变量

- `TTBOX_WORK_DIR`：临时目录，默认系统临时目录
- 前端通过 `VITE_API_BASE` 指向本服务（默认 `http://127.0.0.1:8000`）

## 与前端的关系

前端插件页：`Ttbox-web/src/pages/LivePhoto.vue`，注册在 `Ttbox-web/src/plugins/index.ts`（id: `live-photo`）。
