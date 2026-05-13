import asyncio
import sys
from pathlib import Path

# Allow running as `python scripts/init_db.py` or `python -m scripts.init_db`
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db import models  # noqa: F401,E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine.url import make_url  # noqa: E402
from sqlalchemy.ext.asyncio import create_async_engine  # noqa: E402


async def _ensure_mysql_database_exists() -> None:
    url = make_url(settings.db_url)
    if url.get_backend_name() != "mysql":
        return

    if not url.database:
        raise RuntimeError("MySQL URL must include database name, e.g. .../AiRag")

    # MySQL on Windows常见 lower_case_table_names=2，会把库名落盘为小写
    db_name = url.database.lower()
    # Connect to a known existing DB to create the target DB
    admin_url = url.set(database="mysql")
    admin_engine = create_async_engine(admin_url, future=True, echo=False)
    try:
        async with admin_engine.begin() as conn:
            await conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"))
    finally:
        await admin_engine.dispose()


async def main() -> None:
    await _ensure_mysql_database_exists()
    app_engine = create_async_engine(settings.db_url, future=True, echo=False)
    try:
        async with app_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    finally:
        await app_engine.dispose()
    print("OK: database initialized")


if __name__ == "__main__":
    asyncio.run(main())
