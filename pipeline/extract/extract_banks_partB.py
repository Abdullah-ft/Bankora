"""Bankora Phase 1, Part B: groups 6 (transfer_atm) and 7 (penalty), 5 bank PDFs -> structured_banks_partB.json

Run from the bankora folder:
    python -m pipeline.extract.extract_banks_partB               # all banks, no API, always the same result
    python -m pipeline.extract.extract_banks_partB --bank HBL    # one bank, other banks stay as they are

Same method as Part A: Claude Code read the pages and wrote every row in banks_partB_rows.py, no LLM API is used.
This program proves the rows by the position of their words on the PDF page. A row that cannot be proved gets a
text in the column "problem". How the words of a row are written is explained in extract_banks_partA.py.
"""
import argparse
import csv
import json
import re
import sys

import pymupdf

from pipeline.extract.extract_banks_partA import (AMOUNTS, BANKS, COLUMNS, CON, FILLED_BY, ISL, OUT, PAGES, PDFS, ROOT, WORDS, fee_values, line_of,
                                                  load_json, locate, numbers_in, open_pages, prove_tax, tax_of)

JSON_FILE = OUT / "structured_banks_partB.json"
CSV_FILE = OUT / "structured_banks_partB.csv"

DISCOUNT = re.compile(r"This is the amount after a (\d+)% discount on the list fee of ([\d.]+%|Rs\. [\d,.]*\d)"
                      r"(?: with a minimum of Rs\. ([\d,.]*\d))?(?: (?:with|and) a maximum of Rs\. ([\d,.]*\d))? \(PDF page \d+\)")
LOWEST = r"(?i)\bmin(imum)?\b"
HIGHEST = r"(?i)\bmax(imum)?\b|whichever is (lower|less)|not (to )?exceed|\bor Rs\. ?200\b"
NAMES = {"USD": r"US ?\$|USD", "EUR": "EUR"}
UP_TO = r"(?i)\bup ?to\b|not to exceed|\bexceed 0"


def number(text):
    return float(re.sub(r"Rs\.|[ ,%]", "", text)) if text else None


def problems(r):
    """What does not fit between the numbers of a row and its words."""
    text, bad = r["evidence"] or "", []
    found = numbers_in(text)
    plain = {n for _, n in found}
    percents = {float(n) for n in re.findall(r"(\d*\.?\d+)\s*%", text)}
    off = DISCOUNT.search(r["condition_note"] or "")
    if off:  # the amounts are worked out: list fee and discount are both in the evidence
        less = float(off[1])
        full = {"percent" if "%" in off[2] else "fixed_amount": number(off[2]), "min_amount": number(off[3]), "max_amount": number(off[4])}
        if less not in percents:
            bad.append("the discount is not in the evidence")
        for f in ("percent", *AMOUNTS):
            want = full.get(f)
            if want is not None and want not in (percents if f == "percent" else plain):
                bad.append(f"the list fee ({f}) is not in the evidence")
            if (want is None) != (r[f] is None) or (want is not None and abs(r[f] - want * (100 - less) / 100) > 1e-9):
                bad.append(f"{f} is not the list fee minus the discount")
    else:
        if r["percent"] is not None and (r["percent"] not in percents or re.search(r"(?i)discount|waiver", text)):
            bad.append("percent is not a fee rate of the evidence")  # a discount is never a percent
        for f in AMOUNTS:
            if r[f] is not None and not any(n == r[f] and (c or "PKR") == r["currency"] for c, n in found) and not (
                    r["currency"] != "PKR" and re.search(NAMES.get(r["currency"], r["currency"]), text, re.I) and r[f] in plain):
                bad.append(f"{f} not in evidence with this currency")
    if r["min_amount"] is not None and not re.search(LOWEST, text):
        bad.append("the evidence does not say minimum")
    if r["max_amount"] is not None and not re.search(HIGHEST, text):
        bad.append("the evidence does not say maximum or whichever is lower")
    if (r["min_amount"] is not None or r["max_amount"] is not None) and r["percent"] is None:
        bad.append("minimum or maximum without a percent")
    if r["is_up_to"] and not re.search(UP_TO, text):
        bad.append("the evidence does not say up to")
    if r["waiver_balance"] is not None and r["waiver_balance"] not in plain:
        bad.append("waiver_balance not in evidence")
    if r["status"] == "charged":
        if (r["percent"] is None) == (r["fixed_amount"] is None):
            bad.append("charged needs a percent or a fixed amount, not both")
    else:
        if r["percent"] is not None or any(r[f] is not None for f in AMOUNTS):
            bad.append(f"{r['status']} with a number")
        if not re.search(WORDS[r["status"]] + (r"|\b(no charges?|exempted|no issuance charges|unlimited|waiver per month|not applicable (to|on)|100% discount)\b" if r["status"] == "free" else ""), text, re.I):
            bad.append(f"{r['status']} does not fit the text")
    return bad


