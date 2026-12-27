"""Draws 150 fees for the check by hand and writes evaluation/fee_check.csv. Opens no database and calls no model.

    python evaluation/make_fee_check.py          # refuses if fee_check.csv exists, because it can hold your answers
    python evaluation/make_fee_check.py --key    # prints the same 150 with fee group, JSON file, row id and weight, for the scoring

The rows come from the JSON files that were loaded into fee_item. At least 2 fees from each bank and fee group, the others in proportion to its size.
"""
import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evaluation/fee_check.csv"
SEED, SIZE, LEAST = 2027, 150, 2
PDF = {"HBL": "HBL-Conventional-2027.pdf", "UBL": "UBL-2027.pdf", "MCB": "MCB-Conventional-2027.pdf", "ABL": "Allied-Conventional-2027.pdf", "MEEZAN": "Meezan-2027.pdf"}
NAME = {"ABL": "Allied", "MEEZAN": "Meezan"}
GROUPS = ("card", "upkeep", "transfer_atm", "penalty", "pay_abroad", "remittance")
STATUS = {"free": "Free", "at_actual": "At actual cost", "not_offered": "Not offered", "not_found": "Not found in the PDF"}


def rows():
    for part in ("g1", "g2", "partA", "partB"):
        file = f"structured_banks_{part}.json"
        for row in json.loads((ROOT / "data/extracted" / file).read_text(encoding="utf-8"))["rows"]:
            yield {**row, "file": file}


def sample():
    """[(row, how many fees of the database it stands for)]"""
    cells = {(bank, group): [] for bank in PDF for group in GROUPS}
    for row in rows():
        cells[row["bank_code"], row["category_code"]].append(row)
    total, spare = sum(map(len, cells.values())), SIZE - LEAST * len(cells)
    share = {cell: spare * len(found) / total for cell, found in cells.items()}
    take = {cell: LEAST + int(share[cell]) for cell in cells}
    for cell in sorted(cells, key=lambda c: int(share[c]) - share[c])[:SIZE - sum(take.values())]:
        take[cell] += 1
    dice = random.Random(SEED)
    drawn = [(row, len(cells[cell]) / take[cell]) for cell in cells for row in dice.sample(sorted(cells[cell], key=lambda r: (r["file"], r["id"])), take[cell])]
    return sorted(drawn, key=lambda d: (list(PDF).index(d[0]["bank_code"]), d[0]["pdf_page"] or 999, d[0]["file"], d[0]["id"]))


def number(value):
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def service(row):
    of = dict.fromkeys(filter(None, (row.get("card_name"), row.get("bank_product_name"))))
    line = "Islamic" if row["product_line"] == "islamic" else "conventional"
    kind = f"{row['card_type']} card" if row.get("card_type") else None
    return " | ".join(filter(None, [row["service_name"], *of, kind, line]))


def value(row):
    money = row["currency"]
    if row["status"] == "charged":
        text = " + ".join(filter(None, [row["percent"] is not None and f"{number(row['percent'])}%", row["fixed_amount"] is not None and f"{money} {number(row['fixed_amount'])}"]))
        text = ("up to " if row["is_up_to"] else "") + text
        text += "".join(f", {word} {money} {number(row[key])}" for word, key in (("minimum", "min_amount"), ("maximum", "max_amount")) if row[key] is not None)
    else:
        text = STATUS[row["status"]]
    if row["frequency"] and row["frequency"] != "none" and row["status"] != "not_found":
        text += f", {row['frequency'].replace('_', ' ')}"
    if row["status"] == "charged" and row["tax_included"] is not None:
        text += ", tax included" if row["tax_included"] else ", tax extra"
    if row.get("waiver_balance") is not None:
        text += f". Balance for the waiver: {money} {number(row['waiver_balance'])}"
    if row["condition_note"] and row["status"] != "not_found":
        text += f". Condition: {row['condition_note']}"
    return text


def main():
    drawn = sample()
    if "--key" in sys.argv:
        for n, (row, weight) in enumerate(drawn, 1):
            print(n, row["bank_code"], row["category_code"], row["file"], row["id"], f"{weight:.2f}", sep="\t")
        return
    with OUT.open("x", encoding="utf-8-sig", newline="") as f:
        sheet = csv.writer(f)
        sheet.writerow(["bank", "service", "value in database", "PDF file", "page", "correct (Y/N)", "note"])
        for row, _ in drawn:
            sheet.writerow([NAME.get(row["bank_code"], row["bank_code"]), service(row), value(row), PDF[row["bank_code"]], row["pdf_page"] or "none given", "", ""])
    print(OUT.name, len(drawn))


if __name__ == "__main__":
    main()
