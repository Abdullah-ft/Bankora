"""Tests SBP retrieval from Supabase. No LLM here, only the database.

    python src/test_sbp.py
"""
import sys

from sbp_lookup import connect, sbp_lookup

# question, filters, test on the rows that come back
TESTS = [
    ("What is the most I can keep in an Asaan account?",
     dict(account="asaan", kind="limit", group="max_balance"),
     lambda r: len(r) == 1 and r[0]["amount"] == 3000000),
    ("How much can I take out of an Asaan account in a month?",
     dict(account="asaan", kind="limit", group="debit"),
     lambda r: len(r) == 1 and r[0]["amount"] == 1000000 and r[0]["period"] == "month"),
    ("What are the branchless account limits?",
     dict(account="branchless", kind="limit", group="credit_and_debit"),
     lambda r: {(int(x["amount"]), x["period"]) for x in r} == {(100000, "day"), (300000, "month")}),
    ("Does the freelancer limit apply at every bank?",
     dict(account="freelancer", kind="limit", group="credit_and_debit"),
     lambda r: len(r) == 1 and "microfinance" in r[0]["exception_note"]),
    ("Can I put my salary in a Sohni Dharti account?",
     dict(account="sohni_dharti", kind="limit", group="funding_source"),
     lambda r: len(r) == 1 and "remittances" in r[0]["text"]),
    ("I have a job. Which income proof do I need?",
     dict(customer="salaried_or_retired", kind="document", group="source_of_income"),
     lambda r: len(r) == 7 and all(x["need"] == "any_one" for x in r)),
    ("I have a small business. Which business papers do I need?",
     dict(customer="small_business_freelancer", kind="document", group="business_papers"),
     lambda r: len(r) == 4 and all(x["need"] == "any_one" for x in r)),
    ("Which papers does a partnership need?",
     dict(customer="partnership", kind="document"),
     lambda r: len(r) == 4 and all(x["need"] == "all" for x in r)),
    ("How many days until the bank answers?",
     dict(customer="any", kind="process", group="turn_around_time"),
     lambda r: len(r) == 2),
    ("My CNIC is expired. What now?",
     dict(customer="individual", group="expired_id_handling"),
     lambda r: len(r) == 1 and "NADRA" in r[0]["text"]),
    ("NOT IN THE PDF: What is the opening deposit for Asaan?",
     dict(account="asaan", group="opening_deposit"),
     lambda r: r == []),
]

failed = 0
with connect() as conn:
    for question, filters, good in TESTS:
        rows = sbp_lookup(conn, **filters)
        ok = bool(good(rows))
        failed += not ok
        print(f"\n[{'PASS' if ok else 'FAIL'}] {question}")
        for r in rows:
            need = f"({r['need']}) " if r["need"] else ""
            note = f"  NOTE: {r['exception_note']}" if r["exception_note"] else ""
            print(f"   - {need}{r['text']}{note}  [PDF p.{r['pdf_page']}]")
        if not rows:
            print("   - not found")

print(f"\n{len(TESTS) - failed} of {len(TESTS)} passed.")
sys.exit(1 if failed else 0)
