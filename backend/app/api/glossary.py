"""Custom vocabulary and technical glossary CRUD endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import LinguaBridgeError, NotFoundError
from app.database.session import get_db
from app.models import GlossaryTerm
from app.schemas import GlossaryTermCreate, GlossaryTermOut, GlossaryTermUpdate, StatusMessage

router = APIRouter(prefix="/api/v1/glossary", tags=["Glossary"])

DEFAULT_TECH_TERMS = [
    ("Django", "Django", "framework", "Preserve exact framework name"),
    ("FastAPI", "FastAPI", "framework", "Preserve exact framework name"),
    ("AWS", "AWS", "cloud", "Amazon Web Services"),
    ("Docker", "Docker", "devops", "Preserve exact tool name"),
    ("Kubernetes", "Kubernetes", "devops", "K8s container orchestration"),
    ("PostgreSQL", "PostgreSQL", "database", "Preserve exact database name"),
    ("Redis", "Redis", "database", "In-memory cache / store"),
    ("DevOps", "DevOps", "devops", "Preserve exact discipline name"),
    ("TypeScript", "TypeScript", "language", "Preserve exact language name"),
    ("React", "React", "framework", "Preserve exact UI library name"),
]


@router.get("", response_model=list[GlossaryTermOut])
async def list_glossary(db: AsyncSession = Depends(get_db)) -> list[GlossaryTermOut]:
    rows = list(
        (await db.execute(select(GlossaryTerm).order_by(GlossaryTerm.term.asc()))).scalars().all()
    )
    return [GlossaryTermOut.model_validate(r) for r in rows]


@router.post("/seed", response_model=list[GlossaryTermOut])
async def seed_default_terms(db: AsyncSession = Depends(get_db)) -> list[GlossaryTermOut]:
    existing = {t.lower() for t in (await db.execute(select(GlossaryTerm.term))).scalars().all()}
    for term, pref, cat, notes in DEFAULT_TECH_TERMS:
        if term.lower() not in existing:
            db.add(
                GlossaryTerm(
                    term=term,
                    preferred_translation=pref,
                    category=cat,
                    notes=notes,
                    preserve_exact=True,
                )
            )
    await db.commit()
    return await list_glossary(db)


@router.post("", response_model=GlossaryTermOut, status_code=201)
async def create_term(
    payload: GlossaryTermCreate, db: AsyncSession = Depends(get_db)
) -> GlossaryTermOut:
    existing = (
        await db.execute(select(GlossaryTerm).where(GlossaryTerm.term == payload.term.strip()))
    ).scalar_one_or_none()
    if existing:
        raise LinguaBridgeError(f"Term '{payload.term}' already exists.", status_code=409)
    row = GlossaryTerm(**payload.model_dump())
    row.term = payload.term.strip()
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return GlossaryTermOut.model_validate(row)


@router.patch("/{term_id}", response_model=GlossaryTermOut)
async def update_term(
    term_id: str,
    payload: GlossaryTermUpdate,
    db: AsyncSession = Depends(get_db),
) -> GlossaryTermOut:
    row = await db.get(GlossaryTerm, term_id)
    if not row:
        raise NotFoundError("Glossary term not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    await db.commit()
    await db.refresh(row)
    return GlossaryTermOut.model_validate(row)


@router.delete("/{term_id}", response_model=StatusMessage)
async def delete_term(term_id: str, db: AsyncSession = Depends(get_db)) -> StatusMessage:
    row = await db.get(GlossaryTerm, term_id)
    if not row:
        raise NotFoundError("Glossary term not found")
    await db.delete(row)
    await db.commit()
    return StatusMessage(message="Glossary term deleted.")
