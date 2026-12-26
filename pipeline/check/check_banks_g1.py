"""Checks data/extracted/structured_banks_g1.json against facts read by hand from the PDFs.

    python -m pipeline.check.check_banks_g1
"""
import json
import re
import sys
from collections import Counter, defaultdict

import pymupdf

from pipeline.extract.extract_banks_g1 import (ASKED, ATM, BALANCE, BANKS, DECLINED, JSON_FILE,
                                               PDFS, PURCHASE, clean, make_blocks, missing_services, problems, tax_of)

CON, ISL = "conventional", "islamic"
FREE = ("free", None, None, None)
MEEZAN_TAX = "Taxes are extra. (PDF page 16)"  # old advance tax rate removed
# Fixed by hand after reading the PDF: id -> (field, value now, value the cutter still gives)
HAND_FIXED = {
    6: ("currency", "USD", "PKR"),
    58: ("currency", "USD", "PKR"),
    89: ("currency", "USD", "PKR"),
    46: ("service_name", "dynamic currency conversion", "currency conversion / cross-border fee"),
}


def pct(percent, minimum=None):
    return ("charged", percent, None, minimum)


def flat(amount):
    return ("charged", None, amount, None)


# Read by hand. (bank, product line, card type, card, service): every fee that must be there, and no other.
FACTS = {
    ("MEEZAN", ISL, "debit", "All cards", PURCHASE): [pct(4)],
    ("MEEZAN", ISL, "debit", "FCY Debit Card", PURCHASE): [pct(3)],
    ("MEEZAN", ISL, "debit", "All cards", ATM): [pct(4, 600)],
    ("MEEZAN", ISL, "debit", "All cards", BALANCE): [flat(300)],
    ("MEEZAN", ISL, "debit", "All cards", DECLINED): [flat(99)],
    ("MCB", CON, "debit", "All cards", PURCHASE): [pct(4.4, 120)],
    ("MCB", CON, "debit", "All cards", ATM): [pct(4.5, 120)],
    ("MCB", CON, "debit", "All cards", BALANCE): [flat(250)],
    ("MCB", CON, "debit", "All cards", DECLINED): [flat(110)],
    ("MCB", CON, "credit", "All cards", PURCHASE): [pct(4, 120)],
    ("UBL", CON, "debit", "All cards", PURCHASE): [pct(4.5, 175)],
    ("UBL", CON, "debit", "All cards", ATM): [pct(4.5, 175)],
    ("UBL", CON, "debit", "All cards", BALANCE): [flat(250)],
    ("UBL", CON, "debit", "All cards", DECLINED): [flat(55), flat(100)],
    ("UBL", CON, "credit", "All cards", PURCHASE): [pct(4.5, 100)],
    ("ABL", CON, "debit", "All cards", PURCHASE): [pct(4.5, 100)],
    ("ABL", CON, "debit", "All cards", ATM): [pct(4.5, 100)],
    ("ABL", CON, "debit", "All cards", BALANCE): [flat(250)],
    ("ABL", CON, "debit", "Visa Card", DECLINED): [flat(90)],
    ("ABL", CON, "credit", "All cards", PURCHASE): [pct(4)],
    ("HBL", CON, "debit", "PayPak Chip", PURCHASE): [FREE],
    ("HBL", CON, "debit", "Visa Chip", PURCHASE): [pct(4)],
    ("HBL", CON, "debit", "Visa Chip", ATM): [pct(4, 300)],
    ("HBL", CON, "debit", "Visa Chip", BALANCE): [flat(225)],
    ("HBL", CON, "credit", "HBL CreditCard", PURCHASE): [pct(4)],
}
HBL_CARDS = {"PayPak Chip", "Visa Chip", "MasterCard Standard", "MasterCard Gold", "MasterCard Business Classic",
             "UnionPay & PayPak Co-Badge", "UnionPay Chip", "UnionPay Chip Gold", "Visa Chip USD",
             "MasterCard Titanium", "MasterCard World", "MasterCard Business World"}
