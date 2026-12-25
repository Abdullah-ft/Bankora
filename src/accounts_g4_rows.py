"""Group 4, step 1: what the five bank PDFs say about 3-4 retail accounts per bank. Read by hand from the pages (text and picture), no LLM API.

A row is one statement of the PDF about one account. "quote" = the words of the PDF, as parts that must all be on the page (check_accounts_g4.py).
Three balances are kept apart: "hold" (needed to have the account), "charge" (below it the monthly service charge is taken) and the balance
of a "free" row (needed for that free service). What the PDF does not say is a row with status not_found. Nothing is copied from the
conventional to the Islamic list or back: every quote of an Islamic account is on an Islamic page.
"""
PDF = {"HBL": "HBL-Conventional-2027.pdf", "UBL": "UBL-2027.pdf", "MCB": "MCB-Conventional-2027.pdf", "ABL": "Allied-Conventional-2027.pdf", "MEEZAN": "Meezan-2027.pdf"}
BANKS = {"HBL": "HBL", "UBL": "UBL", "MCB": "MCB", "ABL": "Allied Bank", "MEEZAN": "Meezan Bank"}
AMEEN_PAGES = range(60, 93)  # the UBL Ameen part of the UBL PDF (contents on page 7); page 93 is about the conventional Mukammal account again
MONTHLY, YTD, YEARLY = "monthly average", "year-to-date average", "yearly average"

ACCOUNTS = []  # {key, bank, line, type, name, fee_names, rows}


def account(key, bank, line, kind, name, *rows, fee_names=(), split=False, type_note=None):
    """fee_names = the names of this account in fee_item, for the comparison with the fees that are already stored.
    split = the review shows the services that are always free apart from those that need a balance
    type_note = where the type comes from, if the PDF does not say it"""
    ACCOUNTS.append({"key": key, "bank": bank, "line": line, "type": kind, "name": name, "fee_names": list(fee_names), "rows": list(rows), "split": split, "type_note": type_note})


def _row(kind, text, page, *quote, **more):
    return {"kind": kind, "status": "found", "text": text, "pdf_page": page, "quote": list(quote), "service": None, "card": None, "balance": None,
            "basis": None, "note": None, "seen_in_picture": False, **more}


def who(text, page, *quote, **more):
    return _row("who_for", text, page, *quote, **more)


def hold(text, page, *quote, **more):
    return _row("hold", text, page, *quote, **more)


def charge(text, page, *quote, **more):
    return _row("charge", text, page, *quote, **more)


def free(service, text, page, *quote, **more):
    """service = the name in fee_item, or None if fee_item has no such service"""
    return _row("free", text, page, *quote, service=service, **more)


def perk(text, page, *quote, **more):
    """Something extra that is not a fee, like an insurance"""
    return _row("perk", text, page, *quote, **more)


def waiver(text, page, *quote, **more):
    """A condition or limit that belongs to the free services as a whole"""
    return _row("condition", text, page, *quote, **more)


def lower(service, text, page, *quote, **more):
    """Not free, but less than other accounts pay"""
    return _row("lower_fee", text, page, *quote, service=service, **more)


def missing(kind, text=None):
    return {**_row(kind, text or "not found", None), "status": "not_found"}


NO_WHO, NO_HOLD, NO_CHARGE = missing("who_for"), missing("hold"), missing("charge")
DEPOSIT, WITHDRAW, CHEQUE_IN, TRANSFER = "online cash deposit, other branch", "online cash withdrawal, other branch", "online cheque deposit, other branch", "own-bank transfer, branch"
PAY_ORDER, CANCEL, DUPLICATE = "banker's cheque or pay order, issuance", "banker's cheque, pay order or draft, cancellation", "banker's cheque or pay order, duplicate"
ISSUE, ANNUAL, REPLACE = "card issuance fee", "card annual fee", "card replacement fee"
SMS, SMS_DIGITAL = "SMS alerts, branch transactions", "SMS alerts, digital transactions"
IBFT = [f"other-bank transfer (IBFT), {way}" for way in ("app or internet", "ATM", "branch")]
OTHER_ATM, CLEARING, BOOK, STATEMENT = "ATM withdrawal, other bank's ATM", "cheque clearing, other city", "cheque book", "regular or e-statement"


def online(page, *quote, services=(DEPOSIT, WITHDRAW, TRANSFER), text="Cash deposit, cash withdrawal and transfer at other branches", **more):
    """One line of the PDF that is several services in fee_item"""
    return [free(s, text, page, *quote, **more) for s in services]


# ---------- HBL, conventional ----------
HBL_50 = {"balance": 50000, "basis": MONTHLY}
EXEMPT = "exempt from recovery of “Service Charges”:"
PART_S = "a Where Individuals maintaining daily average balance (Quarterly basis) of Rs.0.100 M in CD Account OR Rs.0.500 M in other Profit"
APPROVAL = "Note: Exemption in any income/commission shall require Functional Head Approval"

account("hbl_current", "HBL", "conventional", "current", "HBL Conventional Current Account",
        NO_WHO, NO_HOLD,
        charge("No monthly service charge, whatever the balance.", 17, EXEMPT, "10) Conventional Current Accounts", balance=0),
        *online(8, "Note (8): Charges mentioned in Point 4 (a, c & g) above are not applicable to", "Accounts, and Conventional Current Accounts.", services=(DEPOSIT, WITHDRAW),
                text="Cash deposit and cash withdrawal at other branches, also in another city"),
        free(CHEQUE_IN, "Cheque of another bank for an account in another city", 8, "Note (8): Charges mentioned in Point 4 (a, c & g) above are not applicable to", "Accounts, and Conventional Current Accounts."),
        free(PAY_ORDER, "Banker's cheque", 7, "Note (ii): No issuance charges on Banker's Cheque for:", "HBL Conventional Current Account, if the monthly average balance is PKR", "50,000/- or more", **HBL_50),
        free(BOOK, "Cheque book", 18, "HBL Conventional Current Account on", "maintaining PKR 50,000 or above monthly average balance", **HBL_50),
        free(SMS, "SMS alerts for counter transactions", 20, "9) Freedom Account, HBL Haryali and Conventional Current Account on maintaining PKR 50,000 or above monthly average", **HBL_50),
        waiver("The bank can waive more charges, if the daily average balance of a quarter is Rs. 100,000 in a CD account. This needs an approval of the bank. The PDF does not explain \"CD Account\".",
               27, PART_S, APPROVAL, balance=100000, basis="daily average of a quarter"))

