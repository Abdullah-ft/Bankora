"""Bankora Phase 2, step 1: check data/extracted/rag_chunks.json against the PDFs.

    python src/check_rag_chunks.py

The chunks were cut with PyMuPDF. This script reads the PDFs with another program
(pypdfium2) and does not use the spec, so one reading mistake cannot hide in both.
No LLM, no database, nothing is written.

A chunk line counts as "on its page" when all its characters are there, in order,
either as the PDF stores the text or as one row reads from left to right. Only spaces,
bullet signs and the cell sign "|" are ignored. For a table row, every cell must be on
the page and stand beside the tallest cell of its row.

Chunks with source = "image" come from a page that is drawn and has no text, so no program
can prove them. They are allowed only on the pages in IMAGE_PAGES, only while that page
really has no text, and they are printed in full for a person to compare with the page.
Such a chunk may also use pages with text; those lines are marked as proved.
Every other chunk gets the strict check.
"""
import copy
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

import pypdfium2

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data/extracted/rag_chunks.json"
SBP_TITLE = "SBP Consolidated Customer Onboarding Framework"
# document title: (bank, how a question names the bank, PDF)
DOCUMENTS = {
    SBP_TITLE: (None, None, "BPRD-2026-CL9-Consolidated-Customer-Onboarding-Framework.pdf"),
    "HBL Schedule of Bank Charges, Jan-Jun 2027": ("HBL", "HBL", "HBL-Conventional-2027.pdf"),
    "UBL Schedule of Charges, Jan-Jun 2027": ("UBL", "UBL", "UBL-2027.pdf"),
    "MCB Schedule of Charges, Jan-Jun 2027": ("MCB", "MCB", "MCB-Conventional-2027.pdf"),
    "Allied Bank Schedule of Charges, Jan-Jun 2027": ("ABL", "Allied", "Allied-Conventional-2027.pdf"),
    "Meezan Schedule of Service Charges, Jan-Jun 2027": ("MEEZAN", "Meezan", "Meezan-2027.pdf"),
}
FIELDS = ["id", "bank", "document", "pdf_page", "pdf_page_end", "section", "text", "question", "source"]
MCB_TITLE = "MCB Schedule of Charges, Jan-Jun 2027"
IMAGE_PAGES = {(MCB_TITLE, 22)}
BUNDLE = "Monthly Bundle Service Charge"  # the note about the accounts marked **
LITTLE_TEXT = 150  # characters; a page with less has no readable text layer
SAME = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\uf02a": "*",
        "\ufffe": "-", "\u2011": "-", "\u00ad": "-", "’": "'", "‘": "'", "“": '"', "”": '"'}
SAME.update({c: str(i) for i, c in enumerate("⁰¹²³⁴⁵⁶⁷⁸⁹")})
IGNORE = re.compile("[\\s|•\uf0b7\uf0a7\x00-\x1f]")
TAX = r"(?:filer|advance tax|withholding tax|with-holding tax|sales tax|excise duty|\bFED\b|\bPST\b)"
TAX_RATE = re.compile(rf"{TAX}[^.\n%]{{0,12}}\d[\d.]*\s?%|\d\s?%\s*(?:of\s+)?{TAX}", re.I)


def key(text):
    return IGNORE.sub("", "".join(SAME.get(c, c) for c in text))


@lru_cache(None)
def pdf(document):
    return pypdfium2.PdfDocument(ROOT / "data/raw_pdfs" / DOCUMENTS[document][2])


@lru_cache(None)
def page(document, number):
    """(raw text, stored text, text row by row, height on the page of each stored character)."""
    text = pdf(document)[number - 1].get_textpage()
    raw = text.get_text_range()
    stored, heights, seen = [], [], []
    for i in range(text.count_chars()):
        c = text.get_text_range(i, 1)
        k = key(c)
        if not k:
            continue
        left, bottom, right, top = text.get_charbox(i, loose=True)
        for one in k:
            stored.append(one)
            heights.append((bottom, top))
        seen.append(((bottom + top) / 2, left, k))
    by_row = ""
    for gap in (3, 5):  # 5 keeps a raised footnote number in the row it belongs to
        rows = []
        for middle, left, k in sorted(seen, key=lambda s: -s[0]):
            if rows and abs(rows[-1][0] - middle) <= gap:
                rows[-1][1].append((left, k))
            else:
                rows.append([middle, [(left, k)]])
        by_row += "\n".join("".join(k for _, k in sorted(row, key=lambda x: x[0])) for _, row in rows) + "\n"
    return raw, "".join(stored), by_row, heights


