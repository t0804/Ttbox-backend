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

当前两项能力：

1. **视频转 iPhone Live Photo**：输出单个 `.livp`（HEIC 静帧 + MOV 视频）
2. **代码库**：常用代码片段的 CRUD、搜索、标签、收藏（SQLite 持久化）

## 技术栈

- Python 3.12
- FastAPI + Uvicorn（HTTP 接口、CORS、Swagger 文档）
- SQLite（标准库 `sqlite3`，WAL 模式，文件即数据库）
- PyAV 16（wheel 自带 FFmpeg 库，含 libx264，**不需要系统安装 ffmpeg**）
- Pillow + pillow-heif（HEIC 静帧读写、EXIF 写入；wheel 自带 libheif）
- 依赖管理：`requirements.txt` + 项目内 `.venv/`

## 目录结构

```
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI 入口、CORS、鉴权、/api/health
│   ├── auth.py                  # X-API-Key 校验（TTBOX_API_KEY）
│   ├── db.py                    # SQLite 连接、建表（data/ttbox.db）
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── live_photo.py        # POST /api/live-photo：上传、处理、打包 .livp
│   │   └── snippets.py          # /api/snippets：代码库 CRUD、meta、export
│   └── services/
│       ├── __init__.py
│       ├── video.py             # 探测、抽帧、转 MOV、写 QuickTime 元数据
│       ├── exif.py              # 大端 TIFF EXIF + Apple MakerNote（0x0011）
│       └── snippets.py          # 片段存取、搜索、统计
├── data/                        # SQLite 文件（不提交）
├── requirements.txt
├── README.md                    # 面向使用者的说明
├── AGENTS.md                    # 本文件：项目知识 + 进度
└── .gitignore                   # 忽略 .venv / data / __pycache__ 等
```

## 当前状态（2026-12-12）

- 仓库：`https://github.com/t0804/Ttbox-backend`，分支 `main`
- 已实现 `GET /api/health`、`POST /api/live-photo`
- 已实现代码库：`GET/POST /api/snippets`、`GET/PUT/DELETE /api/snippets/{id}`、`/meta`、`/export`
- SQLite 落盘在 `data/ttbox.db`（可用 `TTBOX_DB_PATH` 覆盖），启动时自动建表
- 鉴权：设置 `TTBOX_API_KEY` 后，除 `/api/health` 外的接口都要求 `X-API-Key`；未设置时放行（本地开发）
- Live Photo 输出单个 `.livp`，内含 HEIC + MOV；静帧写 Apple MakerNote `0x0011`，MOV 写 `com.apple.quicktime.content.identifier`
- 前端页面：
  - 代码库 `Ttbox-web/src/pages/CodeLibrary.vue`（独立导航页，路由 `/code-library`，不是插件）
  - 视频转 Live 图 `Ttbox-web/src/pages/LivePhoto.vue`（插件 id: `live-photo`）
  - 后端地址/密钥在 `Ttbox-web/src/pages/Settings.vue` 配置，存 localStorage
- **iPhone 实机导入 `.livp` 仍待验证**，缺 `still-image-time` 轨可能影响识别

## 启动与调试

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

- 接口文档：http://127.0.0.1:8000/docs
- 健康检查：`curl http://127.0.0.1:8000/api/health`
- 启用鉴权：`$env:TTBOX_API_KEY='xxx'; uvicorn app.main:app --port 8000`
- 不激活 venv：`.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000`
- 测试数据库：设置 `TTBOX_DB_PATH` 指向临时文件即可隔离

## 接口

### 通用

- `GET /api/health`：不需要鉴权，返回 `{status, service, version}`

### 鉴权

设置 `TTBOX_API_KEY` 后，其他接口要求：

```
X-API-Key: <key>
```

缺失或错误返回 401，`detail` 为中文说明。

### 视频转 Live Photo

`POST /api/live-photo`（multipart/form-data）

| 字段 | 类型 | 说明 |
|------|------|------|
| `file` | 文件 | 视频，≤ 500 MB |
| `time` | float | 静帧时间（秒），默认视频中点 |
| `duration` | float | 输出片段时长 0.5–15 秒，默认 3 |
| `max_width` | int | 输出最大宽度 240–3840，默认 1920 |

返回：`application/octet-stream`，单个 `.livp`（ZIP_STORED）。

响应头：`Content-Disposition: attachment; filename="IMG_*.livp"`、`X-Live-Photo-Id`、`X-Video-Duration`。

