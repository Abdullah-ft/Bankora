"""Builds and checks the review files of group 4, step 1. Reads the PDFs and fee_item, writes no database rows.

    python -m pipeline.check.check_accounts_g4          # checks only
    python -m pipeline.check.check_accounts_g4 --write  # checks, then writes accounts_review.md, structured_accounts_g4.json and .csv
"""
import csv
import json
import re
import sys
import unicodedata
from functools import cache

import pymupdf

from db import ROOT, ask
from pipeline.rows.accounts_g4_rows import ACCOUNTS, AMEEN_PAGES, BANKS, GENERAL, PDF, UNCLEAR

OUT = ROOT / "data/extracted"
DOC = {"HBL": 1, "UBL": 2, "MCB": 3, "ABL": 4, "MEEZAN": 5}
KINDS = ("who_for", "hold", "charge", "free")
TITLES = {"who_for": "Who it is for", "hold": "Balance needed to have the account", "charge": "Monthly charge for a low balance", "free_balance": "Balance needed for the free services"}
fails = done = 0


def show(ok, text, problem=""):
    global fails, done
    done += 1
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""))


def norm(text):
    return " ".join(unicodedata.normalize("NFKC", text).replace("‑", "-").replace("\u2010", "-").split()).lower()


@cache
def page_text(bank, page):
    with pymupdf.open(ROOT / "data/raw_pdfs" / PDF[bank]) as pdf:
        return tuple(norm(pdf[page - 1].get_text(sort=s)) for s in (True, False))


def on_page(bank, page, part):
    return any(norm(part) in text for text in page_text(bank, page))


def owned(rows, bank, line):
    return [(bank, line, r) for r in rows if r["status"] == "found"]


def fee_rows(bank, line, names):
    """The free rows of fee_item for these names; without names those of the normal accounts"""
    where = "bank_product_name = any(%s)" if names else "bank_product_name is null and %s::text[] is not null"
    return ask("select fee_id, bank_product_name, service_name, card_name, status, waiver_balance, pdf_page, condition_note, percent, fixed_amount from fee_item "
               f"where doc_id = %s and product_line = %s and {where}", (DOC[bank], line, names))


def compare_with_fees(accounts=ACCOUNTS):
    """(differences, number of free rows compared). Nothing is changed in fee_item."""
    out, seen = [], 0
    for a in accounts:
        mine = [r for r in a["rows"] if r["kind"] == "free" and r["status"] == "found"]
        stored = fee_rows(a["bank"], a["line"], a["fee_names"])
        normal = fee_rows(a["bank"], a["line"], [])
        for r in mine:
            seen += 1
            if r["service"] is None:
                out.append(f"{a['name']}: \"{r['text']}\" is free in the PDF (page {r['pdf_page']}), but fee_item has no row for it.")
                continue
            fits = [f for f in [*stored, *normal] if f["service_name"] == r["service"] and (not r["card"] or f["card_name"] == r["card"] or not f["bank_product_name"])
                    and (f["status"] == "free" or re.search(r"(?i)pays nothing|not charged|\bfree\b", f["condition_note"] or ""))]
            if not fits:
                out.append(f"{a['name']}: \"{r['text']}\" ({r['service']}) is free in the PDF (page {r['pdf_page']}), but not in fee_item.")
            elif r["balance"] and not any(f["waiver_balance"] == r["balance"] or f"{r['balance']:,}" in (f["condition_note"] or "") or f"{r['balance'] // 10**6} million" in (f["condition_note"] or "") for f in fits):
                out.append(f"{a['name']}: {r['service']}: the balance of Rs. {r['balance']:,} (page {r['pdf_page']}) is not in fee_item (rows {', '.join(str(f['fee_id']) for f in fits)}).")
        for f in stored if a["fee_names"] else []:
            if f["status"] == "free" and f["service_name"] != "account service charge" and not any(r["service"] == f["service_name"] and (not r["card"] or r["card"] == f["card_name"]) for r in mine) \
                    and a["key"] not in ("abl_salary_saving", "abl_freelancer_saving"):  # their fee rows say "current account" in the note
                out.append(f"{a['name']}: fee_item row {f['fee_id']} says {f['service_name']} is free (page {f['pdf_page']}), but the review file does not.")
    if accounts is not ACCOUNTS:
        return list(dict.fromkeys(out)), seen
    work = [f for f in fee_rows("HBL", "conventional", ["HBL @Work Account"]) if f["status"] == "free" and "salary-active" not in (f["condition_note"] or "")]
    if work:
        out.append(f"HBL @Work: the waivers are only for salary-active accounts (page 27). {len(work)} free rows of fee_item do not say this: {', '.join(str(f['fee_id']) for f in work)}.")
    plus = [f for f in fee_rows("MEEZAN", "islamic", ["Meezan Plus Account"]) if f["waiver_balance"] and "first month" not in (f["condition_note"] or "")]
    if plus:
        out.append(f"Meezan Plus: the rule for the first month (page 19) is not in {len(plus)} fee_item rows: {', '.join(str(f['fee_id']) for f in plus)}.")
    return list(dict.fromkeys(out)), seen


