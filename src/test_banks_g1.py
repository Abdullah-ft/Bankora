"""Tests group 1 (pay abroad by card) retrieval. No LLM here, only fixed filters.

    python src/test_banks_g1.py --json   # asks the JSON file, no database
    python src/test_banks_g1.py          # asks Supabase, after load_banks_g1.py
"""
import json
import sys
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "data/extracted/structured_banks_g1.json"
PURCHASE = "foreign purchase (POS / online)"
ATM = "foreign ATM cash withdrawal"
BALANCE = "balance inquiry abroad"
DECLINED = "declined transaction abroad"
CON, ISL = "conventional", "islamic"


def from_json(**filters):
    rows = json.loads(FILE.read_text(encoding="utf-8"))["rows"]
    return [r for r in rows if all(r[k] == v for k, v in filters.items())]


def from_database(conn, **filters):
    """is_checked is not a filter here, because the rows are false until they are confirmed by hand."""
    columns = {"bank_code": "b.code", "product_line": "f.product_line", "card_type": "f.card_type",
               "card_name": "f.card_name", "service_name": "f.service_name"}
    where = " and ".join(f"{columns[k]} = %s" for k in filters)
    return conn.execute(f"""
        select b.code as bank_code, f.card_name, f.status, f.percent, f.fixed_amount, f.min_amount,
               f.is_up_to, f.currency, f.condition_note, f.pdf_page
        from public.fee_item f
        join public.document d on d.doc_id = f.doc_id
        join public.bank b on b.bank_id = d.bank_id
        join public.service_category c on c.category_id = f.category_id
        where c.code = 'pay_abroad' and d.status = 'active' and {where}
        order by f.fee_id""", list(filters.values())).fetchall()


def fees(rows):
    return sorted((r["status"], *(None if r[k] is None else float(r[k])
                                  for k in ("percent", "fixed_amount", "min_amount"))) for r in rows)


def ask(bank, card, service, card_name="All cards", line=CON):
    return dict(bank_code=bank, product_line=line, card_type=card, card_name=card_name, service_name=service)


# question, filters, fees that must come back: (status, percent, fixed, minimum)
TESTS = [
    ("I pay a foreign website with my MCB debit card. What is the fee?",
     ask("MCB", "debit", PURCHASE), [("charged", 4.4, None, 120)]),
    ("Same with a Meezan debit card?",
     ask("MEEZAN", "debit", PURCHASE, line=ISL), [("charged", 4, None, None)]),
    ("Same with a Meezan FCY debit card?",
     ask("MEEZAN", "debit", PURCHASE, "FCY Debit Card", ISL), [("charged", 3, None, None)]),
    ("Same with an HBL PayPak card?",
     ask("HBL", "debit", PURCHASE, "PayPak Chip"), [("free", None, None, None)]),
    ("I take cash from an ATM in Dubai with an HBL MasterCard World. What is the fee?",
     ask("HBL", "debit", ATM, "MasterCard World"), [("charged", 4, None, 300)]),
    ("What does a balance check abroad cost at Allied?",
     ask("ABL", "debit", BALANCE), [("charged", None, 250, None)]),
    ("My UBL debit card is declined abroad. What do I pay?",
     ask("UBL", "debit", DECLINED), [("charged", None, 55, None), ("charged", None, 100, None)]),
    ("And at UBL Ameen?",
     ask("UBL", "debit", DECLINED, line=ISL), [("charged", None, 55, None), ("charged", None, 100, None)]),
    ("I use my UBL credit card abroad. What is the fee?",
     ask("UBL", "credit", PURCHASE), [("charged", 4.5, None, 100)]),
    ("I use my Allied credit card abroad. What is the fee?",
     ask("ABL", "credit", PURCHASE), [("charged", 4, None, None)]),
    ("NOT IN THE PDF: What does HBL take for a declined transaction abroad?",
     ask("HBL", "debit", DECLINED), [("not_found", None, None, None)]),
    ("NOT IN THE PDF: What does a Meezan credit card cost abroad?",
     ask("MEEZAN", "credit", PURCHASE, line=ISL), [("not_found", None, None, None)]),
    ("NO SUCH CARD: HBL Diamond debit card abroad?",
     ask("HBL", "debit", PURCHASE, "Diamond"), []),
]


def run(get):
    failed = 0
    for question, filters, want in TESTS:
        rows = get(**filters)
        ok = fees(rows) == sorted(want)
        failed += not ok
        print(f"\n[{'PASS' if ok else 'FAIL'}] {question}")
        for r in rows:
            if r["status"] == "not_found":
                print("   - not in the PDF, so the answer is 'not found' and not 'free'")
                continue
            parts = [f"{float(r['percent']):g}%" if r["percent"] is not None else "",
                     f"{r['currency']} {float(r['fixed_amount']):g}" if r["fixed_amount"] is not None else "",
                     f"minimum {r['currency']} {float(r['min_amount']):g}" if r["min_amount"] is not None else ""]
            text = ("up to " if r["is_up_to"] else "") + (", ".join(filter(None, parts)) or r["status"])
            note = f"  NOTE: {r['condition_note']}" if r["condition_note"] else ""
            print(f"   - {r['card_name']}: {text}{note}  [PDF p.{r['pdf_page']}]")
        if not rows:
            print("   - not found")
    print(f"\n{len(TESTS) - failed} of {len(TESTS)} passed.")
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
