"""Bankora Phase 1, Part A: groups 3 (card) and 5 (upkeep), 5 bank PDFs -> structured_banks_partA.json

Run from the bankora folder:
    python -m pipeline.extract.extract_banks_partA               # all banks, no API, always the same result
    python -m pipeline.extract.extract_banks_partA --bank HBL    # one bank, other banks stay as they are

No LLM API is used. Claude Code read the pages and wrote every row in banks_partA_rows.py. This program only
proves the rows: it looks for the words of each row on the PDF page, by position, and takes page, account,
product line and tax from the PDF. A row that cannot be proved gets a text in the column "problem".

How the words of a row are written: pieces with " | " between them.
    label | charge      both are on the page and stand on the same height
    @header             the charge stands under this column header
    >heading            the label (or the charge, if there is no label) is the first one below this heading
    ^words              these words are somewhere on the page (a heading or a footnote)
    ^p24:words          the same, on another PDF page
    #2 charge           the 2nd time (from the left) that the charge stands on this line
    image:words         typed from the page image. Only for a page in IMAGE_PAGES, which is drawn and has no text.
"""
import argparse
import csv
import json
import re
import sys

import pymupdf

from pipeline.extract.extract_banks_g1 import BANKS, OUT, PAGES, PDFS, ROOT, clean, load_json, squash

JSON_FILE = OUT / "structured_banks_partA.json"
CSV_FILE = OUT / "structured_banks_partA.csv"
FILLED_BY = "claude-code"
CON, ISL = "conventional", "islamic"
AMOUNTS = ("fixed_amount", "min_amount", "max_amount")
IMAGE_PAGES = {("MCB", 22)}  # drawn pages without text: a person must compare these rows with the page

COLUMNS = ["id", "bank_code", "category_code", "product_line", "account_type", "bank_product_name", "card_type",
           "card_name", "service_name", "status", "percent", "fixed_amount", "min_amount", "max_amount", "is_up_to",
           "currency", "frequency", "tax_included", "tax_note", "waiver_balance", "condition_note", "pdf_page",
           "printed_page", "original_text", "evidence", "block", "problem", "review_note", "fix_note",
           "is_checked", "filled_by"]

# Is tax extra? (note, PDF page, words that prove it). HBL is not here: it says YES or NO on every line.
TAX = {
    ("UBL", CON): ("Government levies are extra.", 6, "Exclusive of FED/Sales Tax, & other Govt. Levies"),
    ("UBL", ISL): ("Government levies are extra.", 65,
                   "In addition to the charges above, all applicable Government levies will also be recovered"),
    ("MCB", CON): ("Sales tax / FED is extra unless the PDF says otherwise.", 19,
                   "will be recovered in addition to the charges, unless specified otherwise"),
    ("ABL", CON): ("FED and other government levies are extra unless the PDF says otherwise.", 1,
                   "charged in addition to the Service Charges as listed below, if not mentioned otherwise"),
    ("MEEZAN", ISL): ("Taxes are extra.", 16, "All charges are exclusive of applicable government levies"),
}
HBL_FED = (495, 575)  # left and right edge of the FED/ST column


# ---------- Find words on a page ----------

