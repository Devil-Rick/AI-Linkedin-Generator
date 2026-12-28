"""Singleton for the trusted local workspace."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, CheckConstraint, DateTime, SmallInteger, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.models.draft import Base


class BrandDNA(Base):
    __tablename__ = "brand_dna"
    __table_args__ = (
        CheckConstraint("workspace_slot = 1", name="ck_brand_slot"),
        CheckConstraint("version > 0", name="ck_brand_version"),
        CheckConstraint("length(btrim(name)) > 0", name="ck_brand_name"),
        CheckConstraint("jsonb_typeof(settings) = 'object'", name="ck_brand_settings"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True)
    workspace_slot: Mapped[int] = mapped_column(SmallInteger, unique=True, server_default="1")
    version: Mapped[int] = mapped_column(BigInteger, server_default="1")
    name: Mapped[str] = mapped_column(String(80))
    enabled: Mapped[bool] = mapped_column(server_default="false")
    settings: Mapped[dict] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
