"""initial_drafts

Revision ID: 0001
Revises:
Create Date: 2026-12-20 15:52:23.415791

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('drafts',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('create_key', sa.Uuid(), nullable=False),
    sa.Column('initial_payload_digest', sa.String(length=64), nullable=False),
    sa.Column('title', sa.String(length=160), nullable=False),
    sa.Column('current_source', sa.String(length=5000), nullable=False),
    sa.Column('audience', sa.String(length=120), nullable=False),
    sa.Column('style', sa.String(length=40), nullable=False),
    sa.Column('editor_text', sa.Text(), nullable=False),
    sa.Column('generation_brief', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.Column('comparison_meta', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.Column('selected_slot', sa.String(length=40), nullable=True),
    sa.Column('version', sa.BigInteger(), server_default='1', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('length(editor_text) BETWEEN 1 AND 12000', name='ck_draft_text'),
    sa.CheckConstraint('length(trim(title)) BETWEEN 1 AND 160', name='ck_draft_title'),
    sa.CheckConstraint('version > 0', name='ck_draft_version'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('create_key')
    )
    op.create_index('ix_drafts_modified', 'drafts', ['updated_at', 'id'], unique=False)
    op.create_table('draft_candidates',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('draft_id', sa.Uuid(), nullable=False),
    sa.Column('slot', sa.String(length=40), nullable=False),
    sa.Column('ordinal', sa.Integer(), nullable=False),
    sa.Column('provider', sa.String(), nullable=False),
    sa.Column('model', sa.String(), nullable=False),
    sa.Column('original_text', sa.Text(), nullable=False),
    sa.CheckConstraint('ordinal >= 0 AND length(original_text) BETWEEN 1 AND 12000', name='ck_candidate_content'),
    sa.ForeignKeyConstraint(['draft_id'], ['drafts.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('draft_id', 'ordinal', name='uq_candidate_order'),
    sa.UniqueConstraint('draft_id', 'slot', name='uq_candidate_slot')
    )
    # Both ends of the circular ownership/selection reference now exist.
    op.create_foreign_key(
        'fk_draft_selection', 'drafts', 'draft_candidates',
        ['id', 'selected_slot'], ['draft_id', 'slot'],
        deferrable=True, initially='DEFERRED',
    )
    op.create_table('draft_revisions',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('draft_id', sa.Uuid(), nullable=False),
    sa.Column('number', sa.Integer(), nullable=False),
    sa.Column('editor_text', sa.Text(), nullable=False),
    sa.Column('form_snapshot', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('selected_slot', sa.String(length=40), nullable=True),
    sa.Column('origin', sa.String(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("origin IN ('initial','edit','refinement','restore')", name='ck_revision_origin'),
    sa.CheckConstraint('number > 0 AND length(editor_text) BETWEEN 1 AND 12000', name='ck_revision_content'),
    sa.ForeignKeyConstraint(['draft_id', 'selected_slot'], ['draft_candidates.draft_id', 'draft_candidates.slot'], ),
    sa.ForeignKeyConstraint(['draft_id'], ['drafts.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('draft_id', 'number', name='uq_revision_number')
    )
    op.create_table('draft_reviews',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('draft_id', sa.Uuid(), nullable=False),
    sa.Column('revision_number', sa.Integer(), nullable=True),
    sa.Column('candidate_slot', sa.String(length=40), nullable=True),
    sa.Column('reviewed_text', sa.Text(), nullable=False),
    sa.Column('reviewed_brief', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('judge_model', sa.String(), nullable=False),
    sa.Column('status', sa.String(), nullable=False),
    sa.Column('feedback', postgresql.JSONB(none_as_null=True, astext_type=sa.Text()), nullable=True),
    sa.Column('overall_score', sa.Double(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(status = 'reviewed' AND feedback IS NOT NULL AND overall_score IS NOT NULL AND overall_score BETWEEN 1 AND 10) OR (status = 'unavailable' AND feedback IS NULL AND overall_score IS NULL)", name='ck_review_outcome'),
    sa.CheckConstraint('length(reviewed_text) BETWEEN 1 AND 12000', name='ck_review_text'),
    sa.ForeignKeyConstraint(['draft_id', 'revision_number'], ['draft_revisions.draft_id', 'draft_revisions.number']),
    sa.ForeignKeyConstraint(['draft_id', 'candidate_slot'], ['draft_candidates.draft_id', 'draft_candidates.slot'], ),
    sa.ForeignKeyConstraint(['draft_id'], ['drafts.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_reviews_draft_time', 'draft_reviews', ['draft_id', 'created_at'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index('ix_reviews_draft_time', table_name='draft_reviews')
    op.drop_table('draft_reviews')
    op.drop_table('draft_revisions')
    op.drop_constraint('fk_draft_selection', 'drafts', type_='foreignkey')
    op.drop_table('draft_candidates')
    op.drop_index('ix_drafts_modified', table_name='drafts')
    op.drop_table('drafts')
