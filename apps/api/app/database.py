from collections.abc import Iterator
from os import environ
from typing import Annotated, Any

import psycopg
from fastapi import Depends
from psycopg.rows import dict_row

from app.problems import ProblemError

Database = psycopg.Connection[dict[str, Any]]


def connect() -> Iterator[Database]:
    dsn = environ.get("DATABASE_URL")
    if not dsn:
        raise ProblemError(503, "database_unavailable", "資料庫尚未設定")
    try:
        connection = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5)
    except psycopg.OperationalError as exc:
        raise ProblemError(503, "database_unavailable", "無法連線到資料庫") from exc

    with connection:
        yield connection


Db = Annotated[Database, Depends(connect, scope="function")]
