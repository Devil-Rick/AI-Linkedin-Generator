"""Add the local writing profile without changing drafts."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "brand_dna",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("workspace_slot", sa.SmallInteger(), nullable=False, unique=True, server_default="1"),
        sa.Column("version", sa.BigInteger(), nullable=False, server_default="1"),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("settings", JSONB(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("workspace_slot = 1", name="ck_brand_slot"),
        sa.CheckConstraint("version > 0", name="ck_brand_version"),
        sa.CheckConstraint("length(btrim(name)) > 0", name="ck_brand_name"),
        sa.CheckConstraint("jsonb_typeof(settings) = 'object'", name="ck_brand_settings"),
    )


def downgrade() -> None:
    op.drop_table("brand_dna")