account("hbl_saving", "HBL", "conventional", "saving", "HBL Regular PLS Saving Account",
        NO_WHO, NO_HOLD,
        charge("No monthly service charge, whatever the balance.", 17, EXEMPT, "9) Regular PLS Saving Accounts", balance=0),
        missing("free", "not found: the PDF names no free service only for this account"),
        waiver("The bank can waive more charges, if the daily average balance of a quarter is Rs. 500,000 in \"other Profit Earning Deposit/ Accounts\". This needs an approval of the bank.",
               27, PART_S, "Earning Deposit/ Accounts.", APPROVAL, balance=500000, basis="daily average of a quarter"))

account("hbl_asaan", "HBL", "conventional", "asaan", "HBL Asaan Account",
        NO_WHO, NO_HOLD,
        charge("No monthly service charge, whatever the balance.", 17, EXEMPT, "13) HBL Asaan Accounts", balance=0),
        free("extra counter transaction fee", "No transaction charges", 18, "d Transaction Charges on HBL Asaan Free"),
        free(ISSUE, "PayPak debit card, only the first year. From the second year the annual fee is taken. For all Asaan variants.", 21,
             "First-year free issuance of PayPak Debit Card for HBL Mahana Amdan, HBL Haryali, all Asaan variants", "Second year onwards, annual fees shall apply.", card="PayPak Chip"),
        fee_names=["HBL Asaan Account", "HBL Asaan Accounts (all variants)"])

WORK = "HBL @Work Account (Current, Saving & FCY)"
account("hbl_salary", "HBL", "conventional", "salary", WORK,
        who("People whose salary comes into this account. The waivers are only for \"salary-active\" accounts.", 27, "Note 5: Waivers and exemptions on HBL @Work accounts, as outlined in the SOBC, apply exclusively to salary-active accounts."),
        NO_HOLD,
        charge("No monthly service charge in general.", 17, EXEMPT, "12) HBL @Work Accounts (Current & Saving)", balance=0),
        charge("@Work Current: Rs. 50 per month, if no salary came in for 3 months and the average balance is below Rs. 200,000. The PDF does not name the period of the average.", 17,
               "3 Service Charges on HBL @Work Rs. 50/- (including FED/ST) will be applicable, in case the salary is not credited to HBL @Work", "Current account for 3 months and the average balance falls below Rs. 200,000/-.",
               balance=200000, basis="average, period not named"),
        *online(8, "HBL @Work Account Holders (Current, Saving & FCY)", services=(DEPOSIT, WITHDRAW), text="Cash deposit and cash withdrawal at other branches, also in another city"),
        free(CHEQUE_IN, "Cheque of another bank for an account in another city", 8, "HBL @Work Account Holders (Current, Saving & FCY)"),
        free(PAY_ORDER, "Banker's cheque", 7, "Note (ii): No issuance charges on Banker's Cheque for:", "(c) HBL @Work Account (Current, Saving & FCY)"),
        free(BOOK, "Only the first cheque book of 10 leaves", 18, "Only first Cheque Book of 10 leaves is free for HBL", "@Work (Current, Saving & FCY)"),
        free("other bank certificate", "Bank certificate", 18, "Note: HBL @Work Accounts are exempted from Bank Certificate Charges."),
        free(SMS, "SMS alerts for counter transactions", 20, "8) HBL @Work"),
        *[free(s, "Classic debit card", 21, "(vi) Free Classic Debit Card for HBL @Work Customers (Current, Saving & FCY).", card="Classic debit card") for s in (ISSUE, ANNUAL)],
        free(OTHER_ATM, "Cash withdrawal at ATMs of other banks", 22, "Free Cash Withdrawals from other Bank's ATMs for HBL @Work Account (Current, Saving & FCY)."),
        free(IBFT[2], "Transfer to another bank at the branch", 8, "@Work accounts are exempted from IBFT Charges."),
        free(IBFT[1], "Transfer to another bank at the ATM", 22, "@Work accounts are exempted from IBFT Charges."),
        free(IBFT[0], "Transfer to another bank with the app", 23, "HBL @Work accounts are exempted from IBFT Charges."),
        free("foreign demand draft issue", "Foreign demand draft", 5, "- Free issuance of FDD for HBL @Work Account (Current, Saving & FCY)"),
        *[free(s, "Commission of a transfer to another country. SWIFT charges are still taken.", 5, "- Commission Charges are to be waived for HBL @Work Account (Current, Saving & FCY) but", "SWIFT Charges will apply")
          for s in ("outward transfer fee, from PKR account", "outward transfer fee, from FCY account")],
        free(TRANSFER, "Foreign currency transfer to an HBL account in another city", 5, "Note: Free Intercity LFFT for HBL @Work Account (Current, Saving & FCY)."),
        waiver("Not free: stop payment of a cheque.", 18, "(2) Stop Payment Charges are applicable on HBL @Work Account (Current, Saving & FCY)."),
        fee_names=["HBL @Work Account", "HBL @Work Account (Current and Saving)", "HBL @Work Current Account"])

# ---------- UBL, conventional ----------
UBL_50 = {"balance": 50000, "basis": YTD}
WAIVERS = "Note: *Waivers can be availed by Mukammal accountholders who maintain a YTD (year-to-date) average"
CLASSIC = "UBL Classic / Premium debit cards"
account("ubl_current", "UBL", "conventional", "current", "UBL Mukammal Current Account / Digital Mukammal Account",
        NO_WHO, NO_HOLD,
        charge("No minimum balance charges.", 12, "Minimum Balance Charges Zero", balance=0),
        *online(12, "Inter Branch Online Transactions - Country Wide Free", text="Online transactions at other branches, in the whole country"),
        free(DEPOSIT, "Cash deposit at the counter", 12, "Over the Counter Cash Deposit Free"),
        free(PAY_ORDER, "Cashier's cheque", 12, "Issuance of Cashier's Cheque /CBC Free"),
        free(CANCEL, "Cancellation of a cashier's cheque", 12, "Cancellation of CC/ CBC Free"),
        free(DUPLICATE, "Duplicate cashier's cheque", 12, "Duplicate Cashier's Cheque/ CBC Free"),
        free(BOOK, "Cheque book", 12, "Cheque Book Free"),
        free(CLEARING, "Clearing of a cheque from another city", 12, "Clean bill for Collection/lntercity Clearing Free"),
        free(ISSUE, "Classic or Premium debit card: issuance of the first card, whatever the balance", 12, "UBL Classic/Premium Debit Card Issuance/Annual* Free", "However, the first debit card issuance fee will remain free.", card=CLASSIC),
        free(ANNUAL, "Classic or Premium debit card: annual fee", 12, "UBL Classic/Premium Debit Card Issuance/Annual* Free", WAIVERS, "balance of Rs.50,000 or above", card=CLASSIC, **UBL_50),
        free("duplicate statement", "Duplicate statement", 12, "*Duplicate Account Statement Free", WAIVERS, "balance of Rs.50,000 or above", **UBL_50),
        free(SMS, "UBL Go Green SMS alerts", 12, "*UBL Go Green SMS Alerts Free", WAIVERS, "balance of Rs.50,000 or above", **UBL_50),
        perk("Free insurance for accidental death and permanent disability, up to PKR 2.5 million", 93, "Free Insurance Coverage of up to PKR 2.5 Million for", "Accidental Death and Permanent Disability*",
             "who maintain a YTD (year-to-date) average of PKR 50,000", **UBL_50),
        fee_names=["UBL Mukammal Current Account", "UBL Digital Mukammal Account"])

