import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session


@lru_cache
def engine():
    url = os.environ["DATABASE_URL"]
    if not url.startswith("postgresql+psycopg://"):
        raise RuntimeError("Configura DATABASE_URL para PostgreSQL con psycopg")
    return create_engine(url, pool_pre_ping=True)


def session():
    with Session(engine()) as connection:
        yield connection
