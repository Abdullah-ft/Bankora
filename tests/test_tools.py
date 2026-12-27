"""Phase 2 step 4: tests the three tools with the real database. Read only, no LLM.

    python -m tests.test_tools             # all
    python -m tests.test_tools fees        # one part: fees, cost or regs
"""
import json
import sys
from datetime import date
from decimal import Decimal as D

from db import ask, remember
from tools.common import MCB_FREE
from tools.cost_calculator import GAP, cost_calculator, work_out
from tools.fee_lookup import fee_lookup

BANKS = ["HBL", "UBL", "MCB", "ABL", "MEEZAN"]
AMOUNTS = ("percent", "fixed_amount", "min_amount", "max_amount")
failed = done = 0


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""))


def asks(answer):
    return {q["what"] for q in answer.get("ask", [])}


def fees():
    seen, wrong = set(), []
    for bank in BANKS:
        for group in ("pay_abroad", "remittance", "card", "upkeep", "transfer_atm", "penalty"):
            answer = fee_lookup(bank, group)
            json.dumps(answer)
            wrong += [r["fee_id"] for r in answer["rows"] if r["account_type"]] + [r["fee_id"] for r in answer["other_rows"] if not r["account_type"]]
            for r in answer["rows"] + answer["other_rows"]:
                seen.add(r["fee_id"])
                empty = all(r[f] is None for f in AMOUNTS)
                if (r["status"] == "not_found") != ("does not mean it is free" in r["meaning"]) or (r["status"] != "charged" and not empty) \
                        or (MCB_FREE in r["notes"]) != (r["bank"] == "MCB" and r["status"] == "free") or (r["status"] != "not_found" and not r["pdf_page"]):
                    wrong.append(r["fee_id"])
    total = ask("select count(*) as n from public.v_fee")[0]["n"]
    show(not wrong, "All groups of all banks: special accounts apart, not_found is never free, MCB free has the Rs. 1 note, page is there", str(wrong[:10]))
    show(len(seen) == total, f"All groups together give all {total} rows of v_fee", str(len(seen)))

    a = fee_lookup("MCB", "cheque book")
    show([(r["fixed_amount"], r["condition_note"]) for r in a["rows"]] == [(24, "Current account."), (38, "Saving account.")] and a["need_to_ask"]
         and "current or saving account" in asks(a), "MCB cheque book: current 24 and saving 38 both come back, ask which", str(a["rows"]))
    a = fee_lookup("MCB", "cheque book", "savings account")
    show([r["fixed_amount"] for r in a["rows"]] == [38] and "current or saving account" not in asks(a), "MCB cheque book, savings account: 38")
    a = fee_lookup("Allied Bank", "locker annual fee")
    show(len(a["rows"]) > 4 and {"current or saving account", "which case"} <= asks(a), "Allied locker: all sizes come back, ask", str(asks(a)))
    a = fee_lookup("MCB", "card annual fee", "Visa Silver")
    show([r["fixed_amount"] for r in a["rows"]] == [3500] and all(r["account_type"] for r in a["other_rows"]) and "account" in asks(a),
         "MCB Visa Silver annual fee: 3,500; the free card of salary accounts is not a main row")
    a = fee_lookup("MCB", "annual fee", "Teenager Visa Silver")
    show([(r["fixed_amount"], r["pdf_page"]) for r in a["rows"]] == [(1750, 22)], "MCB Teenager Visa Silver annual fee: 1,750, page 22")
    a = fee_lookup("Meezan", "foreign purchase", "credit card")
    show([(r["status"], r["percent"]) for r in a["rows"]] == [("not_found", None)], "Meezan credit card purchase abroad: not found, not free")
    a = fee_lookup("UBL", "foreign purchase", "UBL VISA FCY Business Debit Card")
    show([(r["status"], r["pdf_page"]) for r in a["rows"]] == [("free", 41)], "UBL FCY Business card: its own free row, not 'All cards'")
    a = fee_lookup("UBL Ameen", "foreign purchase", "Mastercard Premium debit card")
    show([(r["percent"], r["pdf_page"]) for r in a["rows"]] == [(4.5, 81)], "UBL Ameen Mastercard Premium: the Ameen fee, page 81", str(a))
    a = fee_lookup("UBL", "SMS alerts, branch transactions")
    show({r["product_line"] for r in a["rows"]} == {"conventional", "islamic"} and "conventional or Islamic banking" in asks(a) and a["same_fee"],
         "UBL SMS: conventional and Ameen both come back, same fee")
    show({r["product_line"] for r in fee_lookup("UBL Ameen", "cheque book")["rows"]} == {"islamic"}, "UBL Ameen: only Ameen rows")
    a = fee_lookup("HBL", "cheque return", "Nisa")
    show(a["status"] == "no_own_fee" and not a["rows"] and a["other_rows"] and a["need_to_ask"], "HBL Nisa, cheque return: no own fee, general fees apart")
    show(fee_lookup("Bank Al Habib", "cheque book")["status"] == "unknown_bank", "Unknown bank")
    show(fee_lookup("HBL", "gold loan")["status"] == "unknown_service", "Unknown service")
    show(fee_lookup("HBL", "cheque book", "Moon Account")["status"] == "unknown_name", "Unknown account")
    show(asks(fee_lookup(None, "")) == {"bank", "service"}, "Bank and service missing: ask both")