def build(bank, pages):
    from pipeline.rows.banks_partB_rows import CORE, WHY, rows_of  # the answers

    prove_tax(bank, pages)
    out = []
    for a in rows_of(bank):
        row = dict.fromkeys(COLUMNS)
        line = line_of(bank, a["page"])
        row.update(bank_code=bank, category_code=a["category"], product_line=line, account_type=a["account"], bank_product_name=a["product"],
                   service_name=a["service"], is_up_to=a["up_to"], currency="PKR", frequency=a["frequency"], waiver_balance=a["balance"],
                   condition_note=a["note"], pdf_page=a["page"], printed_page=str(a["page"] - BANKS[bank]["offset"]),
                   block=f"{bank.lower()}_p{a['page']}", review_note=a["review"], is_checked=False, filled_by=FILLED_BY)
        row.update(fee_values(a["fee"]))
        for column, text in (("min_amount", a["lo"]), ("max_amount", a["hi"])):
            if text:
                limit = fee_values(text)
                row[column], row["currency"] = limit["fixed_amount"], limit["currency"]
        exact, box, bad = locate(pages, a["page"], a["source"], a["nth"], a["gap"])
        if a["base"]:  # the list fee, proved in the same way
            b = a["base"]
            more, _, wrong = locate(pages, b["page"], b["source"], b["nth"], b["gap"])
            exact += [m if b["page"] == a["page"] or m.startswith("[PDF page") else f"[PDF page {b['page']}] {m}" for m in more]
            bad += wrong
        if a["eye"]:
            exact.append(f"[read on the page image] {a['eye']}")
        row["evidence"] = row["original_text"] = ": ".join(exact)
        if box or bank != "HBL" or a["tax"]:
            row["tax_included"], row["tax_note"], wrong = tax_of(bank, line, pages[a["page"]], row["status"], box or (0, 0, 0, 0),
                                                                 row["evidence"], a["tax"])
            bad += [wrong] if wrong else []
        elif row["status"] == "charged":
            bad.append("no place for the fee on the page, so no tax answer")
        row["problem"] = "; ".join(bad + problems(row)) or None
        out.append(row)

    for line in sorted({line_of(bank, n) for n in ([50, 70] if bank == "UBL" else [1])}):
        for service, category in CORE.items():
            if not any(r["service_name"] == service and r["product_line"] == line and not r["account_type"] for r in out):
                row = dict.fromkeys(COLUMNS)
                why = WHY.get((bank, line, service)) or WHY.get((bank, service))
                row.update(bank_code=bank, category_code=category, product_line=line, service_name=service, status="not_found", is_up_to=False,
                           currency="PKR", is_checked=False, filled_by=FILLED_BY,
                           condition_note="The PDF does not give this fee for normal accounts. This does not mean it is free.",
                           review_note="; ".join(filter(None, ["not in the PDF", why])))
                out.append(row)
    return out


def save(rows):
    order = list(BANKS)
    rows.sort(key=lambda r: order.index(r["bank_code"]))  # keeps the order inside a bank
    for i, r in enumerate(rows, 1):
        r["id"] = i
    JSON_FILE.write_text(json.dumps({"source_files": {b: BANKS[b]["file"] for b in order}, "rows": rows}, indent=2, ensure_ascii=False),
                         encoding="utf-8")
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
        sys.exit("structured_banks_partB.json has rows fixed or confirmed by hand. Use --overwrite only if you want to lose them.")
    for bank in banks:
        new = build(bank, open_pages(bank))
        old = [r for r in old if r["bank_code"] != bank] + new
        broken = [r for r in new if r["problem"]]
        print(f"{bank}: {len(new)} rows, {len(broken)} with a problem.")
        for r in broken:
            print(f"   p{r['pdf_page']} {r['service_name']} / {r['bank_product_name'] or 'normal'} {r['fixed_amount'] or r['percent'] or r['status']}: {r['problem']}")
        with pymupdf.open(PDFS / BANKS[bank]["file"]) as doc:
            for page in {r["pdf_page"] for r in new if r["pdf_page"]}:
                image = PAGES / f"partB_{bank}_p{page}.png"
                if not image.exists():
                    doc[page - 1].get_pixmap(dpi=150).save(image)
    save(old)
    print(f"Saved {JSON_FILE.relative_to(ROOT)} with {len(old)} rows.")


if __name__ == "__main__":
    main()
