"""Builds and checks the review files of group 4, part A: accounts for women, senior citizens, youth, students, pensioners and freelancers.
Reads the PDFs and fee_item, writes no database rows.

    python -m pipeline.check.check_accounts_g4_groups          # checks only
    python -m pipeline.check.check_accounts_g4_groups --write  # checks, then writes accounts_groups_review.md, structured_accounts_g4_groups.json and .csv
"""
import sys

from pipeline.check.check_accounts_g4 import OUT, check, finish, on_page, save, show, source
from pipeline.rows.accounts_g4_group_rows import GROUPS, NAMES, SPECIAL, UNCLEAR
from pipeline.rows.accounts_g4_rows import BANKS

LINES = [("HBL", "conventional"), ("UBL", "conventional"), ("UBL", "islamic"), ("MCB", "conventional"), ("ABL", "conventional"), ("MEEZAN", "islamic")]
BY = {"PDF": "The PDF says for whom it is.", "name": "Only the name says for whom it is.", "not stated": "The PDF does not say for whom it is. It stands under this group only to check it on the bank website."}


def bank_name(bank, line):
    return BANKS[bank] + (" Ameen" if (bank, line) == ("UBL", "islamic") else "")


def check_groups():
    found = check(SPECIAL, [], UNCLEAR)
    empty = [f"{b} {line} {g}" for b, line in LINES for g in GROUPS if not any((a["bank"], a["line"], a["group"]) == (b, line, g) for a in SPECIAL)]
    show(not empty, "each bank and line has each group, also if it is \"not found\"", str(empty))
    wrong = [a["key"] for a in SPECIAL if (a["by"] == "PDF") != any(r["kind"] == "who_for" and r["status"] == "found" for r in a["rows"]) and not a["key"].startswith("abl_freelancer")]
    show(not wrong, "\"who can open it\" is only filled where the PDF says it", str(wrong))
    general = [a["key"] for a in SPECIAL for r in a["rows"] if r["kind"] == "condition" and r["text"].startswith("General rule of page 17")]
    wrong = [a["key"] for a in SPECIAL if a["key"] in general and [r["text"] for r in a["rows"] if r["kind"] == "charge"] != ["not stated for this account"]]
    show(general == ["hbl_nisa_plus", "hbl_nisa_saving", "hbl_nisa", "hbl_rutba", "hbl_money_club", "hbl_freelancer"] and not wrong, "six HBL accounts: the monthly charge is \"not stated for this account\", the general rule is only a note", f"{general} {wrong}")
    show(all(a["by"] in (*BY, "not found") for a in SPECIAL) and all(on_page(b, p, n) for b, p, n, _ in NAMES), "the names that belong to no group are on the named page")
    return found


def lines(rows):
    out = {}
    for r in rows:
        need = f"With Rs. {r['balance']:,} or above ({r['basis']}): " if r["balance"] else ""
        out[f"- {need}{r['text'].rstrip('.')}{source(r)}"] = None
    return list(out)


def entry(a):
    rows = a["rows"]
    out = [f"### {a['name']}", f"Type: {a['type']}, {a['line']}. {BY[a['by']]}", ""]
    for kind, title in (("who_for", "Who can open it"), ("hold", "Balance needed to have the account"), ("charge", "Monthly charge")):
        out += [f"- **{title}:** {r['text']}{source(r)}" for r in rows if r["kind"] == kind]
    extra = [r for r in rows if r["kind"] in ("free", "lower_fee", "perk") and r["status"] == "found"]
    everyone, needs = [r for r in extra if not r["balance"]], [r for r in extra if r["balance"]]
    out += ["", "Free or cheaper for everyone with this account:", *(lines(everyone) or ["- not found"])]
    out += ["", "Only with a balance:", *(lines(sorted(needs, key=lambda r: r["balance"])) or ["- nothing in the PDF"])]
    more = [f"- {r['text']}{source(r)}" for r in rows if r["kind"] == "condition"]
    return out + (["", "Conditions and limits:", *more] if more else []) + [""]


def review(differ):
    accounts = [a for a in SPECIAL if a["by"] != "not found"]
    out = ["# Review: accounts for women, senior citizens, youth, students, pensioners and freelancers (group 4, part A)", "",
           "From the five bank PDFs only (January to June 2027). Nothing is loaded into the database. \"not found\" = the PDF does not say it; it does not mean free or zero.",
           "Every line has its PDF page. The exact words of the PDF are in `structured_accounts_g4_groups.csv`, column `quote`.",
           "Services that are free for all normal accounts of a bank are in `accounts_review.md` and are not repeated here.",
           "The bundle charge of Rs. 1 of MCB is not listed (your earlier decision).", "", f"{len(accounts)} accounts. Overview:", "",
           "| Group | " + " | ".join(f"{bank_name(b, line)} ({line})" for b, line in LINES) + " |", "|---" * (len(LINES) + 1) + "|"]
    for g in GROUPS:
        cells = []
        for b, line in LINES:
            here = [a for a in SPECIAL if (a["bank"], a["line"], a["group"]) == (b, line, g)]
            cells.append("; ".join("not found" if a["by"] == "not found" else a["name"].replace("|", "/") + (" (*)" if a["by"] == "not stated" else "") for a in here))
        out.append(f"| {g} | " + " | ".join(cells) + " |")
    out += ["", "(*) The PDF does not say for whom this account is.", ""]
    for b, line in LINES:
        out += [f"## {bank_name(b, line)} ({line})", ""]
        for g in GROUPS:
            for a in (a for a in SPECIAL if (a["bank"], a["line"], a["group"]) == (b, line, g)):
                if a["by"] == "not found":
                    out += [f"### {g.capitalize()}: not found", *(f"- {r['text']}{source(r)}" for r in a["rows"] if r["kind"] == "who_for" or r["kind"] == "condition"), ""]
                else:
                    out += [f"*Group: {g}*", "", *entry(a)]
    out += ["## Names that belong to no group", "", *(f"- {BANKS[b]}: {n} (PDF page {p}): {why}." for b, p, n, why in NAMES)]
    out += ["", "## Unclear or contradicting places in the PDFs", ""] + [f"- **{bank_name(b, line)} ({line}):** {text}" for b, line, text, _ in UNCLEAR]
    out += ["", "## Differences to the fees that are already in the database", "", "Only listed, nothing was changed.", ""] + ([f"- {d}" for d in differ] or ["- none"])
    return "\n".join(out) + "\n"


def write(differ):
    rows = [{"account_key": a["key"], "bank": a["bank"], "product_line": a["line"], "account_group": a["group"], "group_from": a["by"], "account_type": a["type"], "account_name": a["name"], **r,
             "quote": " [...] ".join(r["quote"]) or None} for a in SPECIAL for r in a["rows"]]
    unclear = [{"bank": b, "product_line": line, "text": t, "quotes": [{"pdf_page": p, "quote": q} for p, q in quotes]} for b, line, t, quotes in UNCLEAR]
    save("structured_accounts_g4_groups", rows, check_note="Group 4, part A. From the PDFs only, read by Claude Code, not yet checked by the user, not loaded. quote = words of the PDF; [...] joins parts from the same page.",
         is_checked=False, unclear=unclear, differences_to_fee_item=differ)
    (OUT / "accounts_groups_review.md").write_text(review(differ), encoding="utf-8")
    print(f"\nWritten: {len(rows)} rows, {len(SPECIAL)} entries.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    finish(check_groups(), write)
