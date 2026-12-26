"""The fee_item fixes that the account data of group 4 has shown: 31 rows get a missing condition, 19 rows are new.
The recipe files (banks_partA_rows.py, banks_partB_rows.py, group 2) have the same changes. The texts are taken from their JSON files, so a reload gives the same rows.

    python -m pipeline.load.fee_fixes            # only reads: checks every row against the PDF and against the database
    python -m pipeline.load.fee_fixes --review   # the same, and writes data/extracted/fee_fixes_review.md (before and after of every row) and the backup file
    python -m pipeline.load.fee_fixes --try      # tests apply and undo on a temporary copy of the table, which is gone at the end. fee_item is only read
    python -m pipeline.load.fee_fixes --apply    # writes to fee_item, all or nothing. ONLY after the user has approved the review file
    python -m pipeline.load.fee_fixes --undo     # puts the 31 rows back from the backup file and deletes the 19 new ones, all or nothing
"""
import json
import re
import sys
from decimal import Decimal

from db import ROOT, ask, connect
from pipeline.check.check_accounts_g4 import DOC, PDF, on_page, only_picture
from pipeline.extract.extract_banks_g1 import squash
from pipeline.rows.banks_partA_rows import FIRST_MONTH, FREE_ANYWAY, NOT_CLEAR, SALARY_ACTIVE, WITH_50K

REVIEW, BACKUP = ROOT / "data/extracted/fee_fixes_review.md", ROOT / "data/extracted/fee_fixes_backup.json"
ROWS_BEFORE = 2220
FIELDS = ["doc_id", "category_id", "account_type_id", "bank_product_name", "card_type", "card_name", "product_line", "service_name", "status", "percent", "fixed_amount", "min_amount",
          "max_amount", "is_up_to", "currency", "frequency", "tax_included", "tax_note", "waiver_balance", "condition_note", "pdf_page", "printed_page", "original_text", "is_checked"]
CODES = {1: "HBL", 2: "UBL", 3: "MCB", 4: "ABL", 5: "MEEZAN"}

# ---------- 31 rows that get a condition ----------

NOT_NAMED = ("Also not for unclaimed accounts, accounts of School Management Committees (Government of Sindh), accounts nominated for term deposits, and special non-chequeing accounts of "
             "exporters. The page does not name HBL Nisa, HBL Rutba, HBL Money Club and HBL Freelancer Digital, so it does not say if they pay.")

WORK_RULE = [(27, "Waivers and exemptions on HBL @Work accounts, as outlined in the SOBC, apply exclusively to salary-active accounts.")]
PLUS_RULE = [(19, "In the first month of opening an account, customer will be eligible for a waiver of the above services if account balance is at"),
             (19, "least PKR 200,000 at the time of the transaction.")]
UROOJ_RULE = [(13, "*Note: Waivers can be availed by Urooj account holders who maintain a YTD (year-to-date) average"), (13, "balance of PKR 50,000/- or above in their current account relationship balance.")]
FREELANCER_RULE = [(13, "*Note: Waivers can be availed by UBL Freelancer Account holders who maintain a YTD (year-to-date) average"),
                   (13, "balance of PKR 50,000/- or above in their current account relationship balance.")]
SERVICE_CHARGE = [(17, "Note: Applicable where the monthly average balance is less than Rs. 50,000/- on all Current and"),
                  (17, "Savings accounts other than regular PLS Saving Accounts and Conventional Current Accounts."),
                  (17, "6) Accounts in Unclaimed categories"), (17, "7) Accounts of School Management Committee (SMCs) duly constituted by Education Deptt, Govt. of Sindh"),
                  (17, "8) Nominated accounts against all types of Term Deposits"), (17, "11) Special Non-Chequeing Accounts of Exporters (Account Type-CP)")]


def _change(ids, note, quotes, balance=None):
    """note = a sentence to add at the end, or {id: sentence}"""
    return [(n, note[n] if isinstance(note, dict) else note, quotes, balance) for n in ids]


