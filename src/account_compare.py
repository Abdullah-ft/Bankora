"""What the calculator page needs around calculator.py: the choices, the question about the balance, and two or three accounts next to each other.

Every amount comes from calculator.calculate. This program only chooses what to ask it, and works out nothing about fees itself. No LLM."""
from calculator import BY_ID, KIDS, Wrong, _cards, _collect, _effects, _number, calculate, options as _options
from db import once

TYPES = ("current", "saving", "asaan")
# The rows of a comparison, and the costs of the calculator that stand in each
ROWS = [("card", ("new card", "card", "card balance")), ("sms", ("sms", "digital sms")), ("service charge", ("service charge", "benefits")),
        ("cheque books", ("cheque book", "dispatch")), ("atm", ("atm",)), ("transfers", ("transfers", "raast"))]
MAIN = ("card", "sms", "cheque book", "atm", "transfers")  # without these an account can not be compared
USUAL = {"cheque_books": 1, "leaves": 25, "atm_uses": 1, "transfers": 1, "transfer_amount": 60_000}
BALANCES = {"free from": 1, "regular current free from": 1, "only below": 2}  # where the limit stands in the condition


def _type(account):
    """current, saving or asaan. None if the fee list does not say it. The Youth account is not an Asaan account only."""
    return "asaan" if "-asaan" in account["id"] else account["kind"]


def _default_card(id):
    """The lowest-priced plastic card with a known yearly fee. Not the card for children: Meezan's list does not say which account it needs."""
    prices = {}
    for card in _cards(BY_ID[id]):
        fees = {x["id"]: x["amount"] for x in calculate(id, card=card)["lines"]}
        if "card" in fees and "Virtual" not in card and card != KIDS:
            prices[card] = fees["card"] + fees.get("card balance", 0)
    return min(prices, key=prices.get, default=None)


def _enough(id, card):
    """True if the PDF gives each main cost, or how high it can be. The service charge may be missing: the page lists it as not counted."""
    if not _type(BY_ID[id]) or not card:
        return False
    result = calculate(id, card=card, **USUAL)
    known = {x["id"] for x in result["lines"]} | {x["id"] for x in result["unknown"] if x["most"] is not None}
    return known.issuperset(MAIN)


def _more(id):
    """What options() adds to an account: its type, the card to begin with, and if it can be compared"""
    def work():
        card = _default_card(id)
        return {"type": _type(BY_ID[id]), "card": card, "compare": _enough(id, card)}
    return once(("account_compare", id), work)


def options():
    """calculator.options(), and for each account "type", "card" (the default) and "compare" """
    found = _options()
    return {**found, "banks": [{**bank, "accounts": [{**a, **_more(a["id"])} for a in bank["accounts"]]} for bank in found["banks"]]}


def _costs(result):
    return [(x["id"], x["amount"], x["most"]) for x in result["lines"]], [(x["id"], x["most"]) for x in result["unknown"]]


def _written_limits(account):
    """Every balance that stands in a condition of the rows of this account"""
    limits = set()
    for row in (r for rows in _collect(account).values() if isinstance(rows, list) for r in rows if isinstance(r, dict) and "condition_note" in r):
        for what, m in _effects(row)[0]:
            if what in BALANCES:
                limits.add(int(_number(m[BALANCES[what]])))
            elif what in ("waived from", "needs"):
                limits |= {int(x) * 1_000_000 for x in m.groups() if x}
    return limits


def balance_limits(choices, **use):
    """The balances from which a cost of one of these accounts changes, for this use. Empty: the balance changes nothing, so the page does not ask for it.
    choices: [{"account": ..., "card": ...}]"""
    use = {k: v for k, v in use.items() if k != "balance"}
    limits = set()
    for choice in choices:
        if choice["account"] not in BY_ID:
            raise Wrong("account")
        at = lambda balance: _costs(calculate(choice["account"], card=choice["card"], balance=balance, **use))
        limits |= {x for x in _written_limits(BY_ID[choice["account"]]) if x not in limits and at(x - 1) != at(x)}
    return sorted(limits)


def _lowest(results):
    """(the account with the lowest total, None), or (None, why none is marked): a cost is unknown, or the totals are the same or overlap"""
    if any(r["unknown"] for r in results):
        return None, "unknown"
    first, *others = sorted(results, key=lambda r: r["total"])
    highest = first["total"] if first["total_most"] is None else first["total_most"]
    return (first["account"]["id"], None) if all(highest < r["total"] for r in others) else (None, "overlap")


def compare(choices, **use):
    """Two or three accounts of one type with the same use. choices: [{"account": ..., "card": ...}], use: the other inputs of calculate().
    {"type", "columns": [{"card", "result": what calculate() gives}], "rows": [{"id", "costs": ids of lines and unknown costs}], "lowest": id or None, "why"}"""
    if len(choices) not in (2, 3):
        raise Wrong("how many")
    ids = [c["account"] for c in choices]
    if any(id not in BY_ID or not _more(id)["compare"] for id in ids):
        raise Wrong("account")
    if len(set(ids)) < len(ids):
        raise Wrong("same account")
    if len({_type(BY_ID[id]) for id in ids}) > 1:
        raise Wrong("type")
    columns = [{"card": c["card"], "result": calculate(c["account"], card=c["card"], **use)} for c in choices]
    lowest, why = _lowest([c["result"] for c in columns])
    return {"type": _type(BY_ID[ids[0]]), "columns": columns, "rows": [{"id": id, "costs": list(costs)} for id, costs in ROWS], "lowest": lowest, "why": why}