account("ubl_saving", "UBL", "conventional", "saving", "UBL Savings Account",
        NO_WHO, NO_HOLD, NO_CHARGE,
        waiver("The standard charges apply. The PDF gives no own waivers.", 16, "22) Deposits products where standard charges are applicable", "UBL Savings Account"),
        free(BOOK, "Cheque book (all PLS accounts)", 9, "4) Cost of Issuance of all currency cheque books", "i) For PLS Accounts Free"))

account("ubl_asaan", "UBL", "conventional", "asaan", "UBL Asaan Account / Asaan Digital Account / Smart Digital Account (current and savings)",
        NO_WHO, NO_HOLD,
        charge("No minimum balance charges.", 12, "12) UBL Asaan Account / Asaan Digital Account / Smart Digital Account", "Minimum Balance Charges Zero Zero", balance=0),
        missing("free", "not found: the PDF names no free service only for this account"),
        waiver("Not free: the issuance of the debit card, at the normal fee.", 12, "Debit Card Issuance Charges As per SOC As per SOC"),
        fee_names=["UBL Asaan Account / Asaan Digital Account / Smart Digital Account"])


def ubl_work(key, name, head, fee_name, salary, *rows):
    account(key, "UBL", "conventional", "salary", name, who(salary, 22, head), hold("No minimum balance.", 22, head, "Min. Balance Requirement Zero", balance=0), NO_CHARGE, *rows, fee_names=[fee_name])


CITY, OTHER_CITY = "Inter-branch Online Transaction – (Within City) Free", "Inter-branch Online Transaction – (Intercity) Free"
E_STATEMENT = free(STATEMENT, "E-statement", 22, "E-Statements Free")
NET = free(None, "Internet banking and bill payment", 22, "Internet Banking & Bill Payment Free")
GREEN = free(SMS_DIGITAL, "UBL Go Green digital SMS alerts", 22, "UBL Go Green Digital SMS Alerts Free")
WORK_CARD = [free(s, "Classic or Premium debit card, issuance and annual fee", 22, "Issuance/Annual Fee on Classic/Premium Debit Card Free", card=CLASSIC) for s in (ISSUE, ANNUAL)]
ubl_work("ubl_salary_current", "UBL @ Work Current Account", "UBL @ Work Current Account (For Monthly salary < PKR 25,000/-)", "UBL @ Work Current Account (salary below PKR 25,000)", "Monthly salary below PKR 25,000.",
         *online(22, CITY, OTHER_CITY, text="Online transactions at other branches, within the city and to another city"),
         free(DEPOSIT, "Cash deposit at the counter, within the city", 22, "Over the Counter Cash Deposit - Within City Free"), *WORK_CARD, E_STATEMENT, NET, GREEN)
ubl_work("ubl_salary_plus", "UBL @ Work Current Plus Account", "UBL @ Work Current Plus Account (For Monthly salary >= PKR 25,000/-)", "UBL @ Work Current Plus Account (salary PKR 25,000 or more)", "Monthly salary of PKR 25,000 or more.",
         *online(22, CITY, OTHER_CITY, text="Online transactions at other branches, within the city and to another city"),
         free(DEPOSIT, "Cash deposit at the counter, within the city and to another city", 22, "Over the Counter Cash Deposit - Within City / Intercity Free"),
         free(PAY_ORDER, "Cashier's cheque", 22, "Cashiers Cheque Free"), free(DUPLICATE, "Duplicate cashier's cheque", 22, "Duplicate Cashiers Cheque Free"), free(BOOK, "Cheque book", 22, "Cheque Book Free"),
         *WORK_CARD, free(OTHER_ATM, "Cash withdrawal at ATMs of other banks (1Link, M-net)", 22, "Switch Fees ( 1-Link / M-net ) Free"),
         *[free(s, "Transfer to another bank with internet banking, app and ATM", 22, "IBFT (via Internet Banking/Digital App & ATM) Free") for s in IBFT[:2]], E_STATEMENT, NET, GREEN)
ubl_work("ubl_salary_saving", "UBL @ Work Saving Account", "UBL @ Work Saving Account (For Monthly salary >= PKR 25,000/-)", "UBL @ Work Saving Account (salary PKR 25,000 or more)", "Monthly salary of PKR 25,000 or more.",
         *online(22, CITY, text="Online transactions at other branches, only within the city"),
         free(DEPOSIT, "Cash deposit at the counter, within the city", 22, "Over the Counter Cash Deposit - Within City Free"), E_STATEMENT, NET)

# ---------- UBL Ameen, Islamic ----------
AMEEN_CARD, PRIMARY = "UBL Ameen PayPak / VISA Premium / Mastercard Premium", "Primary debit card (PayPak, VISA Premium or Master Premium)"
KEEP = ("Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD", "(year-to-date) average balance in Current/Saving account of UBL Ameen Mukammal Account Segment")
account("ameen_current", "UBL", "islamic", "current", "UBL Ameen Mukammal Current Account (Regular & Digital)",
        NO_WHO, NO_HOLD, NO_CHARGE,
        free(BOOK, "Cheque book", 74, "1. Cheque Book Free Free", *KEEP, **UBL_50),
        free(ISSUE, f"{PRIMARY}: issuance", 74, "2. Primary Debit Card (PayPak/VISA Premium/Master Premium)", "Issuance Free Free", *KEEP, card=AMEEN_CARD, **UBL_50),
        free(ANNUAL, f"{PRIMARY}: annual fee", 74, "2. Primary Debit Card (PayPak/VISA Premium/Master Premium)", "Annual Free* Free*", *KEEP, card=AMEEN_CARD, **UBL_50),
        *online(74, "3. Inter Branch Online Transactions - Country Wide Free Free", *KEEP, text="Online transactions at other branches, in the whole country", **UBL_50),
        free(PAY_ORDER, "Ameen cashier's cheque", 74, "4. Issuance of Ameen Cashier’s Cheque Free Free", *KEEP, **UBL_50),
        free(CANCEL, "Cancellation of a cashier's cheque", 74, "5. Cancellation of Ameen Cashier’s Cheque Free Free", *KEEP, **UBL_50),
        free(DUPLICATE, "Duplicate cashier's cheque", 74, "6. Duplicate Ameen Cashier’s Cheque Free Free", *KEEP, **UBL_50),
        free(CLEARING, "Clearing of a cheque from another city", 74, "7. Clean Bill for Collection /Intercity Clearing Free Free", *KEEP, **UBL_50),
        free("duplicate statement", "Duplicate statement", 74, "8. Duplicate Account Statement Free* Free*", *KEEP, **UBL_50),
        free(SMS, "Go Green SMS alerts", 74, "9. Go Green SMS Alerts Free* Free*", *KEEP, **UBL_50),
        waiver("The UBL Ameen Mukammal Savings Account has the same list.", 74, "UBL Ameen Mukammal UBL Ameen", "(Regular & Digital) Savings Account"),
        fee_names=["UBL Ameen Mukammal Account"])