# not_found needs silence: these words must not be on these PDF pages. None = the whole PDF.
SILENCE = {
    ("HBL", "debit", DECLINED): (None, r"declin"),
    ("HBL", "credit", BALANCE): ([15, 16], r"balance (inquiry|enquiry)"),
    ("HBL", "credit", DECLINED): (None, r"declin"),
    ("MCB", "credit", BALANCE): ([26, 27], r"balance (inquiry|enquiry)"),
    ("MCB", "credit", DECLINED): ([26, 27], r"declin"),
    ("UBL", "credit", BALANCE): ([45, 46, 47, 48, 49], r"balance (inquiry|enquiry)"),
    ("UBL", "credit", DECLINED): ([45, 46, 47, 48, 49], r"declin"),
    ("ABL", "credit", BALANCE): ([9], r"balance (inquiry|enquiry)"),
    ("ABL", "credit", DECLINED): ([9], r"declin"),
    **{("MEEZAN", "credit", s): (None, r"credit card") for s in ASKED["credit"]},
}

if not JSON_FILE.exists():
    sys.exit("structured_banks_g1.json not found. Run extract_banks_g1.py first.")
rows = json.loads(JSON_FILE.read_text(encoding="utf-8"))["rows"]
fails = 0


def show(ok, name, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail and not ok else ""))


def fee_of(r):
    return r["status"], r["percent"], r["fixed_amount"], r["min_amount"]


def bare(text):
    """Words without punctuation at the edges."""
    return {w.strip("*:;,.()-–") for w in clean(text).split()}


def as_cut(r):
    """The row as the cutter would make it, so a known hand fix is not a failure."""
    field, now, before = HAND_FIXED.get(r["id"], (None, None, None))
    return {**r, field: before} if field and r[field] == now else r


found = defaultdict(list)
for r in rows:
    found[r["bank_code"], r["product_line"], r["card_type"], r["card_name"], r["service_name"]].append(r)

# 1. Hand-read facts
for key, want in FACTS.items():
    got = [fee_of(r) for r in found[key]]
    show(Counter(got) == Counter(want), f"{key[0]:<6} {key[2]:<6} {key[3]}: {key[4]} {want}", f"found {got}")
r = found["ABL", CON, "credit", "All cards", PURCHASE]
show(len(r) == 1 and r[0]["is_up_to"], "ABL credit 4% is marked 'up to'")
show([(x["bank_code"], x["card_type"]) for x in rows if x["is_up_to"]] == [("ABL", "credit")] * 2,
     "No other fee is marked 'up to' (Allied also has it for dynamic conversion)")
hbl = [r for r in rows if r["bank_code"] == "HBL" and r["pdf_page"] == 21]
show(all({r["card_name"] for r in hbl if r["service_name"] == s} == HBL_CARDS for s in (PURCHASE, ATM, BALANCE)),
     "HBL has all 12 debit cards for purchase, ATM and balance inquiry")
other = [f"#{r['id']}" for r in hbl if r["card_name"] not in ("PayPak Chip", "Visa Chip USD")
         and fee_of(r) != {PURCHASE: pct(4), ATM: pct(4, 300), BALANCE: flat(225)}[r["service_name"]]]
show(not other, "HBL cards other than PayPak and USD all have the basic fee", ", ".join(other))

# 2. Proof, page and numbers, cut again from the PDF because rows may be edited by hand
bad, order, seen_pages, tax_bad = [], {}, {}, []
for bank, info in BANKS.items():
    mine = [r for r in rows if r["bank_code"] == bank]
    with pymupdf.open(PDFS / info["file"]) as doc:
        blocks = {b["name"]: b for b in make_blocks(bank, doc)}
        text = {n: clean(p.get_text()) for n, p in enumerate(doc, 1)}
        words = {n: bare(" ".join(w[4] for w in p.get_text("words"))) for n, p in enumerate(doc, 1)}
        tax = tax_of(bank, doc)
    seen_pages[bank] = text
    for r in mine:
        wrong = []
        if r["status"] != "not_found":
            part, wrong = problems(as_cut(r), blocks[r["block"]])
            if not r["pdf_page"]:
                bad.append(f"#{r['id']} no page, {', '.join(wrong)}")
                continue
            if part and part["page"] != r["pdf_page"]:
                wrong.append(f"page should be {part['page']}")
            if str(r["pdf_page"] - info["offset"]) != r["printed_page"]:
                wrong.append("printed page does not fit")
            # second proof that does not use our cutter: every word is on that page
            lost = sorted(bare(r["evidence"]) - words[r["pdf_page"]])
            if lost:
                wrong.append(f"words not on the page: {lost}")
            note = MEEZAN_TAX if bank == "MEEZAN" else tax["tax_note"]
            if (r["tax_included"], r["tax_note"]) != (tax["tax_included"], note):
                tax_bad.append(f"#{r['id']}")
        if wrong:
            bad.append(f"#{r['id']} {', '.join(wrong)}")
    lost = [f"{b['name']}: {m}" for b in blocks.values()
            for m in missing_services([as_cut(r) for r in mine if r["block"] == b["name"]], b)]
    order[bank] = lost
