"""Tool 2: what a card purchase abroad costs on top of the price: bank fee, tax on the fee, advance tax 236Y.
Every fee and every rate comes from the database."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from db import ask, run
from tools import tax
from tools.common import (ALL_CARDS, CARD_TYPES, FEES, MCB_FREE, MEANING, fee_of_card, find_bank, has_fees, hay, matching, name_words, no_fees_of, paypak_only,
                          PAYPAK_NOTE, plain, show, terms, unknown_bank, words)

PURCHASE = "foreign purchase (POS / online)"
GAP = "extra, not published"
NO_CARD = {"basic", "normal", "ordinary", "regular", "simple", "standard", "plain"}  # not a card, unless the bank has a card with this word
BRANDS = {"visa", "mastercard", "paypak", "unionpay", "upi"}
REGIONS = {"kpk": "KP", "khyber pakhtunkhwa": "KP", "ict": "Islamabad", "islamabad capital territory": "Islamabad"}


def _amount(value):
    try:
        number = Decimal(str(value).replace(",", "").strip())
    except InvalidOperation:
        return None
    return number if number.is_finite() and number > 0 and not isinstance(value, bool) else None


def _filer(value):
    if isinstance(value, bool):
        return "filer" if value else "non_filer"
    return {"filer": "filer", "nonfiler": "non_filer"}.get("".join(words(str(value or ""))))


def _money(value):
    return None if value is None else value.quantize(Decimal("0.01"), ROUND_HALF_UP)


def _say(row):
    """The fee of a row in words"""
    if row["status"] != "charged":
        return row["status"].replace("_", " ")
    text = " + ".join(filter(None, [row["percent"] is not None and f"{plain(row['percent'])}%",
                                    row["fixed_amount"] is not None and f"{row['currency']} {plain(row['fixed_amount'])}"]))
    for field, word in (("min_amount", "minimum"), ("max_amount", "maximum")):
        if row[field] is not None:
            text += f", {word} {row['currency']} {plain(row[field])}"
    return ("up to " if row["is_up_to"] else "") + text


def _find_card(rows, card, bank, line):
    """(rows for this card, question or None, PayPak-only cards or None). More than one row only if all cost the same.
    With a question or rows, the PayPak-only cards are those that the rows do not speak about."""
    given = name_words(card, bank)
    types = given & CARD_TYPES
    given -= CARD_TYPES
    if len({r["product_line"] for r in rows}) > 1:  # UBL and UBL Ameen
        line = line or ("islamic" if given & {"ameen", "islamic"} else "conventional" if "conventional" in given else None)
        given -= {"ameen", "islamic", "conventional"}
    rows = [r for r in rows if (not line or r["product_line"] == line) and (not types or r["card_type"] in types)]
    known = ask("""select distinct v.card_name, f.card_type, v.product_line, null as bank_product_name, null as account_type
                   from public.v_fee v join public.fee_item f using (fee_id)
                   where v.bank = %s and v.card_name is not null and v.card_name <> %s""", (bank, ALL_CARDS))
    known = [r for r in known if (not types or r["card_type"] in types) and (not line or r["product_line"] == line)]
    given -= {w for w in NO_CARD & given if not any(w in words(r["card_name"]) for r in known)}

    if given:
        cards = matching(known, given, bank)
        if not cards:
            return [], {"what": "card", "why": f"{bank} has no card {card!r} in the database",
                        "options": sorted({r["card_name"] for r in known})}, None
        only = [c for c in cards if paypak_only(c["card_name"])]
        if only and ("paypak" in given or len(only) == len(cards)):
            return [], None, sorted({c["card_name"] for c in only})
        cards = [c for c in cards if c not in only]
        wanted = {r["fee_id"] for c in cards for r in fee_of_card(rows, c)}
        fits = [r for r in rows if r["fee_id"] in wanted]
        if not fits and given <= BRANDS:  # "Visa debit card" at HBL means its Visa cards. Any other name must not be guessed.
            fits = [r for r in rows if given <= hay(r)]
    else:
        only = [c for c in known if paypak_only(c["card_name"])]
        fits = [r for r in rows if r["card_name"] == ALL_CARDS] or [r for r in rows if not paypak_only(r["card_name"])]
    if len({terms(r) for r in fits}) > 1:
        differ = "debit or credit card" if len({r["card_type"] for r in fits}) > 1 else \
            "conventional or Islamic banking" if len({r["product_line"] for r in fits}) > 1 else "card"
        return [], {"what": "card", "why": "these cards do not have the same fee", "differ": differ, "options": [
            f"{r['card_type']} | {r['card_name']} | {r['product_line']}: {_say(r)}" for r in fits]}, None
    return fits, None, sorted({c["card_name"] for c in only})


def work_out(row, amount, tax_percent, advance_percent):
    """(bank fee, tax on the fee, advance tax, notes). None = the amount is not known."""
    notes, fee = [], None
    money = [row[f] for f in ("fixed_amount", "min_amount", "max_amount") if row[f] is not None]
    if row["status"] == "free" and row["bank"] == "MCB":
        notes.append(MCB_FREE)
    elif row["status"] == "free":
        fee = Decimal(0)
    elif row["status"] != "charged":
        notes.append(MEANING[row["status"]])
    elif money and row["currency"] != "PKR":
        notes.append(f"The fee is in {row['currency']}. The bank does not publish its exchange rate, so there is no amount in rupees.")
    elif row["percent"] is not None and row["fixed_amount"] is not None:
        notes.append("The row has a percent and a fixed amount. The database does not say how they go together.")
    else:
        fee = row["fixed_amount"] if row["percent"] is None else amount * row["percent"] / 100
        if row["min_amount"] is not None:
            fee = max(fee, row["min_amount"])
        if row["max_amount"] is not None:
            fee = min(fee, row["max_amount"])
    if fee is None or (row["tax_included"] is None and fee):
        on_fee = None
        if fee is not None:
            notes.append("The PDF does not say if tax is included in the fee.")
    elif row["tax_included"]:
        on_fee = Decimal(0)
        notes.append("Tax is already included in the bank fee.")
    else:
        on_fee = fee * tax_percent / 100
    return _money(fee), _money(on_fee), _money(amount * advance_percent / 100), notes


def cost_calculator(bank=None, card=None, amount_pkr=None, region=None, filer=None, day=None):
    """Cost of one purchase abroad (shop or online), in rupees.

    status  ok; ask (see "ask": what is missing or unclear, with options); no_total (a part is not known, so there is no total);
            may_not_work (a PayPak-only card: no total, paypak_fee has the row if the PDF gives one); unknown_bank;
            no_data (the Islamic fees of HBL, MCB and Allied);
            out_of_date (no fee or tax for this day)
    day     date of the purchase, today if empty. Before the first day of the bank's list, that first day is used.
    """
    if (bank or "").strip():
        code, line = find_bank(bank)
        if not code:
            return unknown_bank(bank)
        if not has_fees(code, line):
            return no_fees_of(code, line)
    else:
        code = line = None
    questions = [] if code else [{"what": "bank", "options": [b["code"] for b in ask("select code from public.bank order by code")]}]
    fits, only = [], []
    if code:
        rows = ask(f"{FEES} where v.bank = %s and v.service_name = %s and v.account_type is null order by v.fee_id", (code, PURCHASE))
        if (card or "").strip():
            fits, question, only = _find_card(rows, card, code, line)
            if only and not fits and not question:
                return {"status": "may_not_work", "total": None, "bank": code, "card": only,
                        "message": f"{PAYPAK_NOTE} So there is no total.",
                        "paypak_fee": [show(r) for r in rows if r["card_name"] in only],
                        "other_cards": sorted({r["card_name"] for r in rows if "paypak" in words(r["card_name"]) and r["card_name"] not in only})}
        else:
            question = {"what": "card", "options": [f"{r['card_type']} | {r['card_name']} | {r['product_line']}: {_say(r)}" for r in rows]}
        questions += [question] if question else []
    elif not (card or "").strip():
        questions.append({"what": "card", "options": []})
    amount, status = _amount(amount_pkr), _filer(filer)
    if amount is None:
        questions.append({"what": "amount in rupees", "options": []})
    places = run(tax.regions)
    said = " ".join((region or "").lower().split())
    place = next((p for p in places if p.lower() == REGIONS.get(said, said).lower()), None)
    if not place:
        questions.append({"what": "region", "options": places})
    if not status:
        questions.append({"what": "filer or non-filer", "options": ["filer", "non-filer"]})
    if questions:
        return {"status": "ask", "ask": questions}
    if not fits:
        return {"status": "no_total", "total": None, "message": f"{code} has no fee row for this card. This does not mean it is free.",
                "cards_with_a_fee_row": [f"{r['card_type']} | {r['card_name']} | {r['product_line']}: {_say(r)}" for r in rows]}

    asked, first = day or date.today(), min(r["effective_from"] for r in fits)
    day = max(asked, first)
    fits = [r for r in fits if r["effective_from"] <= day and (r["effective_to"] is None or day <= r["effective_to"])]
    advance_rate = run(lambda conn: tax.rate(conn, tax.ABROAD, status, day=day))
    try:
        tax_name, tax_rate = run(lambda conn: tax.bank_fee_tax(conn, place, day))
    except LookupError:
        tax_rate = None
    if not fits or advance_rate is None or tax_rate is None:
        return {"status": "out_of_date", "total": None, "message": f"No single fee or tax rate is stored for {day}."}

    row = fits[0]
    fee, on_fee, advance, notes = work_out(row, amount, tax_rate, advance_rate)
    parts = [fee, on_fee, advance]
    total = None if None in parts else sum(parts)
    conditions = {}
    for r in fits:
        if r["condition_note"] and r["status"] != "not_found":
            conditions.setdefault(r["condition_note"], []).append(r)
    for text, having in conditions.items():  # a condition of one card must not read like a condition of all
        notes.append(text if len(having) == len(fits) else f"Condition of {', '.join(sorted({r['card_name'] for r in having}))}: {text}")
    if only:
        notes.append(f"This total does not apply to a PayPak-only card ({', '.join(only)}): it may not work abroad.")
    if asked < first:
        notes.append(f"The bank's list of fees starts on {first}. The fees and taxes are those of that day.")
    if row["is_up_to"]:
        notes.append("The PDF says 'up to': the bank fee, its tax and the total are a maximum.")
    return plain({
        "status": "ok" if total is not None else "no_total",
        "bank": code, "card": sorted({f"{r['card_type']} | {r['card_name']} | {r['product_line']}" for r in fits}),
        "amount_pkr": amount, "region": place, "filer": status, "day": day,
        "parts": [
            {"part": "bank fee", "amount": fee, "rate": _say(row), "source": row["source"],
             "pdf_pages": sorted({r["pdf_page"] for r in fits if r["pdf_page"]})},
            {"part": f"{tax_name} on the bank fee", "amount": on_fee, "rate": f"{plain(tax_rate)}%",
             "source": run(lambda conn: tax.source(conn, tax_name, "any", place, day))},
            {"part": f"{tax.ABROAD} on the payment", "amount": advance, "rate": f"{plain(advance_rate)}%",
             "source": run(lambda conn: tax.source(conn, tax.ABROAD, status, None, day))},
            {"part": "exchange rate gap", "amount": None, "rate": GAP, "source": None}],
        "total": total, "total_is_maximum": row["is_up_to"], "exchange_rate_gap": GAP,
        "paypak_only_cards": only or [],  # the total is not for these cards
        "notes": notes, "fee_rows": [show(r) for r in fits]})
