"""Tests the yearly cost calculator with the real database. Read only, no LLM.

    python -m tests.test_calculator            # all
    python -m tests.test_calculator --show     # also the worked examples, line by line

The amounts are worked out by hand from the pages of the PDFs."""
import re
import sys

import calculator
import llm
from calculator import Wrong, calculate
from db import remember

failed = done = 0


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


def lines(result):
    return {x["id"]: x for x in result["lines"]}


def written(result):
    """The result as text, as in the worked examples"""
    out = [f"{result['account']['name']}. {result['label']}" + (f". {result['may_add']['text']}" if result["may_add"] else "")]
    for x in result["lines"]:
        out.append(f"  {x['name']}: {x['how']} = PKR {x['amount']:,}" + (f" to {x['most']:,}" if x["most"] is not None else "") + (f" [{x['tax']}]" if x["tax"] else "") + (f". {x['condition']}" if x["condition"] else "") + f" (PDF page {', '.join(map(str, x['pages']))})")
        out += [f"      {n}" for n in x["notes"]]
    out += [f"  NOT KNOWN, not in the total: {x['name']}. {x['why']}" + (f" (PDF page {', '.join(map(str, x['pages']))})" if x["pages"] else "") for x in result["unknown"]]
    return "\n".join([*out, *(f"  {n}" for n in result["notes"])])