CHANGES = [
    # Urooj: the star of the rule stands at both columns of the table, so it is for every line. Freelancer: only at the debit card line, so the note says that it is not clear.
    ("UBL: the Rs. 50,000 balance (8 rows)", [
        *_change([2998], f"{FREE_ANYWAY} Free for normal accounts too (PDF page 42).", UROOJ_RULE),
        *_change([2999], WITH_50K, UROOJ_RULE, 50_000),
        *_change([1971, 1972, 1973], f"{FREE_ANYWAY} {NOT_CLEAR}", FREELANCER_RULE),
        *_change([3002], f"{FREE_ANYWAY} {NOT_CLEAR} Free for normal accounts too (PDF page 9).", FREELANCER_RULE),
        *_change([3003], f"{WITH_50K} {NOT_CLEAR}", FREELANCER_RULE, 50_000),
        *_change([3897], f"{WITH_50K} {NOT_CLEAR}", FREELANCER_RULE)]),  # only in words, as in row 3910: the file of this group has no field for the balance and one line of the PDF as proof
    ("HBL @Work: only salary-active accounts (11 rows)", _change([2436, 2437, 2438, 2439, 2440, 2441, 2442, 2443, 2444, 3597, 3612], SALARY_ACTIVE, WORK_RULE)),
    ("Meezan Plus: the rule for the first month (11 rows)", _change([1748, 1749, 1750, 2669, 2671, 2673, 2675, 2676, 2677, 2678, 2679], FIRST_MONTH, PLUS_RULE)),
    ("HBL Rs. 50 service charge: four more exemptions, and accounts that the page does not name (1 row)", _change([3596], NOT_NAMED, SERVICE_CHARGE)),
]

# ---------- 19 new rows, for the 16 services ----------

APP, PROOF = "mobile or WhatsApp banking subscription", "proof of life for pensioners"
UPKEEP, CARD, TRANSFER = 5, 3, 6  # service_category
BRANCHLESS, FREELANCER, SALARY, SENIOR, WOMEN, YOUTH, NAMED = 1, 4, 9, 10, 11, 12, 14  # account_type
WORK = {"Current": "UBL @ Work Current Account (salary below PKR 25,000)", "Current Plus": "UBL @ Work Current Plus Account (salary PKR 25,000 or more)",
        "Saving": "UBL @ Work Saving Account (salary PKR 25,000 or more)"}


def _new(number, bank, page, printed, category, account, product, service, frequency, quotes, note="", card=None, line="conventional", balance=None):
    """number = which of the 16 services"""
    row = dict.fromkeys(FIELDS) | {
        "doc_id": DOC[bank], "category_id": category, "account_type_id": account, "bank_product_name": product, "card_type": "debit" if card else None, "card_name": card, "product_line": line,
        "service_name": service, "status": "free", "is_up_to": False, "currency": "PKR", "frequency": frequency, "waiver_balance": balance and Decimal(balance),
        "condition_note": " ".join(filter(None, [f"Only for {product}.", note])), "pdf_page": page, "printed_page": str(printed), "original_text": None, "is_checked": True}
    return number, row, quotes


