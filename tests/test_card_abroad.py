"""Tests the calculator for a card payment abroad with the real database. Read only, no LLM.

    python -m tests.test_card_abroad            # all
    python -m tests.test_card_abroad --show     # also the table for Rs 30,000

The amounts are worked out by hand from the pages of the PDFs."""
import sys
from datetime import date
from decimal import Decimal

import card_abroad as ca
import llm
from calculator import Wrong
from db import remember
from tools.cost_calculator import cost_calculator

failed = done = 0
START = date(2027, 1, 15)  # inside the period of the fee lists


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


def by_bank(result):
    return {b["bank"]: b for b in result["banks"]}


def row(bank="HBL", percent="4", low=None, high=None, **more):
    """A made-up fee row of an ordinary rupee debit card"""
    number = lambda x: None if x is None else Decimal(x)
    return {"bank": bank, "status": "charged", "percent": number(percent), "fixed_amount": None, "min_amount": number(low), "max_amount": number(high), "is_up_to": False,
            "tax_included": False, "currency": "PKR", "card_type": "debit", "card_name": "All cards", "product_line": "conventional", "condition_note": None, "pdf_page": 1, **more}


def test_rates():
    got = ca.rates(START)
    banks = by_bank(got)
    show(set(banks) == {"HBL", "UBL", "MCB", "ABL", "MEEZAN"}, "all five banks", str(list(banks)))
    want = {"HBL": (4, None, [21]), "UBL": (4.5, 175, [40]), "MCB": (4.4, 120, [24]), "ABL": (4.5, 100, [12]), "MEEZAN": (4, None, [14])}
    show({b: (x["percent"], x["minimum"], x["pages"]) for b, x in banks.items()} == want, "percent, minimum fee and PDF page of each bank", str(banks))
    show({b for b, x in banks.items() if x["lowest"]} == {"HBL", "MEEZAN"} and got["why"] is None, "both banks with the lowest fee are marked")
    show([x["percent"] for x in got["banks"]] == sorted(x["percent"] for x in got["banks"]), "the lowest percent comes first")
    show(got["region"] in got["regions"] and len(got["regions"]) == 5, "the provinces, and the one that is used if none is chosen", str(got["regions"]))
    show((got["valid_from"], got["valid_to"]) == ("2027-01-01", "2027-06-30"), "the period of the fees", str(got))
    show(banks["HBL"]["paypak"] == {"cards": ["PayPak Chip"], "pages": [21]} and "PayPak Chip" not in banks["HBL"]["cards"] and "Visa Chip" in banks["HBL"]["cards"],
         "HBL: its PayPak-only card, free in the list, is named apart and is not the card that is used", str(banks["HBL"]))
    show(not any("USD" in c or "Prestige" in c for c in banks["HBL"]["cards"]), "HBL: no dollar card and no card of Prestige clients", str(banks["HBL"]["cards"]))
    show("FCY Business" in banks["UBL"]["condition"] and "open market" in banks["MCB"]["condition"], "the condition of a fee is kept")
    other = banks["UBL"]["other_list"]
    show(other and (other["percent"], other["minimum"], other["pages"]) == (4.5, 175, [81]) and all(banks[b]["other_list"] is None for b in banks if b != "UBL"), "UBL Ameen has its own list, with its own page", str(other))


def test_mark():
    marked = lambda *rows: ({r["bank"] for r, m in zip(rows, ca.lowest_fees(rows)[0], strict=True) if m}, ca.lowest_fees(rows)[1])
    show(marked(row("A", "4"), row("B", "4.5"), row("C", "4.4", "120")) == ({"A"}, None), "one lowest fee: one mark")
    show(marked(row("A", "3", "100"), row("B", "3", "100"), row("C", "4", "100")) == ({"A", "B"}, None), "a tie: all of them are marked")
    show(marked(row("A", "4"), row("B", "4", "100")) == ({"A"}, None), "the same percent, but one has a minimum fee: only the other one")
    show(marked(row("A", "3", "500"), row("B", "4")) == (set(), "overlap"), "a lower percent with a higher minimum: it depends on the amount, so no mark")
    show(marked(row("A", "4"), row("B", None, status="not_found")) == (set(), "unknown"), "an unknown fee is not zero: no mark")
    show(marked(row("A", "4"), row("B", None, status="free")) == ({"B"}, None), "a free service is the lowest")
    show(marked(row("A", "4", is_up_to=True), row("B", "4.5")) == (set(), "unknown"), "'up to' is not a sure fee: no mark")