# (name, inputs, {line: yearly amount, or (lowest, highest) if it is not sure}, total, unknown costs, words that the text must have, or with ! must not have)
CARD, NEW, SMS, DIGITAL, CHARGE, BOOK, ATM, SEND, RAAST = "card", "new card", "sms", "digital sms", "service charge", "cheque book", "atm", "transfers", "raast"
UBL, ABL, HBL, MEEZAN = "ubl-asaan", "abl-asaan-current", "hbl-asaan", "meezan-asaan-current"
PAYPAK = {"UBL": "UBL PayPak Debit Card", "HBL": "PayPak Chip", "ABL": "UPI PayPak Basic", "MCB": "PayPak Classic", "MEEZAN": "PayPak", "AMEEN": "UBL Ameen PayPak Debit Card"}
WOMEN, KIDS = "Visa Women First Card", "Visa Kids & Teens Card"
EXAMPLES = [
    ("UBL Asaan", dict(account=UBL, card=PAYPAK["UBL"], cheque_books=2, leaves=25, atm_uses=3, transfers=2, transfer_amount=60000, balance=20000),
     {CARD: 2000, SMS: 3000, DIGITAL: 0, CHARGE: 0, BOOK: 0, ATM: 1260, SEND: (0, 420)}, (6260, 6680), [],  # 35 x 3 x 12; 0.1% of 35,000 = 35 x 12
     ["PDF page 41", "PDF page 42", "PDF page 12", "PDF page 9", "PDF page 40", "estimate", "PDF pages 10, 38 and 40", "free from Rs. 1 to 50,000", "PKR 6,260 to 6,680 a year, before extra tax", "!contradicts", "!At least", "can be higher if the bank charges the whole transfer"]),
    ("HBL Asaan with a new card", dict(account=HBL, card=PAYPAK["HBL"], new_card=True, cheque_books=2, leaves=25, atm_uses=2, transfers=1, transfer_amount=50000, balance=20000),
     {CARD: 0, SMS: 3900, DIGITAL: 0, CHARGE: 0, BOOK: 2000, ATM: 840, SEND: 300}, 7040, [],
     ["from the second year", "PKR 2,200", "PDF page 20, 21", "PDF page 19", "PDF page 17", "PDF page 18", "PDF page 22", "PDF page 23", "!At least", "!may add up", "can be higher if the bank charges the whole transfer that crosses PKR 25,000"]),
    ("Allied Asaan", dict(account=ABL, card=PAYPAK["ABL"], cheque_books=1, leaves=25, atm_uses=2, balance=15000),
     {CARD: 2200, SMS: 3000, BOOK: 875, ATM: 840}, 6915, [DIGITAL, CHARGE, "dispatch"],
     ["At least PKR 6,915", "PDF page 9", "PDF page 16", "PDF page 14", "PDF page 12", "PDF page 15", "PKR 600 a year", "does not name this account", "Not counted costs may add up to PKR 600, plus costs without an amount in the PDF"]),
    ("Meezan Asaan Current with a new card", dict(account=MEEZAN, card=PAYPAK["MEEZAN"], new_card=True, cheque_books=1, leaves=25, atm_uses=1, transfers=1, transfer_amount=30000, balance=10000),
     {NEW: 0, CARD: (0, 2500), DIGITAL: 0, BOOK: 0, ATM: 420, SEND: 60}, (480, 2980), [SMS, CHARGE],
     ["PKR 480 to 2,980 a year", "!At least", "Not counted costs may add up to PKR 3,000, plus", "PKR 3,000 a year", "first subscription", "PDF page 14", "PDF page 16", "PDF page 12", "PDF page 15", "does not say if the annual fee is already taken in the first year"]),
    ("HBL Current: an average balance of 60,000 removes two fees", dict(account="hbl-current", card=PAYPAK["HBL"], cheque_books=2, leaves=25, atm_uses=2, transfers=1, transfer_amount=50000, balance=60000),
     {CARD: 2200, SMS: 0, DIGITAL: 0, CHARGE: 0, BOOK: 0, ATM: 840, SEND: 300}, 3340, [], ["PDF page 19", "PDF page 18", "average balance of PKR 50,000", "!At least"]),
    ("Meezan Rupee Current with a new Women First card", dict(account="meezan-current", card=WOMEN, new_card=True, balance=10000),
     {NEW: 500, CARD: (0, 3500), DIGITAL: 0}, (500, 4000), [SMS, CHARGE], ["PKR 500 to 4,000 a year", "PDF page 14", "does not say which account this card needs", "may add up to PKR 3,000"]),
]
MORE = [
    ("    the same with 40,000", {**EXAMPLES[4][1], "balance": 40000}, {CARD: 2200, SMS: 3900, BOOK: 2000}, 9240, [], []),
    ("    and with exactly 50,000", {**EXAMPLES[4][1], "balance": 50000}, {SMS: 0, BOOK: 0}, 3340, [], []),
    ("the example of the plan", dict(account=UBL, card=PAYPAK["UBL"], atm_uses=3), {CARD: 2000, SMS: 3000, ATM: 1260}, 6260, [], ["before extra tax"]),
    ("no card", dict(account=UBL), {SMS: 3000, CHARGE: 0, DIGITAL: 0}, 3000, [], ["!Debit card"]),
    ("UBL without SMS: the fee stays, and we say why", dict(account=UBL, sms=False), {SMS: 3000, CHARGE: 0}, 3000, [], ["mandatory monthly deduction", "PDF page 42"]),
    ("UBL Ameen without SMS: the same", dict(account="ameen-asaan", sms=False), {SMS: 3000}, 3000, [CHARGE], ["mandatory monthly deduction", "PDF page 82"]),
    ("another bank without SMS: no fee", dict(account=HBL, sms=False), {CHARGE: 0}, 0, [], ["!mandatory", "!At least"]),
    ("UBL, new card: one fee or two, so a range", dict(account=UBL, card=PAYPAK["UBL"], new_card=True), {NEW: 2000, CARD: (0, 2000), SMS: 3000}, (5000, 7000), [], ["PKR 5,000 to 7,000 a year", "!At least", "does not say if the annual fee is already taken in the first year"]),
    ("MCB, new card: the same", dict(account="mcb-current", card=PAYPAK["MCB"], new_card=True, sms=False), {NEW: 2500, CARD: (0, 2500), CHARGE: 12}, (2512, 5012), [], []),
    ("Meezan Women First card from last year", dict(account="meezan-current", card=WOMEN), {CARD: 3500}, 3500, [SMS, CHARGE], ["At least PKR 3,500"]),
    ("Meezan Women First, Asaan account: the free issuance is not for this card", dict(account=MEEZAN, card=WOMEN, new_card=True), {NEW: 500, CARD: (0, 3500)}, (500, 4000), [SMS, CHARGE], []),
    ("Meezan Kids and Teens card: free, then 1,250", dict(account="meezan-saving", card=KIDS, new_card=True, sms=False), {NEW: 0, CARD: (0, 1250)}, (0, 1250), [CHARGE], []),
    ("Meezan Platinum, new: its own two columns", dict(account="meezan-saving", card="Visa Platinum Card", new_card=True, sms=False), {NEW: 12000, CARD: (0, 12000)}, (12000, 24000), [CHARGE], []),
    ("Allied, new card: the PDF says that it is one fee", dict(account="abl-current", card="Visa Classic", new_card=True), {CARD: 3400, SMS: 3000, CHARGE: 0}, 6400, [DIGITAL], ["One fee for issuance", "At least", "!already taken in the first year"]),
    ("HBL Current, new card: the issuance fee is not in the PDF", dict(account="hbl-current", card="Visa Chip", new_card=True), {CARD: 3250, SMS: 3900}, 7150, [NEW], ["At least"]),
    ("HBL Asaan, new card of another kind", dict(account=HBL, card="Visa Chip", new_card=True), {CARD: 3250}, 7150, [NEW], []),
    ("HBL Asaan, card from last year", dict(account=HBL, card=PAYPAK["HBL"]), {CARD: 2200, SMS: 3900}, 6100, [], ["!from the second year"]),
    ("Allied Express, new card: free for the first year", dict(account="abl-express-current", card="Visa Classic", new_card=True), {CARD: 0, SMS: 3000}, 3000, [DIGITAL], ["PDF page 22", "PKR 3,400"]),
    ("Allied Freelancer, card from last year", dict(account="abl-freelancer-saving", card="UPI & PayPak Classic"), {CARD: 2900, SMS: 5100}, 8000, [DIGITAL], []),
    ("UBL Mukammal with 50,000", dict(account="ubl-mukammal", card=PAYPAK["UBL"], balance=50000), {CARD: 0, SMS: 0, CHARGE: 0}, 0, [], ["PDF page 12"]),
    ("UBL Mukammal with 49,999, new card", dict(account="ubl-mukammal", card=PAYPAK["UBL"], balance=49999, new_card=True), {NEW: 0, CARD: (0, 2000), SMS: 3000}, (3000, 5000), [], ["PDF page 12, 41"]),
    ("UBL Mukammal: the Premium Plus card is not in the waiver", dict(account="ubl-mukammal", card="UBL VISA Premium Plus Debit Card", balance=90000), {CARD: 4000, SMS: 0}, 4000, [], []),
    ("UBL Pensioner", dict(account="ubl-pensioner", card=PAYPAK["UBL"], cheque_books=1, leaves=50), {CARD: 0, SMS: 0, BOOK: 0, CHARGE: 0}, 0, [], ["PDF page 15"]),
    ("Allied Asaan with 25,000: the unclear rule takes nothing", dict(account=ABL, balance=25000), {CHARGE: 0, SMS: 3000}, 3000, [DIGITAL], ["PDF page 15"]),
    ("Allied Youth, 18 to 25, small balance: the fee for the benefits", dict(account="abl-youth-18-current", balance=5000), {"benefits": 600, SMS: 3000}, 3600, [DIGITAL], ["PDF page 23"]),
    ("    26 to 35", dict(account="abl-youth-26-current", balance=20000), {"benefits": 600}, 3600, [DIGITAL], []),
    ("    18 to 25 with 20,000", dict(account="abl-youth-18-current", balance=20000), {"benefits": 0}, 3000, [DIGITAL], []),
    ("Allied Senior Citizen Saving", dict(account="abl-senior-saving", balance=60000), {"benefits": 1680, SMS: 5100}, 6780, [DIGITAL], ["PDF page 24"]),
    ("Allied Visa Premium: the monthly fee without the balance", dict(account="abl-saving", card="Visa Premium", balance=1000000), {CARD: 21000, "card balance": 36000, SMS: 5100}, 62100, [DIGITAL], []),
    ("    with it", dict(account="abl-saving", card="Visa Premium", balance=3000000), {CARD: 21000, "card balance": 0}, 26100, [DIGITAL], []),
    ("    on a current account the PDF gives no rule", dict(account="abl-current", card="Visa Premium", balance=5000000), {CARD: 21000}, 24000, [DIGITAL, "card balance"], []),
    ("Allied Visa Infinite, current account", dict(account="abl-current", card="Visa Infinite", balance=4000000), {CARD: 0, "card balance": 96000}, 99000, [DIGITAL], []),
    ("MCB: free is Rs. 1 plus tax", dict(account="mcb-current", card=PAYPAK["MCB"], cheque_books=1, leaves=25), {CARD: 2500, SMS: 3000, DIGITAL: 12, CHARGE: 12, BOOK: 600}, 6124, [], ["PDF page 5"]),
    ("MCB Visa Signature: four times a year", dict(account="mcb-saving", card="Visa Signature", sms=False), {CARD: 48000, CHARGE: 12}, 48012, [], []),
    ("    waived with the balance", dict(account="mcb-saving", card="Visa Signature", sms=False, balance=5000000), {CARD: 0}, 12, [], []),
    ("    but not with 2 million in a saving account", dict(account="mcb-saving", card="Visa Signature", sms=False, balance=2000000), {CARD: 48000}, 48012, [], []),
    ("MCB Asaan: its own SMS fee", dict(account="mcb-asaan-saving", cheque_books=1, leaves=10), {SMS: 1620, BOOK: 380}, 2012, [CHARGE], []),
    ("transfers up to 25,000 a month", dict(account=UBL, transfers=3, transfer_amount=25000), {SEND: 0}, 3000, [], ["!can be higher"]),
    ("one large transfer: at most Rs. 200", dict(account=UBL, transfers=1, transfer_amount=1000000), {SEND: 2400}, 5400, [], ["estimate"]),
    ("ten of them", dict(account=UBL, transfers=10, transfer_amount=1000000), {SEND: (0, 11700)}, (3000, 14700), [], []),  # 0.1% of 975,000
    ("    at HBL: all in one large transfer costs Rs. 200", dict(account=HBL, sms=False, transfers=10, transfer_amount=1000000), {SEND: (2400, 11700)}, (2400, 11700), [], ["how the amount is split"]),
    ("    just at the line: 0.1% of the part above is Rs. 200", dict(account=HBL, sms=False, transfers=3, transfer_amount=225000), {SEND: 2400}, 2400, [], ["!how the amount is split"]),
    ("UBL, more than Rs. 50,000 in one transfer: only one rule", dict(account=UBL, sms=False, transfers=1, transfer_amount=60000), {SEND: 420}, 3420, [], ["!also says free"]),
    ("part of a rupee", dict(account=UBL, transfers=1, transfer_amount=25990), {SEND: (0, 11.88)}, (3000, 3011.88), [], []),
    ("Raast is free where the PDF says it", dict(account=UBL, raast_transfers=5), {RAAST: 0}, 3000, [], ["PDF page 10"]),
    ("    at MCB too: SBP has ordered it, so it is not Rs. 1", dict(account="mcb-current", sms=False, raast_transfers=5), {RAAST: 0, CHARGE: 12}, 12, [],
     ["Raast transfers: free = PKR 0 (PDF page 5, 25)", "Person-to-person Raast transfers are free: SBP DI&SD Circular No. 1 of 2022 says that banks must not charge for them. This is the exception on PDF page 5."]),
    ("        in Roman Urdu", dict(account="mcb-saving", sms=False, raast_transfers=5, language="ur"), {RAAST: 0, CHARGE: 12}, 12, [], ["SBP DI&SD Circular No. 1 of 2022", "PDF page 5"]),
    ("    and not known where it does not", dict(account=HBL, raast_transfers=5), {}, 3900, [RAAST], ["At least"]),
    ("Meezan: also", dict(account=MEEZAN, raast_transfers=1, sms=False), {}, 0, [RAAST, CHARGE], []),
    ("UBL regular account: no service charge in the PDF", dict(account="ubl-current"), {SMS: 3000}, 3000, [CHARGE], ["At least"]),
    ("HBL Rutba: the first cheque book", dict(account="hbl-rutba", sms=False, balance=60000, cheque_books=1, leaves=25), {BOOK: 1000, CHARGE: 0}, 1000, [], ["first cheque book of 10 leaves"]),
    ("HBL Money Club: its own card", dict(account="hbl-money-club", sms=False, balance=60000, card="HBL Money Club Debit Card", new_card=True), {CARD: 0, NEW: 0}, 0, [], ["PDF page 21"]),
    ("HBL Nisa: the PDF gives no yearly fee for the card of this name", dict(account="hbl-nisa-current", sms=False, balance=60000, card="HBL Classic (Master) Debit Card"), {}, 0, [CARD], ["At least"]),
    ("    free in the first year", dict(account="hbl-nisa-current", sms=False, balance=60000, card="HBL Classic (Master) Debit Card", new_card=True), {CARD: 0}, 0, [], []),
]
WRONG = [("an account that we do not have", dict(account="hbl-islamic"), "account"), ("a card of another bank", dict(account=UBL, card="Visa Classic"), "card"),
         ("a new card without a card", dict(account=UBL, new_card=True), "new card"), ("an ATM of another bank without a card", dict(account=UBL, atm_uses=1), "atm"),
         ("cheque books without leaves", dict(account=UBL, cheque_books=1), "leaves"), ("transfers without an amount", dict(account=UBL, transfers=1), "transfers"),
         ("an amount without transfers", dict(account=UBL, transfer_amount=1), "transfers"), ("a number below zero", dict(account=UBL, balance=-1), "number"),
         ("a number that is far too large", dict(account=UBL, card=PAYPAK["UBL"], atm_uses=10**9), "number"), ("half a transfer", dict(account=UBL, transfers=1.5, transfer_amount=5), "number"),
         ("not a number", dict(account=UBL, balance=float("nan")), "number")]


