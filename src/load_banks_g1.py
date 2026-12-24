"""Loads structured_banks_g1.json into Supabase. Safe to run again: old rows of this group are replaced,
bank by bank. All or nothing.

    python src/load_banks_g1.py --dry-run   # only check the file, no database
    python src/load_banks_g1.py
"""
import argparse
import json
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "data/extracted/structured_banks_g1.json"
CATEGORY = "pay_abroad"
COLUMNS = ["card_type", "card_name", "product_line", "service_name", "status", "percent", "fixed_amount",
           "min_amount", "max_amount", "is_up_to", "currency", "frequency", "tax_included", "tax_note",
           "condition_note", "pdf_page", "printed_page", "original_text", "is_checked"]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--dry-run", action="store_true")
    args = args.parse_args()

    data = json.loads(FILE.read_text(encoding="utf-8"))
    rows, files = data["rows"], data["source_files"]
    if any(r["problem"] for r in rows):
        sys.exit("Some rows still have a problem. Run check_banks_g1.py first.")
    if any(r["category_code"] != CATEGORY for r in rows):
        sys.exit(f"Some rows are not in the group {CATEGORY}.")
    checked = sum(r["is_checked"] for r in rows)
    print(f"{len(rows)} rows, {checked} confirmed by hand (is_checked).")
    if args.dry_run:
        return

    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        sys.exit("SUPABASE_DB_URL is missing in .env")
    with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn:  # all or nothing
        conn.execute("alter table public.fee_item add column if not exists card_type text")
        category = conn.execute("select category_id from public.service_category where code = %s",
                                (CATEGORY,)).fetchone()
        if not category:
            sys.exit(f"{CATEGORY} is not in service_category. Run 01_bankora_phase1.sql.")
        accounts = dict(conn.execute("select code, account_type_id from public.account_type").fetchall())
        names = ", ".join(["doc_id", "category_id", "account_type_id", *COLUMNS])
        marks = ", ".join(["%s"] * (len(COLUMNS) + 3))
        for bank, file_name in files.items():
            mine = [r for r in rows if r["bank_code"] == bank]
            doc = conn.execute(
                """select d.doc_id from public.document d join public.bank b on b.bank_id = d.bank_id
                   where d.file_name = %s and b.code = %s""", (file_name, bank)).fetchone()
            if not doc:
                sys.exit(f"{file_name} is not in the document table. Run 01_bankora_phase1.sql.")
            old = conn.execute("delete from public.fee_item where doc_id = %s and category_id = %s",
                               (doc[0], category[0])).rowcount
            with conn.cursor() as cur:
                cur.executemany(
                    f"insert into public.fee_item ({names}) values ({marks})",
                    [(doc[0], category[0], accounts[r["account_type"]] if r["account_type"] else None,
                      *(r[c] for c in COLUMNS)) for r in mine])
            new = conn.execute("select count(*) from public.fee_item where doc_id = %s and category_id = %s",
                               (doc[0], category[0])).fetchone()[0]
            if new != len(mine):
                raise RuntimeError(f"{bank}: expected {len(mine)} rows, database has {new}")
            print(f"{bank}: removed {old} old rows, saved {new} rows.")


if __name__ == "__main__":
    main()
