# AGENTS.md

> **Agent 指令**：每次开始对话时，必须先读取本文件了解项目上下文。完成开发任务后，如有以下变更，必须同步更新本文件：
>
> - 新增/删除/重组目录结构
> - 新增/修改启动命令、依赖或部署方式
> - 技术栈或架构变更
> - 接口签名（路径、参数、返回、响应头）或权限变更
> - 功能状态、已知限制或待办事项状态变化
> - 新增开发约定或注意事项

## 项目定位

Ttbox 的 Python 后端服务，独立仓库、独立部署，为前端仓库 `Ttbox-web`（Vue + Electron + Web）提供 API。

当前能力：

1. **代码库**：游客公开只读；管理员通过密码登录后增删改查、导出
2. **视频转 iPhone Live Photo**：管理员专用，输出单个 `.livp`
3. **工具箱可见性**：公开读取被隐藏的插件 id；管理员通过密码登录后设置

## 权限模型

- 游客：代码库列表/详情/统计/搜索 + 健康检查 + 工具箱可见性读取
- 管理员：新增/修改/删除/导出片段、Live Photo 转码、设置工具箱可见性
- 管理员登录：`POST /api/auth/login` 密码换 Bearer 令牌
- **未配置任何管理员密码时写接口放行**（仅本地开发；公网必须配置）
- 已移除 `X-API-Key` / `TTBOX_API_KEY` 兼容鉴权，只保留 Bearer 会话令牌

## 技术栈

- Python 3.12、FastAPI、Uvicorn
- SQLite（标准库 `sqlite3`，WAL 模式）
- PyAV 16（wheel 自带 FFmpeg，含 libx264）
- Pillow + pillow-heif（HEIC 静帧与 EXIF）
- 依赖管理：`requirements.txt` + `.venv/`

## 目录结构

```
├── app/
│   ├── main.py                  # FastAPI 入口、CORS、路由挂载、/api/health
│   ├── auth.py                  # 密码哈希、会话令牌、owner 鉴权依赖
│   ├── env.py                   # 读取项目根目录 .env
│   ├── db.py                    # SQLite 连接、建表（data/ttbox.db）
│   ├── routers/
│   │   ├── auth.py              # 登录 / me / logout
│   │   ├── live_photo.py        # POST /api/live-photo（owner）
│   │   ├── snippets.py          # 代码库：读公开、写 owner
│   │   └── tools.py             # 工具箱可见性：读公开、写 owner
│   └── services/
│       ├── video.py             # 抽帧、转 MOV、写 QuickTime 元数据
│       ├── exif.py              # 大端 TIFF EXIF + Apple MakerNote
│       ├── snippets.py          # 片段存取、搜索、统计
│       └── tools.py             # 隐藏工具 id 的存取
├── scripts/set_password.py      # 生成密码哈希并写入 .env
├── data/                        # SQLite 文件（不提交）
├── requirements.txt
├── README.md
├── AGENTS.md
├── .env.example                 # 环境变量占位模板
└── .gitignore
```

## 当前状态（2026-12-14）

- 仓库：`https://github.com/t0804/Ttbox-backend`，分支 `main`
- 代码库读接口公开；写接口需要管理员
- 管理员密码支持 `TTBOX_ADMIN_PASSWORD_HASH`（PBKDF2）或 `TTBOX_ADMIN_PASSWORD`（本地开发）
- 支持项目根目录 `.env`（`app/env.py` 启动时加载，已存在的环境变量优先）
- 会话令牌 HMAC-SHA256 签名，有效期默认 168 小时
- 前端管理入口 `/admin`（密码登录），公开代码库页面只读
- Live Photo 输出单个 `.livp`（HEIC + MOV）
- iPhone 实机导入 `.livp` 仍待验证
- 工具箱可见性：插件目录仍由前端硬编码，后端只保存被隐藏的插件 id（`tool_visibility` 表），没有记录的插件默认可见；管理后台「工具箱可见性」标签开关工具并保存
- 只支持管理员密码登录换 Bearer 令牌；`X-API-Key` 已移除

## 启动与调试

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 设置管理员密码（写入 .env，只需执行一次）
python scripts/set_password.py
# 或者复制示例再改
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```

- 接口文档：http://127.0.0.1:8000/docs
- 健康检查：`curl http://127.0.0.1:8000/api/health`
- 本地偷懒：`$env:TTBOX_ADMIN_PASSWORD='dev-password'`
- 测试数据库：`TTBOX_DB_PATH` 指向临时文件
- 不激活 venv：`.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000`

## 接口与权限

### 公开

- `GET /api/health`
- `GET /api/snippets`（`q`、`language`、`tag`、`favorite`、`limit`、`offset`）
- `GET /api/snippets/{id}`
- `GET /api/snippets/meta`
- `GET /api/tools/visibility` → `{hidden: string[]}`

### 管理员

请求头：`Authorization: Bearer <token>`。

- `POST /api/auth/login` → `{token, expires_at}`
- `GET /api/auth/me` → `{role, configured}`
- `POST /api/auth/logout`（无状态）
- `POST /api/snippets`、`PUT/DELETE /api/snippets/{id}`
- `GET /api/snippets/export`
- `POST /api/live-photo`
- `PUT /api/tools/visibility`，请求体 `{hidden: string[]}`（整体覆盖隐藏列表；id 需匹配 `^[a-z0-9][a-z0-9-]{0,63}$`）

片段字段：`title`（1-200）、`language`、`code`（≤200k）、`description`（≤5k）、`tags`（≤20，去重）、`favorite`。

## 开发约定