def _both(low, high):
    return low if high is None else (low, high)


def test_examples():
    for name, inputs, amounts, total, unknown, texts in [*EXAMPLES, *MORE]:
        r = calculate(**inputs)
        got, text = lines(r), written(r)
        bad = [f"{k}: {_both(got[k]['amount'], got[k]['most']) if k in got else 'no line'}, not {v}" for k, v in amounts.items() if k not in got or _both(got[k]["amount"], got[k]["most"]) != v]
        bad += [f"total {_both(r['total'], r['total_most'])}, not {total}"] if _both(r["total"], r["total_most"]) != total else []
        bad += [f"unknown {[u['id'] for u in r['unknown']]}"] if sorted(u["id"] for u in r["unknown"]) != sorted(unknown) else []
        bad += [t for t in texts if (t[1:].lower() in text.lower() if t[0] == "!" else t.lower() not in text.lower())]
        if (name, inputs) in [(e[0], e[1]) for e in EXAMPLES] and set(got) != set(amounts):
            bad.append(f"lines {list(got)}")
        show(not bad, name, f"{bad}\n{text}")


def test_wrong():
    for name, inputs, why in WRONG:
        try:
            calculate(**inputs)
            got = "a result"
        except Wrong as e:
            got = e.args[0]
        show(got == why, name, f"{got}")


