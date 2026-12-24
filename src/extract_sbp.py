"""Bankora Phase 1: SBP Framework PDF -> structured_sbp.json

Run from the bankora folder:
    python src/extract_sbp.py --blocks   # only cut the PDF, no LLM
    python src/extract_sbp.py            # full run
    python src/extract_sbp.py --fresh    # ignore saved answers, ask again
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Literal

import pymupdf
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "data/raw_pdfs/BPRD-2026-CL9-Consolidated-Customer-Onboarding-Framework.pdf"
OUT = ROOT / "data/extracted"
BLOCKS_FILE = OUT / "pages/sbp_blocks.md"
CACHE = OUT / "pages/sbp_answers"
JSON_FILE = OUT / "structured_sbp.json"
CSV_FILE = OUT / "structured_sbp.csv"

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
TOKENS_PER_MINUTE = 7500  # Groq free limit is 8000
PRINTED_OFFSET = 2        # PDF page 3 is printed page 1

ACCOUNTS = {  # Annex D row number -> our fixed code
    "1": "branchless", "2": "asaan", "3": "sohni_dharti", "4": "freelancer",
    "5": "roshan_digital", "6": "nran", "7": "roshan_business",
}
ENTITIES = {  # Annex C row number -> our fixed code
    "1": "sole_proprietor", "2": "small_business_freelancer", "3": "partnership",
    "4": "llp", "5": "limited_company", "6": "foreign_company_office",
    "7": "trust_club_society", "8": "ngo_npo_charity",
}


# ---------- What the LLM must return ----------

class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["document", "limit", "eligibility", "process"]
    group_label: str = Field(description="Short snake_case name of the list or topic")
    need: Literal["any_one", "all"] | None = Field(
        description="Only for kind=document: any_one if one paper of the group is enough, all if every one is needed")
    text: str = Field(description="One fact in short plain English")
    amount: float | None = Field(description="Only for kind=limit with a number, else null")
    currency: Literal["PKR", "USD"] | None
    period: Literal["day", "month", "balance"] | None = Field(
        description="day or month for a flow limit, balance for a maximum balance")
    limit_on: Literal["credit", "debit", "credit_and_debit", "max_balance",
                      "cash_withdrawal", "remittance_in", "other"] | None
    exception_note: str | None = Field(description="Exception or condition from the source, else null")
    evidence: str = Field(description="Exact words copied from the source, in one unbroken piece")


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rows: list[Row]


RULES = """You turn State Bank of Pakistan account opening rules into data rows.
Use only the SOURCE. Never add outside knowledge. Never guess.

