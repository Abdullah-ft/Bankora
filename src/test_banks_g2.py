"""Tests group 2 (remittances) retrieval. No LLM here, only fixed filters.

    python src/test_banks_g2.py --json   # asks the JSON file, no database
    python src/test_banks_g2.py          # asks Supabase, after load_banks_g2.py

A normal question always filters on "account_type is empty". Only a question that names a special
account (Roshan, freelancer, premium ...) asks for the rows of that account.
"""
import json
import sys
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "data/extracted/structured_banks_g2.json"
PKR = "outward transfer fee, from PKR account"
FCY = "outward transfer fee, from FCY account"
STUDENT = "outward transfer fee, student"
SWIFT = "SWIFT charge"
OUR = "all charges paid by sender (OUR)"
OTHER_BANKS = "other bank charges"
DRAFT = "foreign demand draft issue"
CANCEL = "cancel or stop transfer or draft"
HOME = "inward home remittance"
INWARD = "inward other remittance"
PRC = "remittance proceeds certificate"
INWARD_DRAFT = "inward foreign draft"  # only MCB, so it is not in the sweep over all banks
SERVICES = [PKR, FCY, STUDENT, SWIFT, OUR, OTHER_BANKS, DRAFT, CANCEL, HOME, INWARD, PRC]
CON, ISL = "conventional", "islamic"
BANKS = [("HBL", CON), ("UBL", CON), ("UBL", ISL), ("MCB", CON), ("ABL", CON), ("MEEZAN", ISL)]


def from_json(**filters):
    rows = json.loads(FILE.read_text(encoding="utf-8"))["rows"]
    return [r for r in rows if all(r[k] == v for k, v in filters.items())]


def from_database(conn, **filters):
    """is_checked is not a filter here, because the rows are false until they are confirmed by hand."""
    columns = {"bank_code": "b.code", "product_line": "f.product_line", "account_type": "a.code",
               "service_name": "f.service_name"}
    where = " and ".join(f"{columns[k]} is not distinct from %s" for k in filters)
    return conn.execute(f"""
        select b.code as bank_code, a.code as account_type, f.bank_product_name, f.status, f.percent,
               f.fixed_amount, f.min_amount, f.max_amount, f.is_up_to, f.currency, f.condition_note, f.pdf_page
        from public.fee_item f
        join public.document d on d.doc_id = f.doc_id
        join public.bank b on b.bank_id = d.bank_id
        join public.service_category c on c.category_id = f.category_id
        left join public.account_type a on a.account_type_id = f.account_type_id
        where c.code = 'remittance' and d.status = 'active' and {where}
        order by f.fee_id""", list(filters.values())).fetchall()


def fees(rows):
    return sorted(((r["status"], r["is_up_to"], r["currency"], *(None if r[k] is None else float(r[k]) for k in (
        "percent", "fixed_amount", "min_amount", "max_amount"))) for r in rows), key=str)


def ask(bank, service, line=CON, account=None):
    return dict(bank_code=bank, product_line=line, account_type=account, service_name=service)


def pct(percent, minimum=None, maximum=None, currency="PKR", up_to=False):
    return ("charged", up_to, currency, percent, None, minimum, maximum)


def flat(amount, currency="PKR"):
    return ("charged", False, currency, None, amount, None, None)


def no_number(status):
    return (status, False, "PKR", None, None, None, None)


