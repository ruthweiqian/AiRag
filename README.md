# AiRag: Enterprise AI Knowledge Copilot

Turn scattered internal documents into a secure, role-aware AI assistant your team can actually trust.

## Why AiRag
- ChatGPT-style experience for enterprise knowledge Q&A
- Role-based access control (RBAC) with reviewer workflows
- Document upload -> pending review -> approved indexing
- DeepSeek-ready model integration with local fallback
- Designed for real teams: admin console, audit-friendly flows, and expandable architecture

## Core Capabilities
- **Knowledge Chat**: ask in natural language, get answers with source context
- **Knowledge Base Management**: categorized docs, searchable content, review gates
- **User & Permission Control**: admin / editor / viewer style role operations
- **Conversation Lifecycle**: user history retention (6 months), fresh session on login

## Tech Stack
- FastAPI + SQLAlchemy + MySQL
- Role/permission model + review workflows
- DeepSeek-compatible provider layer
- Web frontend with ChatGPT-inspired UX

## Quick Start
```bash
cd backend
pip install -r requirements.txt
python -m scripts.init_db
python -m scripts.create_user --username admin --password admin123
python -m scripts.seed_roles --assign-admin-user admin
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- App: http://127.0.0.1:8000/
- Admin UI: http://127.0.0.1:8000/admin-ui
- API Docs: http://127.0.0.1:8000/docs

## Vision
AiRag starts lightweight for local pilots and grows into a production-ready enterprise knowledge platform.

---

中文介绍请见 [README.zh-CN.md](README.zh-CN.md)

