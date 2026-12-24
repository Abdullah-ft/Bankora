"""Fills public.tax_rate for 2026-07-01 to 2027-06-30. Safe to run again: only the rows of these taxes and this period
are replaced. All or nothing. A row that a person has checked (is_checked = true) is never overwritten.

    python src/load_tax_rate.py --dry-run     # only show the rows, no database
    python src/load_tax_rate.py

The table has no column for notes, so a limit is in applies_to and an explanation of the source is in source_url.
Bank fees have one tax per region: sales tax in the provinces, federal excise duty in Islamabad. To look it up, use
applies_to = 'banking services' and the region, not the name of the tax.
"""
import argparse
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
FROM, TO = "2026-07-01", "2027-06-30"
FBR = "https://download1.fbr.gov.pk/Docs/"
CARD = FBR + "202681113864992WithholdingTaxRatesCard2027.pdf"  # 236Y is on PDF page 17, 231AB on page 10
ORDINANCE = FBR + "2026724177725705IncomeTaxOrdinanace2001.pdf"  # section 231AB(1), PDF pages 491-492: the Rs 50,000 limit
EXCISE = FBR + "20267171373633512FEDAct2005updatedupto30-06-2026.pdf"  # First Schedule, Table II

ABROAD, CASH, SALES, DUTY = "advance tax 236Y", "advance tax 231AB", "sales tax on services", "federal excise duty on services"
CARDS = "card payments abroad (credit, debit, prepaid)"
WITHDRAWAL = "cash withdrawal, when all withdrawals of one day together exceed Rs 50,000"
BANKING = "banking services"
# tax_name, applies_to, region, filer_status, percent, source_url
ROWS = [
    (ABROAD, CARDS, None, "filer", "0.5", CARD),
    (ABROAD, CARDS, None, "non_filer", "1.0", CARD),
    (CASH, WITHDRAWAL, None, "filer", "0", f"{CARD} ; limit: {ORDINANCE}"),
    (CASH, WITHDRAWAL, None, "non_filer", "0.8", f"{CARD} ; limit: {ORDINANCE}"),
    # Second Schedule, Part I, serial 1: all services 16% (PDF page 209); standard rate, section 2(41A) (page 79)
    (SALES, BANKING, "Punjab", "any", "16",
     "https://pra.punjab.gov.pk/Downloads/THE-PUNJAB-SALES-TAX-ON-SERVICES-ACT-2012-17th-Edition-2026-2027.pdf"),
    # section 8(1): standard rate 15% (PDF page 61); banks are not in the lists of exempt or reduced services
    (SALES, BANKING, "Sindh", "any", "15", "https://www.srb.gos.pk/srb/wp-content/uploads/2026/08/SSTOS_Act2011.pdf"),
    # section 9(1): standard rate 15% (PDF page 13); banks are not in the lists of exempt, higher or reduced services
    (SALES, BANKING, "KP", "any", "15", "https://kpra.gov.pk/wp-content/uploads/2026/09/KPSTSA-2022-Updated-Finance-act-2026.pdf"),
    # rate of 15% on every taxable service (PDF page 34)
    (SALES, BANKING, "Balochistan", "any", "15", "https://www.ebra.com.pk/storage/uploads/downloads/1785387363.pdf"),
    # not a sales tax. Serial 8: banking services 16% (PDF page 84). Note below the table: not in a province with its own sales tax (page 85)
    (DUTY, BANKING, "Islamabad", "any", "16", f"{EXCISE}#page=84 ; not levied in provinces with their own sales tax: {EXCISE}#page=85"),
]


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--dry-run", action="store_true")
    args = args.parse_args()
    for name, what, region, filer, percent, _ in ROWS:
        print(f"{percent:>4}%  {name} | {region or 'all Pakistan'} | {filer} | {what}")
    if args.dry_run:
        print(f"{len(ROWS)} rows. Nothing was loaded.")
        return

    load_dotenv(ROOT / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        sys.exit("SUPABASE_DB_URL is missing in .env")
    ours = "tax_name = any(%s) and effective_from = %s"
    key = ([ABROAD, CASH, SALES, DUTY], FROM)
    with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn:  # all or nothing
        if conn.execute(f"select count(*) from public.tax_rate where is_checked and {ours}", key).fetchone()[0]:
            sys.exit("Some of these rows have is_checked = true. Nothing changed.")
        others = f"select count(*) from public.tax_rate where not ({ours})"
        before = conn.execute(others, key).fetchone()[0]
        old = conn.execute(f"delete from public.tax_rate where {ours}", key).rowcount
        with conn.cursor() as cur:
            cur.executemany("""insert into public.tax_rate (tax_name, applies_to, region, filer_status, percent, source_url,
                               effective_from, effective_to, is_checked) values (%s, %s, %s, %s, %s, %s, %s, %s, false)""",
                            [(*row, FROM, TO) for row in ROWS])
        new = conn.execute(f"select count(*) from public.tax_rate where {ours}", key).fetchone()[0]
        if new != len(ROWS) or conn.execute(others, key).fetchone()[0] != before:  # an error here undoes everything
            raise RuntimeError(f"Expected {len(ROWS)} rows, database has {new}. Nothing changed.")
        # also counts rows that this program did not write: a bank fee must never get two taxes
        double = conn.execute("""select region, count(*) from public.tax_rate where applies_to = %s and effective_from <= %s
                                 and coalesce(effective_to, 'infinity') >= %s group by region having count(*) <> 1""", (BANKING, TO, FROM)).fetchall()
        if double:
            raise RuntimeError(f"More than one tax on bank fees: {double}. Nothing changed.")
        print(f"tax_rate: removed {old} old rows, saved {new} rows. {before} other rows were not touched.")


if __name__ == "__main__":
    main()
