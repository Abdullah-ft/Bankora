"""Checks the Bankora Supabase setup (Phase 1). Never prints a key.

    python -m pipeline.check_supabase
"""
import os
import sys

from dotenv import load_dotenv

from pipeline import ROOT

load_dotenv(ROOT / ".env")

NEEDED = ["SUPABASE_URL", "SUPABASE_PUBLISHABLE_KEY", "SUPABASE_SECRET_KEY", "SUPABASE_DB_URL"]
missing = [n for n in NEEDED if not (os.getenv(n) or "").strip()]
if missing:
    sys.exit("Missing in .env: " + ", ".join(missing))

URL, PUBLIC, SECRET, DB = (os.environ[n].strip() for n in NEEDED)
failed = 0


def check(name, test):
    """Run one test and print the result, with secrets hidden."""
    global failed
    try:
        print(f"[ OK ] {name}: {test()}")
    except Exception as err:
        failed += 1
        text = f"{type(err).__name__}: {err}"
        for value in (DB, SECRET, PUBLIC):
            text = text.replace(value, "***")
        print(f"[FAIL] {name}: {text[:300]}")


def secret_key():
    from supabase import create_client
    rows = create_client(URL, SECRET).table("bank").select("code").execute().data
    if len(rows) != 5:
        raise RuntimeError(f"expected 5 banks, got {len(rows)}")
    return "5 banks read"


def public_key_blocked():
    from postgrest.exceptions import APIError
    from supabase import create_client
    try:
        rows = create_client(URL, PUBLIC).table("bank").select("code").execute().data
    except APIError as err:
        if str(err.code) == "42501":  # permission denied
            return "blocked, good"
        raise
    if rows:
        raise RuntimeError("public key can read your data")
    return "sees nothing, good"


def database():
    import psycopg
    with psycopg.connect(DB, connect_timeout=15) as conn:
        docs = conn.execute("select count(*) from public.document").fetchone()[0]
    if docs != 7:
        raise RuntimeError(f"expected 7 documents, got {docs}")
    return "7 documents read"


check("Secret key", secret_key)
check("Publishable key", public_key_blocked)
check("Database URL", database)
print("\nAll good." if not failed else f"\n{failed} check(s) failed.")
sys.exit(1 if failed else 0)