### 代码库

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/snippets` | 参数 `q`、`language`、`tag`、`favorite`、`limit`(1-500)、`offset` |
| POST | `/api/snippets` | 新建，201 |
| GET | `/api/snippets/{id}` | 详情，404 表示不存在 |
| PUT | `/api/snippets/{id}` | 全量更新 |
| DELETE | `/api/snippets/{id}` | 204 |
| GET | `/api/snippets/meta` | 总数、收藏数、语言/标签统计 |
| GET | `/api/snippets/export` | 导出 JSON |

片段字段：`title`（1-200 字）、`language`、`code`（≤200k）、`description`（≤5k）、`tags`（≤20 个，去重）、`favorite`。

## 开发约定

- 路由层只做参数校验、文件落盘、返回响应；业务逻辑放 `app/services/`
- 所有公开函数写类型标注，异常信息用中文，方便前端直接展示
- 数据库使用短连接（每次请求一个连接），SQL 用参数绑定，不要拼接用户输入
- 新增表/字段时在 `app/db.py` 的 `SCHEMA` 里用 `CREATE TABLE IF NOT EXISTS`，必要时补迁移说明
- 搜索目前用 `LIKE` 子串匹配（兼容中文）；数据量大再考虑 FTS5
- 新增依赖要写进 `requirements.txt`，并同步「技术栈」和「进度记录」
- 不要提交 `.venv/`、`data/`、`__pycache__/`、日志和临时文件

## Live Photo 实现要点（重要）

- Live Photo 在苹果生态里**本质是「静帧 + MOV」两个文件**，不存在「单个 HEIC 内含视频」的格式
- 静帧：HEIC（pillow-heif），大端 TIFF，Apple MakerNote 前缀 `Apple iOS\0`，标签 `0x0011` 写 UUID
- 视频：QuickTime 容器（`ftyp: qt  `），`movflags=use_metadata_tags`，键 `com.apple.quicktime.content.identifier` 写同一个 UUID
- 封装：`.livp` 是 store-only ZIP，两个文件同名，Photos 导入后按 identifier 自动配对
- 苹果没有公开 `.livp` 文档；内部命名行业上有 `image.heic` + `video.mov` 与 `IMG_xxx.HEIC` + `IMG_xxx.MOV` 两种做法，当前用后者
- 「照片」App 的「存储到文件」导出实况照片通常只给 HEIC 静帧（MOV 被丢弃），这是常见误解来源

## 待办事项

- [x] 视频截取片段并转 H.264 MOV
- [x] 静帧写 Apple ContentIdentifier，与 MOV 配对
- [x] 输出改为单个 `.livp`（HEIC + MOV）
- [x] 代码库 CRUD + 搜索 + 标签 + 收藏 + 导出
- [x] 简单 API Key 鉴权
- [ ] 代码库导入 JSON（恢复备份）
- [ ] 代码库分页 UI / 无限滚动（目前最多取 200 条）
- [ ] 代码库全文搜索升级（FTS5 或 trigram）与高亮
- [ ] iPhone 实机验证 `.livp` 导入；不识别则补 `still-image-time` 轨（需要二进制级后处理）
- [ ] Live Photo 保留音频、处理竖拍旋转
- [ ] pytest 测试（当前只有手工测试脚本）
- [ ] 限流、审计日志、多用户隔离
- [ ] Docker 部署 + HTTPS 反代

## 未来优化方向

### 代码库

- 版本历史（每次保存留快照）
- 公开分享链接（只读 token）
- 语法高亮（前端引入 code highlight 或 CodeMirror）
- 导入/导出、批量标签管理

### 处理性能

- 大视频转码改为异步任务队列（RQ / Celery），提供进度查询
- 抽帧与转码合并为一次解码

### 部署

- 容器化 + 反向代理（HTTPS）
- SQLite 定时备份到对象存储
- 多副本时换 PostgreSQL（SQL 层已隔离，迁移成本可控）

## 架构决策

### 前后端分离

- 前端 `Ttbox-web` 只负责交互与上传/下载，不处理视频编码
- 后端独立仓库、独立部署，通过 `VITE_API_BASE` 对接

### 为什么用 SQLite 而不是 PostgreSQL

- 个人代码库数据量小、单写者，SQLite 零运维、备份简单
- 公网部署时配合 WAL 也能撑住个人/小团队使用
- 业务 SQL 已收敛在 `app/services/snippets.py`，将来换 Postgres 只改这一层

### 为什么用 LIKE 而不是 FTS5

- FTS5 的默认分词对中文不友好，短词/子串匹配容易搜不到
- `LIKE '%关键词%'` 中英文都能用，个人数据量下性能足够
- 数据量上千/上万后再评估 trigram 或外部搜索引擎

### 为什么鉴权用固定 API Key

- 单用户场景不需要账号体系，一个密钥即可挡住公网匿名访问
- 前端把密钥存在 localStorage，不写进构建产物
- 后续需要多用户再引入用户表 + JWT

### 为什么用 PyAV 而不是系统 ffmpeg

- wheel 自带 FFmpeg 库，部署不需要另装 ffmpeg
- 可直接在 Python 里操作帧、封装 MOV、写元数据

### 为什么用 pillow-heif 生成 HEIC

- FFmpeg 没有 HEIF 封装器，PyAV 无法直接输出 HEIC
- pillow-heif 的 wheel 自带 libheif，跨平台可用

## 进度记录

| 日期 | 内容 |
|------|------|
| 2026-12-12 | 初始化仓库；实现 `POST /api/live-photo`（JPG + MOV → ZIP） |
| 2026-12-12 | 静帧改 HEIC，输出改单个 `.livp`；前端同步；提交 `51bb48d` |
| 2026-12-12 | 整理 AGENTS.md（目录、约定、待办、架构决策、进度） |
| 2026-12-12 | 新增代码库：SQLite + CRUD + 搜索/标签/收藏 + 导出；新增 X-API-Key 鉴权；前端新增代码库页与设置页 |

## 常见问题

- `ModuleNotFoundError: pillow_heif`：`pip install -r requirements.txt` 后重启
- 401：后端设置了 `TTBOX_API_KEY`，需要在请求头带 `X-API-Key`，或在前端「设置」页填写
- 数据库被锁：确认没有多个进程同时写同一个 `data/ttbox.db`
- 端口被占用：换 `--port 8001`，并同步前端设置里的 API 地址
- iPhone 不识别实况照片：先确认导入方式，再检查是否需要 `still-image-time` 轨

## 注意事项

- 公网部署必须设置 `TTBOX_API_KEY` 并启用 HTTPS；API Key 走请求头，明文 HTTP 会被截获
- **不要用微信/QQ 传输实况照片**：会压缩或丢元数据
- `.livp` 是 store-only ZIP，不要重新压缩
- `data/` 已在 `.gitignore`，不要把用户数据提交进 git
