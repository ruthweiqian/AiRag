from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import get_current_user
from app.db.models import Document, DocumentDeleteRequest, Role, User, UserRole
from app.db.session import get_db
from app.security.rbac import get_current_role_names

router = APIRouter()


@router.get("/summary")
async def summary(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    total_docs = (
        await db.execute(select(func.count()).select_from(Document).where(Document.status != "deleted"))
    ).scalar_one()
    active_docs = (
        await db.execute(select(func.count()).select_from(Document).where(Document.status == "active"))
    ).scalar_one()
    pending_ingest = (
        await db.execute(select(func.count()).select_from(Document).where(Document.status == "pending"))
    ).scalar_one()
    pending_delete = (
        await db.execute(select(func.count()).select_from(DocumentDeleteRequest).where(DocumentDeleteRequest.status == "pending"))
    ).scalar_one()
    mine_uploads = (
        await db.execute(
            select(func.count())
            .select_from(Document)
            .where(Document.uploader_user_id == current_user.id, Document.status != "deleted")
        )
    ).scalar_one()
    return {
        "total_docs": int(total_docs or 0),
        "active_docs": int(active_docs or 0),
        "pending_ingest": int(pending_ingest or 0),
        "pending_delete": int(pending_delete or 0),
        "mine_uploads": int(mine_uploads or 0),
    }


@router.get("/my-tasks")
async def my_tasks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    role_names: set[str] = Depends(get_current_role_names),
) -> dict:
    tasks: dict[str, list[dict]] = {"ingest_reviews": [], "delete_reviews": [], "my_delete_requests": []}

    my_delete_rows = (
        await db.execute(
            select(DocumentDeleteRequest).where(DocumentDeleteRequest.requested_by_user_id == current_user.id).limit(20)
        )
    ).scalars().all()
    tasks["my_delete_requests"] = [
        {"id": r.id, "document_id": r.document_id, "status": r.status, "created_at": r.created_at} for r in my_delete_rows
    ]

    if "admin" in role_names or "ingest_reviewer" in role_names:
        ingest_rows = (await db.execute(select(Document).where(Document.status == "pending").limit(20))).scalars().all()
        tasks["ingest_reviews"] = [
            {"id": d.id, "title": d.title, "source_path": d.source_path, "created_at": d.created_at} for d in ingest_rows
        ]

    if "admin" in role_names:
        delete_rows = (
            await db.execute(select(DocumentDeleteRequest).where(DocumentDeleteRequest.status == "pending").limit(20))
        ).scalars().all()
        tasks["delete_reviews"] = [
            {"id": r.id, "document_id": r.document_id, "reason": r.reason, "created_at": r.created_at} for r in delete_rows
        ]

    return tasks


@router.get("/knowledge-items")
async def knowledge_items(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    rows = (await db.execute(select(Document).where(Document.status != "deleted").order_by(Document.updated_at.desc()).limit(200))).scalars().all()
    items: list[dict] = []
    for d in rows:
        items.append(
            {
                "id": d.id,
                "name": d.title or d.source_path,
                "kind": "document",
                "category": d.category or ("技术" if (d.title or "").lower().find("api") >= 0 else "产品"),
                "updated_at": d.updated_at.date().isoformat() if d.updated_at else "",
                "size": "",
                "security": "公开" if d.access_level == "public" else ("私密" if d.access_level == "confidential" else "受限"),
                "source_path": d.source_path,
                "status": d.status,
            }
        )
    if not items:
        # Prototype-friendly seed view when DB is empty
        items = [
            {"id": 0, "name": "产品规格文档", "kind": "folder", "category": "产品", "updated_at": "2026-05-10", "size": "", "security": "公开", "source_path": "", "status": "active"},
            {"id": 0, "name": "API技术文档 v3.0", "kind": "document", "category": "技术", "updated_at": "2026-05-12", "size": "2.4 MB", "security": "受限", "source_path": "", "status": "active"},
            {"id": 0, "name": "员工手册2026版", "kind": "document", "category": "人力资源", "updated_at": "2026-05-08", "size": "1.8 MB", "security": "公开", "source_path": "", "status": "active"},
            {"id": 0, "name": "财务报表Q1", "kind": "document", "category": "财务", "updated_at": "2026-05-05", "size": "850 KB", "security": "私密", "source_path": "", "status": "active"},
        ]
    return items


@router.get("/users-overview")
async def users_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    role_names: set[str] = Depends(get_current_role_names),
) -> list[dict]:
    # Super admin and editors can view user list
    if not ({"admin", "uploader", "ingest_reviewer"} & role_names):
        return []

    user_rows = (await db.execute(select(User).order_by(User.created_at.desc()).limit(200))).scalars().all()
    role_rows = (
        await db.execute(
            select(UserRole.user_id, Role.role_name)
            .join(Role, Role.id == UserRole.role_id)
            .where(UserRole.revoked_at.is_(None))
        )
    ).all()
    role_map: dict[int, list[str]] = {}
    for uid, rname in role_rows:
        role_map.setdefault(uid, []).append(rname)

    out: list[dict] = []
    for u in user_rows:
        roles = sorted(role_map.get(u.id, []))
        out.append(
            {
                "id": u.id,
                "name": u.full_name or u.username,
                "username": u.username,
                "email": u.email or "",
                "department": str(u.department_id) if u.department_id is not None else "未设置",
                "status": "未激活" if u.status != "active" else "激活",
                "roles": roles,
                "last_active": "刚刚",
            }
        )
    return out
