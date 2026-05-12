import os
from contextlib import contextmanager

import psycopg


def _url(read_only: bool) -> str:
    key = "CONFIG_DB_URL_RO" if read_only else "CONFIG_DB_URL_RW"
    url = os.environ.get(key)
    if not url:
        raise RuntimeError(
            f"{key} is not set. Configure it via plugin.yaml requires_env."
        )
    return url


def _search_path() -> str:
    raw = os.environ.get("CONFIG_DB_SEARCH_PATH", "public").strip()
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        parts = ["public"]
    return ", ".join(_quote_ident(p) for p in parts)


def _quote_ident(name: str) -> str:
    if not name.replace("_", "").isalnum():
        raise RuntimeError(f"Invalid schema name in CONFIG_DB_SEARCH_PATH: {name!r}")
    return name


@contextmanager
def connection(read_only: bool):
    conn = psycopg.connect(_url(read_only), autocommit=False)
    try:
        with conn.cursor() as cur:
            if read_only:
                cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(f"SET LOCAL search_path TO {_search_path()}")
        yield conn
    finally:
        conn.close()
