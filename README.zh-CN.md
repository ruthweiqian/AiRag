# AiRag：企业级 AI 知识库问答助手

把分散在各处的企业文档，变成一个“可控、可审核、可追溯”的 AI 知识助手。

## 为什么是 AiRag
- ChatGPT 风格交互，学习成本低
- 内置角色权限控制（RBAC）与审核流程
- 文档“上传 -> 待审 -> 入库生效”闭环
- 预留 DeepSeek 接入，同时支持本地降级
- 面向企业落地：管理后台、权限隔离、可持续扩展

## 主要能力
- **智能问答**：自然语言提问，结合知识库上下文返回答案
- **知识库管理**：分类上传、检索、审核入库
- **用户权限体系**：管理员/编辑者/查看者等角色能力分层
- **会话管理**：同用户历史对话可追溯，历史保留半年，登录自动新会话

## 技术栈
- FastAPI + SQLAlchemy + MySQL
- 角色权限与审核流
- DeepSeek 兼容模型接入层
- ChatGPT 风格企业知识库前端

## 快速启动
```bash
cd backend
pip install -r requirements.txt
python -m scripts.init_db
python -m scripts.create_user --username admin --password admin123
python -m scripts.seed_roles --assign-admin-user admin
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- 前端主页：http://127.0.0.1:8000/
- 管理后台：http://127.0.0.1:8000/admin-ui
- 接口文档：http://127.0.0.1:8000/docs

## 项目愿景
先低成本本地试点，再逐步升级为企业级知识中台。

---

English version: [README.md](README.md)

