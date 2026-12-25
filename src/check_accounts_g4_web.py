"""Builds and checks the review files of group 4, part B: facts from the bank websites. Opens no website and no database.

    python src/check_accounts_g4_web.py          # checks only
    python src/check_accounts_g4_web.py --write  # checks, then writes accounts_website_review.md, structured_accounts_g4_web.json and .csv
"""
import re
import sys
from functools import cache

import pymupdf

from accounts_g4_group_rows import SPECIAL
from accounts_g4_rows import ACCOUNTS, BANKS
from accounts_g4_web_rows import CHECKED, CLOSED, CONFLICTS, NAMES, QUESTIONS, REFUSED, SBP, SBP_OPEN, SBP_PDF, SITES, WEB
from check_accounts_g4 import OUT, finish, norm, on_page, save, show
from check_accounts_g4_groups import LINES, bank_name
from db import ROOT

PAGES = ROOT / "data/raw_web"
EVERY = [*ACCOUNTS, *SPECIAL]
KIND = {"who_for": "Who it is for", "open": "Deposit or balance to open it", "limit": "Limits"}


@cache
def page(name):
    """(address, date, text) of a saved page"""
    address, date, text = (PAGES / f"{name}.txt").read_text(encoding="utf-8").split("\n", 2)
    return address, date, norm(text)


@cache
def sbp_page(number):
    with pymupdf.open(ROOT / "data/raw_pdfs" / SBP_PDF) as pdf:
        return norm(pdf[number - 1].get_text())


def in_pdf(bank, number, quote):
    return norm(quote) in sbp_page(number) if bank == "SBP" else on_page(bank, number, quote)


def account_rows():
    """Each account of the PDF files with its website rows; the refused banks get a row that says so"""
    for a in EVERY:
        yield a, WEB.get(a["key"]) or [{"kind": k, "status": "refused", "text": "not checked: the website refuses access", "page": None, "quote": [], "web_name": None} for k in ("who_for", "open")]


def check():
    keys = [a["key"] for a in EVERY]
    wrong = [k for k in WEB if k not in keys] + [a["key"] for a in EVERY if (a["bank"] in REFUSED) == (a["key"] in WEB)]
    show(not wrong and len(keys) == len(set(keys)), f"all {len(keys)} entries of the PDF files are here; only HBL, MCB and Allied are \"refused\"", str(wrong))
    found = [(a, r) for a, rows in account_rows() for r in rows if r["status"] == "found"]
    quotes = [(r["page"], q) for _, r in found for q in r["quote"]] + [x for *_, qs in QUESTIONS for x in qs] + [x for *_, qs in NAMES for x in qs] + [x for *_, web, _ in CONFLICTS for x in web]
    lost = [f"{p}: {q!r}" for p, q in quotes if norm(q) not in page(p)[2]]
    show(not lost, f"the words of the website are in the saved page ({len(quotes)} quotes)", "\n  ".join(lost))
    lost = [f"SBP p{p}: {q!r}" for _, _, p, qs in SBP for q in qs if norm(q) not in sbp_page(p)] + [f"{b} p{p}: {q!r}" for *_, pdf in CONFLICTS for b, p, q in pdf if not in_pdf(b, p, q)]
    show(not lost, "so are the words of the State Bank framework and of the bank PDFs", "\n  ".join(lost))
    show(all(r["quote"] and r["page"] for _, r in found), "every found row has a page and its words")
    bad = [a["key"] for a, rows in account_rows() for r in rows if r["status"] != "found" and (r["page"] or r["quote"] or not r["text"].startswith("not "))]
    show(not bad, "\"not found\" and \"refused\" have no page and no words", str(bad))
    gaps = [f"{a['key']}: {k}" for a, rows in account_rows() for k in ("who_for", "open") if not any(r["kind"] == k for r in rows)]
    show(not gaps, "every entry has who it is for and the deposit, also if it is \"not found\"", str(gaps))
    used = sorted({p for p, _ in quotes})
    wrong = [p for p in used if page(p)[1] != CHECKED or not page(p)[0].startswith(tuple(SITES[b] for b in SITES if b not in REFUSED))]
    show(not wrong, f"the {len(used)} used pages are on the two bank sites that answer, all of {CHECKED}", str(wrong))
    wrong = [a["key"] for a, r in found if not page(r["page"])[0].startswith(SITES[a["bank"]])]
    show(not wrong, "each account uses only the site of its own bank", str(wrong))
    # The digital Asaan and Smart pages are for both lines and say so in the quote; every other Islamic UBL row must come from an Ameen page
    mixed = [f"{a['key']}: {r['page']}" for a, r in found if a["bank"] == "UBL" and (a["line"] == "islamic") != ("/UBL-Ameen/" in page(r["page"])[0]) and not (a["type"] == "asaan" and r["page"] in ("ubl-ubl-asaan-digital-account", "ubl-ubl-smart-account"))]
    both = all("islamic" in page(p)[2] and "conventional" in page(p)[2] for p in ("ubl-ubl-asaan-digital-account", "ubl-ubl-smart-account"))
    show(not mixed and both, "Ameen rows come from Ameen pages, conventional rows do not", str(mixed))
    fees = [r["text"] for _, r in found if re.search(r"(?i)\b(fees?|charges?|waive[dr]?|per leaf|cashback|interest)\b", r["text"])]
    show(not fees, "no fee and no \"interest\" in the rows", str(fees))
    plus = next(a for a in ACCOUNTS if a["key"] == "meezan_plus")
    show(plus["type"] == "not stated", "Meezan Plus still has the type \"not stated\"")


