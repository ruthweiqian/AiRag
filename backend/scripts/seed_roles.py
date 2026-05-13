import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db.models import Permission, Role, RolePermission, User, UserRole  # noqa: E402


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--assign-admin-user", default=None, help="username to grant admin + ingest_reviewer")
    args = ap.parse_args()

    engine = create_async_engine(settings.db_url, future=True, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as db:
        role_specs = [
            ("admin", "system admin"),
            ("uploader", "can upload documents (creates pending)"),
            ("ingest_reviewer", "can approve/reject and ingest documents"),
            ("viewer", "read-only access"),
        ]
        for role_name, desc in role_specs:
            exists = (await db.execute(select(Role).where(Role.role_name == role_name))).scalar_one_or_none()
            if not exists:
                db.add(Role(role_name=role_name, description=desc))

        permission_specs = [
            ("upload_doc", "submit ingest upload request"),
            ("review_ingest", "approve/reject ingest requests"),
            ("search_doc", "search knowledge base"),
            ("chat_doc", "chat with knowledge base"),
            ("manage_roles", "create role and grant permissions"),
            ("manage_user_roles", "assign/revoke user roles"),
            ("review_delete_doc", "review document delete requests"),
        ]
        for permission_name, desc in permission_specs:
            exists = (
                await db.execute(select(Permission).where(Permission.permission_name == permission_name))
            ).scalar_one_or_none()
            if not exists:
                db.add(Permission(permission_name=permission_name, description=desc))

        await db.commit()

        # Bind default permissions to non-admin roles
        role_map = {r.role_name: r for r in (await db.execute(select(Role))).scalars().all()}
        perm_map = {p.permission_name: p for p in (await db.execute(select(Permission))).scalars().all()}
        bindings = {
            "uploader": ["upload_doc", "search_doc", "chat_doc"],
            "ingest_reviewer": ["review_ingest", "search_doc", "chat_doc", "review_delete_doc"],
            "viewer": ["search_doc", "chat_doc"],
        }
        for role_name, perm_names in bindings.items():
            role = role_map.get(role_name)
            if not role:
                continue
            for perm_name in perm_names:
                perm = perm_map.get(perm_name)
                if not perm:
                    continue
                link = (
                    await db.execute(
                        select(RolePermission).where(
                            RolePermission.role_id == role.id, RolePermission.permission_id == perm.id
                        )
                    )
                ).scalar_one_or_none()
                if not link:
                    db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        await db.commit()

        if args.assign_admin_user:
            user = (await db.execute(select(User).where(User.username == args.assign_admin_user))).scalar_one_or_none()
            if not user:
                raise SystemExit(f"user not found: {args.assign_admin_user}")

            roles = (await db.execute(select(Role).where(Role.role_name.in_(["admin", "ingest_reviewer"])))).scalars().all()
            for r in roles:
                link = (
                    await db.execute(
                        select(UserRole).where(UserRole.user_id == user.id, UserRole.role_id == r.id, UserRole.revoked_at.is_(None))
                    )
                ).scalar_one_or_none()
                if not link:
                    db.add(UserRole(user_id=user.id, role_id=r.id))
            await db.commit()
            print(f"OK: assigned admin+ingest_reviewer to {user.username}")

    await engine.dispose()
    print("OK: roles seeded")


if __name__ == "__main__":
    asyncio.run(main())
