"""Bankora Phase 2, step 1: cut the RAG chunks out of the 6 PDFs.

    python src/make_rag_chunks.py

Reads the places in rag_chunks_spec.py and writes data/extracted/rag_chunks.json.
No LLM, no embeddings, no database. The text comes from the PDF, never from the spec.
The one exception is a page that is drawn and has no text: its lines are typed in the spec
and the chunk is marked source = "image". It writes nothing if one place cannot be found.

What is changed in the text: line breaks inside a sentence become spaces, joined
letters (fi, fl) become normal letters, the bullet sign becomes "•", and raised
footnote numbers become ¹²³ so that "limits14" cannot be read as a number, and the
cells of one table row are separated by " | ".
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import pymupdf

from rag_chunks_spec import DOCUMENTS

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/extracted/rag_chunks.json"

RAISED = str.maketrans("0123456789,", "⁰¹²³⁴⁵⁶⁷⁸⁹,")
LOWER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
SAME = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl", "\uf0b7": "•", "\uf0a7": "•", "\uf02a": "*", "\u00a0": " "}
# A PDF line that starts like this begins a new line in the chunk.
NEW_LINE = re.compile(r"^(•|·|\*+[ A-Z]|[-–]( |$)|-[A-Z]|\(?[a-z]\)|\([ivx]+\)|[ivx]+[.)]|\(?\d{1,2}[.)](?!\d)|[a-z]\. |Note)")


def clean(text):
    for bad, good in SAME.items():
        text = text.replace(bad, good)
    return " ".join(text.split())


def stored_lines(page):
    """The lines of the page in the order the PDF stores them."""
    out = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(
                s["text"].translate(RAISED) if s["flags"] & 1 and re.fullmatch(r"[\d,\s]+", s["text"]) else s["text"]
                for s in line["spans"])
            if text.strip():
                out.append(clean(text))
    return out


def words(page):
    """The words of the page, with raised footnote numbers marked as in stored_lines."""
    raised = [(pymupdf.Rect(s["bbox"]), s["text"].strip())
              for b in page.get_text("dict")["blocks"] for line in b.get("lines", []) for s in line["spans"]
              if s["flags"] & 1 and re.fullmatch(r"[\d,\s]*\d[\d,\s]*", s["text"])]
    for x0, y0, x1, y1, text, *_ in page.get_text("words"):
        for box, number in raised:
            if text.endswith(number) and abs(box.x1 - x1) < 2 and box.intersects((x0, y0, x1, y1)):
                text = text[:-len(number)] + number.translate(RAISED)
                break
        yield x0, y0, x1, y1, text


def seen_lines(page):
    """The lines of the page as seen: words at one height, from left to right."""
    rows = []
    for w in sorted(words(page), key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        middle = (w[1] + w[3]) / 2
        if rows and abs(rows[-1][0] - middle) <= 3:
            rows[-1][1].append(w)
        else:
            rows.append([middle, [w]])
    return [clean(" ".join(w[4] for w in sorted(row, key=lambda w: w[0]))) for _, row in rows]


def table_rows(page):
    """The rows of the tables that have drawn borders, cell by cell."""
    rows = []
    for table in page.find_tables().tables:
        for row in table.extract():
            cells = [clean(c) for c in row if c and c.strip()]
            if cells:
                rows.append(" | ".join(cells))
    return rows


READ = {"S": stored_lines, "T": seen_lines, "C": table_rows}


def key(text):
    """Text without spaces and with plain quotes, only used to find a place."""
    text = clean(text).translate(LOWER)
    for bad, good in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"')):
        text = text.replace(bad, good)
    return re.sub(r"[\s|]", "", text)


def cut(lines, first, last, copy, whole_rows):
    """The words from `first` to `last`, both included."""
    chars, where = [], []
    for i, line in enumerate(lines):
        for j, c in enumerate(line):
            k = key(c)
            if k:
                chars.append(k)
                where.append((i, j))
    text = "".join(chars)
    places = [m.start() for m in re.finditer(re.escape(key(first)), text)]
    if len(places) < max(copy, 1):
        raise ValueError(f"first words not found: {first!r}")
    a = places[max(copy, 1) - 1]
    b = text.find(key(last), a)
    if b < 0:
        raise ValueError(f"last words not found after the first: {last!r}")
    if first != last and not copy and len(places) > 1:
        raise ValueError(f"first words are on the page more than once: {first!r}")
    (i1, j1), (i2, j2) = where[a], where[b + len(key(last)) - 1]
    out = []
    for i in range(i1, i2 + 1):
        part = lines[i][j1 if i == i1 else 0:j2 + 1 if i == i2 else None].strip()
        if not part:
            continue
        alone = out and re.fullmatch(r"•|-|\(?[a-z0-9]{1,4}[.)]", out[-1])  # a bullet on its own line
        if not out or ((whole_rows or NEW_LINE.match(part)) and not alone):
            out.append(part)
        else:
            out[-1] += " " + part
    return "\n".join(out)


def build():
    chunks, errors, cache = [], [], {}
    for bank, title, path, spec in DOCUMENTS:
        pdf = pymupdf.open(ROOT / path)
        for number, (section, question, *pieces) in enumerate(spec, 1):
            texts = []
            for how, page, first, last, copy in pieces:
                if how == "I":
                    texts.append(first)
                    continue
                if (path, page, how) not in cache:
                    cache[path, page, how] = READ[how](pdf[page - 1])
                try:
                    texts.append(cut(cache[path, page, how], first, last, copy, how != "S"))
                except ValueError as e:
                    errors.append(f"{bank or 'SBP'} page {page}, {section}: {e}")
            pages = [p[1] for p in pieces]
            chunks.append({
                "id": f"{(bank or 'SBP').lower()}-{number:03d}", "bank": bank, "document": title,
                "pdf_page": min(pages), "pdf_page_end": max(pages),
                "section": section, "text": "\n".join(texts), "question": question,
                "source": "image" if any(p[0] == "I" for p in pieces) else "text"})
    return chunks, errors


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    chunks, errors = build()
    for e in errors:
        print("ERROR", e)
    if errors:
        sys.exit(f"{len(errors)} places not found. Nothing was written.")
    OUT.write_text(json.dumps(chunks, ensure_ascii=False, indent=1), encoding="utf-8")
    for title, n in Counter(c["document"] for c in chunks).items():
        print(f"{n:4}  {title}")
    print(f"{sum(c['source'] == 'image' for c in chunks):4}  of them typed from a page image")
    print(f"{len(chunks):4}  total -> {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
