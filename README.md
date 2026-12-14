# Ttbox Backend

Ttbox 的 Python 后端服务，为前端仓库 `Ttbox-web`（Vue + Electron + Web）提供 API。

当前功能：

- **代码库**：公开只读浏览；管理员通过 `/admin` 登录后新增/修改/删除/导出
- **视频转 iPhone Live Photo**：管理员专用，输出单个 `.livp`（HEIC + MOV）
- **工具箱可见性**：公开读取隐藏列表；管理员在管理后台开关每个工具是否显示

## 权限模型

| 能力 | 游客 | 管理员 |
|------|------|--------|
| 代码库列表/详情/统计/搜索 | ✅ | ✅ |
| 新增/修改/删除片段 | ❌ 401 | ✅ |
| 导出 JSON | ❌ 401 | ✅ |
| 视频转 Live Photo | ❌ 401 | ✅ |
| 健康检查 | ✅ | ✅ |
| 读取工具箱可见性 | ✅ | ✅ |
| 设置工具箱可见性 | ❌ 401 | ✅ |

管理员用密码登录换取 Bearer 令牌，不需要多用户账号体系。

## 技术栈

- Python 3.12、FastAPI、Uvicorn
- SQLite（标准库 `sqlite3`，WAL 模式）
- PyAV（自带 FFmpeg，无需系统安装 ffmpeg）
- Pillow + pillow-heif（HEIC 静帧与 EXIF）

## 启动

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## 管理员配置

在 backend 根目录执行一次：

```powershell
python scripts/set_password.py
```

按提示输入两次密码，脚本会把 PBKDF2 哈希和会话密钥写入 `.env`，重启 uvicorn 即可。`.env` 已加入 `.gitignore`。

也可以复制示例文件再改：

```powershell
Copy-Item .env.example .env
```

`.env` 不会提交，仓库里只保留 `.env.example`（占位示例）。

也可以手动编辑 `.env`（适合本地开发）：

```ini
TTBOX_ADMIN_PASSWORD=dev-password
TTBOX_SESSION_SECRET=随便一串长随机字符串
```

> PowerShell 里不要用双引号设置 `TTBOX_ADMIN_PASSWORD_HASH`：`$200000` 会被当成变量展开，哈希会损坏，表现就是登录一直提示密码错误。用 `.env` 或单引号。

- 未配置任何密码/API Key 时，写接口放行（仅适合本地开发）
- 前端管理入口：`http://localhost:5173/#/admin`

## 接口

### 公开

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/health` | 健康检查 |
| GET | `/api/snippets` | 列表/搜索：`q`、`language`、`tag`、`favorite`、`limit`、`offset` |
| GET | `/api/snippets/{id}` | 详情 |
| GET | `/api/snippets/meta` | 总数、收藏数、语言/标签统计 |
| GET | `/api/tools/visibility` | 被隐藏的工具 id 列表：`{hidden: [...]}` |

### 管理员

登录后把 `token` 放进请求头：`Authorization: Bearer <token>`。

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/auth/login` | `{password}` → `{token, expires_at}` |
| GET | `/api/auth/me` | 当前角色 `owner` / `guest` |
| POST | `/api/auth/logout` | 无状态，客户端删 token 即可 |
| POST | `/api/snippets` | 新建 |
| PUT | `/api/snippets/{id}` | 更新 |
| DELETE | `/api/snippets/{id}` | 删除 |
| GET | `/api/snippets/export` | 导出全部片段 |
| POST | `/api/live-photo` | 视频转 `.livp` |
| PUT | `/api/tools/visibility` | 整体覆盖隐藏列表：`{hidden: [...]}` |

## 数据库

- 默认 `data/ttbox.db`，可用 `TTBOX_DB_PATH` 覆盖
- 启动时自动建表（幂等）
- 备份：停止服务后复制 `ttbox.db`

## 环境变量

| 变量 | 说明 |
|------|------|
| `TTBOX_ADMIN_PASSWORD_HASH` | 管理员密码哈希（推荐） |
| `TTBOX_ADMIN_PASSWORD` | 管理员明文密码（仅本地开发） |
| `TTBOX_SESSION_SECRET` | 会话令牌签名密钥（公网必填） |
| `TTBOX_SESSION_TTL_HOURS` | 会话有效期，默认 168 |
| `TTBOX_DB_PATH` | SQLite 路径 |
| `TTBOX_WORK_DIR` | Live Photo 临时目录 |

## 已知限制

- 未做登录失败锁定/限流（只有 0.4s 延迟）
- 未做多用户、审计日志
- Live Photo 尚未生成 `still-image-time` 轨，iPhone 实机导入待验证
- 输出视频无声，未处理竖拍旋转

## 目录

```
app/
├── main.py                  # FastAPI 入口、CORS、路由挂载
├── auth.py                  # 密码哈希、会话令牌、owner 依赖
├── db.py                    # SQLite 连接与建表
├── routers/
│   ├── auth.py              # 登录 / me / logout
│   ├── live_photo.py        # 视频转 .livp（owner）
│   ├── snippets.py          # 代码库（读公开、写 owner）
│   └── tools.py             # 工具箱可见性（读公开、写 owner）
└── services/
    ├── video.py
    ├── exif.py
    ├── snippets.py
    └── tools.py
```