def only_picture(bank, page):
    """A drawn page: the PDF has no text for it, so its words can not be checked by a program"""
    return len(page_text(bank, page)[0]) < 100


def check(accounts=ACCOUNTS, general=GENERAL, unclear=UNCLEAR):
    keys = [a["key"] for a in accounts]
    show(len(keys) == len(set(keys)), "each account is there once")
    every = [x for a in accounts for x in owned(a["rows"], a["bank"], a["line"])] + [x for bank, line, rows in general for x in owned(rows, bank, line)]
    lost = [f"{bank} p{r['pdf_page']}: {part!r}" for bank, _, r in every for part in r["quote"]
            if not on_page(bank, r["pdf_page"], part) and not (r["seen_in_picture"] and only_picture(bank, r["pdf_page"]))]
    show(not lost, f"the words of the PDF are on the named page ({sum(len(r['quote']) for _, _, r in every)} quotes)", "\n  ".join(lost))
    drawn = sorted({(bank, r["pdf_page"]) for bank, _, r in every if only_picture(bank, r["pdf_page"])})
    if drawn:
        print(f"       Read only from the picture, not checked by this program: {', '.join(f'{b} page {p}' for b, p in drawn)}")
    lost = [f"{bank} p{page}: {part!r}" for bank, _, _, quotes in unclear for page, part in quotes if not on_page(bank, page, part)]
    show(not lost, "so are the words of the unclear places", "\n  ".join(lost))
    show(all(r["quote"] and r["pdf_page"] for _, _, r in every), "every found row has a page and the words of the PDF")
    gaps = [f"{a['key']}: {k}" for a in accounts for k in KINDS if not any(r["kind"] == k for r in a["rows"])]
    show(not gaps, "every account has every field, also if it is \"not found\"", str(gaps))
    bad = [a["key"] for a in accounts for r in a["rows"] if r["status"] == "not_found" and (r["pdf_page"] or r["quote"] or r["balance"] is not None or not r["text"].startswith(("not found", "not stated for this account")))]
    show(not bad, "\"not found\" has no page, no words and no amount", str(bad))

    show({a["line"] for a in accounts} == {"conventional", "islamic"} and {a["bank"] for a in accounts if a["line"] == "islamic"} == {"UBL", "MEEZAN"}
         and {a["line"] for a in accounts if a["bank"] == "MEEZAN"} == {"islamic"}, "each account is conventional or islamic; islamic are only UBL Ameen and Meezan")
    ameen = [r["pdf_page"] for bank, line, r in every if bank == "UBL" and line == "islamic"]
    other = [r["pdf_page"] for bank, line, r in every if bank == "UBL" and line == "conventional"]
    show(all(p in AMEEN_PAGES for p in ameen) and not any(p in AMEEN_PAGES for p in other), "UBL Ameen rows come only from Ameen pages, the conventional rows from none of them", f"{ameen} {other}")
    # "Domestic Banking" is a part that only the Ameen contents (page 7) have, the conventional contents (page 6) do not. Page 73 has only this head.
    only_ameen = on_page("UBL", 7, "ameen") and on_page("UBL", 7, "domestic banking") and not on_page("UBL", 6, "domestic banking")
    strange = [p for p in set(ameen) if not on_page("UBL", p, "ameen") and not page_text("UBL", p)[0].startswith("domestic banking")] + [p for p in set(other) if on_page("UBL", p, "ameen")]
    show(only_ameen and not strange, "the used Ameen pages name Ameen or have the head of an Ameen part, the used conventional pages do not name Ameen", str(strange))
    named = [a["key"] for a in accounts if a["bank"] == "UBL" and a["type"] != "not found" and ("Ameen" in a["name"]) != (a["line"] == "islamic")]
    show(not named, "the names fit too", str(named))
    interest = [r["text"] for _, line, r in every if line == "islamic" and re.search(r"(?i)\binterest\b", r["text"])]
    show(not interest, "no \"interest\" for an Islamic account", str(interest))
    amounts = [r["text"] for _, _, r in every if r["balance"] and r["balance"] >= 1000 and not r["basis"]]
    show(not amounts, "each balance has its kind of average", str(amounts))
    found = [r for _, _, r in every if r["kind"] != "condition" and r["balance"]]
    wrong = [f"{r['balance']} p{r['pdf_page']}" for r in found
             if not any(f"{r['balance']:,}" in q or f"{r['balance'] / 1e6:.2f} M" in q or f"{r['balance'] // 10**6} M" in q or f"{r['balance'] // 1000}k" in q for q in r["quote"])]
    show(not wrong, "each balance is in the words of the PDF", str(wrong))
    differ, seen = compare_with_fees(accounts)
    print(f"\n{seen} free services compared with fee_item. Differences: {len(differ)}")
    print("\n".join(f"- {d}" for d in differ))
    return differ