def cost():
    usual = (30000, "Sindh", "filer")
    plan = [("HBL", "Visa Chip", "Sindh", D("1530"), [21]), ("HBL", "basic debit card", "Sindh", D("1530"), [21, 30]), ("Meezan", "basic debit card", "Sindh", D("1530"), [14]),
            ("MCB", "basic debit card", "Sindh", D("1668"), [24]), ("UBL", "basic debit card", "Sindh", D("1702.5"), [40, 81]),
            ("Allied", "basic debit card", "Sindh", D("1702.5"), [12]), ("HBL", "Visa Chip", "Islamabad", D("1542"), [21])]
    for bank, card, region, want, pages in plan:
        a = cost_calculator(bank, card, 30000, region, "filer")
        json.dumps(a)
        got = [p["amount"] for p in a.get("parts", [])]
        show(a["status"] == "ok" and a["total"] == want and a["parts"][0]["pdf_pages"] == pages and a["exchange_rate_gap"] == GAP and got[3] is None
             and sum(got[:3]) == a["total"], f"Rs 30,000, {bank}, {card}, {region}, filer: {' + '.join(map(str, got[:3]))} = {a.get('total')}",
             f"expected {want}; {a}")
    for bank, want, has_paypak in (("HBL", 1530, True), ("Meezan", 1530, True), ("MCB", 1668, True), ("UBL", 1702.5, True), ("Allied", 1702.5, False)):
        a = cost_calculator(bank, "debit card", *usual)
        show(a.get("total") == want and any("does not apply to a PayPak-only card" in n for n in a["notes"]) == has_paypak,
             f"{bank} 'debit card': {want}" + (", with the line about PayPak-only cards" if has_paypak else ", no PayPak line: its cards are co-badged"), str(a))
    for bank, card, page in (("HBL", "PayPak", 21), ("MCB", "PayPak Gold", None), ("UBL", "PayPak debit card", None), ("UBL Ameen", "PayPak", None), ("Meezan", "PayPak card", None)):
        a = cost_calculator(bank, card)
        show(a["status"] == "may_not_work" and a["total"] is None and [r["pdf_page"] for r in a["paypak_fee"]] == ([page] if page else [])
             and "may not work abroad" in a["message"], f"{bank} {card}: no total" + (f", shows the Nil of page {page}" if page else ""), str(a))
    show(cost_calculator("Allied", "UPI PayPak Basic debit card", *usual).get("total") == 1702.5, "Allied UPI PayPak is co-badged: total")
    show(cost_calculator("HBL", "UnionPay PayPak co-badge", *usual).get("total") == 1530, "HBL UnionPay & PayPak Co-Badge: total")
    show("may not work abroad" in fee_lookup("MCB", "foreign purchase", "PayPak Gold")["message"], "fee_lookup abroad for a PayPak-only card has the warning")
    show(cost_calculator("HBL", "Visa Chip", 30000, "Sindh", "non-filer")["total"] == 1680, "HBL non-filer: 1,680")
    show(cost_calculator("UBL", "debit card", 1000, "Sindh", "filer")["total"] == 206.25, "UBL Rs 1,000: minimum fee 175 + 26.25 + 5 = 206.25")
    show(cost_calculator("UBL", "UBL VISA FCY Business Debit Card", *usual)["total"] == 150, "UBL FCY Business card: no bank fee, only the advance tax 150")
    for bank, card in (("UBL", "UBL Ameen Mastercard Premium Debit Card"), ("UBL Ameen", "Mastercard Premium debit card")):
        a = cost_calculator(bank, card, *usual)
        show(a.get("total") == 1702.5 and a["parts"][0]["pdf_pages"] == [81], f"{bank}, {card}: the Ameen fee, page 81", str(a))
    show(cost_calculator("HBL", "Visa debit card", *usual)["total"] == 1530, "HBL 'Visa debit card': all its Visa cards have the same fee")
    a = cost_calculator("HBL", "Classic debit card", *usual)
    show(a["status"] == "no_total" and "MasterCard Business Classic" in str(a["cards_with_a_fee_row"]), "HBL 'Classic debit card' has no fee row: no guess from a similar name")
    a = cost_calculator("ABL", "credit card", *usual)
    show(a["total"] == 1530 and a["total_is_maximum"], "Allied credit card, 'up to 4%': the total is a maximum")

    show(asks(cost_calculator()) == {"bank", "card", "amount in rupees", "region", "filer or non-filer"}, "Nothing given: ask for all five")
    for name, given, want in [("card", ("MCB", None, *usual), "card"), ("unknown card", ("MCB", "Moon", *usual), "card"),
                              ("card without debit or credit", ("MCB", "Visa Silver", *usual), "card"),
                              ("amount", ("MCB", "debit card", None, "Sindh", "filer"), "amount in rupees"),
                              ("negative amount", ("MCB", "debit card", -5, "Sindh", "filer"), "amount in rupees"),
                              ("region", ("MCB", "debit card", 30000, "", "filer"), "region"),
                              ("unknown region", ("MCB", "debit card", 30000, "Gilgit", "filer"), "region"),
                              ("filer", ("MCB", "debit card", 30000, "Sindh", None), "filer or non-filer"),
                              ("unclear filer", ("MCB", "debit card", 30000, "Sindh", "maybe"), "filer or non-filer")]:
        a = cost_calculator(*given)
        show(a["status"] == "ask" and asks(a) == {want} and "total" not in a, f"Missing or unclear: {name}", str(a))
    show(cost_calculator("Bank Al Habib", "debit card", *usual)["status"] == "unknown_bank", "Unknown bank")
    a = cost_calculator("Meezan", "credit card", *usual)
    show(a["status"] == "no_total" and a["total"] is None and a["parts"][0]["amount"] is None and any("not mean it is free" in n for n in a["notes"]),
         "Meezan credit card: fee not found, so no total")
    show(cost_calculator("HBL", "Visa Chip", *usual, day=date(2027, 7, 1))["status"] == "out_of_date", "A day after the bank's list: no total")

    made_up = {"bank": "HBL", "status": "charged", "percent": D(4), "fixed_amount": None, "min_amount": None, "max_amount": None,
               "currency": "PKR", "tax_included": False}
    for name, change, want in [("maximum fee", {"max_amount": D(500)}, (500, 75, 50)), ("tax included", {"tax_included": True}, (400, 0, 50)),
                               ("tax not stated", {"tax_included": None}, (400, None, 50)), ("minimum in USD", {"min_amount": D(3), "currency": "USD"}, (None, None, 50)),
                               ("at actual", {"status": "at_actual", "percent": None}, (None, None, 50)),
                               ("fixed fee", {"percent": None, "fixed_amount": D(100)}, (100, 15, 50))]:
        amount = D(20000) if name == "maximum fee" else D(10000)
        want = (*want[:2], 100) if name == "maximum fee" else want
        got = work_out({**made_up, **change}, amount, D(15), D("0.5"))[:3]
        show(got == want, f"Made-up row, {name}: {', '.join(map(str, got))}", str(want))


