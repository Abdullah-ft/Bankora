"""Tests Part B (groups transfer_atm and penalty) retrieval. No LLM here, only fixed filters.

    python -m tests.test_banks_partB --json   # asks the JSON file, no database
    python -m tests.test_banks_partB          # asks Supabase, after load_banks_partB.py

A normal question always filters on "account_type is empty". Only a question that names a special account asks for the rows
of that account. The code named_account is only allowed together with the name of the product.
"""
import json
import sys
from collections import Counter
from pathlib import Path

from pipeline.rows.banks_partB_rows import (AGENT_OUT, ASK_OTHER, ATM_OTHER, ATM_OWN, BOUNCE, BOUNCE_COUNTER, CLEAR_CITY, CORE, DECLINED, DEPOSIT,
                                            FAILED, IBFT_APP, IBFT_ATM, IBFT_BRANCH, LATE_LOCKER, MOVE_SERVICES, OWN_APP, OWN_BRANCH, PENALTY_SERVICES,
                                            PO, PO_CANCEL, PO_COPY, RAAST_APP, RAAST_BRANCH, RTGS, STOP, STOP_PO, WITHDRAW)

FILE = Path(__file__).resolve().parents[1] / "data/extracted/structured_banks_partB.json"
CON, ISL = "conventional", "islamic"
BANKS = [("HBL", CON), ("UBL", CON), ("UBL", ISL), ("MCB", CON), ("ABL", CON), ("MEEZAN", ISL)]
NOT_IN_PDF = 24
OTHER_CODES = ["branchless", "asaan", "sohni_dharti", "freelancer", "roshan_digital", "nran", "roshan_business", "premium", "salary",
               "senior_citizen", "women", "youth", "business"]


ROWS = json.loads(FILE.read_text(encoding="utf-8"))["rows"] if FILE.exists() else []


def from_json(**filters):
    return [r for r in ROWS if all(r[k] == v for k, v in filters.items())]


def from_database(conn, **filters):
    """is_checked is not a filter here, because the rows are false until they are confirmed by hand."""
    columns = {"bank_code": "b.code", "product_line": "f.product_line", "account_type": "a.code",
               "service_name": "f.service_name", "bank_product_name": "f.bank_product_name", "status": "f.status"}
    where = " and ".join(f"{columns[k]} is not distinct from %s" for k in filters)
    return conn.execute(f"""
        select b.code as bank_code, f.product_line, f.service_name, a.code as account_type, f.bank_product_name, f.status, f.percent,
               f.fixed_amount, f.min_amount, f.max_amount, f.is_up_to, f.currency, f.waiver_balance, f.condition_note, f.pdf_page
        from public.fee_item f
        join public.document d on d.doc_id = f.doc_id
        join public.bank b on b.bank_id = d.bank_id
        join public.service_category c on c.category_id = f.category_id
        left join public.account_type a on a.account_type_id = f.account_type_id
        where c.code in ('transfer_atm', 'penalty') and d.status = 'active' and {where}
        order by f.fee_id""", list(filters.values())).fetchall()


def fees(rows):
    return Counter((r["status"], r["currency"], *(None if r[k] is None else float(r[k]) for k in (
        "percent", "fixed_amount", "min_amount", "max_amount", "waiver_balance"))) for r in rows)


def ask(bank, service=None, line=CON, account=None, **more):
    """The filters of one question. All questions, normal or special, must go through here. No service = all services."""
    if account == "named_account" and not more.get("bank_product_name"):
        raise ValueError("named_account needs the name of the product")
    if service:
        more["service_name"] = service
    return dict(bank_code=bank, product_line=line, account_type=account, **more)


def flat(amount, currency="PKR", balance=None):
    return "charged", currency, None, amount, None, None, balance


def rate(percent, low=None, high=None, currency="PKR", balance=None):
    return "charged", currency, percent, None, low, high, balance


def no_number(status, balance=None):
    return status, "PKR", None, None, None, None, balance


def product(name):
    return {"account": "named_account", "bank_product_name": name}