class Page:
    """Words of one page, with their position. Words that are printed twice on the same spot count once."""

    def __init__(self, page):
        self.words, spots = [], {}
        for w in page.get_text("words"):
            seen = spots.setdefault(w[4], [])
            if not any(abs(w[0] - x) < 3 and abs(w[1] - y) < 3 for x, y in seen):
                self.words.append(w)
                seen.append(w[:2])
        lines = []
        for w in sorted(self.words, key=lambda w: (w[1] + w[3]) / 2):
            y = (w[1] + w[3]) / 2
            if lines and y - lines[-1][0] < 3:
                lines[-1][1].append(w)
            else:
                lines.append((y, [w]))
        by_line = [w for _, ws in lines for w in sorted(ws, key=lambda w: w[0])]
        self.orders = [self.index(self.words), self.index(by_line)]
        self.text = clean(" ".join(w[4] for w in by_line))

    @staticmethod
    def index(words):
        flat, starts, ends = "", {}, {}
        for i, w in enumerate(words):
            s = squash(w[4])
            if s:
                starts[len(flat)] = i
                flat += s
                ends[len(flat)] = i
        return words, flat, starts, ends

    def find(self, piece):
        """All places of these words, as (x0, y0, x1, y1, exact text). Only whole words."""
        want, found = squash(piece), {}
        for words, flat, starts, ends in self.orders:
            at = flat.find(want) if want else -1
            while at >= 0:
                if at in starts and at + len(want) in ends:
                    ws = words[starts[at]:ends[at + len(want)] + 1]
                    box = (min(w[0] for w in ws), min(w[1] for w in ws), max(w[2] for w in ws), max(w[3] for w in ws))
                    found.setdefault(tuple(round(v) for v in box), (*box, clean(" ".join(w[4] for w in ws))))
                at = flat.find(want, at + 1)
        return sorted(found.values(), key=lambda b: (round(b[1]), b[0]))


def locate(pages, number, source, nth=0, gap=3):
    """Returns (exact pieces, box of the charge, what is wrong). nth = which label, if it is on the page twice."""
    exact, box, bad = [], None, []
    pieces = [p.strip() for p in source.split(" | ")]
    free = [p for p in pieces if p[0] == "^"]
    heads = [p[1:] for p in pieces if p[0] == "@"]
    main = [p for p in pieces if p[0] not in "^@>"]
    page, floor = pages[number], 0
    for p in pieces:
        if p[0] == ">":
            hits = [h for h in page.find(p[1:]) if h[1] >= floor]
            if not hits:
                return exact, None, [f"heading not found: {p[1:]}"]
            floor = hits[0][1] - 2  # the first label may stand on the line of the heading
            exact.append(hits[0][4])

    for p in free:
        other = re.match(r"\^p(\d+):", p)
        where = pages[int(other[1])] if other else page
        words = p[other.end():] if other else p[1:]
        hits = where.find(words)
        if hits:
            exact.append((f"[PDF page {other[1]}] " if other else "") + hits[0][4])
        else:
            bad.append(f"not on the page: {words}")

    label = None
    if len(main) > 1:
        hits = [h for h in page.find(main[0]) if h[1] >= floor]
        if len(hits) <= nth:
            return exact, None, bad + [f"label not found: {main[0]}"]
        label = hits[nth]
        exact.append(label[4])
    for piece in main[1:] or main[:1]:
        turn = re.match(r"#(\d+) ", piece)
        words = piece[turn.end():] if turn else piece
        hits = [h for h in page.find(words) if label or h[1] >= floor]
        if label:
            hits = [h for h in hits if h[1] <= label[3] + gap and h[3] >= label[1] - gap and h[:4] != label[:4]]
            near = min((abs(h[1] + h[3] - label[1] - label[3]) for h in hits), default=0)
            if turn:  # only the ones on the same line, from left to right
                hits = sorted((h for h in hits if abs(h[1] + h[3] - label[1] - label[3]) < near + 6), key=lambda h: h[0])
                hits = hits[int(turn[1]) - 1:int(turn[1])]
        for head in heads:
            tops = page.find(head)
            if not tops:
                bad.append(f"column header not found: {head}")
            hits = [h for h in hits if any(h[0] < t[2] and h[2] > t[0] and t[1] < h[3] for t in tops)]
        if not hits:
            bad.append(f"not on this line or column: {words}")
            continue
        box = min(hits, key=lambda h: abs(h[1] + h[3] - label[1] - label[3])) if label else hits[0]
        exact.append(box[4])
    return exact, box, bad


# ---------- Numbers in the text ----------