def source(r):
    return f" (PDF page {r['pdf_page']}{', seen in the picture of the page' if r['seen_in_picture'] else ''})" if r["pdf_page"] else ""


def balance(r):
    return f" with a {r['basis']} balance of Rs. {r['balance']:,} or above" if r["balance"] else ""


def free_lines(rows):
    """Services with the same words are one line"""
    lines = {}
    for r in rows:
        with_balance = "" if "per month, with" in r["text"] or "no limit, with" in r["text"] else balance(r)
        lines.setdefault((r["text"].rstrip("."), with_balance if with_balance else (" (monthly average balance)" if r["balance"] else ""), source(r)), r)
    return [f"- {text}{more}{page}" for text, more, page in lines]


def review(differ):
    out = ["# Review: account types and free services (group 4, step 1)", "",
           "From the five bank PDFs only (January to June 2027). One exception: the type of Meezan Plus is from the bank website. Nothing is loaded into the database. \"not found\" = the PDF does not say it; it does not mean free or zero.",
           "Every line has its PDF page. The exact words of the PDF are in `structured_accounts_g4.csv`, column `quote`.",
           "Premium debit cards (for example Visa Signature or Visa Infinite) with their own balance rules are not listed here: they belong to the card, not to the account.", "",
           f"{len(ACCOUNTS)} accounts: {', '.join(f'{BANKS[b]} {line} {sum(a['bank'] == b and a['line'] == line for a in ACCOUNTS)}' for b, line, _ in GENERAL)}.", ""]
    for bank, line, general in GENERAL:
        out += [f"## {BANKS[bank]}{' Ameen' if (bank, line) == ('UBL', 'islamic') else ''} ({line})", ""]
        for a in (a for a in ACCOUNTS if (a["bank"], a["line"]) == (bank, line)):
            rows = a["rows"]
            out += [f"### {a['name']}", f"Type: {a['type']}, {line}" + (f". {a['type_note']}" if a["type_note"] else ""), ""]
            for kind, title in TITLES.items():
                out += [f"- **{title}:** {r['text']}" + source(r) for r in rows if r["kind"] == kind]
            free, needs = [r for r in rows if r["kind"] == "free"], []
            for r in free:
                if r["balance"]:
                    needs.append(f"Rs. {r['balance']:,} ({r['basis']})")
            if needs:
                out.append(f"- **{TITLES['free_balance']}:** {'; '.join(dict.fromkeys(needs))}. See below for which service.")
            if a["split"]:
                out += ["", "Free for everyone with this account:", *free_lines([r for r in free if not r["balance"]]),
                        "", "Free only with this balance:", *free_lines([r for r in free if r["balance"]])]
            else:
                out += ["", "Free services:"] + (free_lines([r for r in free if r["status"] == "found"]) or [f"- {r['text']}" for r in free])
            for kind, title in (("perk", "Other perks:"), ("lower_fee", "Lower fee:"), ("condition", "Conditions and limits:")):
                more = [f"- {r['text']}{balance(r) if kind == 'perk' else ''}{source(r)}" for r in rows if r["kind"] == kind]
                out += ["", title, *more] if more else []
            out.append("")
        out += [f"### All normal {BANKS[bank]}{' Ameen' if (bank, line) == ('UBL', 'islamic') else ''} accounts ({line}): also free", ""]
        limits = [f"- {r['text']}{source(r)}" for r in general if r["kind"] != "free"]
        out += free_lines([r for r in general if r["kind"] == "free"]) + (["", "Conditions and limits:", *limits] if limits else []) + [""]
    out += ["## Unclear or contradicting places in the PDFs", ""] + [f"- **{BANKS[b]} ({line}):** {text}" for b, line, text, _ in UNCLEAR]
    out += ["", "## Differences to the fees that are already in the database", "", "Only listed, nothing was changed.", ""] + ([f"- {d}" for d in differ] or ["- none"])
    return "\n".join(out) + "\n"


