"""Checks data/extracted/structured_sbp.json against facts read by hand from the PDF.

    python -m pipeline.check.check_sbp
"""
import json
import sys
from collections import defaultdict
from types import SimpleNamespace

import pymupdf

from pipeline.extract.extract_sbp import JSON_FILE as FILE, PDF, make_blocks, problems

# (account, amount, currency, period, limit_on) - every number in Annex D
LIMITS = {
    ("branchless", 100000, "PKR", "day", "credit_and_debit"),
    ("branchless", 300000, "PKR", "month", "credit_and_debit"),
    ("branchless", 1000000, "PKR", "balance", "max_balance"),
    ("asaan", 3000000, "PKR", "balance", "max_balance"),
    ("asaan", 1000000, "PKR", "month", "debit"),
    ("freelancer", 5000, "USD", "month", "credit_and_debit"),
    ("freelancer", 500000, "PKR", "day", "cash_withdrawal"),
    ("roshan_digital", 5000, "USD", "month", "remittance_in"),
}
# block: (fewest "any_one" papers, fewest "all" papers)
PAPERS = {
    "annex_b_self_employed_or_not_working": (11, 0),
    "annex_b_salaried_or_retired": (14, 0),
    "annex_c_sole_proprietor": (4, 1),
    "annex_c_small_business_freelancer": (4, 1),
    "annex_c_partnership": (0, 4),
    "annex_c_llp": (0, 5),
    "annex_c_limited_company": (0, 5),
    "annex_c_foreign_company_office": (0, 6),
    "annex_c_trust_club_society": (0, 5),
    "annex_c_ngo_npo_charity": (0, 6),
}
# (what, block, words that must all be in one row)
FACTS = [
    ("Individual answer in 2 working days", "section_i_j_time", ["individual", "2|two", "working day"]),
    ("Entity answer in 5 working days", "section_i_j_time", ["entity", "5|five", "working day"]),
    ("Refusal reason in writing", "section_i_j_time", ["reason", "writ"]),
    ("Biometric check", "section_f_identity", ["biometric"]),
    ("Over 60: other check allowed", "section_f_identity", ["60", "verisys"]),
    ("Expired ID: token works, new ID in 3 months", "table_a_person", ["expired", "3 month|03 month|three month"]),
    ("Asaan: one account per person", "annex_d_asaan", ["one|single", "account"]),
    ("Sohni Dharti: only home remittance in", "annex_d_sohni_dharti", ["only", "remittance"]),
    ("Self-declaration can be enough", "annex_b_other", ["self-declaration", "low"]),
    ("Freelancer limits are only for microfinance banks", "annex_d_freelancer", ["microfinance|mfb", "5,000"]),
    ("Minor needs court guardian order", "table_a_person", ["guardian", "minor"]),
    ("Missing NTN is no reason to refuse", "annex_c_sole_proprietor", ["ntn", "refus"]),
]

if not FILE.exists():
    sys.exit("structured_sbp.json not found. Run extract_sbp.py first.")
rows = json.loads(FILE.read_text(encoding="utf-8"))["rows"]
by_block = defaultdict(list)
for r in rows:
    by_block[r["block"]].append(r)
fails = 0


def show(ok, name, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail and not ok else ""))


show(len(by_block) == 21, "All 21 blocks have rows", f"only {len(by_block)}")

# Look for the proof again, because rows may be edited by hand.
with pymupdf.open(PDF) as doc:
    blocks = {b["name"]: b for b in make_blocks(doc)}
bad = []
for r in rows:
    row = SimpleNamespace(**r, limit_on=r["group_label"])
    page, wrong = problems(row, blocks[r["block"]])
    if page != r["pdf_page"] and not wrong:
        wrong = [f"page should be {page}"]
    if wrong:
        bad.append(f"#{r['id']} {', '.join(wrong)}")
show(not bad, "Every row has proof in the PDF", "; ".join(bad))

found = {(r["account_type"], r["amount"], r["currency"], r["period"], r["group_label"])
         for r in rows if r["amount"] is not None}
show(not LIMITS - found, "All 8 money limits found", f"missing {sorted(map(str, LIMITS - found))}")
show(not found - LIMITS, "No extra money limits", f"extra {sorted(map(str, found - LIMITS))}")

for name, (any_min, all_min) in PAPERS.items():
    papers = [r for r in by_block[name] if r["kind"] == "document"]
    n_any = sum(r["need"] == "any_one" for r in papers)
    n_all = sum(r["need"] == "all" for r in papers)
    ok = n_any >= any_min and n_all >= all_min and (any_min > 0 or n_any == 0)
    show(ok, f"Papers in {name}", f"any_one {n_any} (want {any_min}+), all {n_all} (want {all_min}+)")

for name, blk, words in FACTS:
    ok = any(all(any(w in " ".join(str(r[k] or "") for k in ("text", "exception_note", "evidence")).lower()
                     for w in word.split("|")) for word in words) for r in by_block[blk])
    show(ok, name, "not in any row")

print(f"\n{len(rows)} rows. " + ("All checks passed. Now read the rows by eye."
      if not fails else f"{fails} check(s) failed."))
sys.exit(1 if fails else 0)