def link(name):
    return f"[page]({page(name)[0]})"


def lines(rows):
    out, names = [], list(dict.fromkeys(r["web_name"] for r in rows))
    for name in names:
        out += [f"On the website: **{name}**", ""] if name else []
        out += [f"- **{KIND[r['kind']]}:** {r['text']}" + (f" ({link(r['page'])})" if r["page"] else "") for r in rows if r["web_name"] == name] + [""]
    return out


def proof(web, pdf=()):
    return "; ".join([f"\"{q}\" ({link(p)})" for p, q in web] + [f"\"{q}\" ({'State Bank framework' if b == 'SBP' else 'PDF'} page {p})".replace("\uf0b7 ", "") for b, p, q in pdf])


def review(_):
    rows = [(a, r) for a, rs in account_rows() for r in rs]
    out = ["# Review: what the bank websites say about the accounts (group 4, part B)", "",
           f"**Website facts, checked on {CHECKED}.** They show the terms of that day. The PDFs are for January to June 2027. If they differ, the PDF wins.",
           "They are kept apart from the PDF facts (`accounts_review.md`, `accounts_groups_review.md`). Nothing is loaded into the database, and there are no fee amounts here.", "",
           "- \"not found\" = the pages of the site do not say it. It does not mean free or zero.", "- \"not checked: the website refuses access\" = nobody has looked yet. It is not \"not found\".",
           "- The exact words are in `structured_accounts_g4_web.csv`, column `quote`. The text of each quoted page is in `data/raw_web`; it is the whole page, so it also contains fees, but none is used here.", "",
           "## Pages for you to open", "", "These sites refuse access by a program. I did not get around it. I have not opened the addresses below, so some of them may be old.", ""]
    for bank, (why, pages) in REFUSED.items():
        out += [f"**{BANKS[bank]}** ({why}):", "", *(f"- <{p}>" for p in pages), ""]
    out += ["**UBL**: the site answers, but its rules for programs (robots.txt) close the folder with these documents. They may say more about the @ Work and pensioner accounts:", "", *(f"- <{p}>" for p in CLOSED), "",
            "## Your three questions", ""]
    for question, _, _, answer, quotes in QUESTIONS:
        out += [f"**{question}** {answer}" + (f" Words: {proof(quotes)}." if quotes else ""), ""]
    out += ["## Conflicts (listed, not resolved)", ""]
    for kind in dict.fromkeys(c[0] for c in CONFLICTS):
        out += [f"### {kind}", "", *(f"- **{bank_name(b, line)} ({line}):** {text} Words: {proof(web, pdf)}." for k, b, line, text, web, pdf in CONFLICTS if k == kind), ""]
    out += ["## Asaan accounts: rules of the State Bank", "", f"**As SBP rule, not as a claim of a bank.** From `{SBP_PDF}`. They apply to the Asaan accounts of all five banks.", "",
            *(f"- **{KIND[k]}:** {text} (SBP framework, PDF page {p})" for k, text, p, _ in SBP), f"- **{KIND['open']}:** {SBP_OPEN}", ""]
    for bank, line in LINES:
        here = [(a, rs) for a, rs in account_rows() if (a["bank"], a["line"]) == (bank, line)]
        out += [f"## {bank_name(bank, line)} ({line})", ""]
        if bank in REFUSED:
            out += [f"Not checked: the website refuses access. This is the state of all {len(here)} entries of the PDF files:", "", *(f"- {a['name']}" + (f" ({a['group']})" if a["type"] == "not found" else "") for a, _ in here), ""]
            continue
        for a, rs in here:
            title = f"{a['group'].capitalize()} (the PDF has no such account)" if a["type"] == "not found" else a["name"].replace(': not found (only "Meezan Payroll Partner" is named)', "")
            out += [f"### {title}", "", *lines(rs)]
        out += ["### Names that belong to no group", "", *(f"- {n}: {text}. Words: {proof(q)}." for b, l, n, text, q in NAMES if (b, l) == (bank, line)), ""] if any((b, l) == (bank, line) for b, l, *_ in NAMES) else []
    count = {s: sum(r["status"] == s for _, r in rows) for s in ("found", "not_found", "refused")}
    out += ["## Count", "", f"{len(EVERY)} entries of the PDF files, {len(rows)} rows: {count['found']} found, {count['not_found']} not found, {count['refused']} not checked."]
    return "\n".join(out) + "\n"


