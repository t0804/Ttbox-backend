# Ttbox Backend

Ttbox 的 Python 后端服务，为前端仓库 `Ttbox-web`（Vue + Electron + Web）提供 API。

当前功能：

- **视频转 iPhone Live Photo**：输出单个 `.livp`（HEIC + MOV）
- **代码库**：常用代码片段的增删改查、搜索、标签、收藏

## 技术栈

- Python 3.12、FastAPI、Uvicorn
- SQLite（标准库 `sqlite3`，文件即数据库）
- PyAV（自带 FFmpeg 库，无需另装 ffmpeg）
- Pillow + pillow-heif（HEIC 静帧与 EXIF 写入）

## 启动

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

接口文档：http://127.0.0.1:8000/docs

## 鉴权

设置环境变量 `TTBOX_API_KEY` 后，除 `/api/health` 外的接口都要求请求头：

```
X-API-Key: <你的密钥>
```

未设置该变量时不校验，方便本地开发。**公网部署务必设置，并使用 HTTPS。**

## 接口

### 健康检查

`GET /api/health`（不需要 key）

### 视频转 Live Photo

`POST /api/live-photo`（multipart/form-data）

| 字段 | 类型 | 说明 |
|------|------|------|
| `file` | 文件 | 视频，≤ 500 MB |
| `time` | float | 静帧时间（秒），默认视频中点 |
| `duration` | float | 输出片段时长 0.5–15 秒，默认 3 |
| `max_width` | int | 输出最大宽度 240–3840，默认 1920 |

返回单个 `.livp`；响应头 `X-Live-Photo-Id` 是 asset identifier。

### 代码库

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/snippets` | 列表/搜索，参数 `q`、`language`、`tag`、`favorite`、`limit`、`offset` |
| POST | `/api/snippets` | 新建，返回 201 |
| GET | `/api/snippets/{id}` | 详情 |
| PUT | `/api/snippets/{id}` | 更新 |
| DELETE | `/api/snippets/{id}` | 删除，返回 204 |
| GET | `/api/snippets/meta` | 语言/标签统计、总数、收藏数 |
| GET | `/api/snippets/export` | 导出全部片段为 JSON |

片段字段：`title`、`language`、`code`、`description`、`tags`（字符串数组）、`favorite`。

## 数据库

- 默认路径：`backend/data/ttbox.db`
- 可用 `TTBOX_DB_PATH` 覆盖
- 建表在启动时自动完成（幂等）
- 备份：停止服务后复制 `data/ttbox.db` 即可

## 环境变量

| 变量 | 说明 |
|------|------|
| `TTBOX_API_KEY` | 设置后启用 API Key 鉴权 |
| `TTBOX_DB_PATH` | SQLite 文件路径，默认 `data/ttbox.db` |
| `TTBOX_WORK_DIR` | Live Photo 临时目录，默认系统临时目录 |

前端通过 `VITE_API_BASE` 指定后端地址（默认 `http://127.0.0.1:8000`），API Key 在「设置」页保存。

## 已知限制

- 代码库搜索使用 `LIKE` 子串匹配（中英文都可），未做分词/高级排序
- 代码库暂不支持导入 JSON（只有导出）
- 未做限流、审计、多用户隔离
- Live Photo 尚未生成 `still-image-time` 元数据轨，iPhone 实机导入待验证
- Live Photo 输出视频无声，未处理竖拍旋转

## 目录

```
app/
├── main.py                  # FastAPI 入口、CORS、鉴权、健康检查
├── auth.py                  # X-API-Key 校验
├── db.py                    # SQLite 连接与建表
├── routers/
│   ├── live_photo.py        # 视频转 .livp
│   └── snippets.py          # 代码库 CRUD
└── services/
    ├── video.py             # 抽帧、转码 MOV、写 QuickTime 元数据
    ├── exif.py              # Apple MakerNote / EXIF
    └── snippets.py          # 片段存取、搜索、统计
```

## 导入 iPhone（Live Photo）

1. 把 `.livp` AirDrop 到 iPhone，或在「文件」App 中打开并「存储到照片」
2. 若不识别：改名为 `.zip` 解压，得到 HEIC + MOV，两个文件一起导入「照片」
3. 相册按 ContentIdentifier 自动配对，不需要手动合并