Rules:
1. One row = one fact. One paper = one row. One amount = one row.
2. kind: document = paper or declaration the customer gives. limit = money limit or \
restriction on use. eligibility = who can open. process = steps, checks or time.
3. Papers in the same list share one group_label and one need value. \
"Any one of the following" or "OR" means any_one. "All of the following" means all. \
A paper outside any list is need=all.
4. Money: /D is day, /M is month, "Max Credit Balance" is period=balance and \
limit_on=max_balance. "Credit/Debit (limits applicable separately)" is limit_on=credit_and_debit.
5. A limit with no number still gets a row, with amount null.
6. evidence must be copied word for word from the SOURCE, at most 40 words, one unbroken piece, no "...". \
For a money limit it must hold the amount.
7. Put footnote or note exceptions in exception_note of the row they change.
8. Skip duties of the bank that a customer does not need to know."""


# ---------- Cut the PDF into small blocks ----------

def clean(text):
    text = (text or "").replace("\uf0b7", "- ").replace("\u00ad", "")
    return re.sub(r"\s+", " ", text).strip()


def between(text, start, end):
    """Text from start up to end. Stops if the PDF layout changed."""
    i = text.find(start)
    j = text.find(end, i + len(start)) if end else len(text)
    if i < 0 or j < 0:
        raise SystemExit(f"PDF layout changed: cannot find '{start}' or '{end}'")
    return text[i:j].strip()


def table_rows(doc, pages):
    """All table rows as (pdf_page, [non-empty cells by column])."""
    for page in pages:
        for table in doc[page - 1].find_tables().tables:
            for row in table.extract():
                yield page, [clean(c) for c in row]


def block(name, parts, account=None, customer=None, hint=""):
    return {"name": name, "account_type": account, "customer_type": customer,
            "hint": hint, "parts": [(p, t) for p, t in parts if t]}


def make_blocks(doc):
    text = {n: clean(doc[n - 1].get_text()) for n in range(1, len(doc) + 1)}
    blocks = []

    # Table A: what every person gives (PDF pages 4-5)
    blocks.append(block("table_a_person", [
        (4, between(text[4], "D. Account/Wallet Opening for Natural Persons", None)),
        (5, between(text[5], "Table-A", "2. Furthermore")),
    ], customer="individual", hint="Information items (name, date of birth ...) go in one row per "
        "topic with kind=process and group_label=information_asked. Papers are kind=document. "
        "Say in exception_note when a paper is only for a special case."))

    # Sections F, I, J: ID check, time, help
    blocks.append(block("section_f_identity", [
        (7, between(text[7], "F. Verification of Identity", None)),
        (8, between(text[8], "vi. For digital onboarding", "2. Verification of Documents")),
    ], customer="any", hint="kind=process. Keep who it is for in the text."))
    blocks.append(block("section_i_j_time", [
        (9, between(text[9], "I. Turn-Around-Time", "K. Security")),
    ], customer="any", hint="kind=process. Keep only what a customer can expect. "
        "One row for individual decision time, one row for entity decision time."))

    # Annex B: job and income proof
    rows = [cells for _, cells in table_rows(doc, [13])]
    head = next(i for i, c in enumerate(rows) if c[0].startswith("Proof of Business"))
    titles, lists = rows[head], rows[head + 1]
    for customer, a, b in (("self_employed_or_not_working", 0, 2), ("salaried_or_retired", 4, 5)):
        blocks.append(block(f"annex_b_{customer}", [
            (13, f"{titles[a]}: {lists[a]}"), (13, f"{titles[b]}: {lists[b]}")],
            customer=customer,
            hint="Two lists. Use group_label proof_of_work and source_of_income."))
    blocks.append(block("annex_b_other", [
        (13, between(text[13], "Miscellaneous/ Others", None)), (14, text[14])],
        customer="individual",
        hint="Other income sources are need=any_one, group_label=other_income_source. "
             "Self-declaration rules are kind=document, group_label=self_declaration."))

    # Annex C and D: one block per customer type / account type
    def grouped(pages, name_col, codes):
        found, current = {}, None
        for page, cells in table_rows(doc, pages):
            number = cells[0].strip(") ")
            if number in codes and cells[name_col]:
                current = number
                found[current] = []
            elif cells[0].startswith(("Sr", "Authorized", "Banks/")) or (
                    number == "" and "Sr." in cells[1]):
                continue  # header row
            if current and any(cells):
                found[current].append((page, cells))
        if set(found) != set(codes):
            raise SystemExit(f"PDF layout changed: rows {sorted(found)} found, {sorted(codes)} expected")
        return found

    notes_c = between(text[15], "10 In case of Non-resident", None)
    for number, parts in grouped([15, 16, 17], 3, ENTITIES).items():
        cut = [(p, f"{c[3]} {c[4]}".strip()) for p, c in parts]
        if number in ("1", "2"):
            cut.append((15, between(notes_c, "12 The requirement of obtaining NTN", "13 The")))
        blocks.append(block(f"annex_c_{ENTITIES[number]}", cut, customer=ENTITIES[number],
            hint="Every row is kind=document. Use group_label identity for ID papers and "
                 "business_papers for the list. Use the NTN footnote only as exception_note."))

    shared = []
    for number, parts in grouped([18, 19, 20, 21], 1, ACCOUNTS).items():
        code = ACCOUNTS[number]
        cut = []
        for col, label in ((1, "Account"), (4, "Eligible customer"),
                           (5, "Features and requirements"), (6, "Limits")):
            cells = [(page, c[col]) for page, c in parts if c[col]]
            if col == 4:  # rows 5 and 6 share one merged cell in the PDF
                cells = cells or shared
                shared = cells
            cut += [(page, value if i else f"{label}: {value}")  # a cell can run to the next page
                    for i, (page, value) in enumerate(cells)]
        if number == "1":
            cut.append((18, "Footnotes: " + between(text[18], "15 No per day", None)))
            cut.append((21, "Note: " + between(text[21], "3. One individual", "4. Facilitate")))
        if number == "2":
            cut.append((21, "Notes: " + between(text[21], "2. Following exceptions", "5. For SBP REs")))
        blocks.append(block(f"annex_d_{code}", cut, account=code, customer="any",
            hint="Cover who can open, papers, features and every limit."
                 + {"5": " Skip the NRAN line of the eligible list, it is another account.",
                    "6": " Skip the FCVA and NRVA lines of the eligible list, they are another account.",
                    }.get(number, "")))
    return blocks


# ---------- Ask the LLM ----------

def source_of(b):
    return "\n".join(t for _, t in b["parts"])


def ask(llm, b, fresh):
    prompt = (f"ACCOUNT TYPE: {b['account_type'] or 'not about one account type'}\n"
              f"CUSTOMER TYPE: {b['customer_type']}\nHINT: {b['hint']}\n\nSOURCE:\n{source_of(b)}")
    key = hashlib.sha256((MODEL + RULES + prompt).encode()).hexdigest()[:12]
    saved = CACHE / f"{b['name']}_{key}.json"
    if saved.exists() and not fresh:
        return Answer.model_validate_json(saved.read_text(encoding="utf-8")).rows, 0

    error = None
    for _ in range(3):
        try:
            result = llm.invoke([("system", RULES), ("human", prompt)])
        except Exception as err:
            if getattr(err, "status_code", None) != 400:  # bad key, daily limit ...
                raise
            error = err
            time.sleep(20)
            continue
        if result["parsed"] and result["parsed"].rows:
            saved.write_text(result["parsed"].model_dump_json(indent=1), encoding="utf-8")
            used = (result["raw"].usage_metadata or {}).get("total_tokens", 4000)
            return result["parsed"].rows, used
        error = result["parsing_error"] or "empty answer"
        time.sleep(20)
    raise RuntimeError(f"{b['name']}: no valid answer after 3 tries: {error}")


# ---------- Check each row against the PDF ----------

def squash(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def problems(row, b):
    """Find the page and list what looks wrong."""
    proof, bad, page = squash(row.evidence), [], None
    start = squash(source_of(b)).find(proof) if len(proof) >= 5 else -1
    if start < 0:
        bad.append("evidence not found in PDF")
    else:
        end = 0
        for p, t in b["parts"]:
            end += len(squash(t))
            if start < end:
                page = p
                break
    if row.amount is not None:
        numbers = {n.replace(",", "") for n in re.findall(r"\d[\d,]*", row.evidence)}
        if str(int(row.amount)) not in numbers:
            bad.append("amount not in evidence")
        if row.kind != "limit" or not (row.currency and row.period and row.limit_on):
            bad.append("limit row is missing currency, period or limit_on")
    if row.kind == "document" and row.need is None:
        bad.append("document row has no any_one/all")
    return page or b["parts"][0][0], bad


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--blocks", action="store_true")
    args.add_argument("--fresh", action="store_true")
    args.add_argument("--overwrite", action="store_true", help="replace a file fixed by hand")
    args = args.parse_args()

    if not PDF.exists():
        sys.exit(f"PDF not found: {PDF}")
    CACHE.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(PDF) as doc:
        blocks = make_blocks(doc)

    BLOCKS_FILE.write_text("\n\n".join(
        f"## {b['name']} (PDF pages {sorted({p for p, _ in b['parts']})})\n\n{source_of(b)}"
        for b in blocks), encoding="utf-8")
    print(f"{len(blocks)} blocks cut. See {BLOCKS_FILE.relative_to(ROOT)}")
    if args.blocks:
        return

    if JSON_FILE.exists() and not args.overwrite and any(
            r.get("fix_note") for r in json.loads(JSON_FILE.read_text(encoding="utf-8"))["rows"]):
        sys.exit("structured_sbp.json has hand fixes. Use --overwrite only if you want to lose them.")

    load_dotenv(ROOT / ".env")
    if not os.getenv("GROQ_API_KEY"):
        sys.exit("GROQ_API_KEY is missing in .env")
    from langchain_groq import ChatGroq
    llm = ChatGroq(model=MODEL, temperature=0, max_tokens=4500, max_retries=5,
                   reasoning_effort="low").with_structured_output(
        Answer, method="json_schema", strict=True, include_raw=True)

    final = []
    for i, b in enumerate(blocks, 1):
        try:
            rows, used = ask(llm, b, args.fresh)
        except Exception as err:
            sys.exit(f"\nStopped at {b['name']}: {type(err).__name__}: {str(err)[:400]}\n"
                     "Finished blocks are saved. Run the same command again to go on.")
        flagged = 0
        for row in rows:
            page, bad = problems(row, b)
            flagged += bool(bad)
            data = row.model_dump()
            limit_on = data.pop("limit_on")
            if row.kind == "limit" and limit_on:
                data["group_label"] = limit_on
            if row.kind != "document":
                data["need"] = None
            final.append({"id": len(final) + 1, "block": b["name"],
                          "account_type": b["account_type"], "customer_type": b["customer_type"],
                          **data, "pdf_page": page, "printed_page": str(page - PRINTED_OFFSET),
                          "problem": "; ".join(bad) or None, "is_checked": False})
        print(f"[{i:2}/{len(blocks)}] {b['name']:<40} {len(rows):>3} rows"
              + (f", {flagged} to look at" if flagged else ""), flush=True)
        if used and i < len(blocks):
            time.sleep(used / TOKENS_PER_MINUTE * 60)

    JSON_FILE.write_text(json.dumps({
        "source_file": PDF.name, "model": MODEL, "rows": final}, indent=2, ensure_ascii=False),
        encoding="utf-8")
    try:
        with CSV_FILE.open("w", newline="", encoding="utf-8-sig") as f:  # opens well in Excel
            writer = csv.DictWriter(f, fieldnames=list(final[0]))
            writer.writeheader()
            writer.writerows(final)
    except PermissionError:
        print("CSV not saved: close it in Excel and run again.")
    print(f"\n{len(final)} rows, {sum(bool(r['problem']) for r in final)} to look at."
          f"\nSaved {JSON_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
