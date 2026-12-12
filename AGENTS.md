# AGENTS.md

> **Agent 指令**：每次开始对话时，必须先读取本文件了解项目上下文。完成开发任务后，如有以下变更，必须同步更新本文件：
>
> - 新增/删除/重组目录结构
> - 新增/修改启动命令、依赖或部署方式
> - 技术栈或架构变更
> - 接口签名（路径、参数、返回、响应头）变更
> - 功能状态、已知限制或待办事项状态变化
> - 新增开发约定或注意事项

## 项目定位

Ttbox 的 Python 后端服务，独立仓库、独立部署，为前端仓库 `Ttbox-web`（Vue + Electron + Web）提供 API。

当前只提供一项能力：**视频转 iPhone Live Photo**（输出单个 `.livp`，内含 HEIC 静帧 + MOV 视频）。

## 技术栈

- Python 3.12
- FastAPI + Uvicorn（HTTP 接口、CORS、Swagger 文档）
- PyAV 16（wheel 自带 FFmpeg 库，含 libx264，**不需要系统安装 ffmpeg**）
- Pillow + pillow-heif（HEIC 静帧读写、EXIF 写入；wheel 自带 libheif）
- 依赖管理：`requirements.txt` + 项目内 `.venv/`

## 目录结构

```
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI 入口、CORS、/api/health
│   ├── routers/
│   │   ├── __init__.py
│   │   └── live_photo.py        # POST /api/live-photo：上传、处理、打包 .livp
│   └── services/
│       ├── __init__.py
│       ├── video.py             # 探测、抽帧、转 MOV、写 QuickTime 元数据
│       └── exif.py              # 大端 TIFF EXIF + Apple MakerNote（0x0011）
├── requirements.txt
├── README.md                    # 面向使用者的说明
├── AGENTS.md                    # 本文件：项目知识 + 进度
└── .gitignore                   # 忽略 .venv / __pycache__ 等
```

## 当前状态（2026-12-12）

- 仓库：`https://github.com/t0804/Ttbox-backend`，分支 `main`，最新提交 `51bb48d`
- 已实现 `GET /api/health`、`POST /api/live-photo`
- 输出已改为**单个 `.livp` 文件**（store-only ZIP），内含 `IMG_*.HEIC` + `IMG_*.MOV`
- 静帧使用 HEIC（pillow-heif），EXIF 的大端 TIFF + Apple MakerNote `0x0011` 写入 ContentIdentifier
- 视频为 H.264、QuickTime 容器（`ftyp: qt  `），元数据 `com.apple.quicktime.content.identifier` 写入同一个 UUID
- 已验证：JPG/HEIC 与 MOV 的 identifier 一致、MOV 可被 OpenCV 解码、浏览器端上传→下载全链路可用
- 前端插件页：`Ttbox-web/src/pages/LivePhoto.vue`（插件 id：`live-photo`），后端地址通过 `VITE_API_BASE` 配置，默认 `http://127.0.0.1:8000`
- **实机导入 iPhone 相册仍待验证**：`.livp` 的导入路径、以及缺少 `still-image-time` 元数据轨是否影响识别

## 启动与调试

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- 接口文档：http://127.0.0.1:8000/docs
- 健康检查：`curl http://127.0.0.1:8000/api/health`
- 临时目录：`TTBOX_WORK_DIR`（默认系统临时目录）
- 不激活 venv 时也可以：`.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000`

## 接口

### `POST /api/live-photo`

`multipart/form-data`：

| 字段 | 类型 | 说明 |
|------|------|------|
| `file` | 文件 | 视频，≤ 500 MB |
| `time` | float | 静帧时间（秒），默认视频中点 |
| `duration` | float | 输出片段时长 0.5–15 秒，默认 3 |
| `max_width` | int | 输出最大宽度 240–3840，默认 1920 |

返回：`application/octet-stream`，单个 `.livp` 文件（ZIP_STORED）。

响应头：

- `Content-Disposition: attachment; filename="IMG_*.livp"`
- `X-Live-Photo-Id`：本次 asset identifier
- `X-Video-Duration`：输出视频时长（秒）

错误：参数/视频问题返回 400，文件过大 413，编码异常 500，`detail` 为中文说明。

## 开发约定

- 路由层只做参数校验、文件落盘、返回响应；视频/EXIF 逻辑放 `app/services/`
- 所有公开函数写类型标注，异常信息用中文，方便前端直接展示
- 处理过程使用 `TTBOX_WORK_DIR` 下的临时目录，`finally` 中清理
- 单次上传限制 500 MB、片段限制 15 秒，改限制时同步改 README 和本文件
- CORS 目前对开发环境全开（`allow_origins=["*"]`），上线前要收紧
- 新增依赖要写进 `requirements.txt`，并同步「技术栈」和「进度记录」
- 不要提交 `.venv/`、`__pycache__/`、日志和临时文件