def test_every_account():
    """Every account with every card, new or not, with and without a balance"""
    strange, bad, n = {}, [], 0
    for bank in calculator.options()["banks"]:
        for a in bank["accounts"]:
            for card in [None, *a["cards"]]:
                for balance in (0, 60000, 20000000):
                    for new in ((False, True) if card else (False,)):
                        for language in ("en", "ur"):
                            r = calculate(a["id"], card, True, 1, 25, 1 if card else 0, 2, 90000, 1, balance, new, language)
                            n += 1
                            text = written(r)
                            for s in r["not_understood"]:
                                strange[s] = a["id"]
                            wrong = [] if round(sum(x["amount"] for x in r["lines"]), 2) == round(r["total"], 2) else ["the sum"]
                            wrong += [x["id"] for x in r["lines"] if not x["pages"] or x["amount"] < 0 or x["amount"] == 0 and not x["condition"] and not x["how"]]
                            high = round(sum(x["amount"] if x["most"] is None else x["most"] for x in r["lines"]), 2)
                            wrong += ["the highest sum"] if high != (r["total"] if r["total_most"] is None else r["total_most"]) or any(x["most"] is not None and x["most"] <= x["amount"] for x in r["lines"]) else []
                            wrong += ["at least"] if r["at_least"] != (bool(r["unknown"]) and r["total_most"] is None) or (r["label"].startswith(("At least", "Kam se kam")) != r["at_least"]) else []
                            wrong += ["may add"] if bool(r["may_add"]) != bool(r["unknown"]) or r["unknown"] and r["may_add"]["amount"] != sum(x["most"] or 0 for x in r["unknown"]) else []
                            wrong += ["an id twice"] if len({x["id"] for x in r["lines"] + r["unknown"]}) != len(r["lines"] + r["unknown"]) else []
                            wrong += ["SMS or service charge is lost"] if not {SMS, CHARGE} <= {x["id"] for x in r["lines"] + r["unknown"]} else []
                            wrong += ["the card is lost"] if card and "card" not in {x["id"] for x in r["lines"] + r["unknown"]} else []
                            wrong += ["None"] if re.search(r"\bNone\b|\{", text) else []
                            wrong += ["English"] if language == "ur" and re.search(r"before extra tax|months\b|At least|The PDF|average balance of", " ".join([r["label"], *(y for x in r["lines"] for y in [x["how"], *x["notes"]]), *(x["why"] for x in r["unknown"])])) else []
                            if wrong:
                                bad.append(f"{a['id']} {card} {balance} {new} {language}: {wrong}\n{text}")
    show(not strange, f"every condition of the offered accounts is understood ({n} results)", str(strange))
    show(not bad, "every result: the lines make the total, each with a page, and nothing is lost", "\n".join(bad[:3]) + f"\n{len(bad)}")
    show(not calculator.left_out(), "no regular fee of an offered account is left out", str(calculator.left_out()))


