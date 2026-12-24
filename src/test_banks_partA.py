"""Tests Part A (groups card and upkeep) retrieval. No LLM here, only fixed filters.

    python src/test_banks_partA.py --json   # asks the JSON file, no database
    python src/test_banks_partA.py          # asks Supabase, after load_banks_partA.py

A normal question always filters on "account_type is empty". Only a question that names a special
account (Roshan, student, premium ...) asks for the rows of that account. The code named_account stands for
many different products, so it is only allowed together with the name of the product.
"""
import json
import sys
from collections import Counter
from pathlib import Path

from banks_partA_rows import (ANNUAL, BALANCE, BENEFITS, BOOK, CLOSE, CORE, DISPUTE, DUPLICATE, ISSUE, KEY, LOCKER, LOW,
                              MAINTAIN, MEMBER, REPLACE, SERVICE, SHOP, SMS, SMS_DIGITAL, STANDING, SUPP, CARD_SERVICES, UPKEEP_SERVICES)

FILE = Path(__file__).resolve().parents[1] / "data/extracted/structured_banks_partA.json"
CON, ISL = "conventional", "islamic"
BANKS = [("HBL", CON), ("UBL", CON), ("UBL", ISL), ("MCB", CON), ("ABL", CON), ("MEEZAN", ISL)]
NOT_IN_PDF = 14
OTHER_CODES = ["branchless", "asaan", "sohni_dharti", "freelancer", "roshan_digital", "nran", "roshan_business", "premium", "salary",
               "senior_citizen", "women", "youth", "business"]


ROWS = json.loads(FILE.read_text(encoding="utf-8"))["rows"] if FILE.exists() else []


def from_json(**filters):
    return [r for r in ROWS if all(r[k] == v for k, v in filters.items())]


def from_database(conn, **filters):
    """is_checked is not a filter here, because the rows are false until they are confirmed by hand."""
    columns = {"bank_code": "b.code", "product_line": "f.product_line", "account_type": "a.code",
               "service_name": "f.service_name", "card_name": "f.card_name", "bank_product_name": "f.bank_product_name",
               "status": "f.status"}
    where = " and ".join(f"{columns[k]} is not distinct from %s" for k in filters)
    return conn.execute(f"""
        select b.code as bank_code, f.product_line, f.service_name, a.code as account_type, f.bank_product_name, f.card_name, f.status, f.percent,
               f.fixed_amount, f.is_up_to, f.currency, f.waiver_balance, f.condition_note, f.pdf_page
        from public.fee_item f
        join public.document d on d.doc_id = f.doc_id
        join public.bank b on b.bank_id = d.bank_id
        join public.service_category c on c.category_id = f.category_id
        left join public.account_type a on a.account_type_id = f.account_type_id
        where c.code in ('card', 'upkeep') and d.status = 'active' and {where}
        order by f.fee_id""", list(filters.values())).fetchall()


def fees(rows):
    return Counter((r["status"], r["currency"], *(None if r[k] is None else float(r[k]) for k in (
        "percent", "fixed_amount", "waiver_balance"))) for r in rows)


def ask(bank, service=None, line=CON, account=None, **more):
    """The filters of one question. All questions, normal or special, must go through here. No service = all services."""
    if account == "named_account" and not more.get("bank_product_name"):
        raise ValueError("named_account needs the name of the product")
    if service:
        more["service_name"] = service
    return dict(bank_code=bank, product_line=line, account_type=account, **more)


def flat(amount, currency="PKR", balance=None):
    return "charged", currency, None, amount, balance


def rate(percent):
    return "charged", "PKR", percent, None, None


def no_number(status, balance=None):
    return status, "PKR", None, None, balance