def test_card():
    pick = lambda *rows: ca.ordinary(list(rows), "conventional")
    paypak, visa = row(percent=None, status="free", card_name="PayPak Chip"), row(card_name="Visa Chip")
    show(pick(paypak, visa) == [visa], "a PayPak-only card is never the card that is used")
    show(pick(visa, row(card_name="Visa Chip USD", currency="USD"), row(card_name="Visa", card_type="credit"), row(card_name="Ameen", product_line="islamic")) == [visa],
         "no foreign currency card, no credit card, no other fee list")
    show(pick(visa, row(card_name="Elite", percent="1", condition_note="For Prestige clients")) == [visa], "no card with a condition, if there is one without")
    show(pick(visa, row(card_name="All cards", percent="5"))[0]["card_name"] == "All cards", "the fee for all cards comes first")
    show(pick(visa, row(card_name="Gold", percent="2")) == [], "ordinary cards with different fees: none is chosen by the program")


# Rs 30,000, filer, Punjab: bank fee, 16% tax on the fee, 0.5% advance tax, total
EXAMPLE = {"HBL": (1200, 192, 150, 1542), "MEEZAN": (1200, 192, 150, 1542), "MCB": (1320, 211.2, 150, 1681.2), "ABL": (1350, 216, 150, 1716), "UBL": (1350, 216, 150, 1716)}


def parts(bank):
    return bank["fee"], bank["fee_tax"], bank["advance"], bank["total"]


def test_payment():
    got = ca.payment(30000, True, day=START)
    show({b: parts(x) for b, x in by_bank(got).items()} == EXAMPLE, "Rs 30,000, filer, default province", str({b: parts(x) for b, x in by_bank(got).items()}))
    totals = [x["total"] for x in got["banks"]]
    show(totals == sorted(totals) and [x["bank"] for x in got["banks"] if x["lowest"]] == ["HBL", "MEEZAN"], "from the lowest to the highest total, and both lowest are marked", str(totals))
    show(got["region"] == "Punjab" and got["tax_percent"] == 16 and got["advance_percent"] == 0.5 and got["tax_name"] == "sales tax on services", "it says which province and rates are used", str(got)[:300])
    show(all(x["pages"] for x in got["banks"]), "each fee has its PDF page")
    other = by_bank(ca.payment(30000, False, "Islamabad", day=START))
    show(parts(other["HBL"]) == (1200, 192, 300, 1692) and ca.payment(30000, False, "Islamabad", day=START)["tax_name"] == "federal excise duty on services", "non-filer in Islamabad: 16% excise duty and 1% advance tax", str(other["HBL"]))
    small = by_bank(ca.payment(1000, True, day=START))
    show([small[b]["fee"] for b in ("HBL", "MEEZAN", "ABL", "MCB", "UBL")] == [40, 40, 100, 120, 175], "a small amount: the minimum fee counts", str(small))
    show([b["bank"] for b in ca.payment(1000, True, day=START)["banks"]][2:] == ["ABL", "MCB", "UBL"], "and the order changes with it")

    different, n = [], 0  # the chat must give the same numbers
    for region in ca.rates(START)["regions"]:
        for filer in (True, False):
            for amount in (1, 999.99, 2727, 3888, 30000, 1234567.89):
                for code, bank in by_bank(ca.payment(amount, filer, region, day=START)).items():
                    n += 1
                    chat = cost_calculator(code, "conventional debit card" if code != "MEEZAN" else "debit card", amount, region, filer, START)
                    if (*(p["amount"] for p in chat["parts"][:3]), chat["total"]) != parts(bank):
                        different.append((code, region, filer, amount))
    show(not different, f"the same amounts as the cost calculator of the chat ({n} cases)", str(different[:3]))


