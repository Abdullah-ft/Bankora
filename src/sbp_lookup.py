"""Gets SBP rules from Supabase. The LangGraph agent will use this as a tool later."""
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row


def connect():
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
    return psycopg.connect(os.environ["SUPABASE_DB_URL"].strip(), connect_timeout=15, row_factory=dict_row)


def sbp_lookup(conn, account=None, customer=None, kind=None, group=None):
    """Rows that match every filter given. Empty list = not found, so never guess.

    account:  code in account_type, like 'asaan'
    customer: one customer_type or a list, like ['individual', 'salaried_or_retired']
    kind:     document, limit, eligibility or process
    group:    group_label, like 'source_of_income'
    """
    where, values = ["d.status = 'active'", "r.is_checked"], []
    if account:
        where.append("a.code = %s")
        values.append(account)
    if customer:
        where.append("r.customer_type = any(%s)")
        values.append([customer] if isinstance(customer, str) else list(customer))
    if kind:
        where.append("r.kind = %s")
        values.append(kind)
    if group:
        where.append("r.group_label = %s")
        values.append(group)
    return conn.execute(f"""
        select a.code as account, r.customer_type, r.kind, r.group_label, r.need, r.text,
               r.amount, r.currency, r.period, r.exception_note, r.original_text,
               r.pdf_page, r.printed_page, d.title as source, d.effective_from
        from public.account_requirement r
        join public.document d on d.doc_id = r.doc_id
        left join public.account_type a on a.account_type_id = r.account_type_id
        where {' and '.join(where)}
        order by r.req_id""", values).fetchall()
