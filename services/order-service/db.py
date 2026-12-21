"""Database engine: PostgreSQL in deployment, SQLite in unit tests."""
import os
import time

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool


def database_url():
    if os.getenv("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    # URL.create escapes special characters in the password.
    return URL.create(
        "postgresql+psycopg",
        username=os.getenv("DB_USER", "shop"),
        password=os.environ["DB_PASSWORD"],
        host=os.getenv("DB_HOST", "postgres"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "shop"),
    )


def make_engine(url=None):
    url = url or database_url()
    if str(url).startswith("sqlite"):
        return create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    return create_engine(url, pool_size=5, max_overflow=5, pool_pre_ping=True)


def init_schema(engine, setup, attempts=30, delay=2):
    """Run setup(connection) once the database is reachable.

    On PostgreSQL an advisory lock stops several replicas creating tables at once.
    """
    for attempt in range(1, attempts + 1):
        try:
            with engine.begin() as conn:
                if engine.dialect.name == "postgresql":
                    conn.execute(text("SELECT pg_advisory_xact_lock(4242)"))
                setup(conn)
            return
        except OperationalError:
            if attempt == attempts:
                raise
            time.sleep(delay)