## Live Photo 实现要点（重要）

- Live Photo 在苹果生态里**本质是「静帧 + MOV」两个文件**，不存在「单个 HEIC 内含视频」的格式
- 静帧：HEIC（pillow-heif），大端 TIFF，Apple MakerNote 前缀 `Apple iOS\0`，标签 `0x0011` 写 UUID 字符串
- 视频：QuickTime 容器（`ftyp: qt  `），`movflags=use_metadata_tags`，键 `com.apple.quicktime.content.identifier` 写同一个 UUID
- 封装：`.livp` 是 store-only ZIP，两个文件同名，Photos 导入后按 identifier 自动配对；用户不需要手动合并
- 苹果没有公开 `.livp` 文档，内部命名行业上有 `image.heic` + `video.mov` 与 `IMG_xxx.HEIC` + `IMG_xxx.MOV` 两种做法；当前用后者
- 从「照片」App 用「存储到文件」导出实况照片，通常只得到 HEIC 静帧（MOV 被丢弃），这是常见误解来源

## 待办事项

- [x] 视频截取片段并转 H.264 MOV
- [x] 静帧写 Apple ContentIdentifier，与 MOV 配对
- [x] 输出改为单个 `.livp`（HEIC + MOV）
- [ ] iPhone 实机验证 `.livp` 导入；不识别则补 `still-image-time` 元数据轨（PyAV 不支持，需要二进制级后处理）
- [ ] 保留音频（AAC）并处理音画同步
- [ ] 处理手机竖拍视频的旋转元数据
- [ ] 补 pytest 测试（EXIF MakerNote、`.livp` 结构、接口参数校验）
- [ ] 上传/转码改异步任务队列，支持进度查询
- [ ] 上线前收紧 CORS、增加鉴权与限流
- [ ] 提供 Docker 部署

## 未来优化方向

### 处理性能

- 当前同步阻塞：大视频会让请求长时间占用 worker
- 可引入任务队列（RQ / Celery）或 FastAPI BackgroundTasks + 任务状态接口
- 抽帧与转码可以合并成一次解码，减少重复 seek

### 兼容性

- 支持更多输入容器/编码（HEVC、ProRes、WebM）
- 保留 HDR、音频、旋转信息
- 支持批量转换与 ZIP 打包下载

### 部署

- 容器化 + 反向代理（HTTPS）
- 对象存储存放临时产物，避免占本地磁盘

## 架构决策

### 前后端分离

- 前端 `Ttbox-web` 只负责交互与上传/下载，不处理视频编码
- 后端独立仓库、独立部署，通过 `VITE_API_BASE` 对接

### 为什么用 PyAV 而不是系统 ffmpeg

- PyAV 的 wheel 自带 FFmpeg 库，部署时不需要用户安装 ffmpeg
- 可直接在 Python 里操作帧、封装 MOV、写元数据

### 为什么用 pillow-heif 生成 HEIC

- FFmpeg 没有 HEIF 封装器，PyAV 无法直接输出 HEIC
- pillow-heif 的 wheel 自带 libheif，跨平台可用

### 为什么输出 `.livp` 而不是两个文件

- 用户只需要下载/传输一个文件
- `.livp` 是苹果自己的实况照片单文件封装，导入后由系统按 identifier 配对
- 同时保留「解压后得到 HEIC + MOV」的兜底路径

## 进度记录

| 日期 | 内容 |
|------|------|
| 2026-12-12 | 初始化仓库；实现 `POST /api/live-photo`：抽帧 + H.264 MOV + ZIP（JPG + MOV） |
| 2026-12-12 | 静帧改 HEIC，输出改单个 `.livp`；前端同步文案；提交 `51bb48d` 并推送到 GitHub |
| 2026-12-12 | 整理本文件：补齐目录、约定、待办、架构决策与进度记录 |

## 常见问题

- `ModuleNotFoundError: pillow_heif`：`pip install -r requirements.txt` 后重启服务
- 端口被占用：换 `--port 8001`，并同步前端 `VITE_API_BASE`
- iPhone 不识别生成的实况照片：优先确认导入方式（AirDrop / 文件 App / iCloud），再检查是否需要 `still-image-time` 轨
- 前端提示无法连接：确认后端已启动、端口一致、CORS 未被代理拦截

## 注意事项

- **不要用微信/QQ 传输实况照片**：会压缩或丢元数据，导致配对失效
- 传输 `.livp` 时不要改后缀；部分系统/网盘会把它当普通 ZIP
- 静帧与 MOV 必须同名、同 identifier，否则相册只会得到一张照片 + 一段视频
- `.livp` 是 store-only ZIP，不要用会重新压缩的实现（会拖慢导入，但不影响正确性）