def spans(cell, stored, heights):
    """The heights between which each copy of the cell stands."""
    out = []
    for m in re.finditer(re.escape(cell), stored):
        h = heights[m.start():m.end()]
        out.append((min(b for b, _ in h), max(t for _, t in h)))
    return out


def on_page(line, document, number):
    _, stored, by_row, heights = page(document, number)
    k = key(line)
    if k in stored or k in by_row:
        return True
    if "|" not in line:
        return False
    places = [spans(key(cell), stored, heights) for cell in line.split("|")]
    if not all(places):
        return False
    # The tallest cell is as high as the row, so every other cell must stand beside it.
    tallest = max(places, key=lambda p: max(t - b for b, t in p))
    return any(all(any(b < top and t > bottom for b, t in other) for other in places)
               for bottom, top in tallest)


def between(document, first_page, last_page, start, end):
    """The PDF lines from the line that starts with `start` up to the line that starts with `end`."""
    out, inside = [], False
    for n in range(first_page, last_page + 1):
        for line in page(document, n)[0].splitlines():
            if not inside and line.strip().startswith(start):
                inside = True
            elif inside and end and line.strip().startswith(end):
                return out
            if inside and line.strip():
                out.append((n, line.strip()))
    if not inside or end:
        raise SystemExit(f"FAIL  the check itself is broken: {start!r} to {end!r} not found")
    return out


# The SBP parts the user asked for, and the parts that must stay out.
def sbp_parts():
    wanted = (between(SBP_TITLE, 3, 8, "C. Account/Wallet Opening Process", "H. ")
              + between(SBP_TITLE, 8, 9, "I. Turn-Around-Time", "K. ")
              + between(SBP_TITLE, 13, 14, "1. A self-declaration", None)
              + between(SBP_TITLE, 15, 15, "10 In case of Non-resident", None)
              + between(SBP_TITLE, 17, 17, "1. In case of DNFBPs", None)
              + between(SBP_TITLE, 3, 3, "1 Limits and other instructions", None)
              + between(SBP_TITLE, 21, 21, "1. SBP REs shall inform", "5. "))
    unwanted = (between(SBP_TITLE, 3, 3, "A. Preamble", "C. Account/Wallet Opening Process")
                + between(SBP_TITLE, 8, 9, "H. ", "I. Turn-Around-Time")
                + between(SBP_TITLE, 9, 9, "K. ", None)
                + between(SBP_TITLE, 21, 21, "5. ", None))
    return wanted, unwanted


# Lines on the wanted SBP pages that are not text of a rule there: page numbers and table headings.
NOT_A_RULE = re.compile(r"^(Page \d+.*|\d+|\d+ \| ?P ?a ?g ?e|Table-[AB]|Annex ?- ?[A-D]|Information Documents and other requirements)$")


