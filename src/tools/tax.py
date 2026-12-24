"""Tax rates from public.tax_rate. A rate is never written in the program. Works with any psycopg connection."""
from psycopg.rows import tuple_row

from db import once

ABROAD = "advance tax 236Y"
BANKING = "banking services"
VALID = "effective_from <= %s and (effective_to is null or effective_to >= %s)"


def _rows(conn, sql, values):
    def work():
        with conn.cursor(row_factory=tuple_row) as cur:
            return cur.execute(sql, values).fetchall()
    return once((sql, repr(values)), work)


def rate(conn, tax, filer="any", region=None, day=None):
    """Exactly one rate must fit. None = no rate on this day."""
    found = _rows(conn, f"""select percent from public.tax_rate where tax_name = %s and filer_status = %s
                            and region is not distinct from %s and {VALID}""", (tax, filer, region, day, day))
    if len(found) > 1:
        raise LookupError(f"{len(found)} rates for {tax} {filer} {region}")
    return found[0][0] if found else None


def bank_fee_tax(conn, region, day):
    """The one tax on bank fees in this region: (name, percent). It does not ask for a tax by name, so two taxes can not be missed."""
    found = _rows(conn, f"select tax_name, percent from public.tax_rate where applies_to = %s and region = %s and {VALID}",
                  (BANKING, region, day, day))
    if len(found) != 1:
        raise LookupError(f"{len(found)} taxes on bank fees in {region}: {found}")
    return found[0]


def regions(conn):
    return [r[0] for r in _rows(conn, "select distinct region from public.tax_rate where applies_to = %s order by region", (BANKING,))]


def source(conn, tax, filer, region, day):
    """Where the rate comes from"""
    found = _rows(conn, f"""select source_url from public.tax_rate where tax_name = %s and filer_status = %s
                            and region is not distinct from %s and {VALID}""", (tax, filer, region, day, day))
    return found[0][0] if found else None
