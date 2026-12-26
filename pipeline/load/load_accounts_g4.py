"""Loads group 4 (accounts and the facts about them) into the two tables account_product and account_fact of Supabase.
Safe to run again: the rows of these two tables are replaced. All or nothing. No other table is touched.

    python -m pipeline.load.load_accounts_g4 --dry-run   # only checks the three files, no database
    python -m pipeline.load.load_accounts_g4 --test      # loads, checks, undoes and checks again in one transaction that is rolled back
    python -m pipeline.load.load_accounts_g4             # the real load
    python -m pipeline.load.load_accounts_g4 --undo      # drops the view and the two tables, nothing else

Run check_accounts_g4.py, check_accounts_g4_groups.py and check_accounts_g4_web.py first.
"""
import argparse
import json
import sys
from collections import Counter

import psycopg
from psycopg import sql

from db import ROOT, connect
from pipeline.rows.accounts_g4_rows import PDF
from pipeline.rows.accounts_g4_web_rows import READ_BY_ME, SAVED, SBP_PDF, SEARCH

SETUP = ROOT / "sql/03_bankora_group4.sql"
FILES = ("structured_accounts_g4", "structured_accounts_g4_groups", "structured_accounts_g4_web")
SOURCE = {None: "pdf", SAVED: "website", READ_BY_ME: "website_read_by_user", SEARCH: "web_search_not_opened", "SBP rule": "sbp_rule"}
# The numbers that the user approved. Change them only together with the files.
PRODUCTS = 97
BY_SOURCE = {"pdf": 834, "website": 203, "website_read_by_user": 3, "web_search_not_opened": 10, "sbp_rule": 9}
BY_STATUS = {"found": 727, "not_found": 223, "not_opened": 103, "not_stated": 6}
UNTOUCHED = {"fee_item": 2239, "account_perk": 0}
# Names for the customer, in place of names like "No account for women found" in the files. None: no account was found, or the website has two (then
# each fact has its web_name). The files stay as they were approved.
NAMES = {"abl_asaan": "Allied Asaan Account", "meezan_salary": "Meezan Payroll Partner", "meezan_islamic_no_women": "Meezan Women First Account",
         "ubl_conventional_no_senior_citizens": "UBL Zindagi Account", "ubl_islamic_no_senior_citizens": "UBL Ameen Zindagi Account",
         "meezan_islamic_no_youth_and_minors": None, "meezan_islamic_no_freelancers": None, "meezan_islamic_no_pensioners": None,
         "ubl_conventional_no_students": None, "ubl_islamic_no_students": None}
REMARK = " (the PDF does not say for whom it is)"  # a remark of the review in a name of the website
DENIAL = "No pensioner account. "  # the data can not know that a bank has no such account
PRODUCT = ["account_key", "bank_id", "product_line", "account_group", "group_from", "account_type", "type_note", "name", "only_on_website"]
FACT = ["account_key", "kind", "status", "text", "service_name", "card_name", "min_balance", "balance_basis", "web_name", "note", "source", "doc_id", "pdf_page",
        "page_url", "date_checked", "quote", "seen_in_picture", "for_chat", "is_checked"]
UNDO = "drop view if exists public.v_account_fact; drop table if exists public.account_fact; drop table if exists public.account_product;"


def read():
    """(accounts, facts) of the three files. "bank" and "file" stand for the numbers that the database gives."""
    products, facts = {}, []
    for name in FILES:
        for r in json.loads((ROOT / f"data/extracted/{name}.json").read_text(encoding="utf-8"))["rows"]:
            source = SOURCE[r.get("source")]
            products.setdefault(r["account_key"], {
                "account_key": r["account_key"], "bank": r["bank"], "product_line": r["product_line"], "account_group": r.get("account_group"), "group_from": r.get("group_from"),
                "account_type": "not stated" if r["account_type"] == "not found" else r["account_type"], "type_note": r.get("account_type_note"),
                "name": NAMES.get(r["account_key"], r["account_name"]), "only_on_website": source not in ("pdf", "sbp_rule")})
            facts.append({
                "account_key": r["account_key"], "kind": r["kind"], "status": "not_stated" if r["text"].startswith("not stated") else r["status"], "text": r["text"].removeprefix(DENIAL),
                "service_name": r.get("service"), "card_name": r.get("card"), "min_balance": r.get("balance"), "balance_basis": r.get("basis"), "web_name": (r.get("web_name") or "").removesuffix(REMARK) or None, "note": r.get("note"),
                "source": source, "file": PDF[r["bank"]] if source == "pdf" else SBP_PDF if source == "sbp_rule" else None, "pdf_page": r["pdf_page"], "page_url": r.get("page_address"),
                "date_checked": r.get("date_checked") if source != "sbp_rule" and r["status"] == "found" else None, "quote": r["quote"], "seen_in_picture": bool(r.get("seen_in_picture")),
                "for_chat": r.get("for_chat", True), "is_checked": False})
    return list(products.values()), facts