account("ameen_saving", "UBL", "islamic", "saving", "UBL Ameen Saving Account",
        NO_WHO, NO_HOLD, NO_CHARGE,
        free(BOOK, "Cheque book", 75, "16) Segment - UBL Ameen Saving Account Category", "1. Cheque Book Free"),
        free(ANNUAL, f"{PRIMARY}: annual fee", 75, "2. Primary Debit Card (PayPak/VISA Premium/Master Premium)", "Annual Free on maintaining 50,000/- YTD (year-to-date) Avg. Balance", card=AMEEN_CARD, **UBL_50),
        waiver("Not free: the issuance of the debit card, at the normal fee.", 75, "Issuance As per SOC"),
        fee_names=["UBL Ameen Saving Account"])

account("ameen_asaan", "UBL", "islamic", "asaan", "UBL Ameen Asaan / Asaan Digital / Smart Account (current), UBL Ameen Asaan Account (savings)",
        NO_WHO, NO_HOLD, NO_CHARGE,
        free(BOOK, "Cheque book", 74, "14) Segment – UBL Ameen Asaan Account", "Cheque Book Free Free"),
        waiver("Not free: issuance and annual fee of the debit card, at the normal fee.", 74, "Issuance As per SOC As per SOC", "Annual As per SOC As per SOC"),
        fee_names=["UBL Ameen Asaan Account"])

P77 = 77
account("ameen_salary", "UBL", "islamic", "salary", "UBL Ameen @ Work, UBL Ameen Employee Banking Account (current and savings)",
        who("Employees of a company with at least 50 employees. The bank and the customer agree on it case by case.", P77, "Eligibility At least 50 Employees", "Customer eligibility will be decided on case to case basis"),
        hold("No minimum balance.", P77, "Minimum Balance Requirement No No", balance=0), NO_CHARGE,
        *online(P77, "Inter Branch Online Transactions - within City Free Free", "Inter Branch Online Transactions - intercity Free Free", text="Online transactions at other branches, within the city and to another city"),
        free(DEPOSIT, "Cash deposit at the counter, within the city and to another city", P77, "Over the Counter Cash Deposit - Within city Free Free", "Over the Counter Cash Deposit - Intercity Free Free"),
        *[free(s, "Debit card (PayPak, VISA Premium or Master Premium): issuance, annual and replacement fee", P77, "Issuance/Annual/Replacement Fee on Debit Cards Free Free", card=AMEEN_CARD) for s in (ISSUE, ANNUAL, REPLACE)],
        free(PAY_ORDER, "Ameen cashier's cheque", P77, "Issuance of Ameen Cashier’s Cheque Free Free"),
        *[free(s, "Duplicate and cancellation of a cashier's cheque", P77, "Duplicate & Cancelation of Ameen’s Cashier Cheque Free Free") for s in (DUPLICATE, CANCEL)],
        free(STATEMENT, "E-statement", P77, "E-Statement Free Free"), free(BOOK, "Cheque book", P77, "Issuance of Cheque Book Free Free"),
        free(None, "Net banking", P77, "Net Banking Free Free"), free(SMS_DIGITAL, "Digital SMS alerts", P77, "Digital SMS Alert Charges Free Free"),
        free(OTHER_ATM, "Cash withdrawal at ATMs of other banks (switch fee)", P77, "Switch Fee Free Free"),
        *[free(s, "Transfer to another bank. The PDF does not name the channel.", P77, "Inter Bank Fund Transfer (IBFT) Free Free") for s in IBFT],
        fee_names=["UBL Ameen @ Work UBL Ameen Employee Banking Account"])

# ---------- MCB, conventional ----------
NO_SERVICE_CHARGE = charge("No monthly service charge, whatever the balance.", 16, "(a) No Service Charges on regular current and savings accounts.", balance=0)
NO_OWN = missing("free", "not found: the PDF names no free service only for this account")
account("mcb_current", "MCB", "conventional", "current", "MCB regular current account", NO_WHO, NO_HOLD, NO_SERVICE_CHARGE, NO_OWN,
        lower(BOOK, "Cheque book: Rs. 24 per leaf, a saving account pays Rs. 38.", 15, "Current Account Rs. 24/- per leaf"))
account("mcb_saving", "MCB", "conventional", "saving", "MCB regular savings account", NO_WHO, NO_HOLD, NO_SERVICE_CHARGE, NO_OWN)
account("mcb_asaan", "MCB", "conventional", "asaan", "MCB Asaan Account", NO_WHO, NO_HOLD, NO_CHARGE, NO_OWN,
        lower(SMS, "SMS alerts for counter transactions: Rs. 135 per month, other accounts pay Rs. 250.", 15, "Asaan Account Rs. 135/- per month", "Other Accounts Rs. 250/- per month"),
        fee_names=["MCB Asaan Account"])
account("mcb_asaan_digital", "MCB", "conventional", "asaan", "MCB Direct: MCB Asaan Digital Current Account and Savings Account (also the two Remittances accounts)",
        NO_WHO, hold("No minimum balance.", 21, "W MCB Direct", "Minimum balance", balance=0, seen_in_picture=True), NO_CHARGE,
        *online(21, "W MCB Direct", "Intra City & Inter City", text="Cash deposit, cash withdrawal and transfer at other branches, within the city and to another city", seen_in_picture=True),
        free(ISSUE, "Only the first Visa Silver debit card. The annual fee is taken after that.", 21, "First issuance of Visa Silver Debit Card is Free & subsequent Annual Fee will be charged", card="Visa Silver"),
        fee_names=["MCB Direct Asaan Digital Accounts"])

CLUB = "Intra City & Inter City (Deposit, Withdrawal and"
BOOK_10 = "Free - (Initial Cheque Book of 10 Leaves, Subsequent"
for key, name, orders, cards, words in (("mcb_club_current", "MCB Salary Club Current Account", 3, (ISSUE, ANNUAL), "Issuance, annual and renewal fee"),
                                        ("mcb_club_saving", "MCB Salary Club Savings Account", 1, (ISSUE,), "Only the issuance")):
    account(key, "MCB", "conventional", "salary", name,
            missing("who_for", "not found: only the name says that it is for a salary"),
            hold("No minimum balance.", 18, "Minimum Balance Requirement Nil", balance=0), NO_CHARGE,
            *online(18, CLUB, text="Cash deposit, cash withdrawal and transfer at other branches, within the city and to another city"),
            free(BOOK, "Cheque book: the first of 10 leaves, and more on request", 18, BOOK_10, "Cheque book Free Issuance as per Customer Request"),
            free(PAY_ORDER, f"{orders} banker's cheque{'s' if orders > 1 else ''} per month", 18, "Bankers cheque Free (3/month) Free (1/month)"),
            free("other bank certificate", "Bank certificate", 18, "Bank certificate Free"),
            *[free(s, f"PayPak {card} debit card: {words[0].lower()}{words[1:]}", 18, f"Debit Card Paypak {card} Free Issuance / Annual / Renewal Free Issuance only", card=f"PayPak {card}")
              for card in ("Classic", "Gold") for s in cards],
            fee_names=[name])

RANGES = "Salary Ranges (Rs.) up to 50,000 50,001 to 150,000 150,001 to 300,000 300,001 & Above"
LEVELS = (("basic", "Basic", "Monthly salary up to Rs. 50,000.", ("PayPak Classic", "PayPak Gold"), None), ("classic", "Classic", "Monthly salary of Rs. 50,001 to 150,000.", ("Visa Silver",), None),
          ("classic_plus", "Classic Plus", "Monthly salary of Rs. 150,001 to 300,000.", ("Visa Silver",), 10), ("premium", "Premium", "Monthly salary of Rs. 300,001 and above.", ("Visa Gold",), 25))
for key, level, salary, cards, discount in LEVELS:
    name = f"MCB Works {level} Current"
    rows = [who(salary.replace("Monthly salary", "Salary") + " The PDF does not say if this is per month.", 18, RANGES), hold("No minimum balance.", 18, "Requirement NIL NIL NIL NIL", balance=0), NO_CHARGE,
            *online(18, "Intra City (Deposit,", "Inter City (Deposit,", text="Cash deposit, cash withdrawal and transfer at other branches, within the city and to another city"),
            free(CLEARING, "Clearing of a cheque from another city", 18, "Withdrawal, Fund Transfer Free", "and Clearing )"),
            free(BOOK, "Cheque book: the first of 10 leaves, and more on request", 18, "Cheque book Free - (Initial Cheque Book of 10 Leaves, Subsequent Free Issuance as per Customer Request"),
            *[free(s, f"{card} debit card: issuance, annual and renewal fee", 18, "(Issuance, annual & renewal)", "Free PayPak" if level == "Basic" else "Free Visa Gold Debit" if level == "Premium" else "Free Visa Silver Debit Card", card=card)
              for card in cards for s in (ISSUE, ANNUAL)]]
    if level != "Basic":
        rows += [free(OTHER_ATM, "Cash withdrawal at ATMs of other banks", 18, "switch charges (off Net) As per SOBC Free"), free(PAY_ORDER, "Banker's cheque", 18, "Banker’s Cheque As per SOBC Free"),
                 free(SMS, "SMS alerts for counter transactions", 18, "OTC SMS Alerts As per SOBC Free")]
    if discount:
        rows.append(lower("locker annual fee", f"Locker: {discount}% discount on the issuance and annual fee.", 18, "10% discount on 25% discount on", "issuance / annual fee issuance / annual fee"))
    account(f"mcb_works_{key}", "MCB", "conventional", "salary", name, *rows, fee_names=[name])

# ---------- Allied, conventional ----------
GRID = "Rs.250,000 to less Rs.500,000 to less Rs.750,000/- and"
ORDERS = ("Cheque (Payable at Issuing branch) Call Deposit 3 FREE PER MONTH 6 FREE PER MONTH FREE UNLIMITED As per SOC", "Cheque (Payable at Issuing branch) Call Deposit 1 FREE PER MONTH 2 FREE PER MONTH FREE UNLIMITED As per SOC")
STEPS = ((250000, "Rs. 250,000 to less than 500,000", 0), (500000, "Rs. 500,000 to less than 750,000", 1), (750000, "Rs. 750,000 and above", 2))


def step_rows(service, text, numbers, *quote):
    return [free(service, f"{text}: {f'{numbers[n]} per month' if n < 2 else 'no limit'}, with {words}", 23, GRID, *quote, balance=amount, basis=MONTHLY) for amount, words, n in STEPS]


account("abl_current", "ABL", "conventional", "current", "Allied Current Account (categories 1001, 1008)",
        who("All individuals, firms and companies.", 23, "Eligibility All Individuals / Firms/ Companies"), NO_HOLD,
        charge("No monthly service charge: the PDF takes it only from current accounts other than the regular one.", 15, "ii) Current Accounts(other", "than the regular Current", balance=0),
        *[free(s, t, 2, q, "For Current & IBG Categories Account: Free" if s != TRANSFER else "(c) Account to Account Transfer For Current Categories Account: Free")
          for s, t, q in ((WITHDRAW, "Cash withdrawal at other branches", "(a) Cash Withdrawal Through Cheque"), (DEPOSIT, "Cash deposit at other branches", "(b) Cash Deposit"), (TRANSFER, "Transfer between Allied accounts at the branch", "(c) Account to Account Transfer"))],
        *step_rows(CHEQUE_IN, "Cheques for clearing at another branch", (2, 4), "2 FREE 4 FREE", "TRANSACTION PER TRANSACTION PER FREE UNLIMITED As per SOC"),
        *step_rows(PAY_ORDER, "Banker's cheques, pay orders and drafts", (3, 6), "Issuance of Demand Drafts / Allied Banker Cheque", ORDERS[0]),
        *step_rows(CANCEL, "Cancellations of a banker's cheque, pay order or draft", (1, 2), "Cancellation of Demand Drafts / Allied Banker Cheque", "1 FREE PER MONTH 2 FREE PER MONTH FREE UNLIMITED As per SOC"),
        *step_rows(DUPLICATE, "Duplicates of a banker's cheque, pay order or draft", (1, 2), "Duplicate Issuance of Demand Drafts / Allied Banker", "1 FREE PER MONTH 2 FREE PER MONTH FREE UNLIMITED As per SOC"),
        free("locker annual fee", "One normal locker", 6, "(b) One locker (Conventional) is free for customer maintaining 1.00 M average Annual balance in Current Account.", balance=1000000, basis=YEARLY),
        free("locker annual fee", "One digital locker", 6, "(c) One locker (Digital) is free for customer maintaining average annual balances:", "In Current Account: 5 M", balance=5000000, basis=YEARLY),
        waiver("The bank looks at the average balance at the end of each month. The free services are then for the next month.", 23, "Free facilities to remain available in following one month"))

account("abl_saving", "ABL", "conventional", "saving", "Allied Regular Saving Account",
        NO_WHO, NO_HOLD,
        charge("No monthly service charge: the PDF takes it only from saving products other than the regular one.", 15, "iii) Saving Products (other", "than Regular Saving Accounts)", balance=0),
        free(DEPOSIT, "Cash deposit at other branches, only within the city", 2, "(b) Cash Deposit", "a) Within City - Free"),
        free(WITHDRAW, "Cash withdrawal at other branches, only within the city and above Rs. 250,000", 2, "Above Rs. 250,000 - Free"),
        free(TRANSFER, "Transfer between Allied accounts at the branch, only within the city", 2, "(c) Account to Account Transfer", "a) Within City - Free"),
        free("locker annual fee", "One digital locker", 6, "(c) One locker (Digital) is free for customer maintaining average annual balances:", "In Saving Account: 10 M", balance=10000000, basis=YEARLY))

NO_ASAAN = "not found: the PDF names Asaan only as a variant of the Youth, Senior Citizen and Khanum accounts (PDF pages 23, 24, 25)"
account("abl_asaan", "ABL", "conventional", "asaan", "Allied Asaan Account: not found", missing("who_for", NO_ASAAN), NO_HOLD, NO_CHARGE, missing("free"))

account("abl_basic", "ABL", "conventional", "basic banking", "Allied Basic Banking Account",
        NO_WHO, NO_HOLD, NO_CHARGE,
        free("extra counter transaction fee", "2 withdrawals and 2 deposits at the counter of the own branch per month. Each more costs Rs. 50.", 15, "(c) Service charges on \"Allied Basic Banking Accounts\" at",
             "I) 02 withdrawals & 02 deposits through branch I) No Charges", "ii) Additional transactions ii) Rs.50/- each for every withdrawal / deposit"),
        free("ATM withdrawal, own bank's ATM", "Cash withdrawal at an Allied ATM", 15, "iii) Withdrawals through ABL ATM/VDC iii) No Charges"),
        waiver("Not for this account: free transfers to Allied accounts and Pay Anyone with myABL.", 13, "(iii) Fund Transfer to Own Account, Any ABL Account & Pay ABL to ABL Transfer - Free", "(Not applicable on Allied Basic Banking Account holders)"),
        fee_names=["Allied Basic Banking Account"])

SALARY_WHO = who("Salaried individuals.", 22, "Salaried Individual")
SALARY_FREE = free("account service charge", "Account maintenance (monthly service charge)", 22, "ALLIED SALARY MANAGEMENT", "Account Maintenance No Charges")
SALARY_HOLD = _row("free_balance", "No minimum balance is needed for the free services.", 22, "Eligibility Requirement Minimum Average Balance requirement. No Minimum Balance requirement for fee", "exemption grid items' eligibility.", balance=0)
SALARY_CHARGE = charge("No monthly service charge.", 22, "Account Maintenance No Charges", balance=0)
account("abl_salary_current", "ABL", "conventional", "salary", "Allied Salary Management Account, current (categories 1015, 1024, 1027, 1028)",
        SALARY_WHO, NO_HOLD, SALARY_CHARGE, SALARY_HOLD, SALARY_FREE,
        *[free(s, t, 22, q) for s, t, q in ((DEPOSIT, "Cash deposit at other branches", "Online Cash Deposit Free (No minimum balance requirement) Current account Free"),
                                            (WITHDRAW, "Cash withdrawal at other branches", "Online Cash Withdrawal Free (No minimum balance requirement) Current account Free"),
                                            (TRANSFER, "Transfer between Allied accounts at the branch", "Online A/C to A/C Transfer Free (No minimum balance requirement) Current account Free"))],
        free(IBFT[0], "Transfer to another bank \"in Tier 2\". The PDF does not explain Tier 2 or name the channel.", 22, "1- Free IBFT transactions in Tier 2."),
        *[free(s, "UPI & PayPak Classic debit card, free for life", 22, "Free for life UPI & Paypak Classic - Current", card="UPI & PayPak Classic") for s in (ISSUE, ANNUAL)],
        fee_names=["Allied Salary Management Account", "Allied Salary Management Account (Current)"])
account("abl_salary_saving", "ABL", "conventional", "salary", "Allied Salary Management Account, saving (categories 6029, 6030)",
        SALARY_WHO, NO_HOLD, SALARY_CHARGE, SALARY_HOLD, SALARY_FREE,
        waiver("Not free: online deposit, withdrawal and transfer, transfer to other banks and the debit card, at the normal fees.", 22, "For Saving variants Charges will be applied", "Account Variants only."),
        fee_names=["Allied Salary Management Account"])

# ---------- Meezan, Islamic ----------
for key, kind, name in (("meezan_current", "current", "Meezan Rupee Current Account"), ("meezan_asaan", "asaan", "Meezan Asaan Current Account")):
    both = "2. For Meezan Rupee Current Account and Asaan Current Account holders"
    account(key, "MEEZAN", "islamic", kind, name, NO_WHO, NO_HOLD, NO_CHARGE,
            *[free(ISSUE, "ISSUANCE only of one debit card per account: VISA Classic, VISA Gold, Mastercard Classic or PayPak", 16, both,
                   "- No charges on Debit Card issuance: Customer can select any one card from VISA Classic, VISA Gold, Mastercard Classic, or", "PayPak Card (One free primary card per account).", card=card)
              for card in ("Visa Classic Card", "Visa Gold Card", "Mastercard Classic Card", "PayPak")],
            free(SMS, "SMS alerts, only the first subscription", 16, both, "- No charges on SMS Alerts subscription (1st time only)."),
            free(BOOK, "Cheque book (current accounts)", 12, "(xii) Cheque Book Issuance", "Current A/C Free Free", seen_in_picture=True),
            waiver("Charged: the annual, replacement and supplementary fees of the debit card, at the normal fees.", 16, both, "- Annual / Replacement / Supplementary card charges will be as per the prevailing schedule of charges."),
            fee_names=[name])
PLUS_CARDS = (("PayPak", "Meezan PayPak Debit Card"), ("Visa Silver Card", "Meezan VISA Silver Debit Card"),
              ("Mastercard Classic Card", "Meezan Master Classic Debit Card"), ("Visa Gold Card", "Meezan VISA– Gold Debit Card"))
PLUS_200 = {"balance": 200000, "basis": MONTHLY}
PLUS_WAIVERS = ("Following waivers can be availed by Meezan Plus account holders who maintain monthly", "average balance of Rs.200,000 or above**:")
account("meezan_plus", "MEEZAN", "islamic", "current remunerative", "Meezan Plus Account",
        NO_WHO, NO_HOLD, NO_CHARGE,
        free(SMS_DIGITAL, "SMS alerts for digital transactions", 19, "(i) Meezan Plus Account – SMS Alert (ADC – Digital Alerts Only) Free"),
        *[free(ISSUE, "ISSUANCE only of one primary debit card: PayPak, Visa Silver, Mastercard Classic or Visa Gold", 19, "Debit Card Issuance of following Cards will be offered without", quote.replace("VISA–", "Visa"),
               "waiver is applicable for the issuance of one primary Debit Card only.", card=card) for card, quote in PLUS_CARDS],
        free(BOOK, "Cheque book", 12, "(xii) Cheque Book Issuance", "Premium Plus", "Free Free", seen_in_picture=True),
        free(SMS, "SMS alerts for all transactions", 19, *PLUS_WAIVERS, "Meezan Plus Accounts SMS Alert (all transactions) Free", **PLUS_200),
        *[free(ANNUAL, "Annual fee of the debit card: PayPak, Visa Silver, Mastercard Classic or Visa Gold", 19, *PLUS_WAIVERS, "Annual Fee of Debit Cards:", f"{quote} Free", card=card, **PLUS_200) for card, quote in PLUS_CARDS],
        *[free(s, t, 19, *PLUS_WAIVERS, f"{q} Free", **PLUS_200) for s, t, q in (
            (CLEARING, "Clearing of a cheque from another city (NIFT)", "Intercity Clearing through NIFT"), ("stop payment of a cheque", "Stop payment", "Stop Payment Request"),
            ("balance confirmation certificate", "Balance confirmation or account maintenance certificate", "Balance Confirmation / Account Maintenance Certificate"),
            ("account maintenance certificate", "Balance confirmation or account maintenance certificate", "Balance Confirmation / Account Maintenance Certificate"),
            (CANCEL, "Cancellation of a pay order (\"Pay Order / Return Cancellation\")", "Pay Order / Return Cancellation"), ("duplicate statement", "Duplicate statement", "Duplicate Statement of Account"))],
        waiver("The bank checks only the monthly average balance of the previous month. Example of the PDF: a card fee in May depends on the average of April.", 19,
               "**System will check monthly average balance of Rs.200,000/- of previous month only before application of above charges."),
        waiver("First month after the opening: the services with the balance rule are free if the balance is at least PKR 200,000 at the time of the transaction.", 19,
               "In the first month of opening an account, customer will be eligible for a waiver of the above services if account balance is at least PKR 200,000 at the time of the transaction."),
        waiver("Without the balance: the annual fee of the card is charged.", 19, "*Annual fee will be applicable as per the Schedule of Charges (SOCs)"),
        waiver("Charged: safekeeping and destruction of a cheque book that is not collected, Rs. 7 per leaf.", 12, "(xiii) Cheque Book Safekeeping &", "Rs.7 per", seen_in_picture=True),
        waiver("Page 12 has this account only in the line \"Saving A/C / Remunerative Current A/C\"; for \"Current A/C\" it says \"Not Applicable\". The PDF does not say more about the type.", 12,
               "Premium Plus", "Applicable", seen_in_picture=True),
        waiver("All other services have the normal fees.", 19, "Rest of the service charges will be applicable as per the Schedule of Charges."),
        fee_names=["Meezan Plus Account"], split=True,
        type_note="The type is from the Meezan website, checked on 2026-12-25, not from the PDF: the page of the account calls it a \"current remunerative account\". The list of accounts of the same site puts it under \"Special Savings Accounts\".")
account("meezan_saving", "MEEZAN", "islamic", "saving", "Meezan savings account (the PDF gives no product name)",
        NO_WHO, NO_HOLD, NO_CHARGE,
        free("cheque book safekeeping and destruction", "Safekeeping and destruction of a cheque book that is not collected", 12, "(xiii) Cheque Book Safekeeping &", "Saving A/C /", seen_in_picture=True),
        waiver("Not free: the cheque book, Rs. 25 per leaf.", 12, "(xii) Cheque Book Issuance", "Rs.25 per", seen_in_picture=True))
account("meezan_salary", "MEEZAN", "islamic", "salary", "Meezan salary account: not found (only \"Meezan Payroll Partner\" is named)",
        NO_WHO, NO_HOLD, NO_CHARGE, missing("free"),
        waiver("With a gross salary of PKR 750,000 or more in a Meezan Payroll Partner (MPP) account, the customer can get Premium Banking, whatever the balance.", 17,
               "Customers with gross", "salary of PKR", "750,000 or more,", "Partner (MPP)", "Banking irrespective"))

# Free for every normal account of the bank and line, so not said again for each account
GENERAL = [("HBL", "conventional", [free("duplicate statement", "Duplicate statement", 18, "12 Duplicate Statements for all types of Free"), free("account closing", "Closing of the account", 19, "18 Closure of Account Charges Free"),
                                    free(DEPOSIT, "Cash deposit at another branch, within the city", 7, "a Deposit (Cash) (i) Within City Free"), free(TRANSFER, "Transfer to another HBL account", 7, "h Local Funds Transfers (LFTs) Online (i) Within city and Free"),
                                    free(SMS_DIGITAL, "SMS alerts of the debit card", 21, "i SMS Alert Charges Free"), free("ATM withdrawal, own bank's ATM", "Cash withdrawal at an HBL ATM", 22, "a HBL Card on HBL ATMs Nil"),
                                    free("mobile or WhatsApp banking subscription", "HBL mobile app and WhatsApp banking", 23, "3 HBL Digital Channels (Mobile App/ WhatsApp Banking)", "a Subscription Nil")]),
           ("UBL", "conventional", [free(BOOK, "Cheque book", 9, "i) For PLS Accounts Free", "ii) For all other Accounts Free"), *online(9, "2) Inter Branch Online Transactions-both Within City & Intercity", text="Cash deposit, cash withdrawal and transfer at other branches"),
                                    *[free(s, t, 9, q) for s, t, q in ((PAY_ORDER, "Cashier's cheque, paid from the account", "a) Issuance of Cashier's Cheque / CBC - Through Account Free"), (CANCEL, "Cancellation of a cashier's cheque", "b) Cancellation of Cashier's Cheque /CBC For Account Holders Free"),
                                                                       (DUPLICATE, "Duplicate cashier's cheque", "c) Issuance of Duplicate Cashier's Cheque /CBC Free"), (CLEARING, "Clearing of a cheque from another city", "i) Intercity clearing charges Free"))],
                                    free("account maintenance certificate", "Balance and account maintenance certificate", 11, "5) Issuance of Balance/Account maintenance Free"), free(SMS_DIGITAL, "SMS alerts for digital transactions", 42, "All digital transactions (including all transactions"),
                                    free(STATEMENT, "E-statement", 42, "c) E-Statement Free")]),
           ("UBL", "islamic", [free(BOOK, "Cheque book", 62, "i) For PLS Accounts Free", "ii) For all other Accounts Free"), *online(62, "2) Inter Branch Online Transactions-both Within City & Intercity", text="Cash deposit, cash withdrawal and transfer at other branches"),
                               free(PAY_ORDER, "Cashier's cheque, paid from the account", 62, "a) Issuance of Ameen Cashier’s Cheque", "Through Account Free"), free(CANCEL, "Cancellation of a cashier's cheque", 62, "b) Cancelation of Ameen Cashier’s Cheque", "For Account Holder Free"),
                               free(CLEARING, "Clearing of a cheque from another city", 62, "i) Intercity clearing charges Free"), free("account maintenance certificate", "Balance and account maintenance certificate", 73, "5) Issuance of Balance/Account maintenance certificate Free"),
                               free(SMS_DIGITAL, "SMS alerts for digital transactions", 82, "i) SMS Alert / Notification Charges All digital transactions"), free(STATEMENT, "E-statement", 82, "ii) E-statement Free")]),
           ("MCB", "conventional", [*online(13, "Inter City:", "Cash Deposits / Withdrawals Free", "Funds Transfer / MCB Cheques Free", text="Cash deposit, cash withdrawal and transfer at other branches"), free(SMS_DIGITAL, "SMS alerts for digital transactions", 15, "-All Digital Transactions", "Free of cost"),
                                    free("account closing", "Closing of the account", 16, "14 Account Closing Charges - LCY / FCY Free"),
                                    waiver("\"FREE\" does not mean zero in this PDF: Rs. 1 plus tax is taken, except where SBP has ordered a free service.", 5, "The word FREE used in SoBC does not mean Zero Charges, but Rs.1/-", "plus applicable taxes/ duties are mandatory to recover except where")]),
           ("ABL", "conventional", [free("account closing", "Closing of the account", 15, "(a) Local Currency Account Free"), free("ATM withdrawal, own bank's ATM", "Cash withdrawal at an Allied ATM", 12, "(a) Charges on Cash Withdrawal Transactions (Domestic) - No Charge"),
                                    free("mobile or WhatsApp banking subscription", "myABL registration and yearly subscription", 13, "(I) myABL Registration Charges Free", "(ii) myABL Annual Subscription Charges Free"),
                                  waiver("The free cash withdrawal at an Allied ATM is not for Basic Banking accounts, by the words of page 12. Page 15 says something else, see \"Unclear\".", 12, "(Not applicable on Allied Basic Banking Account holders)")]),
           ("MEEZAN", "islamic", [free(PAY_ORDER, "Pay order", 13, "(ii) Pay order Issuance Free"), free("account closing", "Closing of the account", 12, "(viii) Account Closure NIL"), free(SMS_DIGITAL, "SMS and app messages for digital transactions", 15, "(xx) Digital Transactions SMS / Push"),
                                  free("ATM withdrawal, own bank's ATM", "Cash withdrawal at a Meezan ATM", 14, "(vii) Cash Withdrawal – Meezan ATM Free")])]

# Where a PDF does not agree with itself, or can be read in two ways: (bank, line, text, [(page, quote)])
UNCLEAR = [
    ("HBL", "conventional", "The Classic debit card is free for @Work customers (page 21), but the Konnect part lists an \"HBL @Work Debit Card\" at Rs. 1,500, with no charge in the first year (page 26). It can be another card; the PDF does not say.",
     [(21, "(vi) Free Classic Debit Card for HBL @Work Customers (Current, Saving & FCY)."), (26, "xi HBL @Work Debit Card Rs. 1,500/- per Debit Card YES")]),
    ("HBL", "conventional", "Page 17 lists @Work accounts as free of the service charge, and on the same page takes Rs. 50 per month from @Work Current accounts without a salary for 3 months.",
     [(17, "12) HBL @Work Accounts (Current & Saving)"), (17, "3 Service Charges on HBL @Work Rs. 50/- (including FED/ST) will be applicable, in case the salary is not credited to HBL @Work")]),
    ("UBL", "conventional", "Mukammal: on page 12 only the card fee, the duplicate statement and the SMS alerts have a star for the balance of Rs. 50,000. The sentence below the table can also mean all free services. Page 93 has the same stars and also calls the first debit card free, so the review follows the stars.",
     [(12, "*Duplicate Account Statement Free"), (12, "Note: *Waivers can be availed by Mukammal accountholders who maintain a YTD (year-to-date) average"), (93, "*Waivers can be availed by Mukammal account holders")]),
    ("UBL", "islamic", "Ameen Mukammal: page 74 asks Rs. 50,000 for the whole list. Page 76 leaves \"Free Online Banking\" out of this condition, and page 62 gives cheque book, cashier's cheque and online transactions free to all accounts.",
     [(74, "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD"), (76, "*Note: All charges (excluding Free Online Banking) are applicable as per prevailing SOC, however, on maintaining"), (62, "ii) For all other Accounts Free")]),
    ("UBL", "islamic", "The Rs. 50,000 waiver names the Ameen Saving Account on page 5, but not in the same note on page 76. The table of the account itself (page 75) gives the free annual card fee.",
     [(5, "Mukammal/Good citizen /Urooj /Freelancer / Saving/Daily Munafa/Sohni"), (76, "service charges will be waived for UBL Ameen Mukammal/Good citizen/Urooj/Freelancer/Esaar Account segment as")]),
    ("ABL", "conventional", "Basic Banking: page 15 has withdrawals at an Allied ATM without charge. Page 12 says that the line \"No Charge\" at Allied ATMs is not applicable to Basic Banking customers.",
     [(15, "iii) Withdrawals through ABL ATM/VDC iii) No Charges"), (12, "On Net"), (12, "(Not applicable on Allied Basic Banking Account holders)")]),
]
