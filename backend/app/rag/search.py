from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Document


async def keyword_search(db: AsyncSession, query: str, limit: int = 8) -> list[dict]:
    q = f"%{query.strip()}%"
    stmt = (
        select(Chunk, Document)
        .join(Document, Chunk.document_id == Document.id)
        .where(Chunk.content.like(q), Document.status == "active")
        .limit(limit)
    )
    rows = (await db.execute(stmt)).all()
    results: list[dict] = []
    for chunk, doc in rows:
        results.append(
            {
                "chunk_id": chunk.id,
                "document_id": doc.id,
                "title": doc.title,
                "source_path": doc.source_path,
                "section_path": chunk.section_path,
                "content": chunk.content[:800],
            }
        )
    return results
