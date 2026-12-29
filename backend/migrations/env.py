from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.dialects.postgresql.base import ischema_names

from backend.core.config import database_url
from backend.models.draft import Base
from backend.models import brand_dna  # Register the profile on shared metadata.
from backend.models import knowledge

ischema_names["vector"] = knowledge.Vector384


def run_migrations():
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()


run_migrations()
