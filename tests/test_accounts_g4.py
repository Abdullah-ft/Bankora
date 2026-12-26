"""Tests the tables of group 4 in Supabase against the files, and the view for the chat. Needs load_accounts_g4.py first. Changes nothing.

    python -m tests.test_accounts_g4
"""
import sys

from db import connect
from pipeline.load.load_accounts_g4 import check_database, check_files, read

done = failed = 0


def show(ok, text, problem=""):
    global done, failed
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    products, facts = read()
    check_files(products, facts)
    with connect() as conn:
        def rows(query, *values):
            return conn.execute(query, values or None).fetchall()
        with conn.transaction(force_rollback=True):
            try:
                check_database(conn, facts)
                show(True, "the tables are the same as the files, the public key can not read or write, fee_item 2239, account_perk 0")
            except RuntimeError as e:
                show(False, "tables, view and rights", str(e))
        got = rows("select distinct text from public.v_account_fact where status = 'not_opened'")
        show(got == [("not checked, the site refused access",)], "a page that was not opened: only the words of the user", str(got))
        got = rows("select distinct bank from public.v_account_fact where status = 'not_opened' order by 1")
        show([b for b, in got] == ["ABL", "HBL", "MCB"], "only for the three banks that refuse access", str(got))
        got = rows("select a.account_key, k from public.account_product a, unnest(array['who_for', 'open']) k where a.account_key not like '%%\\_all' and a.account_key <> 'sbp_asaan' and not exists "
                   "(select 1 from public.v_account_fact v where v.account_key = a.account_key and v.kind in (k, case k when 'open' then 'hold' else k end)) and %s", True)
        show(not got, "each account has a line for who it is for and for the balance, so no gap reads like \"does not exist\"", str(got))
        got = rows("select account_key from public.v_account_fact where kind = 'charge' and status = 'not_stated' order by 1")
        show([k for k, in got] == ["hbl_freelancer", "hbl_money_club", "hbl_nisa", "hbl_nisa_plus", "hbl_nisa_saving", "hbl_rutba"], "six HBL accounts: the monthly charge is not stated", str(got))
        got = rows("select account_type, type_note like '%%Special Savings Accounts%%' from public.account_product where account_key = %s", "meezan_plus")
        show(got == [("current remunerative", True)], "Meezan Plus: current remunerative, with the note", str(got))
        got = rows("select count(*) from public.v_account_fact where is_checked")[0][0], rows("select count(*) from public.v_account_fact")[0][0]
        show(got[0] == 0 and got[1] == 1052, "is_checked = false hides no row (1052 rows in the view)", str(got))
        got = rows("select distinct bank, product_line from public.v_account_fact where bank is not null order by 1, 2")
        show(got == [("ABL", "conventional"), ("HBL", "conventional"), ("HBL", "islamic"), ("MCB", "conventional"), ("MEEZAN", "islamic"), ("UBL", "conventional"), ("UBL", "islamic")], "banks and lines", str(got))
        got = rows("select distinct kind, status from public.v_account_fact where bank = 'HBL' and product_line = 'islamic' order by 1")
        show(got == [("open", "not_opened"), ("who_for", "not_opened")], "HBL Islamic: nothing but \"not checked\"", str(got))
        got = rows("select count(*) from public.v_account_fact where shown_name ~* 'found|does not say for whom' or account_type = 'not found' or text ~ '^No .*account\\.'")
        show(got == [(0,)], "no name says \"not found\", and no text says that a bank has no such account", str(got))
        got = rows("select distinct shown_name from public.v_account_fact where account_key like 'meezan%%\\_no\\_%%' and kind = 'who_for' and status = 'found' order by 1")
        show(len(got) == 5, "Meezan: five accounts for women, children, teenagers and freelancers have the name of the website", str(got))
        got = rows("select distinct account_key from public.v_account_fact v where shown_name is null and not exists (select 1 from public.v_account_fact w where w.account_key = v.account_key and w.web_name is not null and w.kind = 'who_for') order by 1")
        show([k for k, in got] == ["meezan_islamic_no_pensioners", "ubl_conventional_no_students", "ubl_islamic_no_students"], "no such account in the data: three entries have no name", str(got))
    print(f"{done - failed} of {done} passed.")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