def write(found):
    rows = [{"source": "website", "account_key": a["key"], "bank": a["bank"], "product_line": a["line"], "account_name": a["name"], "web_name": r["web_name"], "kind": r["kind"], "status": r["status"], "text": r["text"],
             "page_address": page(r["page"])[0] if r["page"] else None, "pdf_page": None, "date_checked": CHECKED if r["status"] != "refused" else None, "quote": " [...] ".join(r["quote"]) or None} for a, rs in account_rows() for r in rs]
    rows += [{"source": "SBP rule", "account_key": "sbp_asaan", "bank": None, "product_line": None, "account_name": "Asaan Account (rule for all banks)", "web_name": None, "kind": k, "status": "found", "text": text, "page_address": None, "pdf_page": p,
              "date_checked": None, "quote": " [...] ".join(q).replace("\uf0b7 ", "")} for k, text, p, q in SBP]
    save("structured_accounts_g4_web", rows, check_note="Group 4, part B. Website facts of the day in date_checked, read by Claude Code, not yet checked by the user, not loaded. The PDF always wins. quote = words of the page; [...] joins parts of the same page.", is_checked=False,
         questions=[{"question": q, "status": s, "answer": t, "quotes": [{"page_address": page(p)[0], "quote": w} for p, w in ws]} for q, _, s, t, ws in QUESTIONS],
         conflicts=[{"kind": k, "bank": b, "product_line": line, "text": t, "website": [{"page_address": page(p)[0], "quote": q} for p, q in web], "pdf": [{"document": SBP_PDF if d == "SBP" else d, "pdf_page": p, "quote": q.replace("\uf0b7 ", "")} for d, p, q in pdf]}
                    for k, b, line, t, web, pdf in CONFLICTS],
         refused={b: {"why": why, "pages": pages} for b, (why, pages) in REFUSED.items()}, closed_by_robots_txt=CLOSED)
    (OUT / "accounts_website_review.md").write_text(review(found), encoding="utf-8")
    print(f"\nWritten: {len(rows)} rows, {len(EVERY)} entries.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    finish(check(), write)
