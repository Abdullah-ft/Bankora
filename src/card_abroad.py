"""What a debit card payment on a foreign website or in a foreign shop costs on top of the price, at all five banks. Plain code, no LLM.

    rates()                          # the fee of each bank, before the visitor has typed anything
    payment(30000, filer=True)       # bank fee, tax on the fee, advance tax and total of each bank, from the lowest to the highest total
    payment(120, filer=True, currency="USD", rate=...)   # the same for dollars. The visitor gives the rate; fees and minimums are worked out on the rupee amount

Every fee comes from fee_item and every tax from tax_rate. One payment is worked out by the same function as in the chat (tools/cost_calculator.py).
The card is an ordinary rupee debit card. A PayPak-only card is never used, also if its fee is lower: it may not work abroad."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from answers import BANK_NAMES
from calculator import Wrong
from db import ask, run
from tools import tax
from tools.common import ALL_CARDS, FEES, paypak_only, plain, terms
from tools.cost_calculator import PURCHASE, work_out

DEFAULT_REGION = "Punjab"  # the page says that it is used if the visitor chooses no province
MOST = 10**9  # rupees
HIGHEST_RATE = 10**5  # rupees for one dollar: more is a typing error
PAISA = Decimal("0.01")


def ordinary(rows, line):
    """The fee rows of an ordinary rupee debit card of this product line. Empty if such cards do not all have the same fee: then none may be chosen."""
    rows = [r for r in rows if r["card_type"] == "debit" and r["currency"] == "PKR" and r["product_line"] == line and not paypak_only(r["card_name"])]
    fits = [r for r in rows if r["card_name"] == ALL_CARDS] or [r for r in rows if not r["condition_note"]] or rows
    return fits if len({terms(r) for r in fits}) == 1 else []


def _bounds(row):
    """(percent, minimum, maximum) of the fee, or None if the fee is not known for sure. A fixed fee is a minimum with 0%."""
    if row is None or row["is_up_to"] or row["status"] not in ("charged", "free") or (row["status"], row["bank"]) == ("free", "MCB"):  # at MCB, free means Rs. 1
        return None
    if row["status"] == "free":
        return 0, 0, 0
    percent, fixed, low, high = (row[f] for f in ("percent", "fixed_amount", "min_amount", "max_amount"))
    if (percent is None) == (fixed is None) or row["tax_included"] is not False:
        return None
    return percent or 0, max(fixed or 0, low or 0), Decimal("Infinity") if high is None else high


def lowest_fees(rows):
    """(for each row: is its fee the lowest for every amount?, None), or all False and why: a fee is unknown, or it depends on the amount.
    Rows with the same fee are all marked."""
    bounds = [_bounds(r) for r in rows]
    if None in bounds:
        return [False] * len(rows), "unknown"
    marks = [all(mine <= other for b in bounds for mine, other in zip(a, b, strict=True)) for a in bounds]
    return marks, None if any(marks) else "overlap"


def _say(row):
    return {"percent": row["percent"], "fixed": row["fixed_amount"], "minimum": row["min_amount"], "maximum": row["max_amount"], "is_maximum": row["is_up_to"], "status": row["status"]}


def _pages(rows):
    return sorted({r["pdf_page"] for r in rows if r["pdf_page"]})


def _banks(day):
    """(the banks, each with its row or None, and the day whose fees are used: before the first day of the lists that first day)"""
    rows = ask(f"{FEES} where v.service_name = %s and v.account_type is null order by v.bank, v.fee_id", (PURCHASE,))
    day = max(day or date.today(), min(r["effective_from"] for r in rows))
    rows = [r for r in rows if r["effective_from"] <= day and (r["effective_to"] is None or day <= r["effective_to"])]
    if not rows:
        raise Wrong("out of date")
    found = []
    for bank in ask("select code, type from public.bank order by code"):
        own = [r for r in rows if r["bank"] == bank["code"]]
        line, other = ("islamic", "conventional") if bank["type"] == "islamic" else ("conventional", "islamic")
        fits, second = (ordinary(own, x) if own else [] for x in (line, other))
        paypak = [r for r in own if r["card_type"] == "debit" and paypak_only(r["card_name"])]
        found.append((fits[0] if fits else None, {
            "bank": bank["code"], "name": BANK_NAMES[bank["code"]], "islamic": line == "islamic", "pages": _pages(fits), "source": fits[0]["source"] if fits else None,
            **(_say(fits[0]) if fits else dict.fromkeys(("percent", "fixed", "minimum", "maximum", "is_maximum", "status"))),
            "cards": sorted({r["card_name"] for r in fits if r["card_name"] != ALL_CARDS}),  # empty: the fee is for all debit cards
            "condition": "; ".join(dict.fromkeys(r["condition_note"] for r in fits if r["condition_note"])) or None,
            "other_list": {**_say(second[0]), "pages": _pages(second)} if second else None,  # UBL Ameen
            "paypak": {"cards": sorted({r["card_name"] for r in paypak}), "pages": _pages(paypak)} if paypak else None}))
    ends = [r["effective_to"] for r in rows if r["effective_to"]]
    return found, day, {"valid_from": max(r["effective_from"] for r in rows), "valid_to": min(ends) if ends else None}


def rates(day=None):
    """The default fee of each bank, the lowest percent first. "lowest": its fee is the lowest for every amount. "why": the reason if none is marked."""
    found, _, valid = _banks(day)
    marks, why = lowest_fees([row or {"is_up_to": False, "status": "not_found", "bank": bank["bank"]} for row, bank in found])
    banks = [{**bank, "lowest": mark} for (_, bank), mark in zip(found, marks, strict=True)]
    last = Decimal("Infinity")
    banks.sort(key=lambda b: (b["status"] is None, last if b["percent"] is None else b["percent"], b["minimum"] or 0, b["name"]))
    return plain({"regions": run(tax.regions), "region": DEFAULT_REGION, **valid, "banks": banks, "why": why})


def _rupees(amount, currency, rate):
    """(the amount in rupees, what the visitor has typed)"""
    if currency not in ("PKR", "USD"):
        raise Wrong("currency")
    dollars = currency == "USD"
    typed = amount = Decimal(str(amount))
    rate = Decimal(str(rate)) if dollars and rate is not None else None
    if dollars and (rate is None or not rate.is_finite() or not 0 < rate <= HIGHEST_RATE):
        raise Wrong("exchange rate")
    if amount.is_finite() and dollars and abs(amount) <= MOST:
        amount = (amount * rate).quantize(PAISA, ROUND_HALF_UP)
    if not amount.is_finite() or not PAISA <= amount <= MOST:
        raise Wrong("dollar amount" if dollars else "payment amount")
    return amount, {"currency": currency, "amount": typed, "rate": rate}


def payment(amount, filer, region=None, day=None, currency="PKR", rate=None):
    """The extra cost of one payment at each bank. "amount" in the result is in rupees, "paid" is what was typed. A bank whose fee is not known has no amounts and stands last."""
    amount, paid = _rupees(amount, currency, rate)
    region = region or DEFAULT_REGION
    if region not in run(tax.regions):
        raise Wrong("region")
    found, day, valid = _banks(day)
    status = "filer" if filer else "non_filer"
    try:
        name, percent = run(lambda conn: tax.bank_fee_tax(conn, region, day))
        advance = run(lambda conn: tax.rate(conn, tax.ABROAD, status, day=day))
    except LookupError:
        advance = None
    if advance is None:
        raise Wrong("out of date")
    banks = []
    for row, bank in found:
        fee, on_fee, ahead, _ = work_out(row, amount, percent, advance) if row else (None,) * 4
        known = None not in (fee, on_fee, ahead)
        banks.append({**bank, "fee": fee, "fee_tax": on_fee, "advance": ahead, "total": fee + on_fee + ahead if known else None})
    unsure = any(b["total"] is None or b["is_maximum"] for b in banks)
    least = min((b["total"] for b in banks if b["total"] is not None), default=None)
    banks = [{**b, "lowest": not unsure and b["total"] == least} for b in banks]
    banks.sort(key=lambda b: (b["total"] is None, b["total"] or 0, b["name"]))
    return plain({
        "amount": amount, "paid": paid, "filer": bool(filer), "region": region, **valid,
        "tax_name": name, "tax_percent": percent, "advance_percent": advance, "tax_source": run(lambda conn: tax.source(conn, name, "any", region, day)),
        "advance_source": run(lambda conn: tax.source(conn, tax.ABROAD, status, None, day)), "banks": banks, "why": "unknown" if unsure else None})
