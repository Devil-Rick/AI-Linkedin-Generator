"""Only SQL. The caller owns the transaction."""
from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.models.brand_dna import BrandDNA


def get(session: Session) -> BrandDNA | None:
    return session.scalar(select(BrandDNA).where(BrandDNA.workspace_slot == 1))


def create(session: Session, profile_id, values: dict) -> BrandDNA | None:
    statement = insert(BrandDNA).values(id=profile_id, **values).on_conflict_do_nothing(
        index_elements=[BrandDNA.workspace_slot])
    return session.scalar(statement.returning(BrandDNA))


def replace(session: Session, profile_id, version: int, values: dict) -> BrandDNA | None:
    statement = update(BrandDNA).where(
        BrandDNA.id == profile_id, BrandDNA.version == version
    ).values(**values, version=BrandDNA.version + 1, updated_at=func.now())
    return session.scalar(statement.returning(BrandDNA))


def remove(session: Session, profile_id, version: int) -> bool:
    statement = delete(BrandDNA).where(BrandDNA.id == profile_id, BrandDNA.version == version)
    return session.scalar(statement.returning(BrandDNA.id)) is not None