SIGNS = {"rs": "PKR", "pkr": "PKR", "usd": "USD", "us$": "USD", "$": "USD", "gbp": "GBP", "eur": "EUR", "euro": "EUR",
         "aed": "AED", "sar": "SAR", "cny": "CNY", "jpy": "JPY"}


def numbers_in(text):
    """[(currency or None, number)]. '5 million' and '500k' are also given in full."""
    out = []
    for sign, n, scale in re.findall(
            r"(?:(us\s?\$|usd|\$|rs|pkr|gbp|euro|eur|aed|sar|cny|jpy)[\s.]*)?(\d[\d,]*(?:\.\d+)?)(\s?(?:million|m|k)\b)?",
            clean(text).lower().replace("..", ".")):
        value = float(n.replace(",", ""))
        currency = SIGNS.get(sign.replace(" ", ""))
        out.append((currency, value))
        if scale:
            out.append((currency, value * (1000 if scale.strip() == "k" else 1_000_000)))
    return out


FREE = r"\b(nil|free\d?|waived|no\s+(service\s+)?charges?|zero|complimentary|100% waiver|exempt(ed)?|without charges|not be recovered)\b"
WORDS = {"free": FREE, "at_actual": r"\bactual\b", "not_offered": r"(n/a|\bnot allowed\b|\bnot applicable\b|\bno supplementary card option\b)"}


DISCOUNT = re.compile(r"This is the amount after a (\d+)% discount on the list fee of Rs\. ([\d,.]*\d) \(PDF page \d+\)")


def problems(r):
    """What does not fit between the numbers of a row and its words."""
    text, bad = r["evidence"] or "", []
    found = numbers_in(text)
    percents = {float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)}
    if r["percent"] is not None and (r["percent"] not in percents or re.search(r"(?i)discount|waive", text)):
        bad.append("percent is not a fee rate of the evidence")  # a discount is never a percent
    off = DISCOUNT.search(r["condition_note"] or "")
    if off:  # the amount is worked out: list fee and discount are both in the evidence
        less, full = float(off[1]), float(off[2].replace(",", ""))
        if less not in percents or full not in {n for _, n in found} or r["fixed_amount"] != full * (100 - less) / 100:
            bad.append("the amount is not the list fee minus the discount of the evidence")
    for f in AMOUNTS if not off else ():
        if r[f] is not None and not any(n == r[f] and (c or "PKR") == r["currency"] for c, n in found) and not (
                r["currency"] != "PKR" and re.search(rf"{r['currency'][:3]}", text, re.I) and r[f] in {n for _, n in found}):
            bad.append(f"{f} not in evidence with this currency")
    if r["waiver_balance"] is not None and r["waiver_balance"] not in {n for _, n in found}:
        bad.append("waiver_balance not in evidence")
    if r["status"] == "charged":
        if (r["percent"] is None) == (r["fixed_amount"] is None):
            bad.append("charged needs a percent or a fixed amount, not both")
    else:
        if r["percent"] is not None or any(r[f] is not None for f in AMOUNTS):
            bad.append(f"{r['status']} with a number")
        if r["status"] == "not_found":  # a discount on a fee that the PDF does not give
            if not re.search(r"\d% (waiver|discount)", text, re.I):
                bad.append("not_found with a page needs a discount in the evidence")
        elif not re.search(WORDS[r["status"]], text, re.I) and not (
                r["status"] == "free" and re.search(r"(?i)\(other\b.{0,14}\bthan (the )?regular", text)):  # only the others are charged
            bad.append(f"{r['status']} does not fit the text")
    return bad


def fee_values(fee):
    """'free', 'actual', 'no', 'unknown', '35', 'USD 5', '50%' -> columns."""
    if fee in ("free", "actual", "no", "unknown"):
        return {"status": {"free": "free", "actual": "at_actual", "no": "not_offered", "unknown": "not_found"}[fee]}
    if fee.endswith("%"):
        return {"status": "charged", "percent": float(fee[:-1])}
    currency, _, amount = fee.rpartition(" ")
    return {"status": "charged", "fixed_amount": float(amount.replace(",", "")), "currency": currency or "PKR"}