- 读接口保持公开；任何写操作必须挂 `Depends(require_owner)`
- 密码只从 `.env` 或环境变量读取，绝不写入代码、日志或响应
- 新增写接口时同步检查权限，并更新本文件「接口与权限」
- 会话令牌只放 `Authorization` 头；前端存 localStorage，公网必须 HTTPS
- 数据库短连接、参数绑定；表结构变更写在 `app/db.py` 的 `SCHEMA`
- 搜索用 `LIKE` 子串（兼容中文）；数据量大再评估 FTS5/trigram
- 新增依赖写进 `requirements.txt`，同步「技术栈」「进度记录」
- 不提交 `.venv/`、`data/`、`__pycache__/`、日志

## Live Photo 实现要点（重要）

- Live Photo 本质是「静帧 + MOV」两个文件，不存在「单个 HEIC 内含视频」的格式
- 静帧：HEIC（pillow-heif），大端 TIFF，Apple MakerNote `0x0011` 写 UUID
- 视频：QuickTime（`ftyp: qt  `），`movflags=use_metadata_tags`，键 `com.apple.quicktime.content.identifier`
- 封装：`.livp` 是 store-only ZIP，两个文件同名，Photos 按 identifier 配对
- 「存储到文件」导出实况照片通常只给 HEIC 静帧（MOV 被丢弃）

## 待办事项

- [x] 代码库 CRUD + 搜索 + 标签 + 收藏 + 导出
- [x] 管理员密码登录 + 公开只读 / 管理员写权限
- [x] 输出单个 `.livp`（HEIC + MOV）
- [ ] 登录失败限流/锁定、审计日志
- [ ] 代码库 JSON 导入
- [ ] 代码库分页/无限滚动
- [ ] 公开/桌面端构建只包含代码库（前端 `VITE_EDITION`）
- [ ] iPhone 实机验证 `.livp` 导入；不识别则补 `still-image-time` 轨
- [ ] Live Photo 保留音频、处理竖拍旋转
- [ ] pytest 测试（当前为手工脚本）
- [ ] Docker 部署 + HTTPS 反代
- [x] 工具箱可见性（公开读取隐藏列表，管理员设置）

## 未来优化方向

### 后台

- 片段可见性（public/private）
- 导入 JSON、批量标签
- 操作日志
- 可选：多用户投稿（届时再加 users 表，不是现在）

### 部署

- 容器化 + 反向代理（HTTPS）
- SQLite 定时备份
- 多副本时换 PostgreSQL（SQL 已收敛在 `app/services/snippets.py`）

## 架构决策

### 为什么单管理员 + 密码会话

- 单用户场景不需要用户表、注册、找回密码
- 密码换签名令牌，读接口保持公开，写接口受保护
- 游客零门槛，管理员只多一步登录

### 为什么读公开、写鉴权

- 代码库本身是公开内容，游客应能直接浏览/搜索/复制
- 写操作、导出、Live Photo 转码属于管理能力，必须 owner

### 为什么用 SQLite

- 个人数据量小、单写者，零运维、备份简单
- SQL 收敛在服务层，将来换 Postgres 成本可控

### 为什么用 LIKE 而不是 FTS5

- FTS5 默认分词对中文不友好，短词/子串搜不到
- 个人数据量下 `LIKE '%关键词%'` 足够

### 为什么用 PyAV / pillow-heif

- PyAV wheel 自带 FFmpeg，部署不用另装
- FFmpeg 没有 HEIF 封装器，HEIC 用 pillow-heif（wheel 自带 libheif）

## 进度记录

| 日期 | 内容 |
|------|------|
| 2026-12-12 | 初始化；Live Photo（JPG+MOV → ZIP） |
| 2026-12-12 | 静帧改 HEIC，输出 `.livp`；提交 `51bb48d` |
| 2026-12-12 | 代码库 SQLite CRUD + X-API-Key 鉴权；提交 `4128a07` |
| 2026-12-13 | 改为管理员密码登录 + 公开只读/管理员写权限；新增 `/api/auth/*` |
| 2026-12-13 | 支持 `.env`，新增 `scripts/set_password.py`；`/api/auth/me` 返回 configured |
| 2026-12-13 | 新增 `.env.example` 占位模板，确认 `.env` 不被提交 |
| 2026-12-14 | 新增 `tool_visibility` 表与 `/api/tools/visibility`（GET 公开 / PUT owner），管理后台可开关工具可见性 |
| 2026-12-14 | 移除 `X-API-Key` / `TTBOX_API_KEY` 鉴权与对应文档，仅保留 Bearer 令牌 |

## 常见问题

- 401：写接口需要 `Authorization: Bearer <token>`，先 `POST /api/auth/login`
- 登录 503：后端没有配置 `TTBOX_ADMIN_PASSWORD` / `_HASH`
- 重启后登录失效：未设置 `TTBOX_SESSION_SECRET`，令牌用了进程随机密钥
- `ModuleNotFoundError: pillow_heif`：`pip install -r requirements.txt`
- 登录一直密码错误：多半是 PowerShell 用双引号设置 `TTBOX_ADMIN_PASSWORD_HASH`，`$200000` 被展开导致哈希损坏；改用 `python scripts/set_password.py` 写进 `.env`
- 数据库被锁：确认没有多个进程写同一个 `ttbox.db`
- iPhone 不识别实况照片：先确认导入方式，再检查 `still-image-time` 轨

## 注意事项

- 公网必须设置密码哈希和 `TTBOX_SESSION_SECRET`，并启用 HTTPS
- 不要把管理员密码、令牌写进前端构建产物或日志
- `.env` 已被 `.gitignore` 忽略，只提交 `.env.example` 占位模板
- `data/` 也在 `.gitignore`，不要提交用户数据
- 不要用微信/QQ 传实况照片（会丢元数据）
