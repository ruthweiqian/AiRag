from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Chunk, Document, DocumentDeleteRequest, Embedding
from app.db.session import get_db
from app.db.models import User
from app.api.routes.auth import get_current_user
from app.security.rbac import require_roles
from app.providers.factory import get_embedding_provider
from app.rag.chunking import chunk_markdown


router = APIRouter()


class IngestRequest(BaseModel):
    path: str = Field(..., description="本地文件路径（markdown）")
    version: str = "v1"
    max_chars: int = 1200
    with_embeddings: bool = True


class IngestResponse(BaseModel):
    document_id: int
    chunks: int
    embeddings: int


class UploadResponse(BaseModel):
    document_id: int
    status: str


@router.post("/upload", response_model=UploadResponse, dependencies=[Depends(require_roles("uploader", "admin"))])
async def upload_request(
    req: IngestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UploadResponse:
    file_path = Path(req.path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {req.path}")
    if file_path.suffix.lower() not in {".md", ".markdown", ".txt"}:
        raise HTTPException(status_code=400, detail="Only .md/.markdown/.txt supported in MVP")

    raw = file_path.read_text(encoding="utf-8")
    content_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    existing = (
        await db.execute(
            select(Document).where(Document.source_path == str(file_path), Document.version == req.version)
        )
    ).scalar_one_or_none()

    if existing and existing.content_hash == content_hash:
        return UploadResponse(document_id=existing.id, status=existing.status)

    if existing:
        await db.delete(existing)
        await db.flush()

    doc = Document(
        source_path=str(file_path),
        title=file_path.stem,
        category="未分类",
        doc_type="markdown",
        version=req.version,
        content_hash=content_hash,
        status="pending",
        uploader_user_id=current_user.id,
        updated_at=datetime.utcnow(),
    )
    db.add(doc)
    await db.flush()
    await db.commit()
    return UploadResponse(document_id=doc.id, status=doc.status)


@router.post("/upload-file", response_model=UploadResponse, dependencies=[Depends(require_roles("uploader", "admin"))])
async def upload_file_request(
    file: UploadFile = File(...),
    category: str = Form(...),
    version: str = Form("v1"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UploadResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".md", ".markdown", ".txt"}:
        raise HTTPException(status_code=400, detail="Only .md/.markdown/.txt supported in MVP")

    upload_root = Path("data/uploads")
    upload_root.mkdir(parents=True, exist_ok=True)
    # Keep original filename but prefix with timestamp to avoid overwrite
    ts = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    safe_name = f"{ts}_{Path(file.filename or 'upload.txt').name}"
    save_path = upload_root / safe_name

    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = raw_bytes.decode("utf-8", errors="ignore")
    save_path.write_text(text, encoding="utf-8")
    content_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

    existing = (
        await db.execute(
            select(Document).where(Document.source_path == str(save_path), Document.version == version)
        )
    ).scalar_one_or_none()
    if existing:
        await db.delete(existing)
        await db.flush()

    doc = Document(
        source_path=str(save_path),
        title=Path(file.filename or "upload.txt").stem,
        category=category.strip() or "未分类",
        doc_type="markdown",
        version=version,
        content_hash=content_hash,
        status="pending",
        uploader_user_id=current_user.id,
        updated_at=datetime.utcnow(),
    )
    db.add(doc)
    await db.flush()
    await db.commit()
    return UploadResponse(document_id=doc.id, status=doc.status)


class ReviewRequest(BaseModel):
    document_id: int
    approve: bool = True
    max_chars: int = 1200
    with_embeddings: bool = True


class DeleteRequestCreate(BaseModel):
    document_id: int
    reason: str | None = None


@router.post("/review", response_model=IngestResponse, dependencies=[Depends(require_roles("ingest_reviewer", "admin"))])
async def review_and_ingest(
    req: ReviewRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> IngestResponse:
    doc = (await db.execute(select(Document).where(Document.id == req.document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status != "pending":
        raise HTTPException(status_code=400, detail=f"Document status is {doc.status}, expected pending")

    if not req.approve:
        doc.status = "rejected"
        doc.approved_by_user_id = current_user.id
        doc.approved_at = datetime.utcnow()
        await db.commit()
        return IngestResponse(document_id=doc.id, chunks=0, embeddings=0)

    file_path = Path(doc.source_path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {doc.source_path}")
    raw = file_path.read_text(encoding="utf-8")

    chunks = chunk_markdown(raw, max_chars=req.max_chars)
    chunk_rows: list[Chunk] = []
    for section_path, content in chunks:
        chunk_rows.append(Chunk(document_id=doc.id, section_path=section_path, content=content))
    db.add_all(chunk_rows)
    await db.flush()

    emb_count = 0
    if req.with_embeddings and chunk_rows:
        embedder = get_embedding_provider()
        vectors = await embedder.embed([c.content for c in chunk_rows])
        for c, vec in zip(chunk_rows, vectors, strict=False):
            blob = (",".join([f"{x:.6f}" for x in vec])).encode("utf-8")
            db.add(
                Embedding(
                    chunk_id=c.id,
                    embedding_model=embedder.model_name,
                    dim=len(vec),
                    vector=blob,
                )
            )
            emb_count += 1

    doc.status = "active"
    doc.approved_by_user_id = current_user.id
    doc.approved_at = datetime.utcnow()
    doc.updated_at = datetime.utcnow()
    await db.commit()
    return IngestResponse(document_id=doc.id, chunks=len(chunk_rows), embeddings=emb_count)


@router.get("/pending", dependencies=[Depends(require_roles("ingest_reviewer", "admin"))])
async def list_pending(db: AsyncSession = Depends(get_db)):
    stmt = select(Document).where(Document.status == "pending").order_by(Document.created_at.desc()).limit(50)
    docs = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": d.id,
            "title": d.title,
            "source_path": d.source_path,
            "version": d.version,
            "uploader_user_id": d.uploader_user_id,
            "created_at": d.created_at,
        }
        for d in docs
    ]


@router.post("/delete-request")
async def request_document_delete(
    req: DeleteRequestCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    doc = (await db.execute(select(Document).where(Document.id == req.document_id))).scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.status == "deleted":
        raise HTTPException(status_code=400, detail="Document already deleted")

    dr = DocumentDeleteRequest(
        document_id=req.document_id,
        requested_by_user_id=current_user.id,
        reason=req.reason,
        status="pending",
    )
    db.add(dr)
    await db.commit()
    await db.refresh(dr)
    return {"delete_request_id": dr.id, "status": dr.status}