FREE, NOT_FOUND = no_number("free"), no_number("not_found")
# question, filters, fees that must come back
TESTS = [
    ("What does the Meezan Visa Classic debit card cost per year?", ask("MEEZAN", ANNUAL, ISL, card_name="Visa Classic Card"), [flat(3500)]),
    ("I lost my MCB PayPak Classic card. What is a new one?", ask("MCB", REPLACE, card_name="PayPak Classic"), [flat(1250)]),
    ("What is the yearly fee of the HBL PayPak card?", ask("HBL", ANNUAL, card_name="PayPak Chip"), [flat(2200)]),
    ("What does the UBL PayPak card cost to get?", ask("UBL", ISSUE, card_name="UBL PayPak Debit Card"), [flat(2000)]),
    ("Same at UBL Ameen?", ask("UBL", ISSUE, ISL, card_name="UBL Ameen PayPak Debit Card"), [flat(2000)]),
    ("Yearly fee of the Allied Visa Classic card?", ask("ABL", ANNUAL, card_name="Visa Classic"), [flat(3400)]),
    ("Second card for my wife, UBL VISA Premium?", ask("UBL", SUPP, card_name="UBL VISA Premium Debit Card"), [flat(1500)]),
    ("Allied Visa Infinite: what if I do not keep the balance?", ask("ABL", LOW, card_name="Visa Infinite"), [flat(8000, balance=5000000)]),
    ("I dispute a card payment at Meezan and lose. What is the fee?", ask("MEEZAN", DISPUTE, ISL), [flat(500, "USD")]),
    ("Do I pay a fee in a shop with my Allied card?", ask("ABL", SHOP, card_name="All cards"), [FREE]),
    ("What does MCB take for SMS alerts?", ask("MCB", SMS), [flat(250)]),
    ("And HBL? (free with a balance of Rs. 50,000)", ask("HBL", SMS), [flat(325, balance=50000)]),
    ("SMS for digital payments at HBL?", ask("HBL", SMS_DIGITAL), [FREE]),
    ("Cheque book at HBL, per leaf?", ask("HBL", BOOK), [flat(40, balance=50000)]),
    ("I close my Meezan account. What is the fee?", ask("MEEZAN", CLOSE, ISL), [FREE]),
    ("Duplicate statement at UBL?", ask("UBL", DUPLICATE), [flat(35)]),
    ("Locker rent at MCB, all sizes?", ask("MCB", LOCKER), [flat(n) for n in (8000, 10000, 12000, 16000)]),
    ("Locker key deposit at Meezan?", ask("MEEZAN", KEY, ISL), [flat(5000)]),
    ("Balance certificate at Allied (current, saving)?", ask("ABL", BALANCE), [flat(400), flat(600)]),
    ("Standing instruction at HBL?", ask("HBL", STANDING), [flat(350), flat(250), flat(6, "USD")]),
    ("NOT IN THE PDF: What does it cost to close a UBL account?", ask("UBL", CLOSE), [NOT_FOUND]),
    ("NOT IN THE PDF: Issuance fee of an HBL debit card?", ask("HBL", ISSUE), [NOT_FOUND]),
    ("NOT IN THE PDF: Account maintenance certificate at HBL?", ask("HBL", MAINTAIN), [NOT_FOUND]),
    ("NOT IN THE PDF: SMS alerts for digital payments at Allied?", ask("ABL", SMS_DIGITAL), [NOT_FOUND]),
    ("SPECIAL ACCOUNT: Student card at Meezan?", ask("MEEZAN", ANNUAL, ISL, "youth", card_name="Visa Student Card"), [FREE]),
    ("SPECIAL ACCOUNT: Locker for a senior citizen at MCB (pensioner and senior citizen account)?",
     ask("MCB", LOCKER, account="senior_citizen"), [flat(4000), flat(4000)]),
    ("SPECIAL ACCOUNT: HBL Prestige membership?", ask("HBL", MEMBER, account="premium"), [flat(8000, balance=5000000)]),
    ("SPECIAL ACCOUNT: Allied Senior Citizen Current Account, fee for benefits?",
     ask("ABL", BENEFITS, account="senior_citizen", bank_product_name="Allied Senior Citizen Current Account"), [flat(140, balance=50000)]),
    ("SPECIAL ACCOUNT: MCB Business Account, monthly charge?",
     ask("MCB", SERVICE, account="business", bank_product_name="MCB Business Account"), [flat(50, balance=10000)]),
    ("SPECIAL ACCOUNT: Cheque book with an HBL Roshan Digital Account?", ask("HBL", BOOK, account="roshan_digital"), [FREE]),
    ("Monthly charge of a regular rupee account at Allied? (regular current and saving: none; the others are foreign currency)",
     ask("ABL", SERVICE), [FREE, FREE, *(flat(n, c, b) for c, n, b in (("USD", 2, 500), ("GBP", 2, 500), ("EUR", 2, 500), ("JPY", 300, 50000),
                                                                      ("USD", 5, 500), ("GBP", 5, 500), ("EUR", 5, 500), ("JPY", 500, 50000)))]),
    ("I pay in a shop with the HBL dollar card (a real fee rate)?", ask("HBL", SHOP, card_name="Visa Chip USD"), [rate(1)]),
    ("SPECIAL ACCOUNT: HBL MasterCard Business Classic, yearly fee?", ask("HBL", ANNUAL, account="business", card_name="MasterCard Business Classic"), [FREE]),
    ("SPECIAL ACCOUNT: HBL MasterCard Business World, to get it?", ask("HBL", ISSUE, account="business", card_name="MasterCard Business World"), [FREE]),
    ("SPECIAL ACCOUNT: HBL MasterCard Business World, yearly fee?", ask("HBL", ANNUAL, account="business", card_name="MasterCard Business World"), [flat(11000)]),
    ("SPECIAL ACCOUNT: Cheque book for an MCB senior citizen (current, saving)?",
     ask("MCB", BOOK, account="senior_citizen", bank_product_name="MCB Senior Citizens Account"), [flat(12), flat(19)]),
    ("DISCOUNT WITHOUT A LIST FEE: HBL Preferred, MasterCard Gold issuance?", ask("HBL", ISSUE, account="premium", bank_product_name="HBL Preferred"),
     [no_number("not_found", 500000)]),
    ("I get the Allied Visa Infinite card. What does it cost?", ask("ABL", ISSUE, card_name="Visa Infinite"), [no_number("free", 5000000)]),
    ("And a supplementary Infinite card?", ask("ABL", SUPP, card_name="Visa Infinite"), [no_number("free", 3000000)]),
    ("Meezan Visa Classic, to get it, normal question (no free offer of a named account)?", ask("MEEZAN", ISSUE, ISL, card_name="Visa Classic Card"), [flat(3500)]),
    ("NAMED PRODUCT: Same with the Meezan Rupee Current Account?",
     ask("MEEZAN", ISSUE, ISL, "named_account", bank_product_name="Meezan Rupee Current Account", card_name="Visa Classic Card"), [FREE]),
    ("NAMED PRODUCT: Cheque book with the UBL Ameen Saving Account?",
     ask("UBL", BOOK, ISL, "named_account", bank_product_name="UBL Ameen Saving Account"), [FREE]),
    ("NAMED PRODUCT: Monthly charge of the MCB One Current Account?",
     ask("MCB", SERVICE, account="named_account", bank_product_name="MCB One Current Account"), [flat(50, balance=10000)]),
    ("NAMED PRODUCT: Cheque book with HBL Rutba?", ask("HBL", BOOK, account="named_account", bank_product_name="HBL Rutba"), [FREE]),
    ("NAMED PRODUCT: Locker with the MCB Nayab Current Account?",
     ask("MCB", LOCKER, account="named_account", bank_product_name="MCB Nayab Current Account"), [flat(3200, balance=100000), no_number("free", 1000000)]),
    ("NAMED PRODUCT: SMS alerts with the MCB Teenager Account?",
     ask("MCB", SMS, account="named_account", bank_product_name="MCB Teenager Account"), [flat(135)]),
    ("NAMED PRODUCT: Annual fee of the Visa Silver card with the MCB Teenager Account?",
     ask("MCB", ANNUAL, account="named_account", bank_product_name="MCB Teenager Account", card_name="Visa Silver"), [flat(1750)]),
    ("NO SUCH PRODUCT: a named account that is not in the PDF?", ask("HBL", BOOK, account="named_account", bank_product_name="HBL Moon Account"), []),
    ("NO SUCH ACCOUNT: Meezan freelancer account, cheque book?", ask("MEEZAN", BOOK, ISL, "freelancer"), []),
]