show(not bad, "Every row has proof on its PDF page", "; ".join(bad))
show(not any(order.values()), "Every fee line that was cut has exactly one row per service",
     "; ".join(m for v in order.values() for m in v))
show(not tax_bad, "Tax note is the one of the bank PDF", ", ".join(tax_bad))
printed = []
for bank, page in sorted({(r["bank_code"], r["pdf_page"]) for r in rows if r["pdf_page"]}):
    number = page - BANKS[bank]["offset"]
    if not re.search(rf"(?<!\d){number}(?!\d)", seen_pages[bank][page]):
        printed.append(f"{bank} PDF page {page}: no {number}")
show(not printed, "The printed page number is really on every page used", "; ".join(printed))

# 3. Rules
no_number = [f"#{r['id']}" for r in rows if r["status"] == "charged"
             and r["percent"] is None and r["fixed_amount"] is None]
show(not no_number, "No charged row without a number", ", ".join(no_number))
no_page = [f"#{r['id']}" for r in rows if r["status"] != "not_found" and not r["pdf_page"]]
show(not no_page, "Every row except not_found has a page", ", ".join(no_page))
keys = Counter((r["bank_code"], r["product_line"], r["card_type"], r["card_name"], r["service_name"], fee_of(r))
               for r in rows)
show(max(keys.values()) == 1, "No duplicate rows", str([k for k, n in keys.items() if n > 1]))
same = [k for k, rs in found.items() if len(rs) > 1 and len({r["condition_note"] for r in rs}) != len(rs)]
show(not same, "Two fees for the same thing have different conditions", str(same))
reason = {"MCB": "insufficient.*disabled", "UBL": "insufficient|disabled", "ABL": "low balance"}
silent = [f"#{r['id']}" for r in rows if r["service_name"] == DECLINED and r["status"] == "charged"
          and r["bank_code"] in reason
          and not re.search(reason[r["bank_code"]], r["condition_note"] or "", re.I)]
show(not silent, "Declined fees say the reason (Meezan gives none)", ", ".join(silent))
show({r["bank_code"] for r in rows if r["card_type"] == "debit" and r["status"] != "not_found"} == set(BANKS),
     "Every bank has at least one debit row")
show({r["product_line"] for r in rows if r["bank_code"] == "UBL"} == {CON, ISL}
     and {r["product_line"] for r in rows if r["bank_code"] == "MEEZAN"} == {ISL},
     "UBL conventional and Ameen are apart, Meezan is islamic")
ubl = {line: Counter((r["service_name"], fee_of(r)) for r in rows if r["bank_code"] == "UBL"
                     and r["product_line"] == line and r["card_type"] == "debit" and r["card_name"] == "All cards")
       for line in (CON, ISL)}
show(ubl[CON] == ubl[ISL], "UBL Ameen general debit fees equal the conventional ones")

# 4. not_found means the PDF is silent
gaps, wrong = [r for r in rows if r["status"] == "not_found"], []
for r in gaps:
    if r["percent"] is not None or r["fixed_amount"] is not None or r["pdf_page"]:
        wrong.append(f"#{r['id']} has a number or page")
    if (r["bank_code"], r["product_line"]) == ("UBL", ISL):  # Ameen pages of the UBL PDF
        pages, words_ = range(60, 94), r"credit cards?\b(?! /)"
    elif (r["bank_code"], r["card_type"], r["service_name"]) in SILENCE:
        pages, words_ = SILENCE[r["bank_code"], r["card_type"], r["service_name"]]
    else:
        wrong.append(f"#{r['id']} has no silence test")
        continue
    hits = [n for n, t in seen_pages[r["bank_code"]].items() if (pages is None or n in pages)
            and re.search(words_, t, re.I)]
    if hits:
        wrong.append(f"#{r['id']} {r['bank_code']} {r['service_name']}: PDF pages {hits} say '{words_}'")
show(not wrong, f"All {len(gaps)} not_found rows: the PDF is silent", "; ".join(wrong))

print(f"\n{len(rows)} rows. " + ("All checks passed. Now read the rows by eye."
      if not fails else f"{fails} check(s) failed."))
sys.exit(1 if fails else 0)