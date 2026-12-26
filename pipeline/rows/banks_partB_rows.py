"""Answers of Part B (groups transfer_atm and penalty), read by Claude Code on the PDF pages. No API was used.

One call of add() = one row. extract_banks_partB.py proves every row on the page. How `source` is written is explained
in extract_banks_partA.py.
    add(page, service, fee, source, ...)
fee: "free", "actual", "no" (not offered), "35" (Rupees), "USD 5", "0.1%" (a fee rate, never a discount)
lo:  the bank takes at least this amount ("whichever is higher")   -> min_amount
hi:  the bank takes at most this amount ("whichever is lower")     -> max_amount
"""
from pipeline.rows.banks_partA_rows import (ASAAN, BRANCHLESS, BUSINESS, FIRST_MONTH, FREE_ANYWAY, FREELANCER, FREELANCER_RULE, NAMED, NOT_CLEAR, PLUS_RULE, PREMIUM, ROSHAN, ROSHAN_BUSINESS, SALARY, SALARY_ACTIVE,
                                            SENIOR, SOHNI, WOMEN, WORK_RULE, YOUTH)

# group transfer_atm. Branch, app and ATM are always separate services.
ATM_OWN, ATM_OTHER = "ATM withdrawal, own bank's ATM", "ATM withdrawal, other bank's ATM"
ASK_OWN, ASK_OTHER = "ATM balance inquiry, own bank's ATM", "ATM balance inquiry, other bank's ATM"
SLIP_OWN, SLIP_OTHER = "ATM receipt, own bank's ATM", "ATM receipt, other bank's ATM"
MINI, BIO, CDM = "ATM mini statement", "ATM biometric or QR transaction", "cash deposit machine"
OWN_BRANCH, OWN_APP = "own-bank transfer, branch", "own-bank transfer, app or internet"
OWN_ATM, OWN_PHONE = "own-bank transfer, ATM", "own-bank transfer, phone banking"
IBFT_BRANCH, IBFT_APP, IBFT_ATM = ("other-bank transfer (IBFT), branch", "other-bank transfer (IBFT), app or internet",
                                   "other-bank transfer (IBFT), ATM")
RAAST_BRANCH, RAAST_APP, RAAST_ATM = "Raast transfer, branch", "Raast transfer, app or internet", "Raast transfer, ATM"
RTGS = "large transfer by RTGS, branch"
CNIC_BRANCH, CNIC_APP = "send money to a CNIC (pay anyone), branch", "send money to a CNIC (pay anyone), app or internet"
DEPOSIT, WITHDRAW, CHEQUE = "online cash deposit, other branch", "online cash withdrawal, other branch", "online cheque deposit, other branch"
PO, PO_CANCEL = "banker's cheque or pay order, issuance", "banker's cheque, pay order or draft, cancellation"
PO_COPY, PO_SEND, DRAFT = "banker's cheque or pay order, duplicate", "banker's cheque, courier delivery", "local demand draft, issuance"
CLEAR_CITY, CLEAR_SAME, CLEAR_FCY = "cheque clearing, other city", "cheque clearing, same day", "cheque clearing, foreign currency"
AGENT_IN, AGENT_OUT, AGENT_SEND = "cash deposit at an agent", "cash withdrawal at an agent", "money transfer at an agent"
# group penalty
STOP, STOP_PO = "stop payment of a cheque", "stop payment of a banker's cheque, pay order or draft"
BOUNCE, BOUNCE_COUNTER = "cheque return, your cheque (inward clearing)", "cheque return, at the cash counter"
BOUNCE_OUT = "cheque return, a cheque you deposited (outward clearing)"
DECLINED = "declined transaction in Pakistan"
LATE_LOCKER = "late locker fee"
FAILED = "failed standing instruction"

MOVE_SERVICES = [ATM_OWN, ATM_OTHER, ASK_OWN, ASK_OTHER, SLIP_OWN, SLIP_OTHER, MINI, BIO, CDM, OWN_BRANCH, OWN_APP, OWN_ATM, OWN_PHONE,
                 IBFT_BRANCH, IBFT_APP, IBFT_ATM, RAAST_BRANCH, RAAST_APP, RAAST_ATM, RTGS, CNIC_BRANCH, CNIC_APP, DEPOSIT, WITHDRAW, CHEQUE,
                 PO, PO_CANCEL, PO_COPY, PO_SEND, DRAFT, CLEAR_CITY, CLEAR_SAME, CLEAR_FCY, AGENT_IN, AGENT_OUT, AGENT_SEND]
PENALTY_SERVICES = [STOP, STOP_PO, BOUNCE, BOUNCE_COUNTER, BOUNCE_OUT, DECLINED, LATE_LOCKER, FAILED]
# Every bank must have an answer for these: a general row, or a not_found row made by the program.
CORE = {**{s: "transfer_atm" for s in (ATM_OWN, ATM_OTHER, ASK_OTHER, OWN_BRANCH, OWN_APP, IBFT_BRANCH, IBFT_APP, IBFT_ATM, RAAST_APP, DEPOSIT,
                                       WITHDRAW, PO, PO_CANCEL, PO_COPY)},
        **{s: "penalty" for s in (STOP, BOUNCE, BOUNCE_COUNTER, DECLINED, LATE_LOCKER, FAILED)}}
# Why a not_found row deserves a look.
WHY = {
    ("MCB", ATM_OWN): "PDF pages 24-25 only have the fee for other banks' ATMs and for foreign cards",
    ("MCB", OWN_APP): "PDF page 25 (MCB Live) has no line for a transfer inside MCB; PDF page 13 has it free between branches",
    ("MCB", IBFT_BRANCH): "PDF page 17 only has IBFT via Raast, free",
    ("MCB", DECLINED): "PDF page 24 has a declined transaction fee only for international transactions (Rs. 110)",
    ("UBL", "conventional", BOUNCE_COUNTER): "PDF page 11 has one fee for 'cheque return unpaid' and does not name the counter",
    ("UBL", "islamic", BOUNCE_COUNTER): "PDF page 73 names outward and inward clearing, not the counter",
    ("UBL", "islamic", PO_COPY): "PDF page 62 has the line 'Issuance of Duplicate Ameen Cashier's Cheque', but the charge is left empty",
    ("UBL", "islamic", OWN_APP): "the Ameen pages have it free by ATM and between branches, not for the app",
    ("UBL", "islamic", LATE_LOCKER): "PDF page 65 has the Ameen lockers without a late fee; PDF page 10 has 10%, but for conventional lockers",
    ("ABL", IBFT_BRANCH): "PDF page 2 only has the Raast transfer over the counter, free",
    ("HBL", RAAST_APP): "PDF page 25 has Raast only for the Konnect wallet, free",
}

FREQUENCY = {**dict.fromkeys(MOVE_SERVICES, "per_transaction"), SLIP_OWN: "per_receipt", SLIP_OTHER: "per_receipt",
             **dict.fromkeys((PO, PO_CANCEL, PO_COPY, PO_SEND, DRAFT), "per_item"), **dict.fromkeys((CLEAR_CITY, CLEAR_SAME, CLEAR_FCY), "per_cheque"),
             STOP: "per_instruction", STOP_PO: "per_instruction", BOUNCE: "per_cheque", BOUNCE_COUNTER: "per_cheque",
             BOUNCE_OUT: "per_cheque", DECLINED: "per_transaction", LATE_LOCKER: "yearly", FAILED: "per_attempt"}

rows, now = [], {}
UNNAMED = "The PDF does not name the channel."
CLASH = "The PDF contradicts itself:"


def account(code=None, product=None, section=None, bal=None, rule=None, note=None, look=None, clash=None, end=None):
    """All following rows are for this account. account() = normal accounts again.
    section = "p12:heading": rows of that page are looked for below this heading.
    bal, rule, note, look, clash, end: go to every row of this account (balance condition, its proof, its words, why to check,
    where the PDF contradicts itself, words behind the note of the row)."""
    page, _, heading = (section or "").partition(":")
    now.update(account=code, product=product, page=page and int(page[1:]), heading=heading, bal=bal, rule=rule, note=note, look=look, clash=clash, end=end)


def add(page, service, fee, source, note=None, bal=None, freq=None, tax=None, look=None, nth=0, gap=3, up_to=False, lo=None, hi=None,
        base=None, off=None, eye=None, clash=None, unnamed=False):
    """bal = balance that is needed to get the free service. look = why a person should check.
    base, off = the row with the list fee and the discount in %, if this fee comes from it.
    eye = words that are a drawing in the PDF and not text. A person has to look at the page image.
    clash = the two figures and their pages, if the PDF contradicts itself. unnamed = the PDF does not name the channel."""
    clash = clash or now["clash"]
    note = " ".join(filter(None, [f"Only for {now['product']}." if now["account"] else None, now["note"], note, now["end"],
                                  f"{CLASH} {clash}" if clash else None, UNNAMED if unnamed else None])) or None
    if now["heading"] and now["page"] == page:
        source = f">{now['heading']} | {source}"
    if now["rule"]:
        source = f"{source} | {now['rule']}"
    rows.append(dict(page=page, category="penalty" if service in PENALTY_SERVICES else "transfer_atm", service=service, fee=fee, lo=lo, hi=hi,
                     source=source, note=note, balance=bal or now["bal"], frequency=freq or FREQUENCY[service], tax=tax,
                     review="; ".join(filter(None, [look, now["look"]])) or None, nth=nth, gap=gap, up_to=up_to, account=now["account"],
                     product=now["product"], base=base, off=off, eye=eye))
    return rows[-1]


def each(page, services, fee, source, *args, **more):
    for service in services:
        add(page, service, fee, source, *args, **more)


def rows_of(bank):
    rows.clear()
    account()
    {"MEEZAN": meezan, "MCB": mcb, "UBL": ubl, "ABL": allied, "HBL": hbl}[bank]()
    account()
    return list(rows)


def listed(service, words=""):
    """List fees of normal accounts that were already added."""
    found = [r for r in rows if not r["account"] and r["service"] == service and words in (r["note"] or "")]
    assert found, (service, words)
    return found


def money(fee):
    currency, _, amount = fee.rpartition(" ")
    return f"{currency or 'Rs.'} {amount}"


def say(r):
    """The list fee in words."""
    ends = " and ".join(f"a {name} of {money(r[key])}" for key, name in (("lo", "minimum"), ("hi", "maximum")) if r[key])
    return (r["fee"] if "%" in r["fee"] else money(r["fee"])) + (f" with {ends}" if ends else "")


def cut(page, service, off, source, base, note=None, **more):
    """A discount: one row for each list fee, with the amount that the customer pays. The list fee stays in the evidence."""
    def less(fee):
        return fee and (f"{float(fee[:-1]) * (100 - off) / 100:g}%" if "%" in fee else f"{float(fee.replace(',', '')) * (100 - off) / 100:,.10g}")
    for b in base:
        add(page, service, less(b["fee"]), source, " ".join(filter(None, [
            b["note"], f"This is the amount after a {off}% discount on the list fee of {say(b)} (PDF page {b['page']}).", note])),
            lo=less(b["lo"]), hi=less(b["hi"]), freq=b["frequency"], base=b, off=off, up_to=b["up_to"], tax=b["tax"], **more)


ONLINE = (DEPOSIT, WITHDRAW, OWN_BRANCH)
FREE_25 = "Free up to Rs. 25,000 per month. Above that 0.1% of the amount or Rs. 200, whichever is lower."
SCHOOL = "To pay a fee of a school, university, HEC or board: 0.50% of the fee or Rs. 25, whichever is less."
NO_CHANNEL = dict(unnamed=True, look="the PDF does not name the channel, read as a branch service")
GRACE = "of the yearly locker rent, if the rent is more than 30 days late."


# ---------------------------------------------------------------- Meezan

def meezan():
    add(14, ATM_OWN, "free", "Cash Withdrawal – Meezan ATM | Free")
    add(14, ATM_OTHER, "35", "Cash Withdrawal – 1Link/MNET ATM | Rs. 35/- per transaction", "1Link and MNET ATMs.")
    add(14, ASK_OTHER, "4.67", "Balance Inquiry - 1Link/MNET ATM | Rs.4.67/- per inquiry", "1Link and MNET ATMs.")
    add(14, SLIP_OWN, "4.67", "(a) MBL Card at MBL ATM | Rs. 4.67/- per receipt")
    add(14, SLIP_OTHER, "4.67", "(b) MBL Card at Member Bank ATM | Rs. 4.67/- per receipt")
    add(15, SLIP_OWN, "4.67", "Receipt Printing - QR based withdrawal | Rs. 4.67/- per receipt", "For a cash withdrawal by QR code.")
    add(14, DECLINED, "99", "Rejected Local / Cross border | Rs. 99/- | ^(Per declined Transaction)", "The same fee in Pakistan and abroad.", gap=14)
    for service in (IBFT_APP, IBFT_ATM):
        add(15, service, "0.1%", "Interbank Fund Transfer Facility | Free IBFT - up to Rs.25,000/- per month | 0.1% of the transaction amount or Rs. 200, | "
            "^whichever is lower", FREE_25, hi="200", gap=30,
            look="the line stands under 'ADC Services' and does not name app or ATM, so both are here", unnamed=True)
    add(15, BIO, "20", "(i) Cardholder MBL Customers | Rs. 20/- per session", "Biometric withdrawal, customer with a card.", freq="per_session")
    add(15, BIO, "75", "(ii) Non-Cardholder MBL Customers | Rs. 75/- per session", "Biometric withdrawal, customer without a card.", freq="per_session")
    add(15, BIO, "20", "QR based cash withdrawal through | Rs. 20/- per session", "Withdrawal by QR code.", freq="per_session")
    add(15, CNIC_APP, "100", "Pay anyone | Rs. 100/- per transaction", look="the PDF only says 'Pay anyone' under 'ADC Services', it does not name the channel", unnamed=True)
    memo = "Issuance of Cheque Return Memo | Rs. 625/- (Flat) per Cheque (local & online) | ^Inward Clearing/ Fund Transfer/ | ^Cash Counter"
    for service in (BOUNCE, BOUNCE_COUNTER):
        add(12, service, "625", memo, "For insufficient funds, in inward clearing, fund transfer or at the cash counter.")
    add(12, CLEAR_FCY, "free", "US Dollar Clearing | Free", "US dollar cheques.")
    add(12, CLEAR_SAME, "500", "Same Day Clearing | Rs. 500/- (Flat) per instrument")
    add(12, CLEAR_CITY, "300", "Intercity Clearing | Rs. 300/- (Flat) per instrument")
    add(13, STOP, "300", "Cheque Stop Payment | Rs. 300/- for one cheque", "For one cheque.")
    add(13, STOP, "600", "Cheque Stop Payment | Rs. 600/- more than one cheque", "For more than one cheque.", gap=14)
    for text, note in (("Multiple Credit Transfer - MT 102", "MT 102, several payments in one message."), ("Single Credit Transfer - MT 103", "MT 103, one payment.")):
        add(13, RTGS, "free", f"{text} | Free* | ^* SBP has suspended charges till further instructions", f"{note} The State Bank has suspended the charge until further notice.", **NO_CHANNEL)
    add(13, DRAFT, "200", "(a) Up to Rs. 100,000 | Rs.200/- (Flat) | ^Drafts Drawn on HBL", "Draft drawn on HBL, up to Rs. 100,000.")
    add(13, DRAFT, "0.1%", "(b) Over Rs. 100,000 | 0.1%, minimum Rs. 500/- | ^Drafts Drawn on HBL", "Draft drawn on HBL, over Rs. 100,000.", lo="500")
    add(13, PO, "free", "Pay order Issuance | Free")
    add(13, PO_CANCEL, "375", "Instrument Cancellation charges | Rs.375/- (Flat) per PO / CDR / DD", "Pay order, call deposit receipt or demand draft.")
    add(13, STOP_PO, "375", "(a) Pay order / CDR | Rs.375/- (Flat) per instrument", "Pay order or call deposit receipt.")
    add(13, STOP_PO, "375", "(b) Demand Draft (Local) | Rs.375/- per instrument Plus Courier charges", "Local demand draft. Courier charges are added.")
    add(13, PO_COPY, "300", "Issuance of Duplicate Pay order | Rs.300/- (Flat) per instrument")

    account(PREMIUM, "Meezan Premium Banking", bal=3_000_000, rule="^p17:Equivalent to PKR 3 Million or more | ^b. Free Branch Banking Services",
            note="Free only with a quarterly average balance of Rs. 3 million in checking accounts, or Rs. 5 million with term deposits, or a salary of "
                 "Rs. 750,000 (PDF page 17), else the normal fee.", look="the bank can end the Premium service at its own choice (PDF page 17)")
    add(18, PO_CANCEL, "free", "2. Cancellation of Pay Orders, Demand Drafts and Foreign Demand Drafts")
    add(18, CLEAR_CITY, "free", "5. Inter City Clearing")
    add(18, CLEAR_SAME, "free", "6. Same Day Clearing")
    each(18, (BOUNCE, BOUNCE_COUNTER), "free", "8. Cheque Return Charges")
    add(18, STOP, "free", "11. Cheque Stop Payment")
    account(NAMED, "Meezan Plus Account", bal=200_000, rule="^Following waivers can be availed by Meezan Plus account holders who maintain monthly average "
            f"balance of Rs.200,000 or above** | {PLUS_RULE}", note=f"Free only with a monthly average balance of Rs. 200,000 or above in the previous month, else the normal fee. {FIRST_MONTH}")
    add(19, CLEAR_CITY, "free", "Intercity Clearing through NIFT | Free")
    add(19, STOP, "free", "Stop Payment Request | Free")
    add(19, PO_CANCEL, "free", "Pay Order / Return Cancellation | Free", look="the PDF says 'Pay Order / Return Cancellation'")
    account(NAMED, "Meezan Smart")
    add(23, BIO, "10", "Biometric Cash withdrawal | Rs.10/- with applicable taxes", "Biometric withdrawal.")


# ---------------------------------------------------------------- MCB

def mcb():
    account_600 = "- Issued by debit to account Rs. 600/- Flat"
    walk = "Paid in cash, by account holders and other persons"
    add(12, PO, "600", account_600, "Paid from the account.")
    add(12, PO, "975", "Upto Rs. 200,000 | Rs. 975/-", f"{walk}. Up to Rs. 200,000.")
    add(12, PO, "0.2%", "Exceeding Rs. 200,000 | Rs. 0.20% (Min Charges Rs. 975/- Max Charges Rs. 10,000/-)", f"{walk}. Over Rs. 200,000.", lo="975", hi="10,000")
    for service, head, debit, cash in ((PO_COPY, "(b) Issuance of Duplicate Banker's Cheque", "500", "1000"),
                                       (PO_CANCEL, "(c) Cancellation of Banker's Cheque", "500", "650")):
        old = " Also for an old demand draft or pay order." if service == PO_CANCEL else ""
        add(12, service, debit, f">{head} | - Issued by debit to account | Rs. {debit}/-", f"Paid from the account.{old}")
        add(12, service, cash, f">{head} | - Issued against cash (account holder & | Rs. {cash}/-", f"{walk}.{old}")
    add(13, PO, "0.5%", "^The Charges from student / any other person on behalf of the Student for issuing Banker's Cheque | exceed 0.50% of fee / dues or Rs. 25 "
        "(Inclusive of sales tax) per instrument whichever is less", SCHOOL, hi="25", tax="incl", up_to=True)
    city = "Within the city and to another city."
    add(13, DEPOSIT, "free", "Within City: Cash Deposits / Cash Withdrawals / | Free | ^Cash Deposits / Withdrawals Free", city)
    add(13, WITHDRAW, "free", "Within City: Cash Deposits / Cash Withdrawals / | Free | ^Cash Deposits / Withdrawals Free", city)
    add(13, OWN_BRANCH, "free", "Within City: Cash Deposits / Cash Withdrawals / | Free | ^Fund Transfer / Cheques | ^Funds Transfer / MCB Cheques Free", city)
    add(13, CHEQUE, "free", "Funds Transfer / MCB Cheques | Free | ^Fund Transfer / Cheques", f"MCB cheque between MCB branches. {city} The clearing of other banks' cheques has its own fees (PDF page 16).")
    add(13, CHEQUE, "free", "Cheques / instruments deposited for clearing by | Free | ^remote branch", "Cheque or instrument deposited for clearing at a remote branch. This is the service of the branch. The clearing of other "
        "banks' cheques through NIFT has its own fees (PDF page 16).", look="the PDF does not say if the NIFT clearing fee of PDF page 16 (Rs. 319) is added here")
    add(15, STOP, "700", "Charges per instruction | Rs. 700/- or equivalent for FCY", "Or the same value in foreign currency.")
    for text, fee, size in (("Rs. 250/- for Small", "250", "Small"), ("Rs. 400/- for Medium", "400", "Medium"), ("Rs. 600/- for Large / Extra Large", "600", "Large or extra large")):
        order = "Rs. 250/- for Small - Rs. 400/- for Medium - Rs. 600/-"
        add(15, LATE_LOCKER, fee, f"Late Payment Fee | {order} | ^for Large / Extra Large, Per Month with grace period of", f"{size} locker, per month, after one month of grace.", freq="monthly")
    add(16, BOUNCE, "800", "Charges For Cheques Returned - LCY / FCY (Inward) | Upto Rs. 800/- or equivalent for FCY",
        "For insufficient funds. Or the same value in foreign currency.", up_to=True)
    add(16, BOUNCE_COUNTER, "free", "^Where cheques returned on counter no charges will be recovered | returned on counter no charges will be recovered")
    nift = "The present rate of NIFT, it can change."
    others = "Clearing of other banks' cheques through NIFT. MCB cheques between MCB branches are free (PDF page 13)."
    read = "read as cheques of other banks: the PDF says 'Outward' and 'Present rate charged by NIFT', it does not say 'other banks'"
    for head, clear, one, back, money_note in ((">Same Day Cheque Clearing Charges - LCY (Outward)", CLEAR_SAME, "319", "491", "Same-day clearing."),
                                               (">Inter-City Cheque Clearing Charges - LCY (Outward)", CLEAR_CITY, "319", "319", "Clearing in another city.")):
        add(16, clear, one, f"{head} | a) Clearing Charges | Rs. {one}/- (Present rate charged by NIFT)", f"{others} {nift}", look=read)
        add(16, BOUNCE_OUT, back, f"{head} | b) Clearing Return Charges | Rs. {back}/- (Present rate charged by NIFT)", f"{money_note} {others} {nift}", look=read)
    head = ">Cheque Clearing Charges - FCY (Outward)"
    clash = "{} Rs. 639 on PDF page 16, but up to Rs. {} plus courier and telephone charges on PDF page 40 ('Local US $ collection & settlement')."
    look = "PDF page 40 may mean another way of collection, the PDF does not explain it"
    add(16, CLEAR_FCY, "639", f"{head} | a) Clearing Charges | Rs. 639/- or Equivalent (Present rate charged by NIFT)", f"Cheque of another bank. {nift}", look=look, clash=clash.format("clearing is", 300))
    add(16, BOUNCE_OUT, "639", f"{head} | b) Clearing Return Charges | Rs. 639/- or Equivalent (Present rate charged by NIFT)", f"Foreign currency cheque of another bank. {nift}", look=look, clash=clash.format("a return is", 450))
    add(17, RTGS, "220", "Monday to Friday 9:00 am to 4:30 pm 200 20 220 | ^SBP Charges Bank Charges Total Charges",
        "Monday to Friday, 9:00 am to 4:30 pm. Rs. 200 for the State Bank and Rs. 20 for MCB.", look="the PDF names 'MT 202', which is a transfer between banks; it does not name the channel, read as a branch service", unnamed=True)
    add(17, RAAST_BRANCH, "free", "IBFT via Raast | Free", look="stands in the branch part of the PDF, but the channel is not named", unnamed=True)
    # cards and app
    tax = dict(tax="incl")
    add(24, ATM_OTHER, "35", "Cash withdrawal made on 1Link ATMs: | *Rs. 35/- per transaction (Inclusive of FED / Sales Tax)", "1Link ATMs.", **tax)
    add(24, ASK_OTHER, "4.67", "Balance inquiry: MCB Customer at 1Link ATM | *Rs. 4.67/- per transaction (Inclusive of FED / Sales Tax)", "1Link ATMs.", **tax)
    for service in (SLIP_OWN, SLIP_OTHER):
        add(24, service, "4.67", "ATM Receipt Print charges for cash withdrawal | *Rs. 4.67/- per transaction (Inclusive of FED / Sales Tax) | ^and balance inquiry (on-us & off-us)",
            "For a cash withdrawal or a balance inquiry.", **tax)
    limit = ("^Monthly free limit of Rs. 25,000/- Per Account / Per Wallet | charges will be applicable at Rs. 200/- or 0.1% of the | ^transaction amount, whichever is lower. "
             "(No cap on | ^IBFT number of transactions) Inclusive of FED/Sales Tax")
    for page, ibft, raast in ((24, IBFT_ATM, RAAST_ATM), (25, IBFT_APP, RAAST_APP)):
        look = "stands under 'other charges for all debit cards', so read as ATM" if page == 24 else None
        add(page, ibft, "0.1%", limit, f"{FREE_25} The limit is per account or wallet.", hi="200", look=look, unnamed=page == 24, **tax)
        add(page, raast, "free", "IBFT via Raast | Free", look=look, unnamed=page == 24)
    add(25, MINI, "5", "MCB ATM) Rs. 5/- per Transaction | ^Mini Statement (MCB account statement from")
    add(25, BIO, "18", "Cardless biometric cash withdrawal | Rs. 18/- per Transaction | ^(MCB card at MCB ATM)", "At an MCB ATM.")
    for start, end, fee in (("1", "1,000", 45), ("1,001", "2,500", 90), ("2,501", "4,000", 130), ("4,001", "6,000", 170), ("6,001", "8,000", 225), ("8,001", "10,000", 260),
                            ("10,001", "13,000", 300), ("13,001", "16,000", 350), ("16,001", "20,000", 400), ("20,001", "25,000", 490)):
        add(25, CNIC_APP, str(fee), f"{start}-{end} {fee} | ^Money Transfer - MCB Live to CNIC", f"Rs. {start} to {end}, sent with MCB Live and paid out at an MCB branch. At most Rs. 25,000 per month.")

    # accounts
    after = "More at the normal fee, Rs. 600 from the account (PDF page 12)."
    base = f"^p12:{account_600}"

    def online(page, label, text="Free", note=None, services=ONLINE, **more):
        each(page, services, "free", f"{label} | {text}", " ".join(filter(None, [city, note])), **more)

    def cheques(page, count, label="Banker's Cheque", turn=1, words=None, **more):
        text = words or f"Free ({count}/month)"
        add(page, PO, "free", f"{label} | #{turn} {text} | {base}", f"{count} free per month. {after}", **more)

    for product, count in (("MCB Salary Club Current Account", 3), ("MCB Salary Club Savings Account", 1)):
        account(SALARY, product, "p18:**MCB Salary Club Account (Current and Savings)")
        online(18, "Intra City & Inter City (Deposit, Withdrawal and", gap=8)
        cheques(18, count, "Bankers cheque")
    for name, pay in (("Basic Current", "up to Rs. 50,000"), ("Classic Current", "Rs. 50,001 to 150,000"), ("Classic Plus Current", "Rs. 150,001 to 300,000"),
                      ("Premium Current", "Rs. 300,001 and above")):
        account(SALARY, f"MCB Works {name}", "p18:**MCB Works", note=f"Salary {pay}.")
        online(18, "Withdrawal, Fund Transfer", gap=10)
        add(18, CLEAR_CITY, "free", "Withdrawal, Fund Transfer | Free | ^and Clearing )", gap=10)
        if name != "Basic Current":
            add(18, ATM_OTHER, "free", "switch charges (off Net) | Free", gap=8)
            add(18, PO, "free", "Banker’s Cheque | Free")
    account(BUSINESS, "MCB Smart Business Account", "p18:**MCB Smart Business Account")
    online(18, "Intra City & Inter City")
    cheques(18, 5, "Bankers Cheques", words="5 Free / Month")
    add(18, PO_CANCEL, "free", "Cancellation of Bankers Cheques | Free")
    nayab = "the PDF does not say who Nayab is for"
    account(NAMED, "MCB Nayab Savings Account", "p19:**MCB Nayab Savings Account", look=nayab)
    online(19, "(Deposit, Withdrawal and", gap=8)
    cheques(19, 1, words="Free (1 / month)")
    account(NAMED, "MCB Nayab Current Account", "p19:**MCB Nayab Current Account", look=nayab)
    online(19, "(Deposit, Withdrawal and", gap=8)
    add(19, PO, "free", f"Banker’s Cheque | Free (2/month) | {base}", f"2 free per month at a monthly average balance up to Rs. 100,000. {after}")
    add(19, PO, "free", f"Banker’s Cheque | Free (10/month) | ^Rs. 100,000 to <1,000,000 | {base}",
        f"Free only with a monthly average balance of Rs. 100,000 to below 1,000,000: 10 per month, else 2 per month. {after}", bal=100_000)
    add(19, PO, "free", "Banker’s Cheque | Unlimited | ^Rs. 1,000,000 and above | ^Free (10/month)",
        "Free only with a monthly average balance of Rs. 1,000,000 and above: no limit, else 10 or 2 per month.", bal=1_000_000)
    for product, count, turn in (("MCB Freelancer Pak Rupee Current Account", 2, 1), ("MCB Freelancer Pak Rupee Savings Account", 1, 1)):
        account(FREELANCER, product, "p20:**MCB Freelancer Pak Rupee Account (Current & Savings)")
        online(20, "(Deposit, Withdrawal and", gap=8)
        cheques(20, count)
    account(SOHNI, "MCB Sohni Dharti Remittance Current Account", "p20:**Sohni Dharti Remittance Current Account")
    online(20, "Intra City & Inter City (Withdrawal and", services=(WITHDRAW, OWN_BRANCH), gap=8)
    cheques(20, 2, "Banker’s Cheque", words="Free (2 / month)")
    for page, product, title in ((20, "MCB Pensioners Account", "T MCB Pensioners Account (Current and Savings)"),
                                 (21, "MCB Senior Citizens Account", "U MCB Senior Citizens Account (Current and Savings)")):
        account(SENIOR, product, f"p{page}:{title[2:]}")
        each(page, ONLINE, "free", "Intra City & Inter City (Deposit, Withdrawal and Fund Transfer) - Free", city)
        cut(page, PO, 50, "Bankers Cheque (PO & DD) | ^50% waiver (Being Trade Discount, as per Bank’s Policy) from actual charges",
            [r for r in listed(PO) if r["fee"] != "0.5%"],
            "PDF page 42 gives the same to senior citizens from 65 years, pensioners and physically handicapped persons.",
            look="the PDF only says 'Bankers Cheque (PO & DD)', so cancellation and duplicate are not here")
    account(ROSHAN, "MCB Roshan Digital Account", "p21:**MCB Roshan Digital Account")
    each(21, (IBFT_APP, IBFT_ATM, IBFT_BRANCH), "free", "Inter Bank Funds Transfer | Free", look="the PDF does not name the channel, so all three are here", unnamed=True)
    each(21, (CLEAR_CITY, WITHDRAW, OWN_BRANCH, CHEQUE), "free", "Intercity Clearing / Withdrawal / | Free | ^Funds Transfer / Cheque", "To or in another city.")
    add(21, PO, "free", "xi) Banker’s Cheque | Free")
    account(ASAAN, "MCB Direct Asaan Digital Accounts", "p21:MCB Direct")
    each(21, ONLINE, "free", "Intra City & Inter City", city, eye="NIL", look="the word NIL is a drawing in the PDF, it was read on the page image")
    for product, count in (("MCB Young Current Account", 2), ("MCB Young Savings Account", 1)):
        account(YOUTH, product, "p21:**MCB Young Account (Current and Savings)")
        online(21, "(Deposit, Withdrawal and", gap=8)
        cheques(21, count, "Banker’s Cheque")
    account(PREMIUM, "MCB Privilege Banking", bal=2_000_000, rule="^Minimum Charges of Rs.1/- (or equivalent in FCY) per facility to be recovered from privilege | "
            "^Quarterly average Current deposit account balance of Rs. 2 Million and above", look="the PDF says 'Free' in the heading and Rs. 1 in the footnote",
            clash="PDF page 41 has 'Free Banking Facilities' in the heading, but a minimum of Rs. 1 per facility in the footnote on the same page.",
            note="A minimum of Rs. 1 per facility is taken. Needs a quarterly average of Rs. 2 million in current accounts or Rs. 5 million in total "
                 "deposits, else the normal fee.")
    for services, label in (((STOP,), "Stop Payment of Cheque"), ((PO,), "Banker's Cheque"), (ONLINE, "Intercity Deposit / Withdrawal / Transfer"),
                            ((CLEAR_SAME,), "Same Day Clearing Charges"), ((PO_CANCEL,), "Banker's Cheque Cancellation (for PKR A/c only)")):
        note = {ONLINE: "Another city.", (PO_CANCEL,): "Rupee account."}.get(services)
        each(41, services, "1", f"^Free Banking Facilities* | {label}", note, freq="per_facility")
    account(NAMED, "MCB Motherland Accounts", rule="^A minimum charge for Rs. 1/- per service, to be recovered for the following items",
            look="PDF page 13 has the online transactions free for all accounts",
            clash="Rs. 1 per service on PDF page 42, but free for all accounts on PDF page 13.")
    each(42, ONLINE, "1", "-Intercity / Intracity Cash Withdrawal / Deposit / Transfer", "Minimum charge per service.", freq="per_service")
    now["look"] = now["clash"] = None
    add(42, PO, "1", "-10 Banker’s Cheque (p.a.)", "Minimum charge per service, for 10 banker's cheques per year.", freq="per_service")


# ---------------------------------------------------------------- UBL

UBL_IBFT = "0.1% or Rs. 200 above Rs. 25,000 per month on PDF {}, but free from Rs. 1 to 50,000 in the first table on PDF page 38, which names app, net banking and ATM."
ALSO = "Free for normal accounts too (PDF page {})."


def ubl_stop(page, line, foreign):
    for service in (STOP, STOP_PO):
        what = None if service == STOP else "Pay order or demand draft."
        for currency, fee, text in (("PKR", "600", "For PKR. A/c - Rs. 600/-"), ("USD", "USD 10", foreign), ("GBP", "GBP 6", "GBP 6/- per instruction*"),
                                    ("EUR", "EUR 7", "EURO 7/- per instruction*"), ("AED", "AED 35", "AED 35/- per instruction*"), ("SAR", "SAR 35", "SAR 35/- per instruction*")):
            add(page, service, fee, f"^{line} | {text}", " ".join(filter(None, [what, f"For an account in {currency}. One instruction can cover a series of cheques."])))


def ubl_common(page, atm, transfers):
    """Lines that UBL (PDF pages 9, 10, 40) and UBL Ameen (62, 82) print in the same words."""
    city = "Within the city and to another city."
    for service, label, nth in ((DEPOSIT, "a) Cash Deposits (Charges are to be recovered from the Depositor)", 0),
                                (WITHDRAW, "b) Cash Withdrawals (Charges are to be recovered from", 0)):
        who = "The person who deposits pays." if service == DEPOSIT else None
        add(page, service, "free", f">{label} | i) Within City | Free | ^ii) Intercity Free", city, look=None)
    add(page, CHEQUE, "free", ">c) UBL Cheque Deposit | i) Within City and within the catchment area of one clearing house | Free | ^ii) Intercity Free", f"UBL cheque. {city}")
    add(page, OWN_BRANCH, "free", ">d) Online Funds Transfer in PKR (Account to Account transfer | i) Within City | Free | ^ii) Intercity Free", f"Rupee account. {city}")
    add(page, OWN_BRANCH, "free", ">Inter Branch (A/c to A/c) Foreign Currency | a) Within City | Free | ^b) Intercity Free", f"Foreign currency account. {city}")
    add(page, CLEAR_CITY, "free", "i) Intercity clearing charges | Free")
    add(page, CLEAR_SAME, "free", "ii) Charges for Sameday collection/clearing cheque through NIFT | Free")
    add(page, IBFT_BRANCH, "200", ">Inter Bank Fund Transfer- IBFT | i) Branches | Rs. 200/- (Flat)")
    lower = "0.1% of the transaction amount or Rs. 200, whichever is lower. (Charges are inclusive of"
    add(transfers, IBFT_APP, "0.1%", f"b) Above Aggregate Monthly Limit (Rs. 25,000) | {lower} | ^a) Up to Aggregate Monthly Limit (Rs. 25,000) Free", f"{FREE_25} ATM, app and net banking share the free limit.",
        hi="200", tax="incl", gap=4, look="the first table on PDF page 38 has it free from Rs. 1 to 50,000, the second one has this fee" if page == 9 else None,
        clash=UBL_IBFT.format("page 10 and in the second table on PDF page 38") if page == 9 else None)
    for service in (RAAST_APP, RAAST_ATM):
        add(transfers, service, "free", f"c) IBFT via Raast | Free | ^{'p9:' if page == 9 else ''}ii) ATM, Digital Application & NetBanking")
    # ATM
    ameen = atm == 82
    switch = 81 if ameen else 40
    add(switch, ATM_OTHER, "35", "Withdrawals on 1 Link ATM other than | Rs. 35/- | ^ii) Withdrawals on other switches (Mnet) Rs. 35/-" if ameen else
        "Withdrawals on 1 Link ATMs other than UBL | Rs. 35 | ^ii) Withdrawals on other Switches (Mnet) Rs. 35", "1Link and Mnet ATMs.")
    add(switch, ATM_OWN, "free", "UBL (No Charge on UBL cardholders" + " | ^withdrawing from UBL ATMs)" if ameen else "(No charge on UBL Card holders withdrawing | ^from UBL ATMs)".replace(" | ^", " "))
    add(atm, ASK_OTHER, "4.67", ">c) Balance Inquiry | i) Domestic Transaction | Rs. 4.67/- per transaction", look="the PDF only says 'Domestic Transaction', not if it is another bank's ATM")
    add(atm, DECLINED, "7", "i) Domestic E.com, - insufficient Balance or Excess Over Limit | Rs. 7/-" if ameen else "i) Domestic E-Commerce, Insufficient Balance or | Rs. 7/- | ^Excess Over Limit",
        "Online purchase in Pakistan, declined because of the balance or the limit.")
    add(atm, DECLINED, "100", "ii)E-commerce or International Transactions - Channel Disablement | Rs. 100/-" if ameen else "iii) E-commerce or International Transactions - | Rs. 100/- | ^Channel Disablement",
        "Online purchase, declined because this channel is switched off for the card.",
        look="the PDF says 'E-commerce or International Transactions'; read as also for online purchases in Pakistan. Group 1 has the same line for abroad")
    add(atm, OWN_ATM, "free", "i) Fund Transfer (UBL to UBL) | Free", gap=4)
    add(atm, BIO, "free", "i) UBL A/c holder on UBL ATM | Free", "UBL customer at a UBL ATM.")
    add(atm, SLIP_OWN, "4", "i) UBL Card at UBL ATM | Rs. 4/- per transaction" if ameen else "i) UBL Card Used at UBL ATM Receipt Fee | Rs. 4/- per transaction")
    add(atm, SLIP_OTHER, "4.67", "ii) UBL Card at other bank ATM | Rs. 4.67/- per transaction" if ameen else "ii) UBL Card at other Bank ATMs | Rs. 4.67/- per transaction")


def ubl():
    add(9, PO, "free", "a) Issuance of Cashier's Cheque / CBC - Through Account | Free", "Paid from the account.")
    add(9, PO, "free", "Educational Institution HEC/Board etc. | Free | ^d) Issuance of instrument for payment of fees/dues in favor of", "To pay a fee of a school, university, HEC or board.")
    add(9, PO_CANCEL, "free", "b) Cancellation of Cashier's Cheque /CBC For Account Holders | Free | ^For Non Account Holders Free", "For account holders and other persons.")
    add(9, PO_COPY, "free", "c) Issuance of Duplicate Cashier's Cheque /CBC | Free")
    ubl_common(9, 40, 10)
    add(40, IBFT_ATM, "0.1%", "Above Rs. 25,000(monthly limit)* | 0.1% of transaction amount | ^or Rs.200/- whichever is | ^lower. (Charges are inclusive | ^Upto Rs. 25,000(monthly limit)*",
        f"{FREE_25} ATM, app and net banking share the free limit.", hi="200", tax="incl", clash=UBL_IBFT.format("pages 10 and 40"),
        look="the first table on PDF page 38 has it free from Rs. 1 to 50,000")
    add(38, OWN_APP, "free", "Fund Transfers to UBL Branch A/C | 50,000 | Free | ^Channels Type - SMS, Omni & Digital App, USSD, Netbanking & ATM", "Rs. 1 to 50,000.",
        look="the table has no line for more than Rs. 50,000")
    add(55, CLEAR_FCY, "free", "Local USD Clearing through NIFT | Free", "US dollar cheques.")
    add(10, LATE_LOCKER, "10%", "b) Late payment charges | 10%* of the applicable | ^annually after rent is overdue for more than", f"10% {GRACE} Taken once a year, on top of the rent.", gap=4)
    add(11, RTGS, "free", "Monday to Friday 1:30 pm to 3:00 pm Free | ^3) 3rd Party Funds Transfer through Pakistan Real", "Monday to Friday, 9:00 am to 4:00 pm.", **NO_CHANNEL)
    ubl_stop(11, "6) Stop payment charges of Cheque /TT/RTC/ PO/DD", "USD 10/- per instruction*")
    line = "7) Charges for cheque return unpaid"
    for currency, fee, text in (("PKR", "1,000", "PKR 1,000/-, USD 5/-"), ("USD", "USD 5", "PKR 1,000/-, USD 5/-"), ("GBP", "GBP 3", "GBP 3/-, EUR 4/-"), ("EUR", "EUR 4", "GBP 3/-, EUR 4/-"),
                                ("AED", "AED 20", "AED 20/-, SAR 20/-"), ("SAR", "SAR 20", "AED 20/-, SAR 20/-")):
        add(11, BOUNCE, fee, f"^{line} | {text}", f"If the customer is at fault. For an account in {currency}.", look="the PDF does not say inward clearing or counter")

    # accounts
    def grid(page, code, product, title, lines, page_note=ALSO.format(9), **more):
        account(code, product, f"p{page}:{title}", note=page_note, **more)
        for services, source, *note in lines:
            each(page, services, "free", source, *note)

    star = dict(look="a note below this table asks for a year-to-date average balance of Rs. 50,000, but it has a star and this line has none; "
                "the service is free for normal accounts too")
    branch, clear, copy = "Inter Branch Online Transactions - Country Wide | Free", "Clean bill for Collection/lntercity Clearing | Free", "Duplicate Cashier's Cheque/ CBC | Free"
    for product in ("UBL Mukammal Current Account", "UBL Digital Mukammal Account"):
        grid(12, NAMED, product, "UBL Mukammal Current Account / Digital Mukammal Account", [
            (ONLINE, branch), ((PO,), "Issuance of Cashier's Cheque /CBC | Free"), ((PO_CANCEL,), "Cancellation of CC/ CBC | Free"), ((CLEAR_CITY,), clear), ((PO_COPY,), copy)], **star)
    grid(13, FREELANCER, "UBL Freelancer Account", "UBL Freelancer Account", [
        (ONLINE, "Inter Branch Online Transactions - Country Wide | #1 Free", f"{FREE_ANYWAY} {NOT_CLEAR}")], rule=FREELANCER_RULE, **star)
    account(FREELANCER, "UBL Freelancer Account", "p13:UBL Freelancer Account", bal=50_000,
            rule="^Note: Waivers can be availed by UBL Freelancer Account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/-",
            look="the note about the balance has a star and this line has none; the balance is set to be safe")
    add(13, ATM_OTHER, "free", "ATM - Off Us Transactions | #1 Free", f"Free only with a year-to-date average balance of Rs. 50,000 or above, else Rs. 35 (PDF page 40). {NOT_CLEAR}")
    add(13, IBFT_APP, "free", "Inter Bank Funds Transfer (App/ Net banking) | #1 Free",
        f"Free only with a year-to-date average balance of Rs. 50,000 or above, else the normal fee: 0.1% or Rs. 200, whichever is lower, above Rs. 25,000 per month (PDF page 10). {NOT_CLEAR}")
    grid(13, SOHNI, "UBL Sohni Dharti Remittance Current Account", "UBL Sohni Dharti Remittance Current Account", [
        (ONLINE, "Inter Branch Online Transaction - Country wide | Free"), ((PO, PO_CANCEL, PO_COPY), "Cashier's Cheque (Issuance/Cancellation/Duplicate) | Free")], **star)
    normal = "else the normal fee, which is also free (PDF page 9). The branch manager decides case by case."
    five = f"Free only with an average balance of Rs. 250,000 or above: 5 per month, {normal}"
    grid(14, BUSINESS, "UBL Business Partner", "BUSINESS PARTNER", [
        ((PO,), "Issuance of CC/CBC | 5", five), ((PO_CANCEL,), "Cancellation of PO/CC/CBC/DD or MT | 5", five), ((PO_COPY,), "Duplicate CC/CBC | 5", five),
        ((CLEAR_CITY,), "Clean Bills for Collection/Intercity Clearing | 5", five), (ONLINE, "Online IBTS Transactions-Country Wide | Free", f"Free only with an average balance of Rs. 250,000 or above, {normal}")],
        None, bal=250_000, rule="^Waiver Per Month Applicable On Avg. Balance of Rs. 250,000/- & above")
    grid(14, BUSINESS, "UBL Business Partner Plus", "BUSINESS PARTNER PLUS", [
        (ONLINE, "Inter Branch Online Transactions-Country Wide | Free"), ((PO,), "Issuance of Cashiers Cheque/CBC | Free"), ((PO_CANCEL,), "Cancellation of CC /CBC | Free"),
        ((CLEAR_CITY,), "Clean Bill For Collection/Intercity Clearing | Free"), ((PO_COPY,), "Duplicate Cashier’s Cheque/ CBC | Free")], **star)
    filer = "Tax filers. Free for normal accounts too (PDF page 9)."
    grid(15, NAMED, "UBL Good Citizen Account (tax filers)", "UBL Good Citizen Account", [
        ((DEPOSIT,), "a) Cash Deposit | #1 Free"), ((CHEQUE,), "b) Cheque Deposit | #1 Free"), ((OWN_BRANCH,), "c) Online funds Transfer | #1 Free"), ((WITHDRAW,), "d) Cash withdrawal | #1 Free"),
        ((PO,), "- Issuance of Cashier Cheque | #1 Free"), ((PO_CANCEL,), "- Cancellation of cashier Cheque | #1 Free"), ((PO_COPY,), "- Duplicate Cashier cheque | #1 Free"),
        ((CLEAR_CITY,), "- Clean Bill for collection/ Intercity Clearing | #1 Free")], filer, **star)
    grid(15, SENIOR, "UBL Pensioner Current Account", "UBL Pensioner Current Account", [
        (ONLINE, "Inter Branch Online Transactions - Country Wide | Free"), ((PO,), "Issuance of Cashiers Cheque ICBC | Free"), ((PO_CANCEL,), "Cancellation of CC/ CBC | Free"),
        ((CLEAR_CITY,), "Clean bill for Collection/Intercity Clearing | Free"), ((PO_COPY,), "Duplicate Cashier's Cheque/ CBC | Free")])
    rule = "Any Local Currency Current Account PKR 3 Million Quarterly"
    need = "Free only with a quarterly average of PKR 3 million in a current account, else the normal fee."
    clash = "PDF page 20 also speaks of a year-to-date average of Rs. 50,000 for the waivers, which does not fit the PKR 3 million"
    account(PREMIUM, "UBL Signature Priority Banking", bal=3_000_000, rule=f"^p19:{rule}", note=need, look=clash,
            clash="a quarterly average of PKR 3 million on PDF page 19, but a year-to-date average of Rs. 50,000 on PDF page 20.")
    add(19, PO, "free", "1) Issuance of Cashier's Cheque | Free", gap=6)
    add(19, PO_CANCEL, "free", "2) DD / MT / PO / Cashier's Cheque Cancellation Charges | Free")
    each(19, (DEPOSIT, CHEQUE, OWN_BRANCH), "free", ">a) Cash/Cheque Deposit & Account to Account | i) Within City | Free | ^ii) Intercity Free", "Within the city and to another city.")
    add(19, WITHDRAW, "free", ">b) Cash Withdrawal | i) Within City | Free | ^ii) Intercity Free", "Within the city and in another city.")
    add(19, CLEAR_CITY, "free", "b) Intercity Clearing Charges | Free")
    add(19, STOP, "free", "5) Stop payment of cheque drawn | Free")
    add(19, ATM_OTHER, "free", "i) Withdrawals on 1 Link ATMs other than UBL (No charge | ^ii) Withdrawals on other Switches (Mnet) | Free | ^9) a) Switch Transaction Fee", "1Link and Mnet ATMs.", gap=16)
    add(19, STOP_PO, "free", "10) Stop payment charges for DD / RT / Cashier’s | Free")
    add(19, BOUNCE_OUT, "free", "12) Charges for Cheque return unpaid | Free for outward clearing only", "Not for a cheque that you wrote yourself.", gap=14)
    each(20, (IBFT_APP, IBFT_ATM, IBFT_BRANCH), "free", "16) IBFT | Free", look="the PDF does not name the channel, so all three are here", unnamed=True)
    add(20, CLEAR_SAME, "free", "18) Same Day Clearing Charges | Free")
    add(20, CLEAR_FCY, "free", "19) FCY Collection/Local Clearing | Free")
    both = ("Inter-branch Online Transaction – (Within City) | Free", "Within the city.")
    other = ("Inter-branch Online Transaction – (Intercity) | Free", "To another city.")
    names = ("UBL @ Work Current Account", "UBL @ Work Current Plus Account", "UBL @ Work Saving Account")
    for name, pay in zip(names, ("salary below PKR 25,000", "salary PKR 25,000 or more", "salary PKR 25,000 or more")):
        lines = [(ONLINE, *both)] + ([(ONLINE, *other)] if name != names[2] else [])
        if name == names[1]:
            lines += [((PO,), "Cashiers Cheque | Free"), ((PO_COPY,), "Duplicate Cashiers Cheque | Free")]
        grid(22, SALARY, f"{name} ({pay})", name, lines)
        if name == names[1]:
            now["note"] = None
            add(22, ATM_OTHER, "free", "Switch Fees ( 1-Link / M-net ) | Free", "1Link and M-net ATMs.")
            each(22, (IBFT_APP, IBFT_ATM), "free", "IBFT (via Internet Banking/Digital App & ATM) | Free", "No monthly limit is named.")
    omni()
    ameen()


def omni():
    """UBL Omni wallet, PDF pages 36-38. The numbers of the 'Ref Grid' on page 36 do not fit the numbers on page 37, so the titles were used."""
    account(BRANCHLESS, "UBL Omni Wallet")
    for source, words in (("UBL Omni Wallet to UBL Branch Account", "To a UBL branch account"), ("UBL Omni Wallet to UBL Omni Wallet", "To another Omni wallet")):
        add(36, OWN_APP, "free", f"{source} | Free | @Customer App", f"{words}, by app, SMS or USSD.")
        add(36, AGENT_SEND, "free", f"{source} | Free | @Omni Agent", f"{words}.")
        if "Branch" in source:
            add(36, OWN_ATM, "free", f"{source} | Free | @USSDATM/CDM", f"{words}.")
        else:
            add(36, OWN_BRANCH, "free", f"{source} | Free | @Branch", f"{words}.")
    other = "UBL Omni Wallet to Other Bank account"
    add(36, IBFT_APP, "free", f"{other} | Free | @Customer App | ^p38:Inter Bank Fund Transfers 1 50,000 Free", "By app, SMS or USSD, Rs. 1 to 50,000.",
        look="PDF page 38 has 'free' for the wallet, and 0.1% or Rs. 200 above Rs. 25,000 per month for net banking and the digital app",
        clash="free from Rs. 1 to 50,000 on PDF page 36 and in the first table on PDF page 38, but 0.1% or Rs. 200 above Rs. 25,000 per month in the second table on PDF page 38 (net banking and digital app).")
    add(36, IBFT_ATM, "free", f"{other} | Free | @USSDATM/CDM | ^p38:Inter Bank Fund Transfers 1 50,000 Free", "Rs. 1 to 50,000.",
        look="PDF pages 10 and 40 have 0.1% or Rs. 200 above Rs. 25,000 per month for normal accounts",
        clash="free from Rs. 1 to 50,000 on PDF page 36 and in the first table on PDF page 38, but 0.1% or Rs. 200 above Rs. 25,000 per month for ATM transfers on PDF pages 10 and 40.")
    add(36, ATM_OWN, "free", "ii) Withdrawal from UBL ATM | Free")
    add(36, ATM_OTHER, "23.44", "i)Withdrawal from 1link ATMs(other than UBL) | 23.44", "1Link ATMs.", look="PDF page 40 has Rs. 35 for a normal UBL card; the PDF gives no 'Rs.' with this number")
    add(36, ASK_OWN, "free", "Balance Enquiry | Free | @USSDATM/CDM")
    add(36, DECLINED, "5", "Charges on Declined POS | 5 | @USSDATM/CDM", "Declined card payment in a shop.", look="no 'Rs.' in the PDF; printed in the column ATM/CDM")
    odd = "printed below 'Charges on Declined POS', but the text only names the ATM; it may be the receipt fee"
    add(36, DECLINED, "2.5", "i) UBL Card at UBL ATM | 2.5 | ^Charges on Declined POS", "UBL card at a UBL ATM.", look=odd)
    add(36, DECLINED, "3.13", "ii) UBL Card at member Bank ATM | 3.13 | ^Charges on Declined POS", "UBL card at an ATM of a member bank.", look=odd)
    add(36, CDM, "free", "Cash Deposit into UBL Omni wallet - Self Deposit | Free | @USSDATM/CDM", "Deposit into the own wallet.")
    add(37, AGENT_IN, "0.5%", ">Cash Deposit in Wallet - Omni Agent & Branch | 0.5% or Rs. 100 | ^whichever is lower", "Into the wallet, at an Omni agent or a UBL branch, Rs. 1 to 300,000.", hi="100")

    def slabs(service, title, table, note, look=None, against=None):
        """against: the other table of the PDF with the same title. Its fees for the same amounts go to the note."""
        def whole(n):
            return int(n.replace(",", ""))
        for start, end, fee, *more in table:
            text, why, words = (*more, None, None, None)[:3]
            clash = None
            if against:
                same = [f"Rs. {f} for Rs. {a} to {b}" for a, b, f, *_ in against if whole(a) <= whole(end) and whole(b) >= whole(start)]
                clash = f"PDF page 37 has Rs. {fee} in this table, but the other table with the same title on the same page has " + (
                    ", ".join(same) if same else "no fee for this amount, it ends at Rs. 300,000") + "."
            add(37, service, str(fee), f">{title} | {text or f'{start} {end} {fee}'}", " ".join(filter(None, [f"{note}, Rs. {start} to {end}.", words])),
                look="; ".join(filter(None, [look, why])) or None, clash=clash)

    twice = "PDF page 37 has two tables with this title and different fees (Rs. 50-500 and Rs. 150-300)"
    title = "Cash Deposit- UBL Branch Account Via Agent/Retailer"
    two = [("1", "1,000", 50, "1 1,000 50", "the next slab starts at 10,001, so Rs. 1,001 to 10,000 is missing in the PDF", "This table has no fee for Rs. 1,001 to 10,000 (PDF page 37)."),
           ("10,001", "20,000", 70), ("20,001", "25,000", 80), ("25,001", "50,000", 130), ("50,001", "70,000", 150),
           ("70,001", "100,000", 170), ("100,001", "250,000", 185), ("250,001", "400,000", 250), ("400,001", "500,000", 500)]
    four = [("1", "25,000", 150), ("25,001", "100,000", 200), ("100,001", "200,000", 250), ("200,001", "300,000", 300)]
    slabs(AGENT_IN, title, two, "Into a UBL branch account, table 2", twice, four)
    slabs(AGENT_IN, title, four, "Into a UBL branch account, table 4", twice, two)
    slabs(AGENT_SEND, "Person to Account Fund Transfers - P2A - Omni Agent", [
        ("1", "1,000", 90), ("1,001", "2,500", 90), ("2,501", "4,000", 100), ("4,001", "6,000", 120), ("6,001", "8,000", 130), ("8,001", "10,000", 140),
        ("10,001", "13,000", 150, "13,000 150", "the PDF prints the start of this slab as '0 00.'",
         "Printing error on PDF page 37: the slab starts with '0 00.'. It is read as 10,001, because the slab before ends at 10,000."), ("13,001", "15,000", 170), ("15,001", "20,000", 190), ("20,001", "25,000", 225)], "From a person to an account")
    slabs(AGENT_OUT, "Cash Withdrawal for UBL OMNI A/C Holder (Omni Shop)", [
        ("1", "25,000", 100), ("25,001", "40,000", 125), ("40,001", "70,000", 150), ("70,001", "100,000", 200, "70,0001 100,000 200", "the PDF prints '70,0001'",
         "Printing error on PDF page 37: the slab starts with '70,0001'. It is read as 70,001, because the slab before ends at 70,000.")], "From the wallet")
    slabs(AGENT_IN, "Cash Load into UBL Wiz Card Account from Omni Agent", [
        ("1", "1,000", 70), ("1,001", "2,500", 70), ("2,501", "4,000", 70), ("4,001", "6,000", 70), ("6,001", "8,000", 70), ("8,001", "10,000", 100), ("10,001", "13,000", 100),
        ("13,001", "15,000", 100), ("15,001", "20,000", 100), ("20,001", "25,000", 150), ("25,001", "40,000", 150), ("40,001", "60,000", 150)], "Into a UBL Wiz Card")


def ameen():
    account()
    add(62, PO, "free", ">a) Issuance of Ameen Cashier’s Cheque | Through Account | Free", "Paid from the account.")
    add(62, PO, "free", ">Educational Institution HEC/Board etc. | Through Account | Free | ^Through Cash (for Account Holder and non account holder) Free",
        "To pay a fee of a school, university, HEC or board, from the account or in cash.")
    twice = "PDF page 62 has the cancellation of a cashier's cheque / pay order free, PDF page 63 has Rs. 750 for DD/MT/PO"
    clash = "a cancellation is free on PDF page 62 (cashier's cheque or pay order), but Rs. 750 on PDF page 63 (DD, MT and PO)."
    add(62, PO_CANCEL, "free", ">b) Cancelation of Ameen Cashier’s Cheque | For Account Holder | Free | ^For Non- Account holder Free",
        "Cashier's cheque. For account holders and other persons.", look=twice, clash=clash)
    add(63, PO_CANCEL, "750", "8) DD/MT/PO Cancellation Charges | Rs. 750/- (flat)", "Demand draft, mail transfer or pay order.", look=twice, clash=clash)
    ubl_common(62, 82, 62)
    add(82, IBFT_ATM, "0.1%", "Above Rs. 25,000 (Monthly Limit)* | Rs. 200/- whichever is lower. (Charges | ^0.1% of the transaction amount or | ^are inclusive of sales tax/FED) | "
        "^p62:a) Up to Aggregate Monthly Limit (Rs. 25,000) Free", f"{FREE_25} ATM, app and net banking share the free limit.", hi="200", tax="incl")
    add(89, CLEAR_FCY, "free", "Local USD Clearing through NIFT | Free", "US dollar cheques.")
    add(72, RTGS, "free", "Monday to Friday 1:30 pm to 3:00 pm Free | ^3) 3rd Party Funds Transfer through Pakistan Real", "Monday to Friday, 9:00 am to 4:00 pm.", **NO_CHANNEL)
    ubl_stop(73, "6)Stop payment charges of Cheque /TT/PO/DD", "For F.C A/c - US $ 10/-")
    add(73, BOUNCE_OUT, "free", ">7) Charges for cheque return unpaid | a) Outward Clearing | Free")
    for currency, fee, text in (("PKR", "1,000", "PKR 1,000/- , USD 5/-"), ("USD", "USD 5", "PKR 1,000/- , USD 5/-"), ("GBP", "GBP 3", "GBP 3/-, EUR 4/-"), ("EUR", "EUR 4", "GBP 3/-, EUR 4/-"),
                                ("AED", "AED 20", "AED 20/-, SAR 20/-"), ("SAR", "SAR 20", "AED 20/-, SAR 20/-")):
        add(73, BOUNCE, fee, f"^7) Charges for cheque return unpaid | ^b) Inward Clearing | {text}", f"If the customer is at fault. For an account in {currency}.")

    def grid(page, code, product, lines, note=ALSO.format(62), title=None, **more):
        account(code, product, f"p{page}:{title or product}", note=note, **more)
        for services, source, *words in lines:
            each(page, services, "free", source, *words)

    no_copy = "The PDF gives no fee for a duplicate in the normal list (PDF page 62)."
    ytd = dict(bal=50_000, rule="^Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD")
    keep = "Free only with a year-to-date average balance of Rs. 50,000 or above, else "
    also = f"{keep}the normal fee, which is also free (PDF page 62)."
    title = "UBL Ameen Mukammal Account"
    grid(74, NAMED, title, [(ONLINE, "3. Inter Branch Online Transactions - Country Wide | #1 Free"), ((PO,), "4. Issuance of Ameen Cashier’s Cheque | #1 Free"),
                            ((PO_CANCEL,), "5. Cancellation of Ameen Cashier’s Cheque | #1 Free"), ((CLEAR_CITY,), "7. Clean Bill for Collection /Intercity Clearing | #1 Free")], also, **ytd)
    account(NAMED, title, f"p74:{title}", **ytd)
    add(74, PO_COPY, "free", "6. Duplicate Ameen Cashier’s Cheque | #1 Free", f"{keep}the normal fee. {no_copy}")
    grid(74, BUSINESS, "UBL Ameen Business Accounts (AFIDA, APA, ABA, AIA)", [
        (ONLINE, "Inter Branch Online Transaction-Country wide | Free"), ((PO,), "Issuance of Ameen Cashier’s Cheque | Free"), ((PO_CANCEL,), "Cancellation of Cashier Cheque | Free"),
        ((CLEAR_CITY,), "Clean Bill for Collection /Intercity Clearing | Free")], title="UBL Ameen Business Accounts")
    now["note"] = no_copy
    add(74, PO_COPY, "free", "Duplicate Ameen Cashier’s Cheque | Free")
    grid(75, SENIOR, "UBL Ameen Pensioner Account", [
        (ONLINE, "Inter Branch Online Transaction-Country wide | #1 Free"), ((PO,), "Issuance of Ameen Cashier’s Cheque | #1 Free"),
        ((PO_CANCEL,), "Cancelation of Ameen Cashier’s Cheque | #1 Free")])
    now["note"] = no_copy
    add(75, PO_COPY, "free", "Duplicate Ameen Cashier’s Cheque | #1 Free")
    account(FREELANCER, "UBL Ameen Freelancer Account", "p76:UBL Ameen Freelancer Account", **ytd)
    ibft = "the normal fee: 0.1% or Rs. 200, whichever is lower, above Rs. 25,000 per month (PDF page 62)."
    add(76, IBFT_APP, "free", "Inter Bank Fund Transfer (Digital Channel) | Free*", f"{keep}{ibft}")
    add(76, ATM_OTHER, "free", "ATM off Us Transactions | Free*", f"{keep}Rs. 35 (PDF page 81).")
    title = "Ameen Sohni Dharti Remittance Account"
    grid(76, SOHNI, f"UBL {title}", [(ONLINE, "Inter Branch Online Transaction - Country wide (local credit is not allowed) | Free", "Local credit is not allowed."),
                                     ((PO, PO_CANCEL), "Ameen Cashier's Cheque (Issuance/Cancellation/Duplicate) | Free")], also, title=title, **ytd)
    account(SOHNI, f"UBL {title}", f"p76:{title}", **ytd)
    add(76, PO_COPY, "free", "Ameen Cashier's Cheque (Issuance/Cancellation/Duplicate) | Free", f"{keep}the normal fee. {no_copy}")
    title = "UBL Ameen Good Citizen Account"
    both = f"Tax filers and non-filers. {CLASH} 'No requirement' for the balance of non-filers in the table on PDF page 77, but Rs. 50,000 for all in the note on the same page."
    grid(77, NAMED, title, [(ONLINE, "Inter branch Online | #1 Free", both), ((PO,), "4. Ameen Cashier’s Cheque Issuance | #1 Free", both),
                            ((PO_CANCEL,), "5. Cancellation of Ameen Cashier’s Cheque | #1 Free", both),
                            ((CLEAR_CITY,), "7. Clean Bill for collection/ Intercity | #1 Free", "Tax filers.")], also, **ytd,
         look="the table says 'No requirement' for the balance of non-filers, the note above the list asks for Rs. 50,000")
    account(NAMED, title, f"p77:{title}", rule="^Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD")
    add(77, PO_COPY, "free", "6. Duplicate Ameen Cashier’s Cheque | #1 Free", f"{both} {keep}the normal fee. {no_copy}", bal=50_000)
    star = "the discount has a star; it may point to the note on PDF page 76 about a year-to-date average of Rs. 50,000"
    cut(77, IBFT_APP, 50, "9. Inter Bank Fund Transfer (via Digital) | 50% discount* | ^monthly Avg Bal <500K", [r for r in listed(IBFT_APP) if r["page"] == 62],
        "Only for tax filers with a monthly average balance below Rs. 500,000 and a year-to-date average of Rs. 50,000 or above, else the normal fee.", bal=50_000,
        look=f"read as half of the rate and half of the maximum; {star}")
    add(77, IBFT_APP, "free", "9. Inter Bank Fund Transfer (via Digital) | 100% discount* | ^monthly Avg Bal >=500K",
        "Free only with a monthly average balance of Rs. 500,000 or above and only for tax filers, else 50% discount (tax filers) or the normal fee.", bal=500_000, look=star)
    add(77, ATM_OTHER, "free", "10. ATM Off-us Transaction | Free | ^monthly Avg Bal >=500K",
        "Free only with a monthly average balance of Rs. 500,000 or above and only for tax filers, else Rs. 35 (PDF page 81).", bal=500_000)
    title = "UBL Ameen @ Work UBL Ameen Employee Banking Account"
    firm = "For companies with at least 50 employees."
    grid(77, SALARY, title, [(ONLINE, "Inter Branch Online Transactions - within City | #1 Free | ^Inter Branch Online Transactions - intercity Free Free", firm),
                             ((PO,), "Issuance of Ameen Cashier’s Cheque | #1 Free", firm), ((PO_CANCEL,), "Duplicate & Cancelation of Ameen’s Cashier Cheque | #1 Free", firm)])
    now["note"] = firm
    add(77, PO_COPY, "free", "Duplicate & Cancelation of Ameen’s Cashier Cheque | #1 Free", no_copy)
    add(77, ATM_OTHER, "free", "Switch Fee | #1 Free", look="the PDF only says 'Switch Fee'")
    each(77, (IBFT_APP, IBFT_ATM, IBFT_BRANCH), "free", "Inter Bank Fund Transfer (IBFT) | #1 Free", look="the PDF does not name the channel, so all three are here", unnamed=True)
    account(PREMIUM, "UBL Ameen Signature Priority Banking", rule="^Waived on maintaining PKR 3 million monthly average balance in UBL Ameen",
            note="Members pay Rs. 3,000 per month for Signature Banking, or nothing with a monthly average balance of PKR 3 million.")
    add(79, PO, "free", "1) Issuance of Ameen Cashier’s Cheque | Free", gap=6)
    add(79, PO_CANCEL, "free", "2) Ameen Cashier’s Cheque Cancellation Charges | Free")
    each(79, (DEPOSIT, CHEQUE, OWN_BRANCH), "free", ">a) Cash / Cheque Deposit & Account to | i) Within City | Free | ^ii) Intercity Free", "Within the city and to another city.")
    add(79, WITHDRAW, "free", ">b) Cash Withdrawal | i) Within City | Free | ^ii) Intercity Free", "Within the city and in another city.")
    add(79, CLEAR_CITY, "free", "b) Intercity Clearing Charges | Free")
    add(79, STOP, "free", "5) Stop Payment of cheque drawn | Free")
    add(79, STOP_PO, "free", "8) Stop payment charges for Cashier’s Cheque | Free")
    add(79, BOUNCE_OUT, "free", "10) Charges for Cheque return unpaid | Free for outward clearing only", "Not for a cheque that you wrote yourself.")
    each(79, (IBFT_APP, IBFT_ATM, IBFT_BRANCH), "free", "15) IBFT | Free", look="the PDF does not name the channel, so all three are here", unnamed=True)
    add(79, CLEAR_SAME, "free", "18) Sameday Clearing Charges | Free")
    add(79, CLEAR_FCY, "free", "19) FCY Collection/Local Clearing | Free")
    each(79, (ATM_OWN, ATM_OTHER), "free", "20) ATM withdrawal (UBL/1Link/ Mnet) | Free")


# ---------------------------------------------------------------- Allied

def allied():
    walk = "Paid in cash, by account holders and other persons."
    add(1, PO, "500", "Rs. 500/- Flat for Current Account | ^(a) Issuance of Allied Banker Cheque (ABC) Payable at any", "Current account, paid from the account.")
    add(1, PO, "900", "Rs. 900/- Flat for Saving Account | ^(a) Issuance of Allied Banker Cheque (ABC) Payable at any", "Saving account, paid from the account.")
    add(1, PO, "0.2%", "0.20%, Minimum Rs.1,500/- | ^(a) Issuance of Allied Banker Cheque (ABC) Payable at any | ^Issued Against Cash", walk, lo="1,500")
    student = "HEC /Board etc. not to exceed 0.50% of fee /dues amount or Rs.25/- per instrument (including FED)"
    add(1, PO, "0.5%", f"^The charges for making the instrument for payment of fee dues in favour of educational institutions | {student} | ^whichever is less", SCHOOL, hi="25", tax="incl", up_to=True)
    student = "institutions, i.e., HEC /Board etc. not to exceed 0.50% of fee /dues amount or Rs.25/- per instrument"
    what = "Demand draft, pay order, call deposit receipt or banker's cheque."
    add(1, PO_CANCEL, "500", "Cancellation of Demand Draft/Pay Order/Call Deposit | Rs.500/- (Flat)", f"{what} Paid from the account.", gap=14)
    add(1, PO_CANCEL, "600", "Rs.600/- (Flat) | ^Cancellation of Demand Draft/Pay Order/Call Deposit | ^Issued Against Cash", f"{what} {walk}")
    add(1, PO_CANCEL, "0.5%", f"^The charges for cancellation of instruments issued for payment of fee dues in favour of educational | {student} | ^(including FED) whichever is less",
        SCHOOL, hi="25", tax="incl", up_to=True)
    add(1, PO_COPY, "500", "Issuance of Duplicate Call Deposit Receipt/Allied Banker | Rs.500/- Flat", "Paid from the account.", gap=14)
    add(1, PO_COPY, "600", "Rs. 600/- Flat | ^Issuance of Duplicate Call Deposit Receipt/Allied Banker | ^Issued Against Cash", walk)
    add(1, PO_COPY, "0.5%", f"^The charges for issuance of duplicate instrument issued for payment of fee dues in favour of educational | {student} | ^(including FED) whichever is less",
        SCHOOL, hi="25", tax="incl", up_to=True, nth=1)
    stopped = "The State Bank has suspended the charge."
    add(1, RTGS, "free", "From 9.00 AM to 1.00 PM | #1 Nil | ^Transfer of fund of Rs.1,000,000/- & above through Real | ^(Currently suspended by SBP)", f"MT 103, Rs. 1,000,000 and above. {stopped}", gap=6, **NO_CHANNEL)
    add(2, RTGS, "free", "From 9:00 AM to 3:45 PM | #1 Nil | ^Transfer of fund of Rs.100,000/- & above through Real | ^(Currently suspended by SBP)", f"MT 102, Rs. 100,000 and above. {stopped}", gap=6, **NO_CHANNEL)
    current = "Current account."
    add(2, WITHDRAW, "free", "(a) Cash Withdrawal Through Cheque | For Current & IBG Categories Account: Free", f"{current} Within the city and in another city.")
    add(2, DEPOSIT, "free", "(b) Cash Deposit | For Current & IBG Categories Account: Free", f"{current} Within the city and to another city.")
    add(2, OWN_BRANCH, "free", "(c) Account to Account Transfer | For Current Categories Account: Free", f"{current} Within the city and to another city.")
    saving = "Saving account."
    add(2, WITHDRAW, "20", "Upto Rs. 250,000 - Rs. 20 (to be charged from account holder)", f"{saving} Within the city, up to Rs. 250,000.")
    add(2, WITHDRAW, "free", "Above Rs. 250,000 - Free", f"{saving} Within the city, above Rs. 250,000.")
    add(2, WITHDRAW, "500", "Upto Rs.500,000 - Rs. 500/-", f"{saving} In another city, up to Rs. 500,000.")
    add(2, WITHDRAW, "0.12%", ">(a) Cash Withdrawal Through Cheque | Above Rs.500,000 - 0.12%, Maximum Rs. 3,000/-", f"{saving} In another city, above Rs. 500,000.", hi="3,000")
    add(2, DEPOSIT, "free", ">(b) Cash Deposit | a) Within City - Free", f"{saving} Within the city.")
    add(2, DEPOSIT, "600", "Upto Rs.500,000 - Rs. 600/-", f"{saving} To another city, up to Rs. 500,000.")
    add(2, DEPOSIT, "0.12%", ">(b) Cash Deposit | Above Rs.500,000 - 0.12%, Maximum Rs. 3,000/-", f"{saving} To another city, above Rs. 500,000.", hi="3,000")
    add(2, OWN_BRANCH, "free", ">(c) Account to Account Transfer | a) Within City - Free", f"{saving} Within the city.")
    add(2, OWN_BRANCH, "0.1%", "b) Intercity - 0.1 %, Minimum Rs.600/- Maximum Rs.3,000/-", f"{saving} To another city.", lo="600", hi="3,000")
    head = ">(d) Cheque / Instrument deposit for Clearing /"
    add(2, CHEQUE, "free", f"{head} | a) Within City - Free", "Cheque for clearing or collection, within the city.")
    add(2, CHEQUE, "0.1%", f"{head} | 0.1% Minimum Rs.300/- Maximum Rs.1,000/- for Current Account", f"{current} Cheque for clearing or collection, another city.", lo="300", hi="1,000")
    add(2, CHEQUE, "0.1%", f"{head} | 0.1% Minimum Rs.600/- Maximum Rs.3,000/- for Saving Account", f"{saving} Cheque for clearing or collection, another city.", lo="600", hi="3,000")
    add(2, RAAST_BRANCH, "free", "(e) RAAST Over-the-Counter Inter Bank Fund Transfer | Free")
    add(2, CNIC_BRANCH, "250", "Commission | Rs. 250/- | ^(f) Pay Anyone through Branch Counter (Fund Transfer from", "From an Allied account to the CNIC of any person.")
    # foreign currency, PDF page 20
    for service, head, fees, words in ((WITHDRAW, "(a) Online FCY Cash Withdrawal", ("US $ = 05", "GBP = 03", "EURO = 04", "JPY = 400"), "in"),
                                       (DEPOSIT, "(b) Online FCY Cash Deposit", ("US $ = 05", "GBP = 03", "EURO = 04", "JPY = 400"), "to"),
                                       (OWN_BRANCH, "(c) Online FCY Account to Account Transfer", ("US $ = 03", "GBP = 02", "EURO = 02", "JPY = 300"), "to")):
        add(20, service, "free", f"{head} | For Current & IBG Categories Account: Free", "Foreign currency, current account. At authorized branches only.")
        add(20, service, "free", f">{head} | a) Within City - No Charge", "Foreign currency, saving account. Within the city, at authorized branches only.")
        for currency, text in zip(("USD", "GBP", "EUR", "JPY"), fees):
            add(20, service, f"{currency} {int(text.split('= ')[1])}", f">{head} | {text} | ^b) Inter City Charges (Per transaction)",
                f"Foreign currency ({currency}), saving account. {words.title()} another city, at authorized branches only.")
    add(20, CLEAR_FCY, "550", "a) If credit to Pak. Rupees Account Rs.550/- per | ^(b) (I) Local USD cheques & drafts/ Collection and", "US dollar cheque, paid into a Rupee account. NIFT and collecting bank charges are included.")
    add(20, CLEAR_FCY, "USD 5", "b) If credit to Foreign Currency Account, USD 5/- | ^(b) (I) Local USD cheques & drafts/ Collection and", "US dollar cheque, paid into a foreign currency account. NIFT and collecting bank charges are included.")
    add(20, BOUNCE_OUT, "650", "Rs.650/- per returned cheque inclusive of NIFT | ^(ii) Return Cheque Charges", "US dollar cheque, Rupee account. NIFT charges are included.")
    add(20, BOUNCE_OUT, "USD 6", "USD 6/- or equivalent inclusive of NIFT charges | ^(ii) Return Cheque Charges", "US dollar cheque, foreign currency account. NIFT charges are included.")
    add(5, LATE_LOCKER, "10%", "4 Late Payment Charges on Locker Rent | 10% of the applicable annual locker rent with grace period of 30 days from the due date", f"Normal locker: 10% {GRACE}")
    add(6, LATE_LOCKER, "10%", "4 Digital Locker - Late payment charges | 10% of overdue locker rent with grace period of 30 days from the due date", "Digital locker: 10% of the overdue locker rent, after 30 days of grace.")
    # ATM and app
    basic = "Not for the Allied Basic Banking Account."
    link = "35 is the 1Link fee, it can change."
    add(12, ATM_OWN, "free", "(a) Charges on Cash Withdrawal Transactions (Domestic) - | No Charge")
    add(12, ATM_OTHER, "35", "(b) Charges on Cash Withdrawal Transactions (Domestic) - | Rs.35/- including FED or as applicable by 1Link", "Or the fee that 1Link sets.", tax="incl", gap=8)
    add(12, ASK_OWN, "free", "(e) Charges on Balance Enquiry - On net | No Charge")
    add(12, ASK_OTHER, "5.29", "(f) Charges on Balance Enquiry - Off net | Rs.5.29/- including FED per enquiry or as applicable by 1Link", "Or the fee that 1Link sets.", tax="incl")
    add(12, OWN_ATM, "free", "(h) Inter Accounts Funds Transfer through ATMs (Domestic - | Free")
    add(12, IBFT_ATM, "0.1%", "(I) Inter Bank Funds Transfer through ATMs (Domestic) | 0.1% or Rs. 200 per transaction whichever is lower including FED (Free Upto Rs. 25,000 Per Month Per",
        f"{FREE_25} The limit is per account.", hi="200", tax="incl")
    add(12, BIO, "15", "(j) Biometric Cardless Transaction Fee (On-Us only) | Rs. 15 per transaction", "At an Allied ATM. Card activation by biometric is free.")
    add(12, SLIP_OTHER, "4.67", "Balance Inquiry -Off Net | Rs.4.67/- Including FED or as applicable by 1Link", "For a cash withdrawal or a balance inquiry. Or the fee that 1Link sets.", tax="incl", gap=8)
    add(12, SLIP_OWN, "4.67", "Balance Inquiry -On Net | Rs.4.67/- Including FED or as applicable by 1Link", "For a cash withdrawal or a balance inquiry. Or the fee that 1Link sets.", tax="incl", gap=8)
    add(12, DECLINED, "90", "(c) Declined Transaction Fee (On Low Balance) on Visa | Rs. 90/- per transaction (applicable on cross border and local transactions)",
        "Visa cards, declined because of a low balance. The same fee in Pakistan and abroad.")
    add(13, OWN_APP, "free", "(iii) Fund Transfer to Own Account, Any ABL Account & Pay | ABL to ABL Transfer - Free", f"With myABL. {basic}")
    add(13, CNIC_APP, "200", "^Anyone | Pay anyone Rs 200/- Per transaction", f"With myABL. {basic}")
    add(13, IBFT_APP, "0.1%", "(iv) Inter Bank Funds Transfer through myABL (Domestic) | 0.1% or Rs. 200 per transaction whichever is lower including FED | ^(Free Upto Rs. 25,000 Per Month Per Account)",
        f"With myABL. {FREE_25} The limit is per account.", hi="200", tax="incl", gap=6)
    add(13, RAAST_APP, "free", "Raast Transactions are Free of Cost", "With myABL.")
    add(14, OWN_PHONE, "50", "(a) Funds Transfer – Own Account of Customer | Rs. 50/- per transaction", "To an own account.")
    add(14, OWN_PHONE, "50", "(b) Funds Transfer – Any ABL Account | Rs. 50/- per transaction", "To any other Allied account.")
    add(14, STOP, "750", "2 Stop Payment Instructions | Rs. 750/- per instruction for Rupee Current Account", "Current account.")
    add(14, STOP, "1,200", "2 Stop Payment Instructions | Rs.1200/- per instruction for Rupee Savings Account", "Saving account.", gap=14)
    add(14, STOP, "USD 10", "US$ 10/- per instruction for FC Accounts (or equivalent in other Foreign currencies) and FC Cheques / | ^Stop Payment Instructions",
        "Foreign currency account, or the same value in another currency.")
    add(14, FAILED, "200", "(b) Failed Standing Instructions due to error on | Rs.200/- per attempt", "If the customer made the error.")
    line = "^(a) Cheque returned Inward Clearing/Collection:"
    fault = "If the account holder is at fault, for example a low balance or a wrong signature."
    add(14, BOUNCE, "1,000", f"{line} | Rs. 1000/- per cheque from Issuer (Local Currency) for Current Account", f"{current} {fault}")
    add(14, BOUNCE, "1,300", f"{line} | Rs.1,300/- per cheque from issuer ( Local Currency ) for Saving Account", f"{saving} {fault}")
    add(14, BOUNCE, "USD 5", f"{line} | US$ 5/- per cheque from Issuer (or equivalent in other Foreign currencies)", f"Foreign currency, or the same value in another currency. {fault}")
    add(14, BOUNCE_COUNTER, "free", "(b) Cheque returned on counter | No Charges")
    nift = "NIFT charges are included."
    for page, service, head in ((14, CLEAR_SAME, "(a) Same day clearing (at the time of Lodgment)"), (15, CLEAR_CITY, "(b) Intercity clearing (at the time of Lodgment)")):
        add(page, service, "625", f"{head} | Rs.625/- for Current Account", f"{current} {nift}")
        add(page, service, "800", f"{head} | Rs.800/- for Saving Account", f"{saving} {nift}", gap=14)
    far = "Remote area clearing. Charges of other banks and dispatch are added."
    add(15, CLEAR_CITY, "0.25%", "(c) Remote Area Clearing | 0.25%, Minimum Rs. 300/-, Maximum Rs. 5,000/- for Current Account", f"{current} {far}", lo="300", hi="5,000")
    add(15, CLEAR_CITY, "0.25%", "(c) Remote Area Clearing | 0.25%, Minimum Rs. 500/-, Maximum Rs. 10,000/- for Saving Account", f"{saving} {far}", lo="500", hi="10,000", gap=14)

    # PDF page 23: the normal current account, free with a balance
    tiers = ((250_000, "of Rs. 250,000 to less than 500,000", "Rs.250,000 to less"), (500_000, "of Rs. 500,000 to less than 750,000", "Rs.500,000 to less"),
             (750_000, "of Rs. 750,000 and above", "Rs.750,000/- and"))
    normal = {CHEQUE: ("0.1%, minimum Rs. 300, maximum Rs. 1,000 (PDF page 2)", "p2:0.1% Minimum Rs.300/- Maximum Rs.1,000/- for Current Account"),
              PO: ("Rs. 500 (PDF page 1)", "p1:Rs. 500/- Flat for Current Account"), PO_CANCEL: ("Rs. 500 (PDF page 1)", "p1:Rs.500/- (Flat)"), PO_COPY: ("Rs. 500 (PDF page 1)", "p1:Rs.500/- Flat")}
    for service, label, counts in ((CHEQUE, "Cheque / Instrument deposit for clearing / collection by", (2, 4)), (PO, "Issuance of Demand Drafts / Allied Banker Cheque", (3, 6)),
                                   (PO_CANCEL, "Cancellation of Demand Drafts / Allied Banker Cheque", (1, 2)), (PO_COPY, "Duplicate Issuance of Demand Drafts / Allied Banker", (1, 2))):
        for (bal, words, head), count in zip(tiers, (*counts, None)):
            text = "FREE UNLIMITED" if not count else (f"{count} FREE" if service == CHEQUE else f"{count} FREE PER MONTH")
            fee, proof = normal[service]
            add(23, service, "free", f"{label} | {text} | ^{head} | ^{proof}",
                f"Free only with a monthly average balance {words} in a current account: {f'{count} per month' if count else 'no limit'}, else {fee}."
                + (" Another city." if service == CHEQUE else ""), bal=bal, gap=60 if service == CHEQUE else 25, look="the PDF names the account 'CURRENT ACCOUNT, 1001, 1008', read as the normal current account")

    # accounts
    online = ((DEPOSIT, "Online Cash Deposit"), (WITHDRAW, "Online Cash Withdrawal"), (OWN_BRANCH, "Online A/C to A/C Transfer"))
    account(ROSHAN, "Allied Roshan Digital Account / Simplified-Low Income RDA", "p14:Roshan Digital Account / Simplified-Low Income RDA")
    each(14, (IBFT_APP, IBFT_ATM), "free", "Inter Bank Fund Transfer (IBFT) Charges | Free", look="the PDF does not name the channel, so app and ATM are here", unnamed=True)
    account(ROSHAN_BUSINESS, "Allied NRP Business Value Account / Foreign Currency Business Value Account", "p14:NRP Business Value Account/Foreign Currency Business Value Account")
    each(14, (IBFT_APP, IBFT_ATM), "free", "Inter Bank Fund Transfer (IBFT) Charges | Free", look="the PDF does not name the channel, so app and ATM are here", unnamed=True)
    account(NAMED, "Allied Basic Banking Account")
    add(15, ATM_OWN, "free", "iii) Withdrawals through ABL ATM/VDC | iii) No Charges")
    account(BUSINESS, "Allied Business Account", "p22:PRODUCT NAME")
    for service, label in online:
        add(22, service, "free", f"{label} | Free (No minimum balance requirement)", "No minimum balance.")
    previous = dict(bal=25_000, note="Free only with an average balance of Rs. 25,000 in the previous month, else the normal fee.", rule="^Minimum Average Balance requirement. | ^Rs. 25,000/- in previous month")
    account(BUSINESS, "Allied Business Account", "p22:PRODUCT NAME", **previous)
    for service, label, text in ((CHEQUE, "Cheque / Instrument deposit for clearing / collection by", "FREE"), (PO, "Issuance of Demand Drafts / Allied Banker Cheque", "FREE"),
                                 (PO_CANCEL, "Cancellation of Demand Drafts / Allied Banker Cheque", "FREE"), (PO_COPY, "Duplicate Issuance of Demand Drafts / Allied Banker", "FREE"),
                                 (CLEAR_CITY, "Intercity Clearing / Remote Area Clearing (OBC)", "No Charges")):
        add(22, service, "free", f"{label} | {text}", gap=4)
    account(SALARY, "Allied Salary Management Account (Current)", "p22:PRODUCT NAME")
    for service, label in online:
        add(22, service, "free", f"{label} | ^Current account Free", "The saving variants pay the normal fee.")
    add(22, IBFT_APP, "free", "1- Free IBFT transactions in Tier 2", "The PDF says 'Free IBFT transactions in Tier 2'. The saving variants pay the normal fee.",
        look="the PDF does not explain 'Tier 2' and does not name the channel; it may be the part above Rs. 25,000 per month", unnamed=True)
    account(NAMED, "Allied Express Account", "p22:PRODUCT NAME")
    add(22, DEPOSIT, "no", "Online Cash Deposit | Not Applicable", "The PDF says 'Not Applicable'.", gap=30, look="the PDF does not say if the deposit is not possible or if no fee applies")
    for service, label in online[1:]:
        add(22, service, "free", f"{label} | Free", "No minimum balance.", gap=60 if service == OWN_BRANCH else 40)
    for bal, ages, text in ((10_000, "18 to 25", "Rs.10,000(18-25)"), (50_000, "26 to 35", "Rs.50,000(26-35)")):
        account(YOUTH, "Allied Youth / Youth Asaan Account", "p23:PRODUCT NAME", bal=bal, rule=f"^{text}", note=f"Age {ages}. Free only with an average balance of Rs. {bal:,}, else the normal fee.")
        for service, label in online:
            add(23, service, "free", f"{label} | Free", gap=60, look="the normal current account is free without a balance (PDF page 2)",
                clash=f"needs a balance of Rs. {bal:,} on PDF page 23, but free for current accounts without a balance on PDF page 2.")
    account(SENIOR, "Allied Senior Citizen Current Account", "p24:PRODUCT NAME", bal=50_000, rule="^Rs.50,000", note="Free only with an average balance of Rs. 50,000, else the normal fee.",
            look="the normal current account is free without a balance (PDF page 2)",
            clash="needs a balance of Rs. 50,000 on PDF page 24, but free for current accounts without a balance on PDF page 2.")
    for service, label in online:
        add(24, service, "free", f"{label} | Free", gap=60)
    account(SENIOR, "Allied Senior Citizen Saving Account", "p24:PRODUCT NAME", bal=100_000, rule="^Rs.100,000", note="Free only with an average balance of Rs. 100,000: 2 per month, else the fee for "
            "saving accounts (PDF page 2):")
    then = {DEPOSIT: "to another city Rs. 600, or 0.12% with a maximum of Rs. 3,000 above Rs. 500,000.",
            WITHDRAW: "Rs. 20 in the city up to Rs. 250,000, in another city Rs. 500, or 0.12% with a maximum of Rs. 3,000 above Rs. 500,000.",
            OWN_BRANCH: "to another city 0.1% with a minimum of Rs. 600 and a maximum of Rs. 3,000."}
    for service, label in online:
        add(24, service, "free", f"{label} | 2 FREE TRANSACTION PER MONTH", then[service], gap=60)
    account(FREELANCER, "Allied Freelancer Account", "p25:PRODUCT NAME", note="Current account. The saving variants pay the normal fee.")
    for service, label in online:
        add(25, service, "free", f"{label} | Current account Free", gap=40)
    account(WOMEN, "Allied Khanum Current Account", "p25:PRODUCT NAME", note="No minimum balance.")
    for service, label in online:
        add(25, service, "free", f"{label} | Free | @Current Account(Regular/Asaan)", gap=60)


# ---------------------------------------------------------------- HBL

def hbl():
    incl = "^(Charges are inclusive of FED/ST)"
    fifty = "with a monthly average balance of PKR 50,000 or above"
    # PDF page 7: banker's cheque
    add(7, PO, "750", "a Through A/C | Rs. 750/- Flat | ^HBL Conventional Current Account, if the monthly average balance is PKR | ^50,000/- or more",
        f"Paid from the account. A Conventional Current Account pays nothing {fifty}.", bal=50_000, look="the waiver balance is only for the Conventional Current Account, not for a saving account")
    add(7, PO, "0.5%", "HEC/Board etc. 0.50% of | ^fee/dues or Rs. 25/- per instrument*, whichever is less | ^*Charges amount should not exceed Rs. 25/- inclusive of FED/ST", SCHOOL, hi="25", tax="incl")
    add(7, PO_CANCEL, "750", "c Cancellation of Bankers Cheque | Rs. 750/- Flat | ^(iii) Issued in favour of Educational Institutions, HEC/Board etc.",
        "No charge if it was issued to an educational institution, HEC or board, or to a government department as security deposit.")
    add(7, PO_COPY, "750", "d Issuance of Replacement, in case of | Same as Banker's Cheque issuance charges | ^Through A/C Rs. 750/- Flat", "The PDF says: same as the issuance charge.", tax="yes")
    add(7, PO_SEND, "250", "e Courier Delivery of Banker's Cheque | Rs. 250/-", tax="no")
    # PDF page 7: online transactions. Page 8, note 8: the conventional current account is exempt from 4 a, c and g.
    exempt = "^p8:Note (8): Charges mentioned in Point 4 (a, c & g) above are not applicable to HBL Freedom on maintaining PKR 50,000 or above"
    more = "^p8:Accounts, and Conventional Current Accounts"
    not_current = "Not for a Conventional Current Account, which pays nothing (PDF page 8)."
    look = "note 8 on PDF page 8 names 'Conventional Current Accounts' without a balance"
    head = ">Inter Branch Online Transactions/ Cross Branch Offline Transfers"
    add(7, DEPOSIT, "free", f"{head} | Deposit (Cash) (i) Within City Free", "Within the city.")
    add(7, DEPOSIT, "625", f"{head} | (ii) Inter city Rs. 625/- Flat", f"To another city. The person who deposits pays. {not_current}", look=look)
    add(7, WITHDRAW, "100", f"{head} | (i) Within City Rs. 100/- Flat", f"Within the city. {not_current}", tax="yes", look=look)
    add(7, WITHDRAW, "560", f"{head} | (ii) Inter-city upto Rs. | Rs. 560/- Flat | ^500,000/- per transaction", f"In another city, up to Rs. 500,000. {not_current}", tax="yes", look=look)
    add(7, WITHDRAW, "0.18%", f"{head} | (iii) Inter-City Over Rs. | 0.18% of the transaction amount | ^500,000/- per transaction", f"In another city, over Rs. 500,000. {not_current}", tax="yes", look=look)
    each(7, (DEPOSIT, WITHDRAW), "free", f"^{head[1:]} | {exempt[1:].replace('p8:', '^p8:', 1)} | {more}", "Conventional Current Account, also in another city.", look=look)
    add(7, CHEQUE, "free", "f Cheque Deposits | Free | ^(HBL Cheque - For credit to HBL | ^(ii) Inter city Free", "HBL cheque, within the city and to another city.")
    add(7, CHEQUE, "400", "clearing and funds credited to HBL | Rs.400/- Flat | ^g Non-HBL Cheque deposited in local | ^Inter-city Branch Account", f"Cheque of another bank, credited to an account in another city. {not_current}", tax="yes", look=look)
    add(7, CHEQUE, "free", f"^g Non-HBL Cheque deposited in local | {exempt} | {more}", "Conventional Current Account: cheque of another bank, credited to an account in another city.", look=look)
    add(7, OWN_BRANCH, "free", "(ii) Inter city *NIL | ^Local Funds Transfers (LFTs) Online", "Rupee account, within the city and to another city.")
    for service in (DEPOSIT, WITHDRAW):
        add(7, service, "free", "d FCY Within City Deposit/ | Free", "Foreign currency, within the city.")
    foreign = (("USD", "USD = 5/-", "US$ = 5/-"), ("GBP", "GBP = 3/-", "GBP = 3/-"), ("EUR", "EUR = 4/-", "Euro = 4/-"), ("CNY", "CNY = 20/-", "CNY = 20/-"))
    for currency, text, _ in foreign:
        for service in (DEPOSIT, WITHDRAW):
            add(7, service, "0.1%", f"e FCY Intercity Deposit/ Withdrawal | 0.10% or Minimum - | ^{text}", f"Foreign currency ({currency}), another city. Decimals are rounded down.",
                lo=f"{currency} {text.split('= ')[1][:-2]}", tax="yes")
    add(5, OWN_BRANCH, "free", "LFFT within the same Branch or to | Free", "Foreign currency, same branch or same city.")
    for currency, _, text in foreign:
        add(5, OWN_BRANCH, "0.1%", f"Intercity LFFT | 0.10% | ^Minimum - US$ = 5/- | ^{text}", f"Foreign currency ({currency}), to another city. Decimals are rounded down.", lo=f"{currency} {text.split('= ')[1][:-2]}", tax="yes")
    # PDF page 8
    limit = "Rs. 25,001 and above | Up to 0.1% or Rs. 200 (inclusive of FED/ST) | ^Rs. 1 - 25,000 Free | ^0.1% or Rs. 200 whichever is"
    up = dict(hi="200", tax="incl", up_to=True)
    add(8, IBFT_BRANCH, "0.1%", f">Inter Bank Funds Transfer (IBFT) through Branch | {limit}", FREE_25, **up)
    add(8, RTGS, "free", "9:00 AM to 1:30 PM | *NIL | ^3rd Party Funds Transfer using SBP's RTGS System - MT-103 Facility | ^Threshold amount of 3rd Party Funds Transfer through RTGS via MT-103 is Rs. 1 Million",
        "MT-103, from Rs. 1 million. The charge can come back, if the State Bank says so.", **NO_CHANNEL)
    add(8, RTGS, "free", "First Batch 12:00 PM | *NIL | ^Threshold amount of 3rd Party Funds Transfer through RTGS via MT-102 is Rs. 100,000/-", "MT-102, from Rs. 100,000. The charge can come back, if the State Bank says so.", gap=5, **NO_CHANNEL)
    add(8, CLEAR_FCY, "350", "d Charges for US$ drafts/ cheques | Rs.350/- per instrument Flat", "US dollar cheque or draft.")
    add(9, CLEAR_CITY, "350", "e Intercity clearing through NIFT | Rs. 350/- per instrument Flat")
    add(9, CLEAR_SAME, "500", "f Same Day Clearing of Local | Rs. 500/- per collection")
    add(9, BOUNCE_OUT, "500", "g Returning Charges for Intercity | Rs. 500/- Flat", "Cheque from intercity clearing or collection. For collection, courier charges are added.")
    add(16, LATE_LOCKER, "10%", "b Late payment fee | 10% of the applicable annual advance locker rent with grace period of 30 days from the due date", f"10% {GRACE}")
    phone = "The same fee by phone banking (PDF page 22). Cheques in one sequence count as one instruction."
    add(18, STOP, "1,000", "6 Stop payment of cheque | (i) Rupee A/c Rs. 1,000/- Flat per instruction | ^p22:(i) Rupee A/c Rs. 1,000/- Flat per instruction", f"Rupee account. {phone}")
    add(18, STOP, "USD 15", "(ii) F.C. A/c US$ 15/- or equivalent Flat per instruction | ^p22:(ii) F.C. A/c US$ 15/- Flat per instruction (or equivalent in", f"Foreign currency account, or the same value. {phone}")
    fault = "If the customer is at fault, for example a low balance."
    add(18, BOUNCE, "1,000", "7 Charges on cheques returned in | (i) Rupee A/c Rs. 1,000/- Flat per cheque", f"Rupee account. {fault}")
    add(18, BOUNCE, "USD 6", "(ii) FC A/c US$ 6/- or equivalent Flat per cheque | ^Charges on cheques returned in", f"Foreign currency account, or the same value. {fault}")
    add(18, BOUNCE_COUNTER, "575", "8 Over the counter cash cheque | All types of A/cs Rs. 575/- or the respective equivalent", "For insufficient balance, all accounts. Or the same value in foreign currency.")
    # PDF page 22 and 23: ATM and app. The heading says that tax is included.
    atm = dict(tax="incl")
    add(22, ATM_OWN, "free", ">1.1 Cash Withdrawal | a HBL Card on HBL ATMs | Nil")
    add(22, ATM_OTHER, "35", f">1.1 Cash Withdrawal | b HBL Card on Other Local Bank | Rs. 35 per withdrawal | {incl}", **atm)
    for service, fee, text in ((SLIP_OWN, "3.13", "Rs. 3.13/- (HBL Card on HBL ATMs)"), (SLIP_OTHER, "4.67", "Rs. 4.67/- (HBL Card on Local Banks ATMs and Other Local Bank Card on HBL ATM)")):
        add(22, service, fee, f"^e Cash Withdrawal Receipt Charges | {text} | ^d Balance Inquiry Receipt Charges | {incl}", "For a cash withdrawal or a balance inquiry.", **atm)
    add(22, ASK_OWN, "free", ">1.2 Balance Inquiry | a HBL Card on HBL ATMs | Nil")
    add(22, ASK_OTHER, "4.67", f">1.2 Balance Inquiry | b HBL Card on Other Local Bank | Rs. 4.67/- per inquiry (PayPak, Visa, Master Card & Union Pay) | {incl}", **atm)
    add(22, MINI, "5", f"e HBL Card on HBL ATMs | Rs. 5/- (Green Visa, Gold Visa, Visa Chip, Union Pay, PayPak) | ^Mini Statement | {incl}", "At an HBL ATM.", **atm)
    add(22, OWN_ATM, "free", "Funds Transfer (HBL to HBL) | NIL")
    add(22, IBFT_ATM, "0.1%", limit, FREE_25, **up)
    add(22, CDM, "free", "1.4 Cash Deposit through Cash | Nil")
    add(22, BIO, "15", f"1.6 HBL-ATM Biometric Transactions | Rs. 15/- per transaction | {incl}", "At an HBL ATM.", **atm)
    add(22, OWN_PHONE, "free", ">HBL Phone Banking | a Funds Transfer | Nil")
    add(23, OWN_APP, "free", ">HBL Digital Channels (Mobile App/ WhatsApp Banking) | b Funds Transfer | Nil", "HBL Mobile App and WhatsApp Banking.")
    add(23, IBFT_APP, "0.1%", limit, f"HBL Mobile App and WhatsApp Banking. {FREE_25}", **up)

    # accounts
    keep = dict(bal=50_000, note="Free only with a monthly average balance of PKR 50,000 or above, else the normal fee.")
    work = "HBL @Work Account"
    account(NAMED, "HBL Freedom Account", **keep)
    add(7, PO, "free", "(a) HBL Freedom Account, HBL Haryali Account, and HBL Conventional Current Account, if the monthly average balance is PKR | ^50,000/- or more | ^Note (ii): No issuance charges on Banker's Cheque for:")
    add(7, PO_CANCEL, "free", "(a) HBL Freedom A/c if the monthly average balance is PKR 50,000/- or more | ^(iv) Following are exempted from these charges:")
    each(8, (DEPOSIT, WITHDRAW, CHEQUE), "free", exempt[4:])
    free_ibft = "accounts on maintaining PKR 50,000 or above monthly average balance"
    add(8, IBFT_BRANCH, "free", f"* Freedom {free_ibft}, and HBL | ^@Work accounts are exempted from IBFT Charges")
    add(22, IBFT_ATM, "free", f"* Freedom {free_ibft}, and HBL | ^@Work accounts are exempted from IBFT Charges")
    add(23, IBFT_APP, "free", f"* HBL Freedom {free_ibft} | ^HBL @Work accounts are exempted from IBFT Charges")
    add(9, CLEAR_CITY, "free", "(i) HBL Freedom A/c holder is exempted from these charges on maintaining PKR 50,000 or above monthly average balance")
    add(18, STOP, "free", "(3) HBL Freedom Account holder is exempted from these charges on maintaining PKR 50,000 or above the monthly average balance")
    add(18, BOUNCE, "free", "Account holder maintaining PKR 50,000 or above monthly average balance is exempted from these charges")
    account(NAMED, "HBL Haryali Account", **keep)
    add(7, PO, "free", "(a) HBL Freedom Account, HBL Haryali Account, and HBL Conventional Current Account, if the monthly average balance is PKR | ^50,000/- or more | ^Note (ii): No issuance charges on Banker's Cheque for:")
    account(NAMED, "HBL Haryali Account")
    add(7, PO_CANCEL, "free", "(c) HBL Haryali Account | ^(iv) Following are exempted from these charges:")
    others = "^p8:Note (8): Charges mentioned in Point 4 (a, c & g) above are not applicable to"
    names = "monthly average balance, HBL @Work Account Holders (Current, Saving & FCY), HBL ReadyCash customers, HBL Haryali"
    each(8, (DEPOSIT, WITHDRAW, CHEQUE), "free", f"{names} | {others}")
    add(9, CLEAR_CITY, "free", "(ii) HBL Haryali | ^Note (3): Following are exempted from these charges:")
    account(NAMED, "HBL ReadyCash")
    each(8, (DEPOSIT, WITHDRAW, CHEQUE), "free", f"{names} | {others}")
    add(9, CLEAR_CITY, "free", "(iii) HBL ReadyCash Customers | ^Note (3): Following are exempted from these charges:")
    account(WOMEN, "HBL Nisa Plus Current Account")
    add(7, PO, "free", "(b) HBL Nisa Plus Current Account | ^Note (ii): No issuance charges on Banker's Cheque for:")
    add(7, PO_CANCEL, "free", "(b) Nisa Plus Current Account | ^(iv) Following are exempted from these charges:")
    add(18, STOP, "free", "(4) HBL Nisa Plus Current Accountholders are exempted from these charges")
    account(SALARY, work, note="Current, saving and foreign currency account.", rule=WORK_RULE, end=SALARY_ACTIVE)
    add(7, PO, "free", "(c) HBL @Work Account (Current, Saving & FCY) | ^Note (ii): No issuance charges on Banker's Cheque for:")
    each(8, (DEPOSIT, WITHDRAW, CHEQUE), "free", f"{names} | {others}")
    add(5, OWN_BRANCH, "free", "Note: Free Intercity LFFT for HBL @Work Account (Current, Saving & FCY)", "Foreign currency, to another city.")
    add(8, IBFT_BRANCH, "free", "^@Work accounts are exempted from IBFT Charges")
    add(22, IBFT_ATM, "free", "^@Work accounts are exempted from IBFT Charges")
    add(23, IBFT_APP, "free", "HBL @Work accounts are exempted from IBFT Charges")
    add(22, ATM_OTHER, "free", "Free Cash Withdrawals from other Bank's ATMs for HBL @Work Account (Current, Saving & FCY)")
    exempt_c = "^Note (2): Charges mentioned under 4-c(i) are not applicable on the below account holders:"
    account(SENIOR, "HBL accounts of senior citizens")
    add(8, WITHDRAW, "free", f"Citizens or Physically Handicapped | {exempt_c} | ^pension purposes including widows/children of deceased employees eligible for family pension/ benevolent fund grant etc./ Senior".replace(
        "^pension purposes", "^and pension purposes"), "Within the city. Also for physically handicapped persons, and for salary and pension accounts of government staff.")
    account(YOUTH, "HBL student accounts")
    add(8, WITHDRAW, "free", f"3) Accounts of Students | {exempt_c}", "Within the city.")
    account(BUSINESS, "HBL Pay Business Banking")
    for service, label, fee, note in ((RTGS, "RTGS", "50", "On the HBL Pay Business Banking platform. On top of the State Bank charge."), (OWN_APP, "LFT", "20", None), (IBFT_APP, "IBFT", "75", None)):
        text = "Rs. 50/- over and above SBP charges" if service == RTGS else f"Rs. {fee}/-"
        add(23, service, fee, f">HBL Pay Business Banking Platform | {label} | {text}", note, tax="yes", look="PDF page 22 says that the charges of this part include FED/ST, the line says YES for FED/ST",
            clash=f"Rs. {fee} includes FED/ST by the heading on PDF page 22, but the line on PDF page 23 says YES for FED/ST.")

    # premium
    quarter = "Free only with a quarterly average balance of Rs. {} in a conventional current account, or one of the other ways on PDF page {}, else the normal fee."
    account(PREMIUM, "HBL Prestige", bal=5_000_000, rule="^p28:Conventional Current Account Rs. 5,000,000/- or equivalent Foreign Currency", note=quarter.format("5 million", 28))
    add(28, OWN_APP, "free", "a HBL Mobile Application | Free", "HBL Mobile App.")
    for service, label in ((PO, "c Issuance of Banker's Cheque"), (PO_CANCEL, "d Cancellation of Bankers Cheque"), (PO_COPY, "e Issuance of Replacement, in case of"),
                           (PO_SEND, "f Courier Delivery of Banker's Cheque")):
        add(28, service, "free", f"{label} | Free")
    add(28, DEPOSIT, "free", "g LCY/ FCY Cash Deposit | Free", "Rupee and foreign currency, within the city and to another city.")
    add(28, WITHDRAW, "free", "h LCY/ FCY Cash Withdrawal | Free", "Rupee and foreign currency, within the city and in another city.")
    add(28, CHEQUE, "free", "i Cheque Deposits | Free", "HBL cheques, and cheques of other banks credited to an account in another city.")
    add(28, OWN_BRANCH, "free", "j Local Funds Transfers (LFTs)/ | Free")
    add(28, STOP, "free", "l Stop payment of Cheque | Free")
    add(29, BOUNCE, "free", "m Charges on Cheque returned in | Free")
    add(29, BOUNCE_COUNTER, "free", "n Over the counter cash Cheque | Free")
    each(29, (IBFT_APP, IBFT_ATM, IBFT_BRANCH), "free", "p Interbank Funds Transfer (IBFT) | Free", look="the PDF does not name the channel, so all three are here", unnamed=True)
    add(29, CLEAR_SAME, "free", "t Same Day Clearing via NIFT | Free")
    add(29, RTGS, "free", "u Local Fund Transfers (RTGS) | Free", **NO_CHANNEL)
    account(PREMIUM, "HBL Prestige")
    for nth, kind in enumerate(("Prestige Semi Digital Locker", "Prestige Automated Locker")):
        add(30, LATE_LOCKER, "10%", f">{kind} | Late Payment Fee | 10% of the applicable annual advance locker rent with a grace period of 30 days from the due date", f"{kind}: 10% {GRACE}")
    for product, amount, words, text, heading in (("HBL Premium", 2_000_000, "2 million", "Rs. 2,000,000/- or equivalent Foreign Currency to", "Part U HBL PREMIUM"),
                                                  ("HBL Preferred", 500_000, "500,000", "Rs. 500,000/- or equivalent Foreign Currency to", "Part V HBL PREFERRED")):
        account(PREMIUM, product, f"p31:{heading}", bal=amount, rule=f"^Conventional Current Account {text}", note=quarter.format(words, 31))
        add(31, DEPOSIT, "free", "b Cash Deposit | Free", "Within the city and to another city.")
        add(31, WITHDRAW, "free", "c Cash Withdrawal | Free", "Within the city and in another city.")
        add(31, PO, "free", "f Issuance of Banker's Cheque | Free")
    konnect()


def konnect():
    """HBL Konnect wallet, PDF pages 23-26. The heading on page 23 says that tax is included."""
    account(BRANCHLESS, "HBL Konnect")
    incl = "^p23:HBL Branchless Banking/ HBL Konnect (Charges are inclusive of FED/ST)"
    tax = dict(tax="incl")
    add(23, AGENT_SEND, "10", f"Money Transfer - HBL Konnect Wallet to HBL Konnect Wallet at Agent Location | Rs. 10 per transaction | {incl}", "From wallet to wallet.", **tax)
    for start, end, fee in (("1", "1,000", 30), ("1,001", "2,500", 60), ("2,501", "4,000", 78), ("4,001", "6,000", 96), ("6,001", "8,000", 108), ("8,001", "10,000", 126), ("10,001", "13,000", 144),
                            ("13,001", "15,000", 156), ("15,001", "20,000", 186), ("20,001", "25,000", 204)):
        add(23, AGENT_SEND, str(fee), f">Money Transfer from CNIC to Other Bank Accounts at Agent's Location | Amount Rs. {start} - {end} | Rs. {fee} per transaction | "
            f"^Note: An additional Rs. 10 will be added as agent transfer charges | {incl}", f"Cash to an account at another bank, Rs. {start} to {end}. Rs. 10 agent transfer charge is added.", **tax)
    for start, end, fee in (("1", "200", 5), ("201", "500", 10), ("501", "1,000", 17), ("1,001", "2,500", 38), ("2,501", "4,000", 64), ("4,001", "6,000", 91), ("6,001", "8,000", 112), ("8,001", "10,000", 133),
                            ("10,001", "13,000", 200), ("13,001", "20,000", 280), ("20,001", "25,000", 310), ("25,001", "30,000", 343), ("30,001", "40,000", 448), ("40,001", "100,000", 553)):
        add(24, AGENT_OUT, str(fee), f">Cash Withdrawal from Konnect Account at Agent Location | Amount Rs. {start} - {end} | Rs. {fee} per transaction | {incl}",
            f"From the wallet, Rs. {start} to {end}. With a transaction package, only after its limit is used.", **tax)
    for start, end, fee in (("1", "1,000", 30), ("1,001", "2,500", 30), ("2,501", "4,000", 35), ("4,001", "6,000", 48), ("6,001", "8,000", 55), ("8,001", "10,000", 65), ("10,001", "13,000", 70),
                            ("13,001", "15,000", 120), ("15,001", "20,000", 150), ("20,001", "25,000", 180), ("25,001", "30,000", 210), ("30,001", "40,000", 240), ("40,001", "50,000", 270)):
        add(24, AGENT_IN, str(fee), f">Cash Deposit into HBL Core Banking Account at Agent's location | Transfer Amount Rs. {start} - {end} | Rs. {fee} per transaction | {incl}",
            f"Into a normal HBL account, Rs. {start} to {end}.", **tax)
    add(24, AGENT_IN, "0.5%", "2 Cash Deposit - HBL Konnect Wallet Account | 0.5% of Deposit Amount plus tax", "Into the wallet.",
        clash="0.5% plus tax on PDF page 24, but the heading on PDF page 23 says that the charges include FED/ST.",
        look="stands under 'Services ... via HBL Mobile App', the PDF does not say where the cash is paid in; tax is extra on this line")
    add(24, OWN_APP, "free", "i) Money Transfer Sending | NIL | ^Funds Transfer - HBL Konnect Wallet Account to HBL Konnect Wallet Account (L1)", "To another Konnect wallet.")
    add(24, OWN_APP, "free", "Fund Transfer | *NIL | ^Funds Transfer - HBL Konnect Wallet Account to HBL Core Banking Account", "To a normal HBL account.")
    add(25, IBFT_APP, "0.1%", "Rs. 25,001 and above | Up to 0.1% or Rs. 200 (inclusive of FED/ST) | ^Rs. 1 - 25,000 Free | ^may be charged up to 0.1% or Rs. 200 whichever is", FREE_25, hi="200", tax="incl", up_to=True)
    for start, end, fee in (("1", "500", 12), ("501", "1000", 25), ("1,001", "2,500", 40), ("2501", "4000", 50), ("4,001", "6,000", 60), ("6,001", "8,000", 75), ("8,001", "10,000", 90), ("10,001", "13,000", 100),
                            ("13,001", "16,000", 125), ("16,001", "20,000", 150)):
        add(25, ATM_OWN, str(fee), f">Cash Withdrawal from HBL ATM - HBL Konnect Wallet Account | Transfer Amount Rs. {start} {'-' if start == '501' else '- '}{end} | Rs. {fee} per transaction | "
            f"^p26:Free ONUS ATM Cash Withdrawal Limit/ | {incl}",
            f"Rs. {int(start.replace(',', '')):,} to {int(end.replace(',', '')):,}. Only after the free monthly limit of the card is used: Rs. 200,000 for most Konnect cards, Rs. 30,000 for Kissan cards "
            "(PDF page 26). Pension accounts do not pay.", **tax)
    head = ">ATM Charges - HBL Konnect Wallet Account"
    add(25, ATM_OTHER, "35", f"{head} | i) Cash Withdrawal | Rs. 35/- per withdrawal (Non-HBL ATM) | {incl}", **tax)
    add(25, SLIP_OWN, "3.13", f"{head} | ii) Cash Withdrawal Print Receipt | Rs. 3.13/- per transaction (HBL ATM) | {incl}", "For a cash withdrawal.", **tax)
    add(25, SLIP_OTHER, "4.67", f"{head} | Rs. 4.67/- per transaction (Non-HBL ATM) | {incl}", "For a cash withdrawal.", **tax)
    add(25, ASK_OWN, "3.13", f"{head} | iii) Balance Inquiry | Rs. 3.13/- per inquiry (HBL ATM) | {incl}", look="PDF page 22 has it free for a normal HBL card", **tax,
        clash="Rs. 3.13 at an HBL ATM on PDF page 25, but the general services on the same page have the balance inquiry free, and PDF page 22 has it free for a normal HBL card.")
    add(25, ASK_OTHER, "4.67", f"{head} | Rs. 4.67/- per inquiry (Non-HBL ATM) | {incl}", **tax)
    add(25, BIO, "15", f"1 HBL ATM biometric verification | Rs.15 per transaction | {incl}", "At an HBL ATM.", **tax)
    add(25, RAAST_APP, "free", "21 Fund Transfer To RAAST ID | NIL", unnamed=True, look="stands under 'General Services', the PDF does not name the channel")
    account(SENIOR, "HBL Konnect Pension account")
    exempt = "^Note: Konnect Pension accounts are exempt from all charges (covering withdrawals, deposits, transfers, and other relevant services), except IBFT & ATM withdrawals from other than HBL network"
    for service, note in ((AGENT_OUT, None), (AGENT_IN, None), (AGENT_SEND, "Not for a transfer to another bank."), (OWN_APP, "Not for a transfer to another bank."),
                          (ATM_OWN, "Not at ATMs of other banks.")):
        add(26, service, "free", exempt, note)