def check(chunks):
    """{name of the check: list of problems}"""
    bad = {}

    def rule(name, problems):
        bad[name] = list(problems)

    rule("every chunk has all fields", (
        c.get("id") for c in chunks
        if list(c) != FIELDS or not all(isinstance(c[f], str) and c[f].strip() for f in ("id", "section", "text", "question"))
        or c["source"] not in ("text", "image")))
    if any(bad.values()):
        return bad
    rule("the document is one of the 6 and has the right bank (null for SBP)", (
        c["id"] for c in chunks if c["document"] not in DOCUMENTS or DOCUMENTS[c["document"]][0] != c["bank"]))
    if any(bad.values()):
        return bad
    rule("every document has chunks", set(DOCUMENTS) - {c["document"] for c in chunks})
    rule("the page numbers exist, and a chunk is on 1 page or 2 pages in a row (the ** note: 18 to 22)", (
        c["id"] for c in chunks
        if not 1 <= c["pdf_page"] <= c["pdf_page_end"] <= min(
            c["pdf_page"] + (4 if c["source"] == "image" and BUNDLE in c["text"] else 1), len(pdf(c["document"])))))
    if any(bad.values()):
        return bad

    rule("only chunks of a page without text are marked source = image", (
        c["id"] for c in chunks if c["source"] == "image" and not (
            (c["document"], c["pdf_page_end"]) in IMAGE_PAGES
            and len(page(c["document"], c["pdf_page_end"])[1]) < LITTLE_TEXT
            and all(any(on_page(line, c["document"], n) for line in c["text"].split("\n"))
                    for n in range(c["pdf_page"], c["pdf_page_end"])))))
    marked = [(n, m[0]) for n in range(1, len(pdf(MCB_TITLE)) + 1) for line in page(MCB_TITLE, n)[0].splitlines()
              for m in [re.search(r"\*\*(MCB|Sohni)\b(?!.*Debit Card).*", line)] if m]
    marked += [(c["pdf_page_end"], c["text"].split("\n")[0]) for c in chunks if c["source"] == "image" and BUNDLE not in c["text"]]
    note = [c["text"].split("\n") for c in chunks if BUNDLE in c["text"]]
    listed = [key(line) for line in note[0][:-1]] if note else []
    rule(f"the ** note names every MCB account marked ** ({len({key(m) for _, m in marked})}) and no other",
         [f"page {n}: {m}" for n, m in marked if key(m) not in listed]
         + [f"not marked in the PDF: {x}" for x in listed if x not in {key(m) for _, m in marked}])
    missing, page_unused = [], []
    for c in chunks:
        if c["source"] == "image":
            continue
        used = set()
        for line in c["text"].split("\n"):
            pages = [n for n in range(c["pdf_page"], c["pdf_page_end"] + 1) if on_page(line, c["document"], n)]
            used.update(pages)
            if not pages or not key(line):
                missing.append(f"{c['id']} page {c['pdf_page']}: {line[:90]!r}")
        if not {c["pdf_page"], c["pdf_page_end"]} <= used:
            page_unused.append(c["id"])
    rule("every line of every text chunk is on its page, word for word", missing)
    rule("both pages of a 2-page chunk are really used", page_unused)

    rule("the question is one plain question", (
        c["id"] for c in chunks if not re.fullmatch(r"[A-Z][^?\n]{15,130}\?", c["question"])))
    rule("the question of a bank chunk names the bank", (
        c["id"] for c in chunks if c["bank"] and DOCUMENTS[c["document"]][1] not in c["question"]))
    for field, value in (("id", lambda c: c["id"]), ("question", lambda c: c["question"].lower()),
                         # UBL prints some notes twice: for UBL and for UBL Ameen. Both are needed.
                         ("text in one document", lambda c: (c["document"], "Ameen" in c["section"], key(c["text"])))):
        rule(f"no {field} is there twice", (k for k, n in Counter(map(value, chunks)).items() if n > 1))

    sbp = [c for c in chunks if c["bank"] is None]
    wanted, unwanted = sbp_parts()
    have = key("\n".join(c["text"] for c in sbp))
    rule("SBP: C, D, E, F, G, I, J and the notes of Annex B, C and D (1 to 4), and footnote 1 of B are complete", (
        f"page {n}: {line!r}" for n, line in wanted if key(line) not in have and not NOT_A_RULE.match(line)))
    out = key("\n".join(line for _, line in unwanted))
    inside = key("\n".join(line for _, line in wanted))
    rule("SBP: nothing from A, H, K, the rest of B, the Annex A form or Annex D notes 5 and 6", (
        f"{c['id']}: {line[:80]!r}" for c in sbp for line in c["text"].split("\n")
        if c["pdf_page"] not in (3, 4, 5, 6, 7, 8, 9, 13, 14, 15, 16, 17, 18, 21)
        or (len(key(line)) > 25 and key(line) in out and key(line) not in inside)))
    rule("banks: no tax rate from a bank PDF", (
        f"{c['id']}: {m.group()!r}" for c in chunks if c["bank"] for m in TAX_RATE.finditer(c["text"])))
    return bad


