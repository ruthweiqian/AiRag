from fastapi import FastAPI
from fastapi.responses import FileResponse
from pathlib import Path

from app.api.router import api_router
from app.core.config import settings


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name)
    app.include_router(api_router, prefix="/api")

    @app.get("/", include_in_schema=False)
    async def frontend_home():
        page = Path(__file__).resolve().parent / "static" / "index.html"
        return FileResponse(page)

    @app.get("/admin-ui", include_in_schema=False)
    async def admin_ui_public():
        page = Path(__file__).resolve().parent / "static" / "admin.html"
        return FileResponse(page)

    return app


app = create_app()
