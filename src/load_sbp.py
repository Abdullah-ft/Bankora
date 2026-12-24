"""Loads structured_sbp.json into Supabase. Safe to run again: old SBP rows are replaced.

    python src/load_sbp.py
"""
import json
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "data/extracted/structured_sbp.json"

ACCOUNTS = [  # code, name, who it is for
    ("branchless", "Branchless Banking Account", "Resident Pakistanis"),
    ("asaan", "Asaan Account", "Resident Pakistanis"),
    ("sohni_dharti", "Sohni Dharti Remittance Account (SDRA)", "People who send or get home remittances"),
    ("freelancer", "Freelancer Account", "Resident Pakistani freelancers"),
    ("roshan_digital", "Roshan Digital Account (FCVA and NRVA)", "Mainly non-resident Pakistanis"),
    ("nran", "Non-Resident Rupee Account, Non-Repatriable (NRAN)", "Mainly non-resident Pakistanis"),
    ("roshan_business", "Business Value Account (FCBVA and NRBVA)", "Businesses of non-resident Pakistanis"),
]
COLUMNS = ["customer_type", "kind", "group_label", "need", "text", "amount", "currency",
           "period", "exception_note", "pdf_page", "printed_page"]


def main():
    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        sys.exit("SUPABASE_DB_URL is missing in .env")
    data = json.loads(FILE.read_text(encoding="utf-8"))
    rows = data["rows"]
    if any(r["problem"] for r in rows):
        sys.exit("Some rows still have a problem. Run check_sbp.py first.")

    with psycopg.connect(url, connect_timeout=15) as conn:  # all or nothing
        conn.execute("alter table public.account_requirement add column if not exists original_text text")
        with conn.cursor() as cur:
            cur.executemany(
                """insert into public.account_type (code, name, target_segment) values (%s, %s, %s)
                   on conflict (code) do update
                   set name = excluded.name, target_segment = excluded.target_segment""", ACCOUNTS)
        ids = dict(conn.execute("select code, account_type_id from public.account_type").fetchall())
        doc = conn.execute("select doc_id from public.document where file_name = %s",
                           (data["source_file"],)).fetchone()
        if not doc:
            sys.exit(f"{data['source_file']} is not in the document table. Run 01_bankora_phase1.sql.")

        old = conn.execute("delete from public.account_requirement where doc_id = %s", doc).rowcount
        names = ", ".join(["doc_id", "account_type_id", *COLUMNS, "original_text", "is_checked"])
        marks = ", ".join(["%s"] * (len(COLUMNS) + 4))
        with conn.cursor() as cur:
            cur.executemany(
                f"insert into public.account_requirement ({names}) values ({marks})",
                [(doc[0], ids[r["account_type"]] if r["account_type"] else None,
                  *(r[c] for c in COLUMNS), r["evidence"], True) for r in rows])
        new = conn.execute("select count(*) from public.account_requirement where doc_id = %s",
                           doc).fetchone()[0]
        if new != len(rows):
            raise RuntimeError(f"expected {len(rows)} rows, database has {new}")
    print(f"Removed {old} old rows. Saved {new} rows and {len(ACCOUNTS)} account types.")


if __name__ == "__main__":
    main()
