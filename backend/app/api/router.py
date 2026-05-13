from fastapi import APIRouter, Depends

from app.api.routes.admin import router as admin_router
from app.api.routes import chat, ingest, search
from app.api.routes.auth import get_current_user
from app.api.routes.auth import router as auth_router
from app.api.routes.dashboard import router as dashboard_router

api_router = APIRouter()
# Router-level auth already enforced via dependencies; individual endpoints can still depend on user
protected = [Depends(get_current_user)]
api_router.include_router(ingest.router, prefix="/ingest", tags=["ingest"], dependencies=protected)
api_router.include_router(search.router, prefix="/search", tags=["search"], dependencies=protected)
api_router.include_router(chat.router, prefix="/chat", tags=["chat"], dependencies=protected)
api_router.include_router(dashboard_router, prefix="/dashboard", tags=["dashboard"], dependencies=protected)
api_router.include_router(auth_router, prefix="/auth", tags=["auth"])
api_router.include_router(admin_router, prefix="/admin", tags=["admin"], dependencies=protected)
