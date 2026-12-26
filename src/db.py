"""Connection to the Supabase database, for search.py and the tools. Rows come back as dicts."""
import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]
_conn = None
_kept = ContextVar("kept", default=None)


def connect(**options):
    """Always encrypted. The error text of psycopg names the server, so it is not passed on."""
    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        raise RuntimeError("SUPABASE_DB_URL is missing in .env")
    mode = re.search(r"sslmode=(verify-ca|verify-full)\b", url)
    try:
        return psycopg.connect(url, sslmode=mode.group(1) if mode else "require", connect_timeout=15, prepare_threshold=None, **options)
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


@contextmanager
def remember():
    """Inside this block the same question to the database is asked only once. For one message of a customer: comparing five banks repeats many."""
    token = _kept.set({})
    try:
        yield
    finally:
        _kept.reset(token)


def once(key, work):
    """work(), or what it gave before in this remember() block. The caller must not change the result."""
    kept = _kept.get()
    if kept is None:
        return work()
    if key not in kept:
        kept[key] = work()
    return kept[key]


def ask(sql, values=None):
    return once((sql, repr(values)), lambda: run(lambda conn: conn.execute(sql, values).fetchall()))
