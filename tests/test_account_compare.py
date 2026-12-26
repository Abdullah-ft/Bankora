"""Tests what the calculator page needs around calculator.py: the choices, the balance question and the comparison of accounts. Real database, read only, no LLM.

    python -m tests.test_account_compare"""
import itertools
import json
import re
import sys

import account_compare as ac
import llm
from calculator import ACCOUNTS, BY_ID, KIDS, Wrong, calculate
from db import remember

failed = done = 0
USES = [dict(), dict(atm_uses=2), dict(atm_uses=5, transfers=3, transfer_amount=90000, cheque_books=2, leaves=25, raast_transfers=4), dict(sms=False, new_card=True, balance=50000), dict(balance=10**7, cheque_books=1, leaves=10)]


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


def costs(result):
    return [(x["id"], x["amount"], x["most"]) for x in result["lines"]], [(x["id"], x["most"]) for x in result["unknown"]]


def test_choices():
    accounts = {a["id"]: a for b in ac.options()["banks"] for a in b["accounts"]}
    types = {i: a["type"] for i, a in accounts.items()}
    show(types["ubl-mukammal"] == "current" and types["hbl-saving"] == "saving" and {types[i] for i in ("ubl-asaan", "abl-asaan-current", "abl-asaan-saving", "meezan-asaan-current", "ameen-asaan")} == {"asaan"}, "the type of each account", str(types))
    show(all(accounts[i]["type"] is None and not accounts[i]["compare"] for i in ("hbl-rutba", "hbl-money-club", "ameen-urooj")), "an account whose type the PDF does not say is not offered for comparing")
    offered = [a for a in accounts.values() if a["compare"]]
    show({t: len([a for a in offered if a["type"] == t]) >= 2 for t in ac.TYPES} == dict.fromkeys(ac.TYPES, True) and {a["islamic"] for a in offered} == {True, False}, "each type has accounts to compare, conventional and Islamic")
    poor = []
    for a in offered:  # each main cost has an amount, or a highest amount. Only the service charge may be missing: it is then listed as not counted
        r = calculate(a["id"], card=a["card"], cheque_books=1, leaves=25, atm_uses=1, transfers=1, transfer_amount=60000)
        known = {x["id"] for x in r["lines"]} | {x["id"] for x in r["unknown"] if x["most"] is not None}
        poor += [(a["id"], x) for x in ("card", "sms", "cheque book", "atm", "transfers") if x not in known]
    show(not poor, "an offered account has all main costs", str(poor))
    cards = {i: a["card"] for i, a in accounts.items()}
    show(cards["ubl-asaan"] == "UBL PayPak Debit Card" and cards["hbl-current"] == "PayPak Chip" and cards["abl-current"] == "UPI PayPak Basic" and cards["meezan-current"] == "PayPak" and cards["mcb-saving"] == "PayPak Classic", "the default card", str(cards))
    dear = []
    for a in accounts.values():
        price = lambda card: sum(x["amount"] for x in calculate(a["id"], card=card)["lines"] if x["id"] in ("card", "card balance"))
        known = [c for c in a["cards"] if "Virtual" not in c and c != KIDS and any(x["id"] == "card" for x in calculate(a["id"], card=c)["lines"])]
        if price(a["card"]) != min(map(price, known)) or a["card"] not in known:
            dear.append(a["id"])
    show(not dear, "it is the lowest-priced plastic card of the account, not a virtual card and not the card for children", str(dear))


def test_balance():
    find = lambda account, card=None, **use: ac.balance_limits([{"account": account, "card": card}], **use)
    for text, got, wanted in (
            ("UBL Mukammal", find("ubl-mukammal"), [50000]), ("UBL Asaan: no question", find("ubl-asaan", "UBL PayPak Debit Card"), []),
            ("HBL Current", find("hbl-current"), [50000]), ("    without SMS and cheque books nothing depends on it", find("hbl-current", sms=False), []), ("    with cheque books it does", find("hbl-current", sms=False, cheque_books=1, leaves=10), [50000]),
            ("Allied Asaan, current", find("abl-asaan-current"), [25000]), ("    saving", find("abl-asaan-saving"), [10000]), ("    two limits with Visa Infinite", find("abl-asaan-current", "Visa Infinite"), [25000, 5000000]),
            ("MCB Visa Signature, saving", find("mcb-saving", "Visa Signature"), [5000000]), ("Allied Youth, 18 to 25", find("abl-youth-18-current"), [10000]),
            ("the limits of all accounts together", ac.balance_limits([{"account": "abl-asaan-current", "card": None}, {"account": "abl-asaan-saving", "card": None}]), [10000, 25000])):
        show(got == wanted, f"balance question, {text}", str(got))
    # Between two limits nothing may change, for every account and card
    wrong, points = [], (0, 5000, 9999, 10000, 20000, 25000, 49999, 50000, 99999, 100000, 500000, 10**6, 2 * 10**6, 3 * 10**6, 5 * 10**6 - 1, 5 * 10**6, 10**7, 10**8)
    accounts = {a["id"]: a for b in ac.options()["banks"] for a in b["accounts"]}
    for a in accounts.values():
        for card in (None, *a["cards"]):
            use = dict(card=card, new_card=bool(card), cheque_books=1, leaves=25)
            limits = ac.balance_limits([{"account": a["id"], "card": card}], new_card=bool(card), cheque_books=1, leaves=25)
            for balance in points:
                if costs(calculate(a["id"], **use, balance=balance)) != costs(calculate(a["id"], **use, balance=max([x for x in limits if x <= balance], default=0))):
                    wrong.append((a["id"], card, balance))
    show(not wrong, "every account and card: the answers to the question cover every balance", str(wrong[:5]))