# ---------- Tax ----------

def tax_of(bank, line, page, status, box, evidence, said):
    """Only if tax is extra, never a tax rate. said = 'incl' if the line says that tax is in the fee.
    said = 'yes' or 'no' (HBL): one FED/ST cell stands for many lines, a person read which one."""
    if status in ("free", "not_offered", "not_found"):
        return None, None, None
    if said == "incl":
        ok = re.search(r"(?i)\b(inclusive|including|include)\b", evidence)
        return True, f"Tax is already in the fee. (PDF page {page.number})", None if ok else "PDF does not say tax included"
    if bank != "HBL":
        text, number, _ = TAX[bank, line]
        return False, f"{text} (PDF page {number})", None
    # HBL: the last mark in the FED/ST column that is not below the charge
    marks = [(w[1], w[4]) for w in page.words if HBL_FED[0] <= w[0] < HBL_FED[1]
             and re.fullmatch(r"YES|NO|-|Isb-N", w[4]) and w[1] <= box[1] + 5]
    mark = max(marks)[1] if marks else None
    if said in ("yes", "no"):
        mark = said.upper()
        if not any(w[4] == mark and HBL_FED[0] <= w[0] < HBL_FED[1] and abs(w[1] - box[1]) < 40 for w in page.words):
            return None, None, f"no {mark} near this line in the FED/ST column"
    if mark == "YES":
        return False, f"FED/ST is extra. (PDF page {page.number})", None
    if mark == "NO":
        return None, f"FED/ST does not apply to this charge. (PDF page {page.number})", None
    if mark == "Isb-N":
        return False, ("FED/ST is extra in Sindh, Punjab, Balochistan and KPK, not in Islamabad, AJK and "
                       f"Gilgit-Baltistan. (PDF page {page.number})"), None
    if mark == "-":
        return None, f"The PDF does not say if FED/ST is added to this charge. (PDF page {page.number})", None
    return None, None, f"no YES or NO in the FED/ST column ({mark})"


def prove_tax(bank, pages):
    for (code, _), (_, number, proof) in TAX.items():
        if code == bank and not pages[number].find(proof) and squash(proof) not in squash(pages[number].text):
            raise SystemExit(f"{bank}: tax rule not found on PDF page {number}: {proof}")


# ---------- Build the rows ----------

def open_pages(bank):
    with pymupdf.open(PDFS / BANKS[bank]["file"]) as doc:
        pages = {}
        for n, p in enumerate(doc, 1):
            pages[n] = Page(p)
            pages[n].number = n
    return pages


def line_of(bank, page):
    return ISL if bank == "MEEZAN" or (bank == "UBL" and page >= 60) else CON


