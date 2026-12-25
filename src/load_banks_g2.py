"""Loads structured_banks_g2.json into Supabase. Safe to run again: old rows of this group are replaced,
bank by bank. All or nothing. Other groups, like pay_abroad, are never touched.

    python src/load_banks_g2.py --dry-run             # only check the file, no database
    python src/load_banks_g2.py
    python src/load_banks_g2.py --add-account-types   # also adds the account types listed in NEW_ACCOUNT_TYPES
"""
import argparse
import json
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "data/extracted/structured_banks_g2.json"
CATEGORY = "remittance"
OTHER_ROWS = 2115  # fee_item rows of all other groups: 98 pay_abroad + 1188 of part A + 829 of part B. Change it when a group is added.
COLUMNS = ["bank_product_name", "card_type", "card_name", "product_line", "service_name", "status", "percent",
           "fixed_amount", "min_amount", "max_amount", "is_up_to", "currency", "frequency", "tax_included",
           "tax_note", "condition_note", "pdf_page", "printed_page", "original_text"]
# Not in the account_type table yet. Only added with --add-account-types: (code, name, target_segment)
NEW_ACCOUNT_TYPES = [
    ("premium", "Premium or Priority Banking", "Customers with a high balance"),
    ("salary", "Salary Account", "Salaried people paid through the bank"),
]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--dry-run", action="store_true")
    args.add_argument("--add-account-types", action="store_true")
    args = args.parse_args()

    data = json.loads(FILE.read_text(encoding="utf-8"))
    rows, files = data["rows"], data["source_files"]
    if any(r["problem"] for r in rows):
        sys.exit("Some rows still have a problem. Run check_banks_g2.py first.")
    if any(r["category_code"] != CATEGORY for r in rows):
        sys.exit(f"Some rows are not in the group {CATEGORY}.")
    if {r["bank_code"] for r in rows} != set(files):
        sys.exit("Some banks have no rows. Run extract_banks_g2.py for all banks first.")
    if any(not isinstance(r["is_checked"], bool) for r in rows):
        sys.exit("is_checked must be true or false in every row.")
    print(f"{len(rows)} rows, {sum(r['is_checked'] for r in rows)} confirmed by hand (is_checked).")
    if args.dry_run:
        return

    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        sys.exit("SUPABASE_DB_URL is missing in .env")
    with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn:  # all or nothing
        category = conn.execute("select category_id from public.service_category where code = %s",
                                (CATEGORY,)).fetchone()
        if not category:
            sys.exit(f"{CATEGORY} is not in service_category. Run 01_bankora_phase1.sql.")
        others = "select count(*) from public.fee_item where category_id <> %s"
        before = conn.execute(others, category).fetchone()[0]
        if before != OTHER_ROWS:
            raise RuntimeError(f"Expected {OTHER_ROWS} rows of other groups, database has {before}. Nothing changed.")

        if args.add_account_types:
            with conn.cursor() as cur:
                cur.executemany("insert into public.account_type (code, name, target_segment) values (%s, %s, %s) "
                                "on conflict (code) do nothing", NEW_ACCOUNT_TYPES)
        accounts = dict(conn.execute("select code, account_type_id from public.account_type").fetchall())
        missing = sorted({r["account_type"] for r in rows if r["account_type"]} - set(accounts))
        if missing:  # never load them without account_type: a normal user would get a special-account "free"
            sys.exit(f"Not in the account_type table: {', '.join(missing)}. Nothing changed. "
                     "Use --add-account-types to add them.")

        names = ", ".join(["doc_id", "category_id", "account_type_id", *COLUMNS, "is_checked"])
        marks = ", ".join(["%s"] * (len(COLUMNS) + 4))
        for bank, file_name in files.items():
            mine = [r for r in rows if r["bank_code"] == bank]
            doc = conn.execute(
                """select d.doc_id from public.document d join public.bank b on b.bank_id = d.bank_id
                   where d.file_name = %s and b.code = %s""", (file_name, bank)).fetchone()
            if not doc:
                raise RuntimeError(f"{file_name} is not in the document table. Run 01_bankora_phase1.sql.")
            old = conn.execute("delete from public.fee_item where doc_id = %s and category_id = %s",
                               (doc[0], category[0])).rowcount
            with conn.cursor() as cur:
                cur.executemany(
                    f"insert into public.fee_item ({names}) values ({marks})",
                    [(doc[0], category[0], accounts[r["account_type"]] if r["account_type"] else None,
                      *(r[c] for c in COLUMNS), r["is_checked"]) for r in mine])
            new = conn.execute("select count(*) from public.fee_item where doc_id = %s and category_id = %s",
                               (doc[0], category[0])).fetchone()[0]
            if new != len(mine):
                raise RuntimeError(f"{bank}: expected {len(mine)} rows, database has {new}")
            print(f"{bank}: removed {old} old rows, saved {new} rows.")

        after = conn.execute(others, category).fetchone()[0]
        total = conn.execute("select count(*) from public.fee_item").fetchone()[0]
        if after != before or total != OTHER_ROWS + len(rows):  # an error here undoes everything
            raise RuntimeError(f"Expected {OTHER_ROWS} + {len(rows)} rows, database has {total}. Nothing changed.")
        print(f"fee_item has {total} rows = {OTHER_ROWS} of other groups + {len(rows)} of this group.")


if __name__ == "__main__":
    main()
