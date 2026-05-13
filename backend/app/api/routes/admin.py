from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pathlib import Path

from app.api.routes.auth import get_current_user
from app.db.models import Chunk, Document, DocumentDeleteRequest, Permission, Role, RolePermission, User, UserRole
from app.db.session import get_db
from app.security.rbac import require_roles

router = APIRouter(dependencies=[Depends(require_roles("admin"))])


class CreateRoleRequest(BaseModel):
    role_name: str
    description: str | None = None


class CreatePermissionRequest(BaseModel):
    permission_name: str
    description: str | None = None


class AssignRoleRequest(BaseModel):
    role_name: str


class AssignPermissionsRequest(BaseModel):
    permission_names: list[str]


class DeleteRequestReview(BaseModel):
    approve: bool


@router.get("/roles")
async def list_roles(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Role))).scalars().all()
    return [{"id": r.id, "role_name": r.role_name, "description": r.description} for r in rows]


@router.post("/roles")
async def create_role(req: CreateRoleRequest, db: AsyncSession = Depends(get_db)):
    exists = (await db.execute(select(Role).where(Role.role_name == req.role_name))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Role already exists")
    role = Role(role_name=req.role_name, description=req.description)
    db.add(role)
    await db.commit()
    await db.refresh(role)
    return {"id": role.id, "role_name": role.role_name}


@router.get("/permissions")
async def list_permissions(db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Permission))).scalars().all()
    return [{"id": p.id, "permission_name": p.permission_name, "description": p.description} for p in rows]


@router.post("/permissions")
async def create_permission(req: CreatePermissionRequest, db: AsyncSession = Depends(get_db)):
    exists = (await db.execute(select(Permission).where(Permission.permission_name == req.permission_name))).scalar_one_or_none()
    if exists:
        raise HTTPException(status_code=400, detail="Permission already exists")
    p = Permission(permission_name=req.permission_name, description=req.description)
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return {"id": p.id, "permission_name": p.permission_name}


@router.post("/roles/{role_id}/permissions")
async def assign_permissions_to_role(role_id: int, req: AssignPermissionsRequest, db: AsyncSession = Depends(get_db)):
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    perm_rows = (
        await db.execute(select(Permission).where(Permission.permission_name.in_(req.permission_names)))
    ).scalars().all()
    found = {p.permission_name for p in perm_rows}
    missing = [n for n in req.permission_names if n not in found]
    if missing:
        raise HTTPException(status_code=404, detail=f"Permissions not found: {missing}")

    for p in perm_rows:
        exists = (
            await db.execute(
                select(RolePermission).where(RolePermission.role_id == role.id, RolePermission.permission_id == p.id)
            )
        ).scalar_one_or_none()
        if not exists:
            db.add(RolePermission(role_id=role.id, permission_id=p.id))
    await db.commit()
    return {"role_id": role.id, "permissions": list(found)}


@router.post("/roles/{role_id}/permissions/{permission_id}")
async def grant_permission_to_role(role_id: int, permission_id: int, db: AsyncSession = Depends(get_db)):
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    perm = (await db.execute(select(Permission).where(Permission.id == permission_id))).scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="Permission not found")

    exists = (
        await db.execute(
            select(RolePermission).where(RolePermission.role_id == role_id, RolePermission.permission_id == permission_id)
        )
    ).scalar_one_or_none()
    if not exists:
        db.add(RolePermission(role_id=role_id, permission_id=permission_id))
        await db.commit()
    return {"role_id": role_id, "permission_id": permission_id, "granted": True}


@router.delete("/roles/{role_id}/permissions/{permission_id}")
async def revoke_permission_from_role(role_id: int, permission_id: int, db: AsyncSession = Depends(get_db)):
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    perm = (await db.execute(select(Permission).where(Permission.id == permission_id))).scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="Permission not found")

    link = (
        await db.execute(
            select(RolePermission).where(RolePermission.role_id == role_id, RolePermission.permission_id == permission_id)
        )
    ).scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Role-permission link not found")
    await db.delete(link)
    await db.commit()
    return {"role_id": role_id, "permission_id": permission_id, "revoked": True}


@router.get("/roles-matrix")
async def roles_matrix(db: AsyncSession = Depends(get_db)):
    roles = (await db.execute(select(Role))).scalars().all()
    permissions = (await db.execute(select(Permission))).scalars().all()
    role_perms = (await db.execute(select(RolePermission))).scalars().all()

    perm_by_id = {p.id: p.permission_name for p in permissions}
    perm_name_to_id = {p.permission_name: p.id for p in permissions}
    matrix: list[dict] = []
    for role in roles:
        linked = {rp.permission_id for rp in role_perms if rp.role_id == role.id}
        matrix.append(
            {
                "role_id": role.id,
                "role_name": role.role_name,
                "permissions": sorted([perm_by_id[pid] for pid in linked if pid in perm_by_id]),
            }
        )
    return {
        "permissions": sorted([p.permission_name for p in permissions]),
        "permission_ids": perm_name_to_id,
        "roles": matrix,
    }