FREE, NOT_FOUND = no_number("free"), no_number("not_found")
IBFT_FEE = rate(0.1, high=200)
# question, filters, fees that must come back
TESTS = [
    ("I take cash from another bank's ATM with my HBL card?", ask("HBL", ATM_OTHER), [flat(35)]),
    ("Same with Meezan?", ask("MEEZAN", ATM_OTHER, ISL), [flat(35)]),
    ("Same with Allied?", ask("ABL", ATM_OTHER), [flat(35)]),
    ("Cash from a UBL ATM with my UBL card?", ask("UBL", ATM_OWN), [FREE]),
    ("Balance check at another bank's ATM, Allied card?", ask("ABL", ASK_OTHER), [flat(5.29)]),
    ("I send money to another bank with the HBL app?", ask("HBL", IBFT_APP), [IBFT_FEE]),
    ("Same with the MCB app?", ask("MCB", IBFT_APP), [IBFT_FEE]),
    ("Same at an Allied ATM?", ask("ABL", IBFT_ATM), [IBFT_FEE]),
    ("Same at a UBL branch (another channel, another fee)?", ask("UBL", IBFT_BRANCH), [flat(200)]),
    ("Same at an HBL branch?", ask("HBL", IBFT_BRANCH), [IBFT_FEE]),
    ("Raast with the UBL app?", ask("UBL", RAAST_APP), [FREE]),
    ("Raast at an MCB branch?", ask("MCB", RAAST_BRANCH), [FREE]),
    ("Transfer to another HBL account with the app?", ask("HBL", OWN_APP), [FREE]),
    ("Transfer to another Allied account at a branch (current, saving, foreign currency)?", ask("ABL", OWN_BRANCH),
     [FREE] * 4 + [rate(0.1, 600, 3000), flat(3, "USD"), flat(2, "GBP"), flat(2, "EUR"), flat(300, "JPY")]),
    ("Cash deposit at another MCB branch?", ask("MCB", DEPOSIT), [FREE]),
    ("Cash withdrawal at another HBL branch (in the city, other city, Conventional Current, foreign currency)?", ask("HBL", WITHDRAW),
     [flat(100), flat(560), rate(0.18), FREE, FREE, rate(0.1, 5, currency="USD"), rate(0.1, 3, currency="GBP"), rate(0.1, 4, currency="EUR"),
      rate(0.1, 20, currency="CNY")]),
    ("Banker's cheque at HBL (free for a Conventional Current Account with Rs. 50,000; school fee)?", ask("HBL", PO),
     [flat(750, balance=50000), rate(0.5, high=25)]),
    ("Banker's cheque at MCB (account, cash, large cash, school fee)?", ask("MCB", PO),
     [flat(600), flat(975), rate(0.2, 975, 10000), rate(0.5, high=25)]),
    ("Pay order at Meezan?", ask("MEEZAN", PO, ISL), [FREE]),
    ("Cancel a pay order at Meezan?", ask("MEEZAN", PO_CANCEL, ISL), [flat(375)]),
    ("RTGS at MCB?", ask("MCB", RTGS), [flat(220)]),
    ("Stop a cheque at HBL (Rupees, foreign currency)?", ask("HBL", STOP), [flat(1000), flat(15, "USD")]),
    ("Stop a cheque at UBL, PDF page 11?", ask("UBL", STOP), [flat(600), *(flat(n, c) for n, c in ((10, "USD"), (6, "GBP"), (7, "EUR"), (35, "AED"), (35, "SAR")))]),
    ("Stop a pay order at UBL Ameen, PDF page 73?", ask("UBL", STOP_PO, ISL),
     [flat(600), *(flat(n, c) for n, c in ((10, "USD"), (6, "GBP"), (7, "EUR"), (35, "AED"), (35, "SAR")))]),
    ("Stop one cheque, or more, at Meezan?", ask("MEEZAN", STOP, ISL), [flat(300), flat(600)]),
    ("My cheque bounced at Allied (current, saving, foreign currency)?", ask("ABL", BOUNCE), [flat(1000), flat(1300), flat(5, "USD")]),
    ("My cheque came back at the MCB counter?", ask("MCB", BOUNCE_COUNTER), [FREE]),
    ("And at the HBL counter?", ask("HBL", BOUNCE_COUNTER), [flat(575)]),
    ("Card payment declined in Pakistan, UBL (no balance, channel switched off)?", ask("UBL", DECLINED), [flat(7), flat(100)]),
    ("I pay my HBL locker late?", ask("HBL", LATE_LOCKER), [rate(10)]),
    ("I pay my MCB locker late (small, medium, large)?", ask("MCB", LATE_LOCKER), [flat(250), flat(400), flat(600)]),
    ("My standing instruction failed at Allied?", ask("ABL", FAILED), [flat(200)]),
    ("NOT IN THE PDF: Raast with the Meezan app?", ask("MEEZAN", RAAST_APP, ISL), [NOT_FOUND]),
    ("NOT IN THE PDF: Declined card payment in Pakistan, MCB?", ask("MCB", DECLINED), [NOT_FOUND]),
    ("NOT IN THE PDF: Failed standing instruction at HBL?", ask("HBL", FAILED), [NOT_FOUND]),
    ("NOT IN THE PDF: Duplicate cashier's cheque at UBL Ameen (the charge is left empty)?", ask("UBL", PO_COPY, ISL), [NOT_FOUND]),
    ("SPECIAL ACCOUNT: Other bank's ATM with an HBL @Work Account?", ask("HBL", ATM_OTHER, account="salary"), [FREE]),
    ("SPECIAL ACCOUNT: Other bank's ATM with the UBL Freelancer Account (needs Rs. 50,000)?", ask("UBL", ATM_OTHER, account="freelancer"), [no_number("free", 50000)]),
    ("SPECIAL ACCOUNT: Stop a cheque with Meezan Premium?", ask("MEEZAN", STOP, ISL, "premium"), [no_number("free", 3000000)]),
    ("SPECIAL ACCOUNT: Stop a cheque with MCB Privilege (Rs. 1)?", ask("MCB", STOP, account="premium"), [flat(1, balance=2000000)]),
    ("SPECIAL ACCOUNT: Banker's cheque for an MCB pensioner (50% off, account, cash, large cash)?",
     ask("MCB", PO, account="senior_citizen", bank_product_name="MCB Pensioners Account"), [flat(300), flat(487.5), rate(0.1, 487.5, 5000)]),
    ("SPECIAL ACCOUNT: IBFT with HBL Pay Business?", ask("HBL", IBFT_APP, account="business"), [flat(75)]),
    ("SPECIAL ACCOUNT: Take cash from a Konnect wallet at an agent?", ask("HBL", AGENT_OUT, account="branchless"),
     [flat(n) for n in (5, 10, 17, 38, 64, 91, 112, 133, 200, 280, 310, 343, 448, 553)]),
    ("SPECIAL ACCOUNT: Cash deposit, Allied Youth Account (18 to 25, 26 to 35)?", ask("ABL", DEPOSIT, account="youth"),
     [no_number("free", 10000), no_number("free", 50000)]),
    ("NAMED PRODUCT: Stop a cheque with the HBL Freedom Account?", ask("HBL", STOP, **product("HBL Freedom Account")), [no_number("free", 50000)]),
    ("NAMED PRODUCT: Clearing in another city with HBL ReadyCash?", ask("HBL", CLEAR_CITY, **product("HBL ReadyCash")), [FREE]),
    ("NAMED PRODUCT: IBFT with the UBL Ameen Good Citizen Account (50% off, or free with Rs. 500,000)?",
     ask("UBL", IBFT_APP, ISL, **product("UBL Ameen Good Citizen Account")), [rate(0.05, high=100, balance=50000), no_number("free", 500000)]),
    ("NAMED PRODUCT: Cash deposit with the Allied Express Account?", ask("ABL", DEPOSIT, **product("Allied Express Account")), [no_number("not_offered")]),
    ("NO SUCH PRODUCT: a named account that is not in the PDF?", ask("HBL", STOP, **product("HBL Moon Account")), []),
    ("NO SUCH ACCOUNT: Meezan freelancer account, stop a cheque?", ask("MEEZAN", STOP, ISL, "freelancer"), []),
]