PENSION = ["Note: Konnect Pension accounts are exempt from all charges (covering withdrawals, deposits, transfers, and other relevant services), except", "IBFT & ATM withdrawals from other than HBL network."]
TEEN = "**MCB Teenager Account (Current & Savings)"
NEW = [
    _new(1, "HBL", 20, 20, UPKEEP, SENIOR, "HBL pension accounts", PROOF, "per_transaction", ["Biometric at Branches for proof of", "life against pension accounts", "Biometric at Konnect agent location", "Nil"],
         "Biometric check at a branch or at a Konnect agent."),
    *(_new(2, "HBL", 26, 26, TRANSFER, SENIOR, "HBL Konnect Pension account", service, "per_transaction", PENSION, note) for service, note in (
        ("cash withdrawal at an agent", ""), ("cash deposit at an agent", ""), ("money transfer at an agent", "Not for a transfer to another bank."),
        ("own-bank transfer, app or internet", "Not for a transfer to another bank."), ("ATM withdrawal, own bank's ATM", "Not at ATMs of other banks."))),
    _new(3, "HBL", 25, 25, UPKEEP, BRANCHLESS, "HBL Konnect", PROOF, "per_transaction", ["General Services", "Pensioner Proof of Life (POL)", "NIL"]),
    _new(4, "UBL", 15, 8, UPKEEP, YOUTH, "UBL First Minor Account", APP, "monthly", ["UBL First Minor Account", "UBL Net Banking / App Free"], "UBL net banking and app."),
    _new(5, "UBL", 75, 68, UPKEEP, WOMEN, "UBL Ameen Urooj Account", APP, "monthly",
         ["Segment - UBL Ameen Urooj Account", "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date)", "UBL Net Banking/App Free"],
         "UBL net banking and app. With a year-to-date average balance of Rs. 50,000 or above, otherwise the normal fee.", line="islamic", balance=50_000),
    _new(6, "MCB", 19, 17, UPKEEP, NAMED, "MCB Nayab Savings Account", APP, "monthly", ["**MCB Nayab Savings Account", "MCB Live Free"], "MCB Live, the app of the bank."),
    _new(7, "MCB", 19, 17, UPKEEP, NAMED, "MCB Nayab Current Account", APP, "monthly", ["**MCB Nayab Current Account", "MCB Live Free"], "MCB Live, the app of the bank."),
    _new(8, "MCB", 22, 20, CARD, NAMED, "MCB Teenager Account", "card issuance fee", "one_time", [TEEN, "Debit Card", "Free PayPak Classic Card (Issuance & Annual)"], "Current and saving account.", "PayPak Classic"),
    _new(9, "MCB", 22, 20, CARD, NAMED, "MCB Teenager Account", "card annual fee", "yearly", [TEEN, "Debit Card", "Free PayPak Classic Card (Issuance & Annual)"], "Current and saving account.", "PayPak Classic"),
    _new(10, "MCB", 22, 20, CARD, NAMED, "MCB Teenager Account", "card issuance fee", "one_time", [TEEN, "Debit Card", "Visa Silver Card (Free Issuance only)"],
         "Current and saving account. Only the issuance is free.", "Visa Silver"),
    _new("11 and 12", "ABL", 25, 25, UPKEEP, FREELANCER, "Allied Freelancer Account", APP, "monthly", ["Allied Freelancer Account", "2. Free Access to Internet Banking"],
         "Internet banking, current and saving account. Free for normal accounts too (PDF page 13)."),
    *(_new(13 + n, "UBL", 22, 15, UPKEEP, SALARY, product, APP, "monthly", [f"UBL @ Work {name} Account", "Internet Banking & Bill Payment Free"], "Internet banking and bill payment.")
      for n, (name, product) in enumerate(WORK.items())),
    _new(16, "UBL", 77, 70, UPKEEP, SALARY, "UBL Ameen @ Work UBL Ameen Employee Banking Account", APP, "monthly", ["UBL Ameen Employee Banking Account", "Net Banking Free"],
         "Net banking. For companies with at least 50 employees.", line="islamic"),
]


# ---------- before and after ----------

def file_rows():
    """The rows of the three JSON files that a reload would write"""
    return [r for name in ("partA", "partB", "g2") for r in json.loads((ROOT / f"data/extracted/structured_banks_{name}.json").read_text(encoding="utf-8"))["rows"]]


def in_files(row, files):
    """The words of the PDF in the JSON file for this row. Exactly one row must have the same account, service, condition and balance."""
    fits = [r for r in files if CODES[row["doc_id"]] == r["bank_code"] and all(r[k] == row[k] for k in ("bank_product_name", "service_name", "card_name", "product_line", "condition_note", "pdf_page"))
            and (r.get("waiver_balance") or 0) == (row["waiver_balance"] or 0) and r["status"] == row["status"]]
    if len(fits) != 1:
        sys.exit(f"{len(fits)} rows in the JSON files for {row['bank_product_name']}, {row['service_name']}: {row['condition_note']}")
    return fits[0]["original_text"]


def fill_new():
    """The new rows get their words of the PDF. Apply and undo both need them."""
    files = file_rows()
    for _, row, _ in NEW:
        row["original_text"] = in_files(row, files)


def planned(stored):
    """[(title, [(id, before, after, quotes)])]. stored = {fee_id: row}"""
    out, files = [], file_rows()
    for title, changes in CHANGES:
        rows = []
        for n, note, quotes, balance in changes:
            before = {k: stored[n][k] for k in FIELDS}
            after = before | {"condition_note": f"{before['condition_note']} {note}"}
            if balance:
                after["waiver_balance"] = Decimal(balance)
            after["original_text"] = in_files(after, files)
            rows.append((n, before, after, quotes))
        out.append((title, rows))
    return out