def test_dollars():
    rupees, dollars = (ca.payment(amount, True, day=START, **more) for amount, more in ((30000, {}), (120, {"currency": "USD", "rate": 250})))
    show(rupees["paid"] == {"currency": "PKR", "amount": 30000, "rate": None}, "a payment in rupees has no exchange rate", str(rupees.get("paid")))
    show(dollars["paid"] == {"currency": "USD", "amount": 120, "rate": 250} and dollars["amount"] == 30000, "120 dollars at 250 are Rs 30,000", str(dollars)[:200])
    show(dollars["banks"] == rupees["banks"], "and cost the same as Rs 30,000")
    small = by_bank(ca.payment(4, True, day=START, currency="USD", rate=250))
    show([small[b]["fee"] for b in ("HBL", "MEEZAN", "ABL", "MCB", "UBL")] == [40, 40, 100, 120, 175], "the minimum fee is compared with the rupee amount", str(small))
    # 12.99 x 281.55 = 3657.3345 rupees; HBL 4%: 146.29, 16% tax on it: 23.41, 0.5% advance tax: 18.29
    odd = ca.payment(12.99, True, day=START, currency="USD", rate=281.55)
    show(odd["amount"] == 3657.33 and parts(by_bank(odd)["HBL"]) == (146.29, 23.41, 18.29, 187.99), "the rupee amount is rounded to paisa", str((odd["amount"], parts(by_bank(odd)["HBL"]))))
    show(ca.payment(30000, True, day=START, rate=250)["paid"]["rate"] is None, "a rate does not change an amount in rupees")


def test_unknown():
    old = ca.ordinary
    ca.ordinary = lambda rows, line: [] if rows[0]["bank"] == "MCB" else old(rows, line)
    try:
        got = ca.payment(30000, True, day=START)
        last = got["banks"][-1]
        show(last["bank"] == "MCB" and parts(last) == (None, None, None, None) and got["why"] == "unknown" and not any(b["lowest"] for b in got["banks"]), "a bank without a clear fee stands last, without a total, and nothing is marked", str(last))
    finally:
        ca.ordinary = old


def test_wrong():
    for text, values, why in (("no amount", (0, True), "payment amount"), ("below zero", (-5, True), "payment amount"), ("not a number", (float("nan"), True), "payment amount"), ("too large", (10**10, True), "payment amount"),
                              ("less than one paisa", (0.001, True), "payment amount"), ("an unknown province", (100, True, "Gilgit"), "region"), ("a day after the lists", (100, True, None, date(2027, 7, 1)), "out of date")):
        try:
            show(False, f"wrong input: {text}", str(ca.payment(*values)))
        except Wrong as e:
            show(e.args[0] == why, f"wrong input: {text}", str(e.args))
    usd = {"currency": "USD", "rate": 250}
    for text, amount, more, why in (("dollars without a rate", 100, {"rate": None}, "exchange rate"), ("a rate of zero", 100, {"rate": 0}, "exchange rate"), ("a rate below zero", 100, {"rate": -250}, "exchange rate"),
                                    ("a rate that is no number", 100, {"rate": float("nan")}, "exchange rate"), ("a rate that is too large", 100, {"rate": 10**6}, "exchange rate"), ("no dollars", 0, {}, "dollar amount"),
                                    ("too many dollars", 10**8, {}, "dollar amount"), ("less than one paisa in dollars", 0.00001, {}, "dollar amount"), ("an unknown currency", 100, {"currency": "EUR"}, "currency")):
        try:
            show(False, f"wrong input: {text}", str(ca.payment(amount, True, day=START, **{**usd, **more}))[:200])
        except Wrong as e:
            show(e.args[0] == why, f"wrong input: {text}", str(e.args))
    show(ca.payment(100, True, day=date(2026, 12, 1))["valid_from"] == "2027-01-01", "before 1 January: the fees of the first day of the lists")


def table():
    got = ca.payment(30000, True)
    print(f"\nRs 30,000, filer, {got['region']}")
    for b in got["banks"]:
        print(f"  {b['name']:<22} fee {b['fee']:>9,.2f}  tax {b['fee_tax']:>7,.2f}  advance {b['advance']:>7,.2f}  total {b['total']:>9,.2f}  page {b['pages']}{'  LOWEST' if b['lowest'] else ''}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    calls, old = [], llm.complete
    llm.complete = lambda *a, **k: calls.append(a)
    try:
        with remember():
            for test in (test_rates, test_mark, test_card, test_payment, test_dollars, test_unknown, test_wrong):
                test()
            if "--show" in sys.argv:
                table()
    finally:
        llm.complete = old
    show(not calls, "no model is asked")
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
