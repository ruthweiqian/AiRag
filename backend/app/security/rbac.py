from __future__ import annotations

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routes.auth import get_current_user
from app.db.models import Permission, Role, RolePermission, User, UserRole
from app.db.session import get_db


async def get_current_role_names(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> set[str]:
    stmt = (
        select(Role.role_name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == current_user.id, UserRole.revoked_at.is_(None))
    )
    rows = (await db.execute(stmt)).all()
    return {r[0] for r in rows}


def require_roles(*required: str):
    required_set = set(required)

    async def _dep(role_names: set[str] = Depends(get_current_role_names)) -> None:
        if not (role_names & required_set):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing role, requires one of: {sorted(required_set)}",
            )

    return _dep


async def get_current_permissions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> set[str]:
    role_stmt = (
        select(Role.role_name)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == current_user.id, UserRole.revoked_at.is_(None))
    )
    role_rows = (await db.execute(role_stmt)).all()
    role_names = {r[0] for r in role_rows}
    if "admin" in role_names:
        return {"*"}

    perm_stmt = (
        select(Permission.permission_name)
        .join(RolePermission, RolePermission.permission_id == Permission.id)
        .join(Role, Role.id == RolePermission.role_id)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == current_user.id, UserRole.revoked_at.is_(None))
    )
    perm_rows = (await db.execute(perm_stmt)).all()
    return {p[0] for p in perm_rows}


def require_permissions(*required: str):
    required_set = set(required)

    async def _dep(permission_names: set[str] = Depends(get_current_permissions)) -> None:
        if "*" in permission_names:
            return
        if not required_set.issubset(permission_names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permission, requires: {sorted(required_set)}",
            )

    return _dep