def stored_rows():
    ids = [n for _, changes in CHANGES for n, *_ in changes]
    return {r["fee_id"]: r for r in ask("select * from public.fee_item where fee_id = any(%s)", (ids,))}


def is_there(row):
    """The new row is in fee_item already"""
    return bool(ask("select 1 as x from public.fee_item where doc_id = %s and service_name = %s and bank_product_name = %s and card_name is not distinct from %s and product_line = %s",
                    (row["doc_id"], row["service_name"], row["bank_product_name"], row["card_name"], row["product_line"])))


def check(plan):
    """Problems with the plan, [] if none. The words of each new condition and each new row must be on their page."""
    bad = []
    for _, rows in plan:
        for n, before, after, quotes in rows:
            bank = CODES[before["doc_id"]]
            bad += [f"{n}: page {page} does not have {words!r}" for page, words in quotes if not on_page(bank, page, words)]
            if n != 3897:  # one line of the PDF is the proof in group 2
                bad += [f"{n}: {words!r} is not in the words kept with the row" for _, words in quotes if squash(words.removeprefix("Note: ")) not in squash(after["original_text"])]
            own = re.split(r": |\[PDF page \d+\]", before["original_text"])
            bad += [f"{n}: page {before['pdf_page']} does not have {part.strip()!r}" for part in own if part.strip() and not on_page(bank, before["pdf_page"], part.strip(" :"))]
            if after["condition_note"] == before["condition_note"]:
                bad.append(f"{n}: nothing changes")
    for number, row, quotes in NEW:
        bank = CODES[row["doc_id"]]
        bad += [f"new {number}: {words!r} is not in the words kept with the row" for words in quotes if squash(words.split("Segment - ")[-1]) not in squash(row["original_text"])]
        if not only_picture(bank, row["pdf_page"]):
            bad += [f"new {number}: page {row['pdf_page']} does not have {words!r}" for words in quotes if not on_page(bank, row["pdf_page"], words)]
        if is_there(row):
            bad.append(f"new {number}: {row['bank_product_name']}, {row['service_name']} is in fee_item already")
    return bad


# ---------- the review file ----------

def _show(value):
    return "empty" if value is None else f"{value:,.0f}" if isinstance(value, Decimal) else str(value)


def review(plan):
    changed, total = sum(len(rows) for _, rows in plan), ROWS_BEFORE + len(NEW)
    out = ["# Fixes for fee_item: before and after", "", "The user has approved these rows. Written with --apply, taken back with --undo.", "",
           f"- {changed} rows change. They keep their number, their fee and their page. {len(NEW)} rows are new. No row is deleted.",
           f"- fee_item: {ROWS_BEFORE:,} rows before, {total:,} after.", ""]
    for title, rows in plan:
        out += [f"## {title}", ""]
        for n, before, after, quotes in rows:
            out += [f"### Row {n}: {before['bank_product_name']}, {before['service_name']}" + (f", {before['card_name']}" if before["card_name"] else ""), "",
                    f"PDF page {before['pdf_page']}: \"{before['original_text']}\"", "",
                    "New condition, " + "; ".join(f"PDF page {page}: \"{words}\"" for page, words in quotes), ""]
            for field in ("condition_note", "waiver_balance"):
                if before[field] != after[field]:
                    out += [f"- {field} before: {_show(before[field])}", f"- {field} after: {_show(after[field])}"]
            out += [f"- original_text after: {after['original_text']}", ""]
    out += [f"## New rows ({len(NEW)} rows for the 16 services)", "", "Before: there is no row. Every new row has status free, no amount, currency PKR.", ""]
    for number, row, quotes in NEW:
        read = " (read from the picture of the page, it has no text)" if only_picture(CODES[row["doc_id"]], row["pdf_page"]) else ""
        out += [f"### Service {number}: {row['bank_product_name']}, {row['service_name']}" + (f", {row['card_name']}" if row["card_name"] else ""), "",
                f"PDF page {row['pdf_page']}{read}: " + "; ".join(f"\"{words}\"" for words in quotes), "",
                f"- {row['product_line']}, {row['frequency']}, waiver_balance {_show(row['waiver_balance'])}", f"- condition_note: {row['condition_note']}", ""]
    return "\n".join(out)


