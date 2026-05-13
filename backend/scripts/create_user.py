import argparse
import asyncio
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.db.models import User  # noqa: E402
from app.security.passwords import hash_password  # noqa: E402


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--username", required=True)
    ap.add_argument("--password", required=True)
    ap.add_argument("--email", default=None)
    ap.add_argument("--full-name", default=None)
    args = ap.parse_args()

    engine = create_async_engine(settings.db_url, future=True, echo=False)
    Session = async_sessionmaker(engine, expire_on_commit=False)
    async with Session() as db:
        user = User(
            username=args.username,
            password_hash=hash_password(args.password),
            email=args.email,
            full_name=args.full_name,
            status="active",
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        print(f"OK: created user id={user.id} username={user.username}")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())

