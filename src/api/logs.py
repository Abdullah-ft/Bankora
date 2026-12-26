"""One line of JSON for each request: time, id, method, route, status, duration, and what happened. Never the message, the address, a cookie, a key
or the text of an error, because each of them can be private. The line goes to the output of the program, and to the database if BANKORA_SHARED is set."""
import json
import logging
import sys
import time
from contextvars import ContextVar

import db
import settings

RETRY = 30  # seconds without the database after it did not answer
_note = ContextVar("note", default=None)
_out = logging.getLogger("bankora")
_out.setLevel(logging.INFO)
_out.propagate = False
if not _out.handlers:
    _out.addHandler(logging.StreamHandler(sys.stderr))
logging.getLogger("uvicorn.access").disabled = True  # it writes the address of each visitor
_closed = 0.0


def begin():
    """The notes of this request. Everything that works on it can add to them."""
    note = {}
    _note.set(note)
    return note


def add(**values):
    note = _note.get()
    if note is not None:
        note.update(values)


def write(line):
    _out.info(json.dumps(line, ensure_ascii=True))


def keep(line):
    """Also in the database. If that fails, only the line in the output is left."""
    global _closed
    if not settings.on("BANKORA_SHARED") or time.monotonic() < _closed:
        return
    try:
        db.run(lambda conn: conn.execute("select public.api_log_add(%s::jsonb)", (json.dumps(line),)))
    except Exception as e:
        _closed = time.monotonic() + RETRY
        _out.warning(json.dumps({"route": "log", "error": type(e).__name__}))