def expect(what, got, wanted):
    if got != wanted:  # inside a transaction this error undoes everything
        raise RuntimeError(f"{what}: expected {wanted}, got {got}. Nothing changed.")


def check_files(products, facts):
    expect("accounts", len(products), PRODUCTS)
    expect("facts by source", dict(Counter(f["source"] for f in facts)), BY_SOURCE)
    expect("facts by status", dict(Counter(f["status"] for f in facts)), BY_STATUS)
    expect("sources of the facts that are not for chat", {f["source"] for f in facts if not f["for_chat"]}, {"web_search_not_opened"})
    expect("facts for chat", sum(f["for_chat"] for f in facts), len(facts) - BY_SOURCE["web_search_not_opened"])
    expect("names that say that something was not found", [p["name"] for p in products if "found" in (p["name"] or "")] + [f["web_name"] for f in facts if REMARK in (f["web_name"] or "")], [])
    expect("accounts only on a website", [p["account_key"] for p in products if p["only_on_website"]], ["hbl_islamic_asaan"])


def one(conn, query, values=None):
    return conn.execute(query, values).fetchone()[0]


def untouched(conn):
    return {t: one(conn, sql.SQL("select count(*) from public.{}").format(sql.Identifier(t))) for t in UNTOUCHED}


def there(conn):
    return [n for n in ("account_product", "account_fact", "v_account_fact") if one(conn, "select to_regclass(%s) is not null", (f"public.{n}",))]


def load(conn, products, facts):
    expect("rows of the other tables before", untouched(conn), UNTOUCHED)
    conn.execute(SETUP.read_text(encoding="utf-8"))
    banks = dict(conn.execute("select code, bank_id from public.bank").fetchall())
    documents = dict(conn.execute("select file_name, doc_id from public.document where status = 'active'").fetchall())
    old = conn.execute("delete from public.account_fact").rowcount
    conn.execute("delete from public.account_product")
    with conn.cursor() as cur:
        for table, columns, rows in (("account_product", PRODUCT, [{**p, "bank_id": banks[p["bank"]] if p["bank"] else None} for p in products]),
                                     ("account_fact", FACT, [{**f, "doc_id": documents[f["file"]] if f["file"] else None} for f in facts])):
            cur.executemany(f"insert into public.{table} ({', '.join(columns)}) values ({', '.join(['%s'] * len(columns))})", [[r[c] for c in columns] for r in rows])
    return old


def refused(conn, role, query):
    """True if the database does not let this role do it. Whatever it does is taken back."""
    try:
        with conn.transaction(force_rollback=True):
            conn.execute(sql.SQL("set local role {}").format(sql.Identifier(role)))
            conn.execute(query)
    except psycopg.errors.InsufficientPrivilege:
        return True
    return False