# ---------- the database ----------

def apply(conn, plan, table="public.fee_item"):
    _count(conn, ROWS_BEFORE, table)
    names = ", ".join(FIELDS)
    for _, rows in plan:
        for n, before, after, _ in rows:
            done = conn.execute(f"update {table} set condition_note = %s, original_text = %s, waiver_balance = %s where fee_id = %s and condition_note = %s and original_text = %s",
                                (after["condition_note"], after["original_text"], after["waiver_balance"], n, before["condition_note"], before["original_text"])).rowcount
            if done != 1:
                raise RuntimeError(f"Row {n} is not as expected. Nothing changed.")
    for _, row, _ in NEW:
        conn.execute(f"insert into {table} ({names}) values ({', '.join(['%s'] * len(FIELDS))})", [row[k] for k in FIELDS])
    _count(conn, ROWS_BEFORE + len(NEW), table)


def undo(conn, table="public.fee_item"):
    for _, row, _ in NEW:
        gone = conn.execute(f"delete from {table} where doc_id = %s and service_name = %s and bank_product_name = %s and card_name is not distinct from %s and original_text = %s",
                            (row["doc_id"], row["service_name"], row["bank_product_name"], row["card_name"], row["original_text"])).rowcount
        if gone != 1:
            raise RuntimeError(f"{gone} rows for {row['bank_product_name']}, {row['service_name']}. Nothing changed.")
    for n, old in json.loads(BACKUP.read_text(encoding="utf-8")).items():
        conn.execute(f"update {table} set condition_note = %s, original_text = %s, waiver_balance = %s where fee_id = %s",
                     (old["condition_note"], old["original_text"], old["waiver_balance"], int(n)))
    _count(conn, ROWS_BEFORE, table)


def _count(conn, want, table):
    total = conn.execute(f"select count(*) from {table}").fetchone()[0]
    if total != want:
        raise RuntimeError(f"{table} has {total} rows, not {want}. Nothing changed.")
    print(f"{table} has {total} rows.")


def try_it(plan):
    """Apply and undo on a temporary copy. The copy must differ in exactly the planned rows, and after the undo in none."""
    differ = "select count(*) from (select {0} from fee_try except select {0} from public.fee_item) x".format(", ".join(["fee_id", *FIELDS]))
    with connect() as conn:
        conn.execute("create temporary table fee_try on commit drop as select * from public.fee_item")
        conn.execute("alter table fee_try alter column fee_id set not null")
        conn.execute("alter table fee_try alter column fee_id add generated by default as identity (start with 1000000)")
        apply(conn, plan, "fee_try")
        print(f"After apply: {conn.execute(differ).fetchone()[0]} rows differ from fee_item, {sum(len(rows) for _, rows in plan) + len(NEW)} are planned.")
        undo(conn, "fee_try")
        print(f"After undo: {conn.execute(differ).fetchone()[0]} rows differ from fee_item.")
        conn.rollback()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    fill_new()
    if "--undo" in sys.argv:
        with connect() as conn:  # all or nothing
            return undo(conn)
    stored = stored_rows()
    plan = planned(stored)
    bad = check(plan)
    print("\n".join(bad) or f"{sum(len(rows) for _, rows in plan)} changed and {len(NEW)} new rows: every quote is on its page (read from the picture: {PDF['MCB']} page 22).")
    if bad:
        sys.exit("Nothing was written.")
    if "--review" in sys.argv:
        REVIEW.write_text(review(plan), encoding="utf-8")
        BACKUP.write_text(json.dumps({n: {k: None if r[k] is None else str(r[k]) for k in ("condition_note", "original_text", "waiver_balance")} for n, r in sorted(stored.items())},
                                     indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Written: {REVIEW.name}, {BACKUP.name}. Nothing in the database.")
    if "--try" in sys.argv:
        try_it(plan)
    if "--apply" in sys.argv:
        if not BACKUP.exists():
            sys.exit("Run --review first: the undo needs the backup file.")
        with connect() as conn:  # all or nothing
            apply(conn, plan)


if __name__ == "__main__":
    main()
