"""Add local knowledge storage. Leave the shared extension installed on downgrade."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


class Vector384(sa.types.UserDefinedType):
    cache_ok = True

    def get_col_spec(self, **kw):
        return "vector(384)"


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public VERSION '0.8.2'")
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM pg_extension
                WHERE extname = 'vector' AND extversion = '0.8.2'
                AND extnamespace = 'public'::regnamespace
            ) THEN
                RAISE EXCEPTION 'Expected vector 0.8.2 in public';
            END IF;
        END $$;
    """)
    op.create_table(
        "knowledge_documents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("filename", sa.String(160)),
        sa.Column("source", sa.String(8), nullable=False),
        sa.Column("raw_sha256", sa.String(64), nullable=False, unique=True),
        sa.Column("normalized_sha256", sa.String(64), nullable=False),
        sa.Column("byte_count", sa.Integer(), nullable=False),
        sa.Column("extractor", sa.String(64), nullable=False),
        sa.Column("warnings", JSONB(), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("model", sa.String(128), nullable=False),
        sa.Column("model_revision", sa.String(40), nullable=False),
        sa.Column("embedding_contract", sa.String(128), nullable=False),
        sa.Column("strategy_id", sa.String(160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("length(btrim(title)) > 0", name="ck_knowledge_title"),
        sa.CheckConstraint("source IN ('txt','md','pdf','note')", name="ck_knowledge_source"),
        sa.CheckConstraint("byte_count BETWEEN 1 AND 5242880", name="ck_knowledge_bytes"),
        sa.CheckConstraint("chunk_count BETWEEN 1 AND 512", name="ck_knowledge_count"),
        sa.CheckConstraint("jsonb_typeof(warnings) = 'array'", name="ck_knowledge_warnings"),
        sa.CheckConstraint("raw_sha256 ~ '^[0-9a-f]{64}$' AND normalized_sha256 ~ '^[0-9a-f]{64}$'",
                           name="ck_knowledge_hashes"),
    )
    op.create_table(
        "knowledge_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("knowledge_documents.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("headings", JSONB(), nullable=False),
        sa.Column("page", sa.Integer()),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("token_count", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("embedding", Vector384(), nullable=False),
        sa.UniqueConstraint("document_id", "ordinal", name="uq_knowledge_position"),
        sa.CheckConstraint("ordinal BETWEEN 0 AND 511", name="ck_knowledge_ordinal"),
        sa.CheckConstraint("page BETWEEN 1 AND 50", name="ck_knowledge_page"),
        sa.CheckConstraint("token_count BETWEEN 1 AND 254", name="ck_knowledge_tokens"),
        sa.CheckConstraint("jsonb_typeof(headings) = 'array'", name="ck_knowledge_headings"),
        sa.CheckConstraint("start_offset >= 0 AND end_offset <= 100000 AND "
                           "end_offset - start_offset = length(text) AND length(btrim(text)) > 0",
                           name="ck_knowledge_span"),
        sa.CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name="ck_knowledge_content_hash"),
        sa.CheckConstraint("abs(vector_norm(embedding) - 1) < 0.0001", name="ck_knowledge_unit"),
    )


def downgrade() -> None:
    op.drop_table("knowledge_chunks")
    op.drop_table("knowledge_documents")
