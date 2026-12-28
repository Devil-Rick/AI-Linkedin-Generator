"""Run inside the backend container. PostgreSQL removes the temp table on disconnect."""
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.core.database import make_engine


def main():
    engine = make_engine()
    try:
        with engine.connect() as connection, Session(connection) as session:
            with session.begin():
                session.execute(text("CREATE TEMP TABLE demo_entry (label text NOT NULL)"))
                insert = text("INSERT INTO pg_temp.demo_entry VALUES (:label)")
                session.execute(insert, {"label": "kept"})
            session.execute(insert, {"label": "undone"})
            session.rollback()
            assert session.scalars(text("SELECT label FROM pg_temp.demo_entry")).all() == ["kept"]
        assert engine.pool.checkedout() == 0
        print("Verified commit, rollback and connection return.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
