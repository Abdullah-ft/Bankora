"""Connection to the Supabase database, for search.py and the tools. Rows come back as dicts."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
_conn = None


def connect(**options):
    """The error text of psycopg names the server, so it is not passed on."""
    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        raise RuntimeError("SUPABASE_DB_URL is missing in .env")
    try:
        return psycopg.connect(url, connect_timeout=15, prepare_threshold=None, **options)
    except psycopg.Error:
        raise RuntimeError("No connection to the database") from None


def run(work):
    """work(connection). Keeps one connection open. If the server has closed it, opens a new one and tries once more."""
    global _conn
    for last in (False, True):
        if _conn is None or _conn.closed:
            _conn = connect(autocommit=True, row_factory=dict_row)
        try:
            return work(_conn)
        except psycopg.OperationalError:
            _conn.close()
            if last:
                raise RuntimeError("The database did not answer") from None


def ask(sql, values=None):
    return run(lambda conn: conn.execute(sql, values).fetchall())