def broken_copies(chunks):
    """Chunks with one mistake each. The checks must catch all of them."""
    def change(name, words, **new):
        """Change the first chunk that has these words."""
        c = copy.deepcopy(chunks)
        one = next(x for x in c if words in x["text"])
        before = dict(one)
        for field, value in new.items():
            one[field] = value(one[field]) if callable(value) else value
        if one == before:
            raise SystemExit(f"FAIL  the test itself is broken: {name!r} changed nothing")
        return name, c

    def swap(old, new):
        return lambda text: text.replace(old, new)

    return [
        change("a changed number", "monthly average balance is less than Rs. 50,000/-", text=swap("50,000", "60,000")),
        change("a lost 'not'", "4-c(i) are not applicable", text=swap("are not applicable", "are applicable")),
        change("a wrong page", "UBL Freelancer Account holders", pdf_page=15, pdf_page_end=15),
        change("a cell from another table row", "Conventional Savings Account | Rs. 15,000,000/-",
               text=swap("Conventional Savings Account | Rs. 15,000,000/-", "Conventional Savings Account | Rs. 5,000,000/-")),
        change("a row label from another row", "In Case deposit remains in the FC Account for less than 15 days.",
               text=swap("(ii) | In Case deposit remains in the FC Account for less than 15 days. | 0.25%",
                         "(I) | In Case deposit remains in the FC Account for 15 days. | 0.25%")),
        change("SBP with a bank name", "Turn-Around-Time (TAT)", bank="HBL"),
        change("an empty question", "The word FREE used in SoBC", question=""),
        change("a text chunk marked as image", "The word FREE used in SoBC", source="image"),
        change("an image chunk marked as text", "Monthly Bundle Service Charge", source="text"),
        change("a ** account left out", BUNDLE, text=swap("**MCB Nayab Savings Account\n", "")),
        change("a tax rate", "All charges are exclusive of applicable", text=lambda t: t + "\nFiler: 5% & Non-Filer: 10%"),
        ("a chunk stored twice", chunks + [dict(chunks[0], id="sbp-999")]),
        ("a missing SBP rule", [c for c in chunks if "In case of decline of account" not in c["text"]]),
    ]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    failed = 0
    for name, problems in check(chunks).items():
        print("FAIL " if problems else "PASS ", name)
        for p in problems:
            print("       ", p)
        failed += bool(problems)
    if not failed:
        for name, copy_ in broken_copies(chunks):
            by = [rule for rule, problems in check(copy_).items() if problems]
            caught = bool(by)
            print("PASS " if caught else "FAIL ", f"test: {name} is caught" + (f" by: {by[0]}" if by else ""))
            failed += not caught

    print("\nChunks per document")
    for title in DOCUMENTS:
        own = [c for c in chunks if c["document"] == title]
        print(f"{len(own):4}  {title}, from {len({c['pdf_page'] for c in own})} pages")
    print(f"{len(chunks):4}  total")

    print("\nTo check by eye: chunks typed from a page image")
    for c in chunks:
        if c["source"] == "image":
            print(f"\n  {c['id']}, {c['bank']} PDF page {c['pdf_page_end']}: {c['question']}")
            for line in c["text"].split("\n"):
                proved = [n for n in range(c["pdf_page"], c["pdf_page_end"]) if on_page(line, c["document"], n)]
                print("      " + line + (f"   [proved by the text of page {proved[0]}]" if proved else ""))

    print("\nPages with almost no readable text (covers, dividers or drawn pages: look at them by eye)")
    for title in DOCUMENTS:
        empty = [n for n in range(1, len(pdf(title)) + 1) if len(page(title, n)[1]) < LITTLE_TEXT]
        print("     ", title + ":", ", ".join(map(str, empty)) or "none")
    sys.exit(f"\n{failed} checks FAILED" if failed else 0)


if __name__ == "__main__":
    main()