def save(name, rows, **more):
    """The same rows as JSON and as CSV"""
    (OUT / f"{name}.json").write_text(json.dumps({**more, "rows": rows}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    with open(OUT / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as f:
        table = csv.DictWriter(f, list(rows[0]))
        table.writeheader()
        table.writerows(rows)


def write(differ):
    rows = [{"account_key": a["key"], "bank": a["bank"], "product_line": a["line"], "account_type": a["type"], "account_type_note": a.get("type_note"), "account_name": a["name"], **r, "quote": " [...] ".join(r["quote"]) or None}
            for a in [*ACCOUNTS, *({"key": f"{b.lower()}_{line}_all", "bank": b, "line": line, "type": "all normal accounts", "name": f"All normal {BANKS[b]} accounts ({line})", "rows": rows} for b, line, rows in GENERAL)]
            for r in a["rows"]]
    note = "Group 4, step 1. From the PDFs only (the type of Meezan Plus is from the bank website, decided by the user), read by Claude Code, approved by the user on 2026-12-25 with two fixes (Meezan Plus added, debit card issuance only), not loaded. quote = words of the PDF; [...] joins parts from the same page."
    unclear = [{"bank": b, "product_line": line, "text": t, "quotes": [{"pdf_page": p, "quote": q} for p, q in quotes]} for b, line, t, quotes in UNCLEAR]
    save("structured_accounts_g4", rows, check_note=note, is_checked=False, unclear=unclear, differences_to_fee_item=differ)
    (OUT / "accounts_review.md").write_text(review(differ), encoding="utf-8")
    print(f"\nWritten: {len(rows)} rows, {len(ACCOUNTS)} accounts.")


def finish(found, write):
    if "--write" in sys.argv and not fails:
        write(found)
    print(f"\n{done - fails} of {done} checks passed.")
    sys.exit(bool(fails))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    finish(check(), write)
