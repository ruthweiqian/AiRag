from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.db.models import User
from app.api.routes.auth import get_current_user
from app.rag.search import keyword_search
from app.security.rbac import require_permissions


router = APIRouter()


class SearchRequest(BaseModel):
    query: str
    limit: int = 8


@router.post("", dependencies=[Depends(require_permissions("search_doc"))])
async def search(
    req: SearchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    results = await keyword_search(db, req.query, limit=req.limit)
    return {"query": req.query, "results": results}