def test_unknown_condition():
    """A new condition in the data must not be counted as if it were understood"""
    old = calculator.KNOWN
    calculator.KNOWN = [k for k in old if "no matter how many SMS" not in k[0]]
    try:
        r = calculate(UBL)
        show(SMS not in lines(r) and SMS in {u["id"] for u in r["unknown"]} and r["at_least"], "a condition that the program does not know makes the cost unknown", written(r))
    finally:
        calculator.KNOWN = old


def test_options():
    o = calculator.options()
    accounts = {a["id"]: a for b in o["banks"] for a in b["accounts"]}
    show(PAYPAK["UBL"] in accounts[UBL]["cards"] and WOMEN in accounts[MEEZAN]["cards"] and not accounts[UBL]["partly"] and accounts["ubl-current"]["partly"] and accounts[ABL]["partly"], "the choices, and which accounts are only partly known", str(accounts[UBL]))
    show(not any("islamic" in i for i in accounts) and "hbl-current" in accounts and len(accounts) == len(set(accounts)), "no Islamic account of HBL, MCB or Allied", str(list(accounts)))
    show(all("USD" not in c and "group" not in c for a in accounts.values() for c in a["cards"]), "only rupee cards")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    calls, old = [], llm.complete
    llm.complete = lambda *a, **k: calls.append(a)
    try:
        with remember():
            for test in (test_examples, test_wrong, test_every_account, test_unknown_condition, test_options):
                test()
            if "--show" in sys.argv:
                print("\n" + "\n\n".join(written(calculate(**e[1])) for e in EXAMPLES))
    finally:
        llm.complete = old
    show(not calls, "no model is asked")
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