@router.post("/users/{user_id}/roles")
async def assign_role_to_user(user_id: int, req: AssignRoleRequest, db: AsyncSession = Depends(get_db)):
    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    role = (await db.execute(select(Role).where(Role.role_name == req.role_name))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")

    link = (
        await db.execute(
            select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == role.id, UserRole.revoked_at.is_(None))
        )
    ).scalar_one_or_none()
    if not link:
        db.add(UserRole(user_id=user.id, role_id=role.id))
        await db.commit()
    return {"user_id": user.id, "role_name": role.role_name}


@router.delete("/users/{user_id}/roles/{role_name}")
async def revoke_role_from_user(user_id: int, role_name: str, db: AsyncSession = Depends(get_db)):
    role = (await db.execute(select(Role).where(Role.role_name == role_name))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    link = (
        await db.execute(
            select(UserRole).where(UserRole.user_id == user_id, UserRole.role_id == role.id, UserRole.revoked_at.is_(None))
        )
    ).scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=404, detail="Active user role link not found")
    link.revoked_at = datetime.utcnow()
    await db.commit()
    return {"user_id": user_id, "role_name": role_name, "revoked": True}


@router.get("/users/{user_id}/roles")
async def list_user_roles(user_id: int, db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(
            select(Role.role_name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id, UserRole.revoked_at.is_(None))
        )
    ).all()
    return {"user_id": user_id, "roles": [r[0] for r in rows]}


@router.delete("/roles/{role_id}")
async def delete_role(role_id: int, db: AsyncSession = Depends(get_db)):
    role = (await db.execute(select(Role).where(Role.id == role_id))).scalar_one_or_none()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.role_name == "admin":
        raise HTTPException(status_code=400, detail="Cannot delete admin role")

    active_links = (
        await db.execute(select(UserRole).where(UserRole.role_id == role_id, UserRole.revoked_at.is_(None)))
    ).scalars().all()
    if active_links:
        raise HTTPException(status_code=400, detail="Role still assigned to users; revoke first")

    await db.delete(role)
    await db.commit()
    return {"role_id": role_id, "deleted": True}


@router.delete("/permissions/{permission_id}")
async def delete_permission(permission_id: int, db: AsyncSession = Depends(get_db)):
    perm = (await db.execute(select(Permission).where(Permission.id == permission_id))).scalar_one_or_none()
    if not perm:
        raise HTTPException(status_code=404, detail="Permission not found")

    linked = (await db.execute(select(RolePermission).where(RolePermission.permission_id == permission_id))).scalars().all()
    if linked:
        raise HTTPException(status_code=400, detail="Permission still bound to role(s)")

    await db.delete(perm)
    await db.commit()
    return {"permission_id": permission_id, "deleted": True}


@router.get("/delete-requests")
async def list_delete_requests(db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(DocumentDeleteRequest).where(DocumentDeleteRequest.status == "pending").limit(100))
    ).scalars().all()
    return [
        {
            "id": r.id,
            "document_id": r.document_id,
            "requested_by_user_id": r.requested_by_user_id,
            "reason": r.reason,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/delete-requests/{request_id}/review")
async def review_delete_request(
    request_id: int,
    req: DeleteRequestReview,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dr = (await db.execute(select(DocumentDeleteRequest).where(DocumentDeleteRequest.id == request_id))).scalar_one_or_none()
    if not dr:
        raise HTTPException(status_code=404, detail="Delete request not found")
    if dr.status != "pending":
        raise HTTPException(status_code=400, detail=f"Delete request already {dr.status}")

    dr.reviewed_by_user_id = current_user.id
    dr.reviewed_at = datetime.utcnow()
    dr.updated_at = datetime.utcnow()

    doc = (await db.execute(select(Document).where(Document.id == dr.document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if req.approve:
        dr.status = "approved"
        doc.status = "deleted"
        doc.updated_at = datetime.utcnow()

        chunks = (await db.execute(select(Chunk).where(Chunk.document_id == doc.id))).scalars().all()
        for c in chunks:
            await db.delete(c)
    else:
        dr.status = "rejected"

    await db.commit()
    return {"request_id": dr.id, "status": dr.status, "document_status": doc.status}


@router.get("/ui")
async def admin_ui():
    page = Path(__file__).resolve().parents[2] / "static" / "admin.html"
    return FileResponse(page)