def regs():
    from tools.regs_search import regs_search

    everything = ask("select id, bank, document from public.rag_chunk order by document, id")
    for question, rewrite, bank in [("Ghar bethe account khul sakta hai ya bank jana zaroori hai?", "Can I open an account from home, or do I need to visit the bank?", None),
                                    ("What happens if my HBL Freedom Account falls below Rs. 50,000?", None, "Habib Bank"),
                                    ("Why does an Islamic bank like Meezan charge fees?", None, "Meezan")]:
        a = regs_search(question, rewrite, bank)
        json.dumps(a)
        hits, near = ([c for c in a["chunks"] if c["role"] == role] for role in ("hit", "neighbor"))
        want = {}
        for h in hits:
            same = [c["id"] for c in everything if (c["bank"], c["document"]) == (h["bank"], h["document"])]
            at = same.index(h["id"])
            for i in same[max(at - 1, 0):at] + same[at + 1:at + 2]:
                want.setdefault(i, set()).add(h["id"])
        want = {i: v for i, v in want.items() if i not in {h["id"] for h in hits}}
        show(len(hits) == 5 and [h["place"] for h in hits] == [1, 2, 3, 4, 5] and {c["id"]: set(c["neighbor_of"]) for c in near} == want
             and {c["bank"] or "SBP" for c in a["chunks"]} == {a["bank"]}, f"{a['bank']}: 5 hits ({', '.join(h['id'] for h in hits)}) and {len(near)} neighbors",
             f"{[c['id'] for c in near]} expected {want}")
    show(len({c["id"] for c in a["chunks"]}) == len(a["chunks"]) and hits[0]["id"] == "meezan-001", "The first chunk of a document has no neighbor before it; no chunk twice")
    with remember():  # one message can ask the same twice
        first, second = (regs_search("How long can a bank take for an account?", None, None, 3) for _ in range(2))
        show(first == second and any(c["role"] == "neighbor" for c in first["chunks"]), "The same search twice in one message gives the same")
    show(regs_search("When is a locker free?", None, "Bank Al Habib")["status"] == "unknown_bank", "Unknown bank")
    show(regs_search(" ")["status"] == "ask", "No question: ask")


def islamic():
    """HBL, MCB and Allied: the data has no Islamic fees. The tools say so and never give the conventional ones."""
    from tools.regs_search import regs_search
    for bank in ("HBL Islamic", "MCB Islamic Bank", "Allied Islamic"):
        for a in (fee_lookup(bank, "cheque book"), cost_calculator(bank, "debit card", 30000), regs_search("What is the cheque book fee?", None, bank)):
            show(a["status"] == "no_data" and "PKR 40" not in json.dumps(a) and not a.get("rows") and not a.get("chunks"), f"{bank}: no data", str(a)[:300])
    for bank in ("HBL", "HBL conventional", "UBL Islamic", "UBL Ameen", "Meezan Islamic"):
        a = fee_lookup(bank, "cheque book")
        show(a["status"] == "ok" and a["rows"], f"{bank}: fees as before", str(a)[:300])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parts = {"fees": fees, "cost": cost, "regs": regs, "islamic": islamic}
    for name in sys.argv[1:] or parts:
        parts[name]()
    print(f"{done - failed} of {done} passed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
