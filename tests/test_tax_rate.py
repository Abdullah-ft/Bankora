"""Tests public.tax_rate together with the bank fees in Supabase. No LLM, only fixed filters. Changes nothing.

    python -m tests.test_tax_rate          # after load_tax_rate.py
"""
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv

from tools.tax import bank_fee_tax, rate

DAY = date(2027, 1, 15)  # inside the period of the bank PDFs (January to June 2027) and of the taxes
ABROAD, CASH, SALES, DUTY = "advance tax 236Y", "advance tax 231AB", "sales tax on services", "federal excise duty on services"
REGIONS = {"Punjab": (SALES, 16), "Sindh": (SALES, 15), "KP": (SALES, 15), "Balochistan": (SALES, 15), "Islamabad": (DUTY, 16)}


def purchase_abroad(conn, amount, bank, card, filer, region):
    """Bank fee, sales tax or excise duty on the fee, advance tax on the amount, all together."""
    rows = conn.execute("""select percent, fixed_amount, min_amount, max_amount, tax_included, currency from public.v_fee
                           where bank = %s and category = 'pay_abroad' and card_name = %s and service_name = 'foreign purchase (POS / online)'
                           and status = 'charged' and account_type is null and effective_from <= %s and effective_to >= %s""", (bank, card, DAY, DAY)).fetchall()
    assert len(rows) == 1, f"{len(rows)} fees for {bank} {card}"
    percent, fixed, low, high, included, currency = rows[0]
    assert percent is not None and fixed is None and low is None and high is None and included is False and currency == "PKR", rows[0]
    fee = amount * percent / 100
    on_fee, advance = fee * bank_fee_tax(conn, region, DAY)[1] / 100, amount * rate(conn, ABROAD, filer, day=DAY) / 100
    return tuple(map(Decimal, (fee, on_fee, advance, fee + on_fee + advance)))


def main():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    url = (os.getenv("SUPABASE_DB_URL") or "").strip()
    if not url:
        sys.exit("SUPABASE_DB_URL is missing in .env")
    with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn:
        conn.read_only = True
        cases = [
            ("Rs 30,000 abroad, HBL Visa Chip, filer, Sindh: fee, sales tax, advance tax, total",
             purchase_abroad(conn, Decimal(30000), "HBL", "Visa Chip", "filer", "Sindh"), (1200, 180, 150, 1530)),
            ("Rs 30,000 abroad, HBL Visa Chip, filer, Islamabad: fee, excise duty, advance tax, total",
             purchase_abroad(conn, Decimal(30000), "HBL", "Visa Chip", "filer", "Islamabad"), (1200, 192, 150, 1542)),
            ("The first case for a non-filer", purchase_abroad(conn, Decimal(30000), "HBL", "Visa Chip", "non_filer", "Sindh"), (1200, 180, 300, 1680)),
            ("Cash withdrawal: filer, non-filer", (rate(conn, CASH, "filer", day=DAY), rate(conn, CASH, "non_filer", day=DAY)), (0, Decimal("0.8"))),
            *[(f"One tax on bank fees in {region}", bank_fee_tax(conn, region, DAY), want) for region, want in REGIONS.items()],
            ("Regions with a tax on bank fees, and rows for them", conn.execute(
                "select count(distinct region), count(*) from public.tax_rate where applies_to = 'banking services' or tax_name = any(%s)", ([SALES, DUTY],)).fetchone(), (5, 5)),
            ("The Rs 50,000 limit is in both rows for cash", conn.execute(
                "select count(*) from public.tax_rate where tax_name = %s and applies_to like '%%one day%%exceed Rs 50,000%%'", (CASH,)).fetchone(), (2,)),
            ("Rows still marked 'confirm'", conn.execute("select count(*) from public.tax_rate where source_url ilike '%confirm%'").fetchone(), (0,)),
            ("No rate before and after the period", (rate(conn, ABROAD, "filer", day=date(2026, 6, 30)), rate(conn, ABROAD, "filer", day=date(2027, 7, 1))), (None, None)),
        ]
    failed = 0
    for name, got, want in cases:
        failed += got != want
        words = ", ".join("none" if g is None else g if isinstance(g, str) else f"{float(g):,g}" for g in got)
        print(f"[{'PASS' if got == want else 'FAIL'}] {name}: {words}" + ("" if got == want else f", expected {want}"))
    print(f"{len(cases) - failed} of {len(cases)} passed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
