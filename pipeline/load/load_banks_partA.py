"""Loads structured_banks_partA.json (groups card and upkeep) into Supabase. Safe to run again: old rows of these two
groups are replaced, bank by bank. All or nothing. Other groups are never touched.

    python -m pipeline.load.load_banks_partA --dry-run             # only check the file, no database
    python -m pipeline.load.load_banks_partA
    python -m pipeline.load.load_banks_partA --add-account-types   # also adds the account types listed in NEW_ACCOUNT_TYPES
"""
import argparse
import json
import os
import sys
from collections import Counter

import psycopg
from dotenv import load_dotenv

from pipeline import ROOT
from pipeline.rows.banks_partA_rows import NEW_ACCOUNT_TYPES  # not in the account_type table yet: (code, name, target_segment)

FILE = ROOT / "data/extracted/structured_banks_partA.json"
CATEGORIES = ["card", "upkeep"]
OTHER_ROWS = 1051  # fee_item rows of all other groups: 98 pay_abroad + 124 remittance + 829 of part B. Change it when a group is added.
COLUMNS = ["bank_product_name", "card_type", "card_name", "product_line", "service_name", "status", "percent",
           "fixed_amount", "min_amount", "max_amount", "is_up_to", "currency", "frequency", "tax_included",
           "tax_note", "waiver_balance", "condition_note", "pdf_page", "printed_page", "original_text"]
OLD_ACCOUNT_TYPES = {"branchless", "asaan", "sohni_dharti", "freelancer", "roshan_digital", "nran", "roshan_business",
                     "premium", "salary"}


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--dry-run", action="store_true")
    args.add_argument("--add-account-types", action="store_true")
    args = args.parse_args()

    data = json.loads(FILE.read_text(encoding="utf-8"))
    rows, files = data["rows"], data["source_files"]
    if any(r["problem"] for r in rows):
        sys.exit("Some rows still have a problem. Run check_banks_partA.py first.")
    if {r["category_code"] for r in rows} != set(CATEGORIES):
        sys.exit(f"The rows are not in the groups {', '.join(CATEGORIES)}.")
    if {r["bank_code"] for r in rows} != set(files):
        sys.exit("Some banks have no rows. Run extract_banks_partA.py for all banks first.")
    if any(not isinstance(r["is_checked"], bool) for r in rows):
        sys.exit("is_checked must be true or false in every row.")
    if any(r["account_type"] == "named_account" and not (r["bank_product_name"] or "").strip() for r in rows):
        sys.exit("A named_account row has no product name.")
    unknown = {r["account_type"] for r in rows if r["account_type"]} - OLD_ACCOUNT_TYPES - {c for c, *_ in NEW_ACCOUNT_TYPES}
    if unknown:
        sys.exit(f"Unknown account_type: {', '.join(sorted(unknown))}")
    print(f"{len(rows)} rows {dict(Counter(r['category_code'] for r in rows))}, "
          f"{sum(r['is_checked'] for r in rows)} with is_checked = true. {data.get('check_note') or ''}")
    if args.dry_run:
        new = Counter(r["account_type"] for r in rows if r["account_type"] in {c for c, *_ in NEW_ACCOUNT_TYPES})
        print(f"Rows that need a new account type: {dict(new)}")
        print(f"After loading, fee_item must have {OTHER_ROWS + len(rows)} rows. Nothing was loaded.")
        return

    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        sys.exit("SUPABASE_DB_URL is missing in .env")
    with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn:  # all or nothing
        category = dict(conn.execute("select code, category_id from public.service_category where code = any(%s)",
                                     (CATEGORIES,)).fetchall())
        if set(category) != set(CATEGORIES):
            sys.exit("card or upkeep is not in service_category. Run 01_bankora_phase1.sql.")
        ours = list(category.values())
        others = "select count(*) from public.fee_item where category_id <> all(%s)"
        before = conn.execute(others, (ours,)).fetchone()[0]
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
            old = conn.execute("delete from public.fee_item where doc_id = %s and category_id = any(%s)",
                               (doc[0], ours)).rowcount
            with conn.cursor() as cur:
                cur.executemany(
                    f"insert into public.fee_item ({names}) values ({marks})",
                    [(doc[0], category[r["category_code"]], accounts[r["account_type"]] if r["account_type"] else None,
                      *(r[c] for c in COLUMNS), r["is_checked"]) for r in mine])
            new = conn.execute("select count(*) from public.fee_item where doc_id = %s and category_id = any(%s)",
                               (doc[0], ours)).fetchone()[0]
            if new != len(mine):
                raise RuntimeError(f"{bank}: expected {len(mine)} rows, database has {new}")
            print(f"{bank}: removed {old} old rows, saved {new} rows.")

        after = conn.execute(others, (ours,)).fetchone()[0]
        total = conn.execute("select count(*) from public.fee_item").fetchone()[0]
        if after != before or total != OTHER_ROWS + len(rows):  # an error here undoes everything
            raise RuntimeError(f"Expected {OTHER_ROWS} + {len(rows)} rows, database has {total}. Nothing changed.")
        print(f"fee_item has {total} rows = {OTHER_ROWS} of other groups + {len(rows)} of these groups.")


if __name__ == "__main__":
    main()