# question, filters, fees that must come back
TESTS = [
    ("I send money abroad from my HBL rupee account. What is the fee?", ask("HBL", PKR), [pct(0.25, 750)]),
    ("Same at UBL? (the PDF gives two rates and does not say which one)",
     ask("UBL", PKR), [pct(0.12, 6, 30, "USD"), pct(0.25, 12, 60, "USD")]),
    ("Same at UBL Ameen?", ask("UBL", PKR, ISL), [pct(0.12, 6, 30, "USD")]),
    ("Same at MCB?", ask("MCB", PKR), [pct(0.1, 5, 100, "USD", up_to=True)]),
    ("Same at Allied?", ask("ABL", PKR), [pct(0.1, 500)]),
    ("Same at Meezan?", ask("MEEZAN", PKR, ISL), [flat(35, "USD")]),
    ("I send dollars from my Allied dollar account. What is the fee?",
     ask("ABL", FCY), [flat(5, "USD"), pct(0.25, 10, 100, "USD"), pct(0.25, 5, None, "USD")]),
    ("I pay my son's university abroad through Allied. What is the fee?", ask("ABL", STUDENT), [flat(400)]),
    ("Same at UBL?", ask("UBL", STUDENT), [flat(200)]),
    ("What is the SWIFT charge at HBL?", ask("HBL", SWIFT), [flat(500)]),
    ("And at UBL? (extra, but the PDF gives no amount for transfers)", ask("UBL", SWIFT), [no_number("at_actual")]),
    ("And at MCB?", ask("MCB", SWIFT), [flat(1000)]),
    ("And at Allied?", ask("ABL", SWIFT), [flat(700)]),
    ("And at Meezan?", ask("MEEZAN", SWIFT, ISL), [flat(750)]),
    ("I want to pay all charges myself (OUR) at MCB. What is added?", ask("MCB", OUR), [flat(40, "USD")]),
    ("What do other banks take on a UBL transfer?", ask("UBL", OTHER_BANKS), [no_number("at_actual")]),
    ("What does a foreign draft cost at Meezan?", ask("MEEZAN", DRAFT, ISL), [flat(15, "USD")]),
    ("I cancel my Allied transfer or stop a draft. What is the fee?", ask("ABL", CANCEL), [flat(500), flat(10, "USD")]),
    ("My brother sends me money from Dubai to HBL. What do I pay?", ask("HBL", HOME), [no_number("free")]),
    ("A client abroad pays me at UBL. What do I pay?",
     ask("UBL", INWARD), [no_number("free"), flat(500), no_number("free")]),
    ("What does a proceeds certificate cost at Meezan?",
     ask("MEEZAN", PRC, ISL), [no_number("free"), flat(500), flat(700)]),
    ("I cancel my UBL transfer. What is the fee?", ask("UBL", CANCEL), [flat(500)]),
    ("Same at UBL Ameen?", ask("UBL", CANCEL, ISL), [flat(500)]),
    ("I receive a foreign draft at MCB. What is the fee?", ask("MCB", INWARD_DRAFT), [pct(0.15, 400)]),
    ("NOT IN THE PDF: A client abroad sends me a transfer to MCB. What do I pay?",
     ask("MCB", INWARD), [no_number("not_found")]),
    ("NOT IN THE PDF: Is there a student rate at HBL?", ask("HBL", STUDENT), [no_number("not_found")]),
    ("NOT IN THE PDF: What does Allied take for a home remittance?", ask("ABL", HOME), [no_number("not_found")]),
    ("NOT IN THE PDF: What does OUR cost at Meezan?", ask("MEEZAN", OUR, ISL), [no_number("not_found")]),
    ("SPECIAL ACCOUNT: I have an MCB Roshan Digital Account and send money abroad. What is the fee?",
     ask("MCB", FCY, account="roshan_digital"), [no_number("free")]),
    ("SPECIAL ACCOUNT: I am a Meezan Premium customer. What does a transfer cost?",
     ask("MEEZAN", PKR, ISL, "premium"), [no_number("free")]),
    ("SPECIAL ACCOUNT: Can I send money abroad from an HBL Sohni Dharti account?",
     ask("HBL", PKR, account="sohni_dharti"), [no_number("not_offered")]),
    ("NO SUCH ACCOUNT: Allied freelancer account, transfer from FCY account?", ask("ABL", FCY, account="freelancer"), []),
]


def show(rows):
    for r in rows:
        if r["status"] == "not_found":
            print("   - not in the PDF, so the answer is 'not found' and not 'free'")
            continue
        parts = [f"{float(r['percent']):g}%" if r["percent"] is not None else "",
                 f"{r['currency']} {float(r['fixed_amount']):g}" if r["fixed_amount"] is not None else "",
                 f"minimum {r['currency']} {float(r['min_amount']):g}" if r["min_amount"] is not None else "",
                 f"maximum {r['currency']} {float(r['max_amount']):g}" if r["max_amount"] is not None else ""]
        text = ("up to " if r["is_up_to"] else "") + (", ".join(filter(None, parts)) or r["status"])
        name = f"{r['bank_product_name']}: " if r["account_type"] else ""
        note = f"  NOTE: {r['condition_note']}" if r["condition_note"] else ""
        print(f"   - {name}{text}{note}  [PDF p.{r['pdf_page']}]")
    if not rows:
        print("   - not found")


def run(get):
    failed = 0
    for question, filters, want in TESTS:
        rows = get(**filters)
        ok = fees(rows) == sorted(want, key=str)
        failed += not ok
        print(f"\n[{'PASS' if ok else 'FAIL'}] {question}")
        show(rows)

    # Every normal question, for every bank: an answer is there, and never a row of a special account.
    empty, leaked, special = [], [], 0
    for bank, line in BANKS:
        for service in SERVICES:
            rows = get(**ask(bank, service, line))
            if not rows:
                empty.append(f"{bank} {line} {service}")
            leaked += [f"{bank} {service}: {r['bank_product_name']}" for r in rows
                       if r["account_type"] or r["bank_product_name"]]
            everything = get(bank_code=bank, product_line=line, service_name=service)
            special += len(everything) - len(rows)
    checks = [("A normal question never returns a special-account row", not leaked and special > 0,
               f"{special} special-account rows stay hidden" if not leaked else "; ".join(leaked)),
              ("Every normal question has an answer or a not_found row", not empty, "; ".join(empty))]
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