def show(rows):
    for r in rows:
        if r["status"] == "not_found" and not r["account_type"]:
            print("   - not in the PDF, so the answer is 'not found' and not 'free'")
            continue
        fee = (f"{float(r['percent']):g}%" if r["percent"] is not None else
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
    empty, leaked, special, silent = [], [], 0, 0
    conditional = []
    named = [r for bank in dict(BANKS) for r in get(bank_code=bank, account_type="named_account")]
    nameless = sum(not (r["bank_product_name"] or "").strip() for r in named)
    normal, other_special, mixed, found = 0, 0, [], 0
    for bank, line in BANKS:  # one query brings all services of a bank line, so the database test stays short
        rows = get(**ask(bank, None, line))
        by_service = {s: [r for r in rows if r["service_name"] == s] for s in CARD_SERVICES + UPKEEP_SERVICES}
        empty += [f"{bank} {line} {s}" for s in CORE if not by_service[s]]
        silent += sum(any(r["status"] == "not_found" for r in by_service[s]) for s in CORE)
        leaked += [f"{bank} {r['service_name']}: {r['bank_product_name']}" for r in rows if r["account_type"] or r["bank_product_name"]]
        special += len(get(bank_code=bank, product_line=line)) - len(rows)
        if bank == "ABL":
            conditional = [r for r in rows if r["status"] == "free" and "Infinite" in (r["card_name"] or "")]
        products = {r["bank_product_name"] for r in named if r["bank_code"] == bank and r["product_line"] == line}
        normal += sum(r["account_type"] == "named_account" or r["bank_product_name"] in products for r in rows)
        for code in OTHER_CODES:
            other_special += sum(r["account_type"] == "named_account" for r in get(**ask(bank, None, line, code)))
        for product in products:
            rows = get(bank_code=bank, product_line=line, account_type="named_account", bank_product_name=product)
            found += len(rows)
            mixed += [product for r in rows if r["bank_product_name"] != product]
    bare = [r for r in conditional if not r["waiver_balance"] or not r["condition_note"].startswith("Free only with")
            or "else Rs. 8,000 per month" not in r["condition_note"]]
    try:
        ask("HBL", BOOK, account="named_account")
        guarded = False
    except ValueError:
        guarded = True

    checks = [(f"All {len(named)} named_account rows carry a product name", named and not nameless, f"{nameless} without a name" if nameless else ""),
              ("A normal question never returns a named_account row, for all services and banks", not normal, f"{normal} returned" if normal else ""),
              ("A question for another special account never returns a named_account row", not other_special, f"{other_special} returned" if other_special else ""),
              ("Asking for a product returns its own rows only, and every named_account row can be found by its product",
               not mixed and found == len(named), f"{found} of {len(named)} found" if found != len(named) else "; ".join(mixed)),
              ("A question for named_account without a product name is refused", guarded, ""),
              ("Allied Infinite is never free without the balance and the Rs. 8,000 per month", len(conditional) == 6 and not bare,
               f"{len(conditional)} free rows, {len(bare)} without the condition"),
              ("A normal question never returns a special-account row", not leaked and special > 0,
               f"{special} special-account rows stay hidden" if not leaked else "; ".join(leaked)),
              (f"Each of the {len(CORE)} core questions has an answer or a not_found row, for {len(BANKS)} bank lines",
               not empty, "; ".join(empty)),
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
        from sbp_lookup import connect
        with connect() as conn:
            conn.prepare_threshold = None  # the Supabase pooler does not keep prepared statements
            result = run(lambda **filters: from_database(conn, **filters))
    sys.exit(1 if result else 0)