def test_compare():
    accounts = [a for b in ac.options()["banks"] for a in b["accounts"] if a["compare"]]
    different, lost, marked, n = [], [], [], 0
    for kind in ac.TYPES:
        group = [a for a in accounts if a["type"] == kind]
        for pair in itertools.combinations(group, 2):
            for use in USES:
                n += 1
                got = ac.compare([{"account": a["id"], "card": a["card"]} for a in pair], **use)
                for a, column in zip(pair, got["columns"], strict=True):
                    if column["result"] != calculate(a["id"], card=a["card"], **use) or column["card"] != a["card"]:
                        different.append((a["id"], use))
                    shown = [i for row in got["rows"] for i in row["costs"]]
                    if any(shown.count(x["id"]) != 1 for x in column["result"]["lines"] + column["result"]["unknown"]):
                        lost.append((a["id"], use))
                r = [c["result"] for c in got["columns"]]
                ends = [(x["total"], x["total"] if x["total_most"] is None else x["total_most"]) for x in r]
                clear = [x["account"]["id"] for x, mine, other in zip(r, ends, ends[::-1]) if mine[1] < other[0]]
                if got["lowest"] != (clear[0] if clear and not any(x["unknown"] for x in r) else None) or (got["lowest"] is None) != (got["why"] is not None):
                    marked.append((pair[0]["id"], pair[1]["id"], got["lowest"]))
    show(not different, f"each column is the result of the calculator for the same inputs ({n} comparisons)", str(different[:3]))
    show(not lost, "each cost stands in one row of the comparison", str(lost[:3]))
    show(not marked, "a lowest total is marked only if it is sure", str(marked[:3]))
    two = lambda *ids, **use: ac.compare([{"account": i, "card": next(a["card"] for a in accounts if a["id"] == i)} for i in ids], **use)
    show(two("ubl-asaan", "hbl-asaan")["lowest"] == "ubl-asaan", "UBL and HBL Asaan: all costs are known, 5,000 and 6,100", str([c["result"]["label"] for c in two("ubl-asaan", "hbl-asaan")["columns"]]))
    got = two("ubl-asaan", "abl-asaan-current")
    show(got["lowest"] is None and got["why"] == "unknown", "Allied Asaan has unknown costs: no mark")
    got = two("ubl-mukammal", "ubl-digital-mukammal")
    show(got["lowest"] is None and got["why"] == "overlap", "the same total: no mark")
    got = two("ubl-asaan", "hbl-asaan", new_card=True)
    show((got["lowest"] is None) == (got["why"] == "overlap"), "ranges", str(got["why"]))
    got = two("ubl-asaan", "hbl-asaan", "meezan-asaan-current", language="ur")
    show(len(got["columns"]) == 3 and "saalana" in got["columns"][0]["result"]["label"] and got["type"] == "asaan" and [c["result"]["account"]["islamic"] for c in got["columns"]] == [False, False, True], "three accounts, in Roman Urdu")
    show(not re.search(r"\b(best|winner|behtar\w*)\b", json.dumps(got) + open(ac.__file__, encoding="utf-8").read(), re.I), "nothing is called the best")


def test_wrong():
    a, b = {"account": "ubl-asaan", "card": "UBL PayPak Debit Card"}, {"account": "hbl-asaan", "card": "PayPak Chip"}
    for text, choices, why, use in (("one account", [a], "how many", {}), ("none", [], "how many", {}), ("four", [a, b, {**a, "account": "ameen-asaan"}, {**a, "account": "mcb-asaan-current"}], "how many", {}), ("the same account two times", [a, a], "same account", {}),
                                    ("two types", [a, {"account": "hbl-current", "card": "PayPak Chip"}], "type", {}), ("an account that is not offered", [a, {"account": "hbl-rutba", "card": "PayPak Chip"}], "account", {}), ("an unknown account", [a, {"account": "x", "card": None}], "account", {}),
                                    ("a card of another bank", [a, {**b, "card": "UBL PayPak Debit Card"}], "card", {}), ("a number below zero", [a, b], "number", {"atm_uses": -1})):
        try:
            ac.compare(choices, **use)
            show(False, text, "no error")
        except Wrong as e:
            show(e.args[0] == why, f"wrong input: {text}", str(e.args))
    try:
        ac.balance_limits([{"account": "x", "card": None}])
        show(False, "balance question for an unknown account", "no error")
    except Wrong as e:
        show(e.args[0] == "account", "balance question for an unknown account")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    calls, old = [], llm.complete
    llm.complete = lambda *a, **k: calls.append(a)
    try:
        with remember():
            for test in (test_choices, test_balance, test_compare, test_wrong):
                test()
    finally:
        llm.complete = old
    show(not calls, "no model is asked")
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