def check_database(conn, facts):
    """What must be true after the load. Changes nothing."""
    expect("account_product", one(conn, "select count(*) from public.account_product"), PRODUCTS)
    expect("account_fact by source", dict(conn.execute("select source, count(*) from public.account_fact group by 1").fetchall()), BY_SOURCE)
    expect("account_fact by status", dict(conn.execute("select status, count(*) from public.account_fact group by 1").fetchall()), BY_STATUS)
    names = [c for c in FACT if c != "doc_id"]
    stored = conn.execute(f"select {', '.join(f'f.{c}' for c in names)}, d.file_name from public.account_fact f left join public.document d using (doc_id) order by f.fact_id").fetchall()
    wanted = [(*(f[c] if c != "date_checked" else f[c] and str(f[c]) for c in names), f["file"]) for f in facts]
    at = names.index("date_checked")
    expect("facts that differ from the files", sum((*r[:at], r[at] and str(r[at]), *r[at + 1:]) != w for r, w in zip(stored, wanted, strict=True)), 0)
    expect("names", dict(conn.execute("select account_key, name from public.account_product").fetchall()), {p["account_key"]: p["name"] for p in read()[0]})
    expect("rows with is_checked = true", one(conn, "select count(*) from public.account_fact where is_checked"), 0)
    # the view: every fact for chat, less the website facts that the PDF replaces, and one line for each field that only a web search has
    beaten = conn.execute("""select account_key, kind from public.account_fact f where for_chat and source like 'website%%' and not exists (select 1 from public.v_account_fact v where v.fact_id = f.fact_id)
                             order by 1, 2""", ()).fetchall()
    expect("website facts that the PDF replaces", beaten, [("ameen_salary", "open"), ("ameen_salary", "who_for")])
    added = conn.execute("select account_key, kind, status, text from public.v_account_fact where fact_id is null order by 1, 2").fetchall()
    unopened = ("not_opened", "not checked, the site refused access")
    expect("fields that only a web search has", added, [(k, kind, *unopened) for k, kind in (("abl_basic", "open"), ("abl_current", "open"), ("hbl_islamic_asaan", "open"), ("hbl_islamic_asaan", "who_for"), ("mcb_asaan", "open"))])
    expect("rows of the view", one(conn, "select count(*) from public.v_account_fact"), len(facts) - BY_SOURCE["web_search_not_opened"] - len(beaten) + len(added))
    expect("web search facts in the view", one(conn, "select count(*) from public.v_account_fact where source = 'web_search_not_opened' or fact_id in (select fact_id from public.account_fact where not for_chat)"), 0)
    expect("Allied current account with 25,000 in the view", one(conn, "select count(*) from public.v_account_fact where account_key = 'abl_current' and text like '%25,000%'"), 0)
    # security: the public key must neither read nor write
    expect("tables with row level security", one(conn, "select count(*) from pg_class where relnamespace = 'public'::regnamespace and relname in ('account_product', 'account_fact') and relrowsecurity"), 2)
    expect("policies", one(conn, "select count(*) from pg_policies where schemaname = 'public' and tablename in ('account_product', 'account_fact') and roles <> '{bankora_api}'"), 0)
    expect("the view follows the rules of the tables", one(conn, "select reloptions::text from pg_class where oid = 'public.v_account_fact'::regclass"), "{security_invoker=true}")
    rights = one(conn, """select count(*) from unnest(array['anon', 'authenticated']) r, unnest(array['account_product', 'account_fact', 'v_account_fact']) t,
                          unnest(array['SELECT', 'INSERT', 'UPDATE', 'DELETE', 'TRUNCATE', 'REFERENCES', 'TRIGGER']) p where has_table_privilege(r, 'public.' || t, p)""")
    expect("rights of anon and authenticated", rights, 0)
    tries = ("insert into public.account_product (account_key, account_type, name) values ('x', 'x', 'x')", "update public.account_fact set text = 'x'", "delete from public.account_fact", "truncate public.account_fact",
             "delete from public.account_product", "select 1 from public.account_fact", "select 1 from public.v_account_fact")  # nobody can write to this view
    expect("tries of the public key that the database let through", [(r, t) for r in ("anon", "authenticated") for t in tries if not refused(conn, r, t)], [])
    expect("rows of the other tables", untouched(conn), UNTOUCHED)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    way = args.add_mutually_exclusive_group()
    for name in ("--dry-run", "--test", "--undo"):
        way.add_argument(name, action="store_true")
    args = args.parse_args()

    if args.undo:
        with connect() as conn:
            conn.execute(UNDO)
            expect("what is left", there(conn), [])
            expect("rows of the other tables", untouched(conn), UNTOUCHED)
        print("Dropped: v_account_fact, account_fact, account_product. Nothing else changed.")
        return

    products, facts = read()
    check_files(products, facts)
    print(f"Files: {len(products)} accounts, {len(facts)} facts. {BY_SOURCE} {BY_STATUS}")
    if args.dry_run:
        print("Nothing was loaded.")
        return

    if args.test:
        with connect() as conn:
            before = there(conn)
            with conn.transaction(force_rollback=True):
                load(conn, products, facts)
                check_database(conn, facts)
                print("Load: all checks passed (inside the transaction).")
                conn.execute(UNDO)
                expect("what is left after the undo", there(conn), [])
                expect("rows of the other tables after the undo", untouched(conn), UNTOUCHED)
                print("Undo: the view and both tables are gone, the other tables are the same.")
            expect("tables after the rollback", there(conn), before)
            expect("rows of the other tables after the rollback", untouched(conn), UNTOUCHED)
        print(f"Rolled back. In the database now: {', '.join(before) or 'none of the three'}. Nothing was loaded.")
        return

    with connect() as conn:  # all or nothing
        old = load(conn, products, facts)
        check_database(conn, facts)
    print(f"Loaded: {len(products)} accounts, {len(facts)} facts (removed {old} old facts). All checks passed. {UNTOUCHED}")


if __name__ == "__main__":
    main()