def show(rows):
    for r in rows:
        if r["status"] == "not_found":
            print("   - not in the PDF, so the answer is 'not found' and not 'free'")
            continue
        ends = "".join(f", {word} {float(r[k]):,g}" for k, word in (("min_amount", "at least"), ("max_amount", "at most")) if r[k] is not None)
        fee = (f"{float(r['percent']):g}%{ends}" if r["percent"] is not None else
               f"{r['currency']} {float(r['fixed_amount']):,g}" if r["fixed_amount"] is not None else r["status"])
        keep = f" (balance {float(r['waiver_balance']):,.0f})" if r["waiver_balance"] is not None else ""
        name = f"{r['bank_product_name']}: " if r["account_type"] else ""
        note = f"  NOTE: {r['condition_note']}" if r["condition_note"] else ""
        print(f"   - {name}{'up to ' if r['is_up_to'] else ''}{fee}{keep}{note}  [PDF p.{r['pdf_page']}]")
    if not rows:
        print("   - not found")


def run(get):
    failed = 0
    for question, filters, want in TESTS:
        rows = get(**filters)
        ok = fees(rows) == Counter(want)
        failed += not ok
        print(f"\n[{'PASS' if ok else 'FAIL'}] {question}")
        show(rows)

    # Every normal question, for every bank: an answer is there, and never a row of a special account.
    empty, leaked, special, silent, limits, bare, balances = [], [], 0, 0, [], [], 0
    named = [r for bank in dict(BANKS) for r in get(bank_code=bank, account_type="named_account")]
    nameless = sum(not (r["bank_product_name"] or "").strip() for r in named)
    other_special, mixed, found = 0, [], 0
    for bank, line in BANKS:  # one query brings all services of a bank line, so the database test stays short
        everything = get(bank_code=bank, product_line=line)
        rows = get(**ask(bank, None, line))
        by_service = {s: [r for r in rows if r["service_name"] == s] for s in MOVE_SERVICES + PENALTY_SERVICES}
        empty += [f"{bank} {line} {s}" for s in CORE if not by_service[s]]
        silent += sum(any(r["status"] == "not_found" for r in by_service[s]) for s in CORE)
        leaked += [f"{bank} {r['service_name']}: {r['bank_product_name']}" for r in rows if r["account_type"] or r["bank_product_name"]]
        special += len(everything) - len(rows)
        with_balance = [r for r in everything if r["status"] == "free" and r["waiver_balance"] is not None]
        balances += len(with_balance)
        bare += [r["service_name"] for r in with_balance if "Free only with" not in (r["condition_note"] or "")]
        limits += [f"{bank} {s}" for s in (IBFT_BRANCH, IBFT_APP, IBFT_ATM) for r in by_service[s]
                   if r["percent"] is not None and "Free up to Rs. 25,000 per month" not in (r["condition_note"] or "")]
        for code in OTHER_CODES:
            other_special += sum(r["account_type"] == "named_account" for r in get(**ask(bank, None, line, code)))
        for name in {r["bank_product_name"] for r in named if r["bank_code"] == bank and r["product_line"] == line}:
            rows = get(**ask(bank, None, line, "named_account", bank_product_name=name))
            found += len(rows)
            mixed += [name for r in rows if r["bank_product_name"] != name]
    try:
        ask("HBL", STOP, account="named_account")
        guarded = False
    except ValueError:
        guarded = True

    checks = [(f"All {len(named)} named_account rows carry a product name", named and not nameless, f"{nameless} without a name" if nameless else ""),
              ("A question for another special account never returns a named_account row", not other_special, f"{other_special} returned" if other_special else ""),
              ("Asking for a product returns its own rows only, and every named_account row can be found by its product",
               not mixed and found == len(named), f"{found} of {len(named)} found" if found != len(named) else "; ".join(mixed)),
              ("A question for named_account without a product name is refused", guarded, ""),
              (f"All {balances} rows that are free with a balance say 'Free only with'", balances and not bare, "; ".join(bare)),
              ("Every IBFT rate comes with its free limit per month", not limits, "; ".join(limits)),
              ("A normal question never returns a special-account row", not leaked and special > 0,
               f"{special} special-account rows stay hidden" if not leaked else "; ".join(leaked)),
              (f"Each of the {len(CORE)} core questions has an answer or a not_found row, for {len(BANKS)} bank lines", not empty, "; ".join(empty)),
              (f"{NOT_IN_PDF} core questions are answered with not_found", silent == NOT_IN_PDF, f"found {silent}")]
    for name, ok, detail in checks:
        failed += not ok
        print(f"\n[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    total = len(TESTS) + len(checks)
    print(f"\n{total - failed} of {total} passed.")
    return failed


if __name__ == "__main__":
    if "--json" in sys.argv:
        result = run(from_json)
    else:
        from psycopg.rows import dict_row

        from db import connect
        with connect(row_factory=dict_row) as conn:
            result = run(lambda **filters: from_database(conn, **filters))
    sys.exit(1 if result else 0)
