"""Checks data/extracted/structured_banks_g2.json against facts read by hand from the PDFs.

    python -m pipeline.check.check_banks_g2
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict

import pymupdf

from pipeline.extract.extract_banks_g2 import (AMOUNTS, BANKS, BRANCHLESS, CANCEL, CATEGORY, CLAUDE, CSV_FILE, DRAFT, FCY, FREELANCER, HOME,
                                               INWARD, INWARD_DRAFT, JSON_FILE, MODEL, NRAN, OTHER_BANKS, OUR, PDFS, PKR, PRC, PREMIUM, ROSHAN, SALARY,
                                               SERVICES, SOHNI, STUDENT, SWIFT, ask, clean, make_blocks, missing_services, original_text,
                                               problems, prove_tax, tax_of)

CON, ISL = "conventional", "islamic"
FREE = ("free", None, None, None, None, "PKR")
ACTUAL = ("at_actual", None, None, None, None, "PKR")
NOT_ALLOWED = ("not_offered", None, None, None, None, "PKR")
NOT_FOUND = ("not_found", None, None, None, None, "PKR")
# Fixed by hand after reading the PDF: id -> (field, value now, value the cutter still gives)
HAND_FIXED = {}


def pct(percent, minimum=None, maximum=None, currency="PKR"):
    return ("charged", percent, None, minimum, maximum, currency)


def flat(amount, currency="PKR"):
    return ("charged", None, amount, None, None, currency)


# Read by hand. (bank, product line, account, service): every fee that must be there, and no other.
FACTS = {
    ("HBL", CON, None, PKR): [pct(0.25, 750)],
    ("HBL", CON, None, FCY): [pct(0.25, 750), pct(0.25, 300)],  # second one: sent within 14 days of a cash deposit
    ("HBL", CON, None, DRAFT): [pct(0.25, 1000), pct(0.25, 300)],
    ("HBL", CON, None, STUDENT): [NOT_FOUND],
    ("HBL", CON, None, SWIFT): [flat(500)],
    ("HBL", CON, None, OUR): [NOT_FOUND],
    ("HBL", CON, None, OTHER_BANKS): [ACTUAL],
    ("HBL", CON, None, CANCEL): [flat(500)],
    ("HBL", CON, None, HOME): [FREE],
    ("HBL", CON, None, INWARD): [FREE, FREE],
    ("HBL", CON, None, PRC): [flat(500)],
    ("HBL", CON, SALARY, PKR): [FREE],
    ("HBL", CON, SALARY, FCY): [FREE],
    ("HBL", CON, SALARY, DRAFT): [FREE],
    **{("HBL", CON, PREMIUM, s): [FREE] for s in (PKR, FCY, DRAFT, CANCEL, INWARD, PRC)},
    **{("HBL", CON, ROSHAN, s): [FREE] for s in (PKR, FCY, HOME)},
    ("HBL", CON, NRAN, PKR): [NOT_ALLOWED],
    ("HBL", CON, SOHNI, PKR): [NOT_ALLOWED],
    ("HBL", CON, BRANCHLESS, HOME): [FREE],

    # From PKR: the PDF says "same as above", but above are two rates. So both are there.
    ("UBL", CON, None, PKR): [pct(0.12, 6, 30, "USD"), pct(0.25, 12, 60, "USD")],
    ("UBL", CON, None, FCY): [pct(0.12, 6, 30, "USD"), pct(0.25, 12, 60, "USD"), pct(0.25, 200)],
    ("UBL", CON, None, DRAFT): [pct(0.12, 6, 30, "USD"), pct(0.25, 12, 60, "USD"), pct(0.25, 200),
                                pct(0.12, 6, 30, "USD"), pct(0.25, 12, 60, "USD")],
    ("UBL", CON, None, STUDENT): [flat(200)],
    ("UBL", CON, None, SWIFT): [ACTUAL],
    ("UBL", CON, None, OUR): [NOT_FOUND],
    ("UBL", CON, None, OTHER_BANKS): [ACTUAL],
    ("UBL", CON, None, CANCEL): [flat(500)],  # stop payment (pages 11 and 73) is left for group 7
    ("UBL", CON, None, HOME): [FREE],
    ("UBL", CON, None, INWARD): [FREE, flat(500), FREE],
    ("UBL", CON, None, PRC): [flat(500)],
    ("UBL", CON, FREELANCER, PRC): [FREE],
    ("UBL", ISL, None, PKR): [pct(0.12, 6, 30, "USD")],
    ("UBL", ISL, None, FCY): [pct(0.12, 6, 30, "USD"), pct(0.25, 200)],
    ("UBL", ISL, None, DRAFT): [NOT_FOUND],
    ("UBL", ISL, None, STUDENT): [flat(200)],
    ("UBL", ISL, None, SWIFT): [ACTUAL],
    ("UBL", ISL, None, OUR): [NOT_FOUND],
    ("UBL", ISL, None, OTHER_BANKS): [ACTUAL],
    ("UBL", ISL, None, CANCEL): [flat(500)],
    ("UBL", ISL, None, HOME): [FREE],
    ("UBL", ISL, None, INWARD): [FREE, flat(500), FREE],
    ("UBL", ISL, None, PRC): [flat(500)],
    ("UBL", ISL, FREELANCER, PRC): [FREE],

    ("MCB", CON, None, PKR): [pct(0.1, 5, 100, "USD")],
    ("MCB", CON, None, FCY): [pct(0.1, 5, 100, "USD"), pct(0.25), pct(0.5)],  # last two: within 10 days of cash
    ("MCB", CON, None, DRAFT): [NOT_FOUND],
    ("MCB", CON, None, STUDENT): [NOT_FOUND],
    ("MCB", CON, None, SWIFT): [flat(1000)],
    ("MCB", CON, None, OUR): [flat(40, "USD")],
    ("MCB", CON, None, OTHER_BANKS): [ACTUAL],
    ("MCB", CON, None, CANCEL): [flat(500), flat(350)],
    ("MCB", CON, None, HOME): [FREE],
    ("MCB", CON, None, INWARD): [NOT_FOUND],
    ("MCB", CON, None, INWARD_DRAFT): [pct(0.15, 400)],
    ("MCB", CON, None, PRC): [flat(500), flat(1000)],
    ("MCB", CON, FREELANCER, FCY): [FREE],
    ("MCB", CON, ROSHAN, PKR): [FREE],
    ("MCB", CON, ROSHAN, FCY): [FREE],

    ("ABL", CON, None, PKR): [pct(0.1, 500)],
    ("ABL", CON, None, FCY): [flat(5, "USD"), pct(0.25, 10, 100, "USD"), pct(0.25, 5, None, "USD")],
    ("ABL", CON, None, DRAFT): [NOT_FOUND],
    ("ABL", CON, None, STUDENT): [flat(400)],
    ("ABL", CON, None, SWIFT): [flat(700)],
    ("ABL", CON, None, OUR): [flat(40, "USD")],
    ("ABL", CON, None, OTHER_BANKS): [ACTUAL],
    ("ABL", CON, None, CANCEL): [flat(500), flat(10, "USD")],
    ("ABL", CON, None, HOME): [NOT_FOUND],
    ("ABL", CON, None, INWARD): [FREE],
    ("ABL", CON, None, PRC): [flat(600), flat(300), flat(600)],
    ("ABL", CON, ROSHAN, PKR): [FREE],
    ("ABL", CON, ROSHAN, FCY): [FREE],

    ("MEEZAN", ISL, None, PKR): [flat(35, "USD")],
    ("MEEZAN", ISL, None, FCY): [flat(35, "USD")],
    ("MEEZAN", ISL, None, DRAFT): [flat(15, "USD")],
    ("MEEZAN", ISL, None, STUDENT): [NOT_FOUND],
    ("MEEZAN", ISL, None, SWIFT): [flat(750)],
    ("MEEZAN", ISL, None, OUR): [NOT_FOUND],
    ("MEEZAN", ISL, None, OTHER_BANKS): [ACTUAL],
    ("MEEZAN", ISL, None, CANCEL): [flat(10, "USD"), flat(10, "USD")],
    ("MEEZAN", ISL, None, HOME): [NOT_FOUND],
    ("MEEZAN", ISL, None, INWARD): [NOT_FOUND],
    ("MEEZAN", ISL, None, PRC): [FREE, flat(500), flat(700)],
    **{("MEEZAN", ISL, PREMIUM, s): [FREE] for s in (PKR, FCY, DRAFT, CANCEL)},
    ("MEEZAN", ISL, ROSHAN, PKR): [FREE],
    ("MEEZAN", ISL, ROSHAN, FCY): [FREE],
    ("MEEZAN", ISL, ROSHAN, INWARD): [FREE],
    ("MEEZAN", ISL, ROSHAN, HOME): [flat(20, "SAR")],
}

# What condition_note must say, so that the number is not misread. (bank, line, account, service, fee) -> pattern.
# None as fee = every row of this service.
MUST_SAY = [
    (("HBL", CON, None, PKR), None, r"500"),
    (("HBL", CON, None, FCY), pct(0.25, 750), r"500"),
    (("HBL", CON, None, FCY), pct(0.25, 300), r"14 days.*(does not say|not (state|specif|mention|clear))"),
    (("HBL", CON, None, DRAFT), pct(0.25, 1000), r"500"),
    (("HBL", CON, None, DRAFT), pct(0.25, 300), r"14 days.*(does not say|not (state|specif|mention|clear))"),
    (("HBL", CON, None, SWIFT), None, r"26.*1,000|1,000.*26"),
    (("HBL", CON, None, CANCEL), None, r"drawee.*500"),
    (("HBL", CON, None, PRC), None, r"year.*ePRC"),
    (("HBL", CON, SALARY, PKR), None, r"SWIFT"),
    (("HBL", CON, SALARY, FCY), None, r"SWIFT"),
    (("HBL", CON, SALARY, DRAFT), None, r"salary.*does not say"),
    *[(("HBL", CON, PREMIUM, s), None, r"intermediary") for s in (PKR, FCY, INWARD)],
    (("UBL", CON, None, PKR), None, r"does not say which.*SWIFT"),
    (("UBL", CON, None, SWIFT), None, r"^SWIFT extra, amount not stated"),  # the Rs. 1,000 of page 59 does not name transfers
    (("UBL", ISL, None, SWIFT), None, r"^SWIFT extra, amount not stated"),
    (("UBL", CON, None, DRAFT), pct(0.12, 6, 30, "USD"), r"current.*SWIFT"),
    (("UBL", CON, None, DRAFT), pct(0.25, 12, 60, "USD"), r"saving.*SWIFT"),
    (("UBL", CON, None, CANCEL), flat(500), r"SWIFT.*foreign bank"),
    (("UBL", ISL, None, CANCEL), None, r"SWIFT"),
    (("MCB", CON, None, HOME), None, r"Rebate"),
    (("MEEZAN", ISL, ROSHAN, HOME), None, r"Free Send"),
    *[(("MEEZAN", ISL, ROSHAN, s), None, r"correspondent") for s in (PKR, FCY, INWARD)],
    (("UBL", CON, None, FCY), pct(0.12, 6, 30, "USD"), r"current.*SWIFT"),
    (("UBL", CON, None, FCY), pct(0.25, 12, 60, "USD"), r"saving.*SWIFT"),
    (("UBL", CON, None, FCY), pct(0.25, 200), r"15 days"),
    (("UBL", CON, None, DRAFT), pct(0.25, 200), r"15 days"),
    (("UBL", CON, None, STUDENT), None, r"foreign bank.*SWIFT"),
    (("UBL", CON, None, INWARD), flat(500), r"other"),
    (("UBL", CON, None, PRC), None, r"year"),
    (("UBL", ISL, None, PKR), None, r"SWIFT"),
    (("UBL", ISL, None, FCY), pct(0.12, 6, 30, "USD"), r"SWIFT"),
    (("UBL", ISL, None, FCY), pct(0.25, 200), r"15 days"),
    (("UBL", ISL, None, STUDENT), None, r"foreign bank.*SWIFT"),
    (("UBL", ISL, None, INWARD), flat(500), r"other"),
    (("MCB", CON, None, PKR), None, r"SWIFT"),
    (("MCB", CON, None, FCY), pct(0.25), r"10,000.*10 days|10 days.*10,000"),
    (("MCB", CON, None, FCY), pct(0.5), r"10,001.*10 days|10 days.*10,001"),
    (("MCB", CON, None, OUR), None, r"OUR"),
    (("MCB", CON, None, INWARD_DRAFT), None, r"draft.*up to"),
    (("MCB", CON, None, CANCEL), flat(500), r"foreign currency account.*(SWIFT|postage)"),
    (("MCB", CON, None, CANCEL), flat(350), r"SBP"),
    (("MCB", CON, FREELANCER, FCY), None, r"SWIFT.*correspondent"),
    (("UBL", ISL, None, PRC), None, r"year"),
    (("UBL", CON, None, INWARD), FREE, r"credited to a UBL|commission"),
    (("UBL", ISL, None, INWARD), FREE, r"credited to a UBL|commission"),
    (("ABL", CON, None, FCY), flat(5, "USD"), r"1,?000.*SWIFT"),
    (("ABL", CON, None, FCY), pct(0.25, 10, 100, "USD"), r"1,?000.*SWIFT"),
    (("ABL", CON, None, FCY), pct(0.25, 5, None, "USD"), r"15 days"),
    (("ABL", CON, None, PKR), None, r"SWIFT.*1,500"),
    (("ABL", CON, None, STUDENT), None, r"SWIFT"),
    (("ABL", CON, None, OUR), None, r"OUR"),
    (("ABL", CON, None, INWARD), None, r"credited.*DD/PO"),
    (("MEEZAN", ISL, None, PKR), None, r"750"),
    (("MEEZAN", ISL, None, FCY), None, r"750"),
    (("MEEZAN", ISL, None, DRAFT), None, r"750.*includ|includ.*750"),
    (("MEEZAN", ISL, None, CANCEL), None, r"750"),
    (("MEEZAN", ISL, None, OTHER_BANKS), None, r"received"),
]

# not_found needs silence: these words must not be on these PDF pages. None = the whole PDF.
OUR_WORD = r"\bOUR\b"  # capital letters only
SILENCE = {
    ("HBL", CON, STUDENT): ([5, 6], r"(?i)student|education"),
    ("HBL", CON, OUR): (None, OUR_WORD),
    ("UBL", CON, OUR): (range(1, 60), OUR_WORD),
    ("UBL", ISL, OUR): (range(60, 94), OUR_WORD),
    ("UBL", ISL, DRAFT): (range(60, 94), r"(?i)\bFDDs?\b|foreign (demand )?draft"),
    ("MCB", CON, DRAFT): (None, r"(?i)\bFDDs?\b|foreign demand draft|issuance of foreign"),
    ("MCB", CON, STUDENT): ([39, 40], r"(?i)student|education"),
    # page 20 is the freelancer account and only says "As per SOBC"; "against inward remittances" on page 39 is
    # paid by the sending bank; "Inward Remittances:" on page 39 is a heading above a draft and a cheque
    ("MCB", CON, INWARD): ([n for n in range(1, 60) if n != 20],
                           r"(?i)(?<!against )inward (foreign |telegraphic )?(remittances?\b(?!:)|transfers?)"),
    ("ABL", CON, DRAFT): (None, r"(?i)\bFDDs?\b|foreign demand draft|issuance of foreign"),
    ("ABL", CON, HOME): (None, r"(?i)(?<!other than )home remittance"),
    ("MEEZAN", ISL, STUDENT): ([11], r"(?i)student|education"),
    ("MEEZAN", ISL, OUR): (None, OUR_WORD),
    ("MEEZAN", ISL, HOME): (None, r"(?i)home remittance(?! customers)"),
    ("MEEZAN", ISL, INWARD): ([n for n in range(1, 24) if n != 19],  # page 19 is the Roshan account
                              r"(?i)(?<!charges on )inward (foreign )?remittance"),
}
# These home remittances are free with no condition, so a condition there would be made up.
NO_CONDITION = [("HBL", CON, None, HOME), ("UBL", CON, None, HOME), ("UBL", ISL, None, HOME)]
# Page numbers that are a drawing and not text in the PDF, read by eye on the page image.
PRINTED_BY_EYE = {("MCB", 13): 11}
SPECIAL = r"(?i)@work|prestige|roshan|\bRDA\b|freelancer|premium|sohni|\bNRAN\b|konnect"

if not JSON_FILE.exists():
    sys.exit("structured_banks_g2.json not found. Run extract_banks_g2.py first.")
rows = json.loads(JSON_FILE.read_text(encoding="utf-8"))["rows"]
fails = 0


def show(ok, name, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail and not ok else ""))


def fee_of(r):
    return r["status"], r["percent"], r["fixed_amount"], r["min_amount"], r["max_amount"], r["currency"]


def key_of(r):
    return r["bank_code"], r["product_line"], r["account_type"], r["service_name"]


def bare(text):
    """Words without punctuation at the edges."""
    return {w.strip("*:;,.()-–") for w in clean(text).split()}


def as_cut(r):
    """The row as the cutter would make it, so a known hand fix is not a failure."""
    field, now, before = HAND_FIXED.get(r["id"], (None, None, None))
    return {**r, field: before} if field and r[field] == now else r


found = defaultdict(list)
for r in rows:
    found[key_of(r)].append(r)

# 1. Hand-read facts
for key, want in FACTS.items():
    got = [fee_of(r) for r in found[key]]
    bank, line, account, service = key
    show(Counter(got) == Counter(want), f"{bank:<6} {line[:3]} {account or 'general'}: {service} "
         + " + ".join(" ".join(str(x) for x in w if x is not None) for w in want), f"found {got}")
extra = sorted({str(k) for k in found if k not in FACTS})
show(not extra, "No row that is not in the facts", "; ".join(extra))
show([(r["bank_code"], r["service_name"], r["percent"], r["fixed_amount"]) for r in rows if r["is_up_to"]]
     == [("MCB", PKR, 0.1, None), ("MCB", FCY, 0.1, None), ("MCB", CANCEL, None, 350)],
     "Only the MCB 0.1% and the MCB Rs. 350 are marked 'up to'")
mute = []
for key, one, pattern in MUST_SAY:
    hits = [r for r in found[key] if one is None or fee_of(r) == one]
    if not hits:
        mute.append(f"no row for {key} {one}")
    mute += [f"#{r['id']} must say '{pattern}'" for r in hits
             if not re.search(pattern, r["condition_note"] or "", re.I | re.S)]
show(not mute, f"The {len(MUST_SAY)} important conditions are in condition_note", "; ".join(mute))
made_up = [f"#{r['id']}" for k in NO_CONDITION for r in found[k] if r["condition_note"]]
show(not made_up, "A free home remittance has no made-up condition", ", ".join(made_up))
show(all("26" in (r["review_note"] or "") for r in found["HBL", CON, None, SWIFT]),
     "HBL SWIFT conflict (page 5 and page 26) is flagged")
rates = {word: sum(word in (r["condition_note"] or "").lower() for r in found["UBL", CON, None, PKR])
         for word in ("current", "saving")}
show(all(rates.values()) and all(r["review_note"] for r in found["UBL", CON, None, PKR]),
     "UBL from PKR: both rates are shown and flagged")

# 2. Proof, page and numbers, cut again from the PDF because rows may be edited by hand
bad, order, seen_pages, tax_bad, other = [], {}, {}, [], []
for bank, info in BANKS.items():
    mine = [r for r in rows if r["bank_code"] == bank]
    with pymupdf.open(PDFS / info["file"]) as doc:
        blocks = {b["name"]: b for b in make_blocks(bank, doc)}
        text = {n: clean(p.get_text()) for n, p in enumerate(doc, 1)}
        words = {n: bare(" ".join(w[4] for w in p.get_text("words"))) for n, p in enumerate(doc, 1)}
        prove_tax(bank, doc)
    seen_pages[bank] = text
    for r in mine:
        wrong = []
        if r["status"] != "not_found":
            b = blocks[r["block"]]
            part, wrong = problems(as_cut(r), b)
            if not r["pdf_page"]:
                bad.append(f"#{r['id']} no page, {', '.join(wrong)}")
                continue
            if part and part["page"] != r["pdf_page"]:
                wrong.append(f"page should be {part['page']}")
            if part and original_text(part) != r["original_text"]:
                wrong.append("original_text is not the PDF text")
            if str(r["pdf_page"] - info["offset"]) != r["printed_page"]:
                wrong.append("printed page does not fit")
            if any(r[f] != b[f] for f in ("product_line", "account_type", "bank_product_name")):
                wrong.append("account or product line is not the one of the block")
            # second proof that does not use our cutter: every word is on that page
            lost = sorted(bare(r["evidence"]) - words[r["pdf_page"]])
            if lost:
                wrong.append(f"words not on the page: {lost}")
            if part and part["ref"]:
                lost = sorted(bare(part["ref"][1]) - words[part["ref"][0]])
                if lost:
                    wrong.append(f"words not on page {part['ref'][0]}: {lost}")
            if part and tax_of(bank, r["product_line"], part, r["status"]) != {
                    "tax_included": r["tax_included"], "tax_note": r["tax_note"]}:
                tax_bad.append(f"#{r['id']}")
        if wrong or r["problem"]:
            bad.append(f"#{r['id']} {', '.join(wrong) or r['problem']}")
    for b in blocks.values():  # the rows are still the ones of the saved answer, and it is known who filled them
        saved, _, _, who = ask(None, b)
        block_rows = [as_cut(r) for r in mine if r["block"] == b["name"]]
        if ({r["filled_by"] for r in block_rows} != {who} or Counter((r["service_name"], fee_of(r)) for r in block_rows)
                != Counter((r.service_name, fee_of(r.model_dump())) for r in saved)):
            other.append(b["name"])
    order[bank] = [f"{b['name']}: {m}" for b in blocks.values()
                   for m in missing_services([as_cut(r) for r in mine if r["block"] == b["name"]], b)]
show(not bad, "Every row has proof on its PDF page", "; ".join(bad))
show(not any(order.values()), "Every fee line that was cut has exactly one row per service",
     "; ".join(m for v in order.values() for m in v))
show(not other, "Rows and filled_by are the ones of the saved answers", ", ".join(other))
filler = [f"#{r['id']}" for r in rows if r["filled_by"] not in (MODEL, CLAUDE, "code")
          or (r["filled_by"] == "code") != (r["status"] == "not_found")]
show(not filler, "Every row says who filled it", ", ".join(filler))
quoted = [f"#{r['id']}" for r in rows for q in re.findall(r"(?<!\w)['\"]([^'\"]{6,})['\"](?!\w)", r["condition_note"] or "")
          if clean(q).lower() not in " ".join(seen_pages[r["bank_code"]].values()).lower()]
show(not quoted, "Quoted words in condition_note are really in the PDF", ", ".join(quoted))
show(not tax_bad, "Tax note is the one of the bank PDF", ", ".join(tax_bad))
rate = [f"#{r['id']}" for r in rows if re.search(r"\d\s*%", r["tax_note"] or "")
        or (r["tax_note"] and "PDF page" not in r["tax_note"])]
show(not rate, "Tax note has a page and no tax rate", ", ".join(rate))
printed = []
for bank, page in sorted({(r["bank_code"], r["pdf_page"]) for r in rows if r["pdf_page"]}):
    number = page - BANKS[bank]["offset"]
    if PRINTED_BY_EYE.get((bank, page)) == number:
        continue
    if not re.search(rf"(?<!\d)0?{number}(?!\d)", seen_pages[bank][page]):
        printed.append(f"{bank} PDF page {page}: no {number}")
show(not printed, "The printed page number is really on every page used", "; ".join(printed))

# 3. Rules
no_number = [f"#{r['id']}" for r in rows if r["status"] == "charged"
             and r["percent"] is None and r["fixed_amount"] is None]
show(not no_number, "No charged row without a number", ", ".join(no_number))
number = [f"#{r['id']}" for r in rows if r["status"] != "charged"
          and any(r[f] is not None for f in ("percent", *AMOUNTS))]
show(not number, "No free, at_actual, not_offered or not_found row with a number", ", ".join(number))
no_page = [f"#{r['id']}" for r in rows if r["status"] != "not_found" and not r["pdf_page"]]
show(not no_page, "Every row except not_found has a page", ", ".join(no_page))
names = sorted({r["service_name"] for r in rows} - {*SERVICES, INWARD_DRAFT})
show(not names, "Only the 12 agreed service names", str(names))
stops = [f"#{r['id']}" for r in rows if r["bank_code"] == "UBL" and re.search("(?i)stop payment", r["original_text"] or "")]
show(not stops, "UBL stop payment is left for group 7", ", ".join(stops))
show({r["category_code"] for r in rows} == {CATEGORY}, f"Every row is in the group {CATEGORY}")
card = [f"#{r['id']}" for r in rows if r["card_type"] or r["card_name"]]
show(not card, "Card columns are empty", ", ".join(card))
ticked = [f"#{r['id']}" for r in rows if not isinstance(r["is_checked"], bool)]
show(not ticked, "is_checked is true or false in every row", ", ".join(ticked))
print(f"       {sum(r['is_checked'] is True for r in rows)} of {len(rows)} rows are confirmed by hand")
twice = [k for k, n in Counter((key_of(r), fee_of(r), r["condition_note"]) for r in rows).items() if n > 1]
show(not twice, "No duplicate rows", str(twice))
same = [k for k, rs in found.items() if len(rs) > 1 and len({r["condition_note"] for r in rs}) != len(rs)]
show(not same, "Two fees for the same thing have different conditions", str(same))
hidden = [f"#{r['id']}" for r in rows if not r["account_type"]
          and (r["bank_product_name"] or re.search(SPECIAL, f"{r['original_text']} {r['condition_note']}"))]
show(not hidden, "No general row talks about a special account", ", ".join(hidden))
nameless = [f"#{r['id']}" for r in rows if r["account_type"]
            and not (r["bank_product_name"] and re.search(SPECIAL, r["bank_product_name"]))]
show(not nameless, "Every special row has account_type and the name of the bank product", ", ".join(nameless))
show({r["product_line"] for r in rows if r["bank_code"] == "UBL"} == {CON, ISL}
     and {r["product_line"] for r in rows if r["bank_code"] == "MEEZAN"} == {ISL}
     and all((r["pdf_page"] >= 60) == (r["product_line"] == ISL)
             for r in rows if r["bank_code"] == "UBL" and r["pdf_page"]),
     "UBL conventional (before page 60) and Ameen (from page 60) are apart, Meezan is islamic")
with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
    table = list(csv.DictReader(f))
show([{k: "" if v is None else str(v) for k, v in r.items()} for r in rows] == table, "CSV and JSON are the same")

# 4. not_found means the PDF is silent
gaps, wrong = [r for r in rows if r["status"] == "not_found"], []
for r in gaps:
    if r["pdf_page"] or "not mean it is free" not in (r["condition_note"] or ""):
        wrong.append(f"#{r['id']} has a page, or does not say that this is not free")
    if (r["bank_code"], r["product_line"], r["service_name"]) not in SILENCE:
        wrong.append(f"#{r['id']} has no silence test")
        continue
    pages, words_ = SILENCE[r["bank_code"], r["product_line"], r["service_name"]]
    hits = [n for n, t in seen_pages[r["bank_code"]].items() if (pages is None or n in pages)
            and re.search(words_, t)]
    if hits:
        wrong.append(f"#{r['id']} {r['bank_code']} {r['service_name']}: PDF pages {hits} say '{words_}'")
show(not wrong, f"All {len(gaps)} not_found rows: the PDF is silent", "; ".join(wrong))

print(f"\n{len(rows)} rows. " + ("All checks passed. Now read the rows by eye."
      if not fails else f"{fails} check(s) failed."))
sys.exit(1 if fails else 0)
