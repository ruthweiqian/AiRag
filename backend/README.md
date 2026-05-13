# AiRag Backend (FastAPI) Skeleton

本目录是“钢铁AI知识库/本地RAG”后端骨架，目标：

- 本地可运行（SQLite）
- 模型/Embedding 可插拔（预留 DeepSeek 接入）
- 支持后续扩展：增量入库、混合检索、重排、权限、评测

## 目录结构

- `app/main.py`：FastAPI 入口
- `app/core/config.py`：配置（环境变量）
- `app/db/`：SQLAlchemy 数据层
- `app/providers/`：LLM/Embedding Provider 抽象与本地占位实现
- `app/rag/`：切片与检索占位实现
- `app/api/`：路由（ingest/search/chat）
- `scripts/init_db.py`：初始化数据库

## 快速启动

1) 安装依赖

```bash
cd backend
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

2) 配置数据库（MySQL）

在 `backend/.env` 设置（示例见 `.env.example`）：

```text
AIRAG_DB_URL=mysql+aiomysql://root:root@127.0.0.1:3306/airag?charset=utf8mb4
```

注意：如果你本机 MySQL 的 `root` 不是 `root/root`，把用户名密码改成你的实际值，或新建一个专用账号并授权到库 `AiRag`。

3) 初始化数据库（自动建库 + 建表）

```bash
python -m scripts.init_db
```

4) 启动服务

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

5) 打开接口文档

- http://127.0.0.1:8000/docs
- http://127.0.0.1:8000/ （业务前端页面）
- http://127.0.0.1:8000/admin-ui （管理员前端页面）

## MVP 接口示例

### 1) 入库（Markdown）

```bash
curl -X POST http://127.0.0.1:8000/api/ingest ^
  -H "Content-Type: application/json" ^
  -d "{\"path\":\"G:\\\\chenguang.dai\\\\AiRag\\\\基础RAG版本需求文档.md\",\"version\":\"v1\",\"with_embeddings\":true}"
```

### 2) 检索（当前为关键词 LIKE，占位）

```bash
curl -X POST http://127.0.0.1:8000/api/search ^
  -H "Content-Type: application/json" ^
  -d "{\"query\":\"RAG\",\"limit\":5}"
```

### 3) 对话（当前 LLM 为 stub，占位）

```bash
curl -X POST http://127.0.0.1:8000/api/chat ^
  -H "Content-Type: application/json" ^
  -d "{\"question\":\"这个项目的RAG版本需求是什么？\",\"top_k\":6}"
```

## 配置（可选）

复制 `.env.example` 为 `.env`，按需填写。

### 接入 DeepSeek（OpenAI-compatible）

在 `.env` 里设置：

```text
AIRAG_LLM_PROVIDER=deepseek
AIRAG_DEEPSEEK_API_KEY=你的key
AIRAG_DEEPSEEK_CHAT_MODEL=deepseek-v4-flash
```

如果你也要用 DeepSeek embeddings（用于向量检索），再设置：

```text
AIRAG_EMBEDDING_PROVIDER=deepseek
AIRAG_DEEPSEEK_EMBEDDING_MODEL=你的embedding模型名
```

## 登录（MVP）

当前提供最小登录能力（JWT），表结构参考 `database.txt` 的 `users/roles/user_roles` 方向做了精简落地。

1) 初始化数据库

```bash
python -m scripts.init_db
```

2) 创建用户

```bash
python -m scripts.create_user --username admin --password admin123
```

3) 初始化角色（第一次需要）

```bash
python -m scripts.seed_roles --assign-admin-user admin
```

4) 登录获取 token

```bash
curl -X POST http://127.0.0.1:8000/api/auth/login ^
  -H "Content-Type: application/json" ^
  -d "{\"username\":\"admin\",\"password\":\"admin123\"}"
```

5) 获取当前用户

```bash
curl http://127.0.0.1:8000/api/auth/me -H "Authorization: Bearer <token>"
```

6) 上传入库申请（需要 `uploader` 或 `admin` 角色，进入 `pending`）

```bash
curl -X POST http://127.0.0.1:8000/api/ingest/upload ^
  -H "Authorization: Bearer <token>" ^
  -H "Content-Type: application/json" ^
  -d "{\"path\":\"G:\\\\chenguang.dai\\\\AiRag\\\\基础RAG版本需求文档.md\",\"version\":\"v1\"}"
```

7) 审核入库（需要 ingest_reviewer 或 admin）

```bash
curl -X POST http://127.0.0.1:8000/api/ingest/review ^
  -H "Authorization: Bearer <token>" ^
  -H "Content-Type: application/json" ^
  -d "{\"document_id\":1,\"approve\":true,\"with_embeddings\":false}"
```

8) 访问受保护接口（search/chat 都需要登录且只检索 active 文档）

```bash
curl -X POST http://127.0.0.1:8000/api/search ^
  -H "Authorization: Bearer <token>" ^
  -H "Content-Type: application/json" ^
  -d "{\"query\":\"RAG\",\"limit\":5}"
```

## 管理员能力（`admin`）

管理员拥有最高权限（在后端校验中可全通），并可进行：

- 创建角色：`POST /api/admin/roles`
- 创建权限：`POST /api/admin/permissions`
- 给角色分配权限：`POST /api/admin/roles/{role_id}/permissions`
- 给用户分配角色：`POST /api/admin/users/{user_id}/roles`
- 撤销用户角色：`DELETE /api/admin/users/{user_id}/roles/{role_name}`
- 查看用户角色：`GET /api/admin/users/{user_id}/roles`
- 删除角色：`DELETE /api/admin/roles/{role_id}`（`admin` 角色不可删除，已绑定用户需先撤销）
- 删除权限：`DELETE /api/admin/permissions/{permission_id}`（已绑定角色的权限不能直接删）
- 角色权限矩阵：`GET /api/admin/roles-matrix`
- 查看删除申请：`GET /api/admin/delete-requests`
- 审核删除申请：`POST /api/admin/delete-requests/{request_id}/review`
- 管理页（前端）：`GET /admin-ui`（页面内填 token 调管理员 API）

普通用户删除流程：

- 提交删除申请：`POST /api/ingest/delete-request`
- 管理员审核通过后，文档状态变为 `deleted`，并清理对应切片数据

权限级校验说明：

- `POST /api/search` 需要 `search_doc` 权限
- `POST /api/chat` 需要 `chat_doc` 权限

工作台原型接口（用于首页统计与待办）：

- `GET /api/dashboard/summary`
- `GET /api/dashboard/my-tasks`