def build(bank, pages):
    from pipeline.rows.banks_partA_rows import CORE, CORE_OF_BANK, WHY, rows_of  # the answers

    prove_tax(bank, pages)
    out = []
    for a in rows_of(bank):
        row = dict.fromkeys(COLUMNS)
        line = line_of(bank, a["page"])
        row.update(bank_code=bank, category_code=a["category"], product_line=line, account_type=a["account"],
                   bank_product_name=a["product"], card_type=a["card_type"], card_name=a["card"],
                   service_name=a["service"], is_up_to=a["up_to"], currency="PKR", frequency=a["frequency"],
                   waiver_balance=a["balance"], condition_note=a["note"], pdf_page=a["page"],
                   printed_page=str(a["page"] - BANKS[bank]["offset"]), block=f"{bank.lower()}_p{a['page']}",
                   review_note=a["review"], is_checked=False, filled_by=FILLED_BY)
        row.update(fee_values(a["fee"]))
        if a["source"].startswith("image:"):  # no words to find on this page
            drawn = (bank, a["page"]) in IMAGE_PAGES and len(pages[a["page"]].text) < 150
            exact, box, bad = [a["source"][6:]], None, [] if drawn else ["image: is only for a page without text"]
        else:
            exact, box, bad = locate(pages, a["page"], a["source"], a["nth"], a["gap"])
        if a["base"]:  # the list fee, proved in the same way
            b = a["base"]
            more, _, wrong = locate(pages, b["page"], b["source"], b["nth"], b["gap"])
            exact += [m if b["page"] == a["page"] or m.startswith("[PDF page") else f"[PDF page {b['page']}] {m}" for m in more]
            bad += wrong
        row["evidence"] = row["original_text"] = ": ".join(exact)
        if box or bank != "HBL":
            row["tax_included"], row["tax_note"], wrong = tax_of(
                bank, line, pages[a["page"]], row["status"], box, row["evidence"], a["tax"])
            bad += [wrong] if wrong else []
        row["problem"] = "; ".join(bad + problems(row)) or None
        out.append(row)

    for line in sorted({line_of(bank, n) for n in ([50, 70] if bank == "UBL" else [1])}):
        for service, category in {**CORE, **CORE_OF_BANK.get(bank, {})}.items():
            if not any(r["service_name"] == service and r["product_line"] == line and not r["account_type"] for r in out):
                row = dict.fromkeys(COLUMNS)
                why = WHY.get((bank, line, service)) or WHY.get((bank, service))
                row.update(bank_code=bank, category_code=category, product_line=line, service_name=service,
                           status="not_found", is_up_to=False, currency="PKR", is_checked=False, filled_by=FILLED_BY,
                           card_type="debit" if category == "card" else None,
                           card_name="All cards" if category == "card" else None,
                           condition_note="The PDF does not give this fee for normal accounts. "
                                          "This does not mean it is free.",
                           review_note="; ".join(filter(None, ["not in the PDF", why])))
                out.append(row)
    return out


def save(rows):
    order = list(BANKS)
    rows.sort(key=lambda r: order.index(r["bank_code"]))  # keeps the order inside a bank
    for i, r in enumerate(rows, 1):
        r["id"] = i
    JSON_FILE.write_text(json.dumps({"source_files": {b: BANKS[b]["file"] for b in order}, "rows": rows},
                                    indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        with CSV_FILE.open("w", newline="", encoding="utf-8-sig") as f:  # opens well in Excel
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except PermissionError:
        print("CSV not saved: close it in Excel and run again.")


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--bank", choices=list(BANKS), help="only this bank")
    args.add_argument("--overwrite", action="store_true", help="replace rows fixed or confirmed by hand")
    args = args.parse_args()
    banks = [args.bank] if args.bank else list(BANKS)

    old = load_json(JSON_FILE, {"rows": []})["rows"]
    if not args.overwrite and any((r.get("fix_note") or r.get("is_checked")) and r["bank_code"] in banks for r in old):
        sys.exit("structured_banks_partA.json has rows fixed or confirmed by hand. "
                 "Use --overwrite only if you want to lose them.")
    for bank in banks:
        new = build(bank, open_pages(bank))
        old = [r for r in old if r["bank_code"] != bank] + new
        broken = [r for r in new if r["problem"]]
        print(f"{bank}: {len(new)} rows, {len(broken)} with a problem.")
        for r in broken:
            print(f"   p{r['pdf_page']} {r['service_name']} {r['card_name'] or ''} {r['fixed_amount'] or r['status']}: "
                  f"{r['problem']}")
        for page in {r["pdf_page"] for r in new if r["pdf_page"]}:
            image = PAGES / f"partA_{bank}_p{page}.png"
            if not image.exists():
                with pymupdf.open(PDFS / BANKS[bank]["file"]) as doc:
                    doc[page - 1].get_pixmap(dpi=150).save(image)
    save(old)
    print(f"Saved {JSON_FILE.relative_to(ROOT)} with {len(old)} rows.")


if __name__ == "__main__":
    main()
