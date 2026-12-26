"""Group 4, part A: accounts for women, senior citizens, youth and minors, students, pensioners and freelancers in the five bank PDFs.
Read by hand from the pages (text and picture), no LLM API. The kinds of rows are explained in accounts_g4_rows.py.

"by" says where the group comes from: "PDF" = the PDF says who can open it, "name" = only an everyday word in the name says it,
"not stated" = the PDF does not say for whom it is; it stands under this group only so that the bank website can be checked.
"""
from pipeline.rows.accounts_g4_rows import (AMEEN_CARD, ANNUAL, BOOK, CANCEL, CLASSIC, CLEARING, DEPOSIT, DUPLICATE, EXEMPT, IBFT, ISSUE, MONTHLY, NO_CHARGE, NO_HOLD, OTHER_ATM,
                                            PAY_ORDER, SMS, SMS_DIGITAL, STATEMENT, TRANSFER, UBL_50, WITHDRAW, charge, free, hold, lower, missing, online, perk, waiver, who)

GROUPS = ("women", "senior citizens", "youth and minors", "students", "pensioners", "freelancers")
SPECIAL = []  # {key, bank, line, group, by, type, name, fee_names, rows}
LOCKER, CERTIFICATES = "locker annual fee", ("balance confirmation certificate", "account maintenance certificate")
AVERAGE = "average, period not named"
C, I = "conventional", "islamic"


def account(key, bank, line, group, by, kind, name, *rows, fee_names=()):
    SPECIAL.append({"key": key, "bank": bank, "line": line, "group": group, "by": by, "type": kind, "name": name, "fee_names": list(fee_names), "rows": list(rows)})


def nothing(bank, line, group, text="", *rows):
    """The bank has no such account in its PDF. rows = what the PDF does say about these people, not about an account"""
    account(f"{bank.lower()}_{line}_no_{group.replace(' ', '_')}", bank, line, group, "not found", "not found", f"No account for {group} found",
            missing("who_for", "not found" + (f": {text}" if text else "")), NO_HOLD, NO_CHARGE, missing("free"), *rows)


def by_name(group):
    return missing("who_for", f"not found: only the name says that it is for {group}")


NOT_STATED = missing("who_for", "not found: the PDF does not say for whom it is")
NO_FREE = missing("free", "not found: the PDF names no free service only for this account")

# ---------- HBL, conventional ----------
# The general rule is only a note: nobody may read it as the charge of these accounts. The note has no "balance", so no program can compare with it
HBL_RULE = (missing("charge", "not stated for this account"),
            waiver("General rule of page 17, not a statement about this account: Rs. 50 per month (tax included) on current and savings accounts if the monthly average balance is below Rs. 50,000. The same page exempts Conventional Current "
                   "Accounts and regular PLS Saving Accounts, and it does not name this account. So the PDF does not say if the charge applies here.", 17,
                   "Note: Applicable where the monthly average balance is less than Rs. 50,000/- on all Current and", "Savings accounts other than regular PLS Saving Accounts and Conventional Current Accounts.",
                   "10) Conventional Current Accounts", "9) Regular PLS Saving Accounts"))
NISA = "Nisa Plus Current Account and Nisa Saving Account customers are entitled to choose either of the two cards HBL Classic"
NISA_CARDS = [free(ISSUE, "Issuance of one debit card, HBL Classic (Master) or HBL Gold (Master), only the first year. After that the annual fee is taken.", 21, NISA, "The issuance charges are waived off for the first", card=card)
              for card in ("HBL Classic (Master) Debit Card", "HBL Gold (Master) Debit Card")]
NISA_BOTH = "HBL Nisa Plus Current Account / Nisa Saving Account"
FIRST_BOOK = ("Only first Cheque Book of 10 leaves is free for HBL", "HBL Nisa, HBL Mahana Amdan, HBL Money Club")
FIRST_TEXT = "Only the first cheque book of 10 leaves"
account("hbl_nisa_plus", "HBL", C, "women", "not stated", "current", "HBL Nisa Plus Current Account", NOT_STATED, NO_HOLD, *HBL_RULE,
        free(PAY_ORDER, "Banker's cheque", 7, "Note (ii): No issuance charges on Banker's Cheque for:", "(b) HBL Nisa Plus Current Account"),
        free(CANCEL, "Cancellation of a banker's cheque", 7, "(iv) Following are exempted from these charges:", "(b) Nisa Plus Current Account"),
        free("stop payment of a cheque", "Stop payment of a cheque", 18, "(4) HBL Nisa Plus Current Accountholders are exempted from these charges."), *NISA_CARDS,
        fee_names=["HBL Nisa Plus Current Account", NISA_BOTH])
account("hbl_nisa_saving", "HBL", C, "women", "not stated", "saving", "HBL Nisa Saving Account", NOT_STATED, NO_HOLD, *HBL_RULE, *NISA_CARDS, fee_names=[NISA_BOTH])
account("hbl_nisa", "HBL", C, "women", "not stated", "not stated", "\"HBL Nisa\" (the PDF does not say which of the Nisa accounts)", NOT_STATED, NO_HOLD, *HBL_RULE,
        free(BOOK, FIRST_TEXT, 18, *FIRST_BOOK),
        lower(LOCKER, "Locker: 50% off the annual fee, only the first year. For each locker, if the customer has more Nisa accounts.", 16, "Note: 50% waiver for HBL Nisa Accountholders on Safe Deposit Lockers Fee (annual fee) for the first year."),
        fee_names=["HBL Nisa Account"])
account("hbl_nisa_asaan", "HBL", C, "women", "not stated", "asaan", "HBL Nisa Asaan Account", NOT_STATED, NO_HOLD,
        charge("No monthly service charge: page 17 exempts \"HBL Asaan Accounts\".", 17, EXEMPT, "13) HBL Asaan Accounts", balance=0),
        free(ISSUE, "PayPak debit card, only the first year. For all Asaan variants.", 21, "all Asaan variants", "Second year onwards, annual fees shall apply.", card="PayPak Chip"),
        lower(ISSUE, "Classic debit card: 50% off. The PDF does not say on which fee.", 21, "(ix) 50% Waiver on Nisa Assan Classic customers."), fee_names=["HBL Nisa Asaan Account"])

CARE = ("purposes including widows/children of deceased employees eligible for family pension/ benevolent fund grant etc./ senior citizens or physically", "handicapped.")
WITHIN = "Note (2): Charges mentioned under 4-c(i) are not applicable on the below account holders:"
WITHDRAW_TEXT = "Cash withdrawal at another branch within the city (point 4-c(i) of page 7)"
VALUE = waiver("On a Value Account or a Basic Banking Account they also do not pay the charge for more than 2 counter withdrawals per month.", 18,
               "Note: Waiver from Transaction Charges will be allowed on Accounts belonging to category of customers, who are exempted from", "Service Charges as per Part-L, 1.")
account("hbl_senior", "HBL", C, "senior citizens", "PDF", "not stated", "HBL: accounts of senior citizens (no product name)",
        who("Senior citizens. The PDF gives no age.", 17, *CARE), NO_HOLD, charge("No monthly service charge, whatever the balance.", 17, EXEMPT, *CARE, balance=0),
        free(WITHDRAW, WITHDRAW_TEXT, 8, WITHIN, "Citizens or Physically Handicapped."), VALUE, fee_names=["HBL accounts of senior citizens"])
account("hbl_rutba", "HBL", C, "senior citizens", "not stated", "not stated", "HBL Rutba", NOT_STATED, NO_HOLD, *HBL_RULE,
        free(ISSUE, "Classic debit card, only the first year. After that the annual fee is taken.", 21, "(iv) For HBL iD and HBL Rutba, Classic variant debit card is free for first year.", card="Classic debit card"),
        free(BOOK, FIRST_TEXT, 18, FIRST_BOOK[0], "Rutba, and CNY accounts."), fee_names=["HBL Rutba"])

account("hbl_rise", "HBL", C, "youth and minors", "PDF", "not stated", "HBL Rise debit card, \"Youth Proposition\" (the PDF names no account)",
        who("\"Youth Proposition\". The PDF gives no age.", 21, "for Youth Proposition"), NO_HOLD, NO_CHARGE,
        free(ISSUE, "Rise debit card (MasterCard Classic or PayPak Classic), only the first year. After that the annual fee is taken.", 21,
             "(xii) Rise Debit Card (MasterCard Classic and PayPak Classic) for Youth Proposition is free for first year.", card="Rise Debit Card (MasterCard Classic, PayPak Classic)"),
        waiver("HBL Konnect wallet: the annual fee of the Konnect Rise debit card is also free in the first year. The PDF does not say that this card is for youth.", 26, "Annual fee for Konnect Rise Debit Card is waived for first year."),
        fee_names=["HBL Rise (Youth Proposition)"])
account("hbl_money_club", "HBL", C, "youth and minors", "not stated", "not stated", "HBL Money Club", NOT_STATED, NO_HOLD, *HBL_RULE,
        *[free(s, "HBL Money Club debit card", 21, "(viii) Free HBL Money Club Debit Card for Money Club customers.", card="HBL Money Club Debit Card") for s in (ISSUE, ANNUAL)],
        free(BOOK, FIRST_TEXT, 18, *FIRST_BOOK), fee_names=["HBL Money Club"])

account("hbl_student", "HBL", C, "students", "PDF", "not stated", "HBL: accounts of students (no product name)", who("Students. The PDF gives no age or other rule.", 17, "3) Accounts of Students"), NO_HOLD,
        charge("No monthly service charge, whatever the balance.", 17, EXEMPT, "3) Accounts of Students", balance=0), free(WITHDRAW, WITHDRAW_TEXT, 8, WITHIN, "3) Accounts of Students"),
        free("other bank certificate", "Verification of accounts and bank statements, for students who apply for education in another country", 18, "Free for:", "- Students Applying for Foreign Education"), VALUE,
        fee_names=["HBL student accounts"])

GOVERNMENT = ("1) A/cs of employees of Government/Semi-Government institutions including Armed Forces Employees/Pensioners opened for salary and pension", CARE[0])
account("hbl_pension", "HBL", C, "pensioners", "PDF", "not stated", "HBL: pension accounts of the Government (no product name)",
        who("Accounts that are opened for the pension of the Government, half-government institutions or armed forces, also for widows and children with a family pension.", 17, *GOVERNMENT), NO_HOLD,
        charge("No monthly service charge, whatever the balance.", 17, EXEMPT, *GOVERNMENT, balance=0),
        free(WITHDRAW, WITHDRAW_TEXT, 8, WITHIN, "Pensioners opened for salary", "and pension purposes including widows/children of deceased employees"),
        free(None, "Biometric proof of life for a pension account, at a branch or at a Konnect agent", 20, "a Biometric at Branches for proof of Nil", "b Biometric at Konnect agent location Nil"), VALUE)
account("hbl_konnect_pension", "HBL", C, "pensioners", "PDF", "wallet", "HBL Konnect Pension account", who("Pensioners, by the words \"Konnect Pension accounts\".", 26, "Note: Konnect Pension accounts are exempt from all charges"),
        hold("No average minimum balance is required (all Konnect wallet accounts).", 25, "9 Average Minimum Balance required NIL", balance=0), charge("No account maintenance charge (all Konnect wallet accounts).", 25, "12 Account Maintenance NIL", balance=0),
        free(None, "All services (withdrawal, deposit, transfer and others), but not transfers to other banks and withdrawals at ATMs of other banks", 26,
             "Note: Konnect Pension accounts are exempt from all charges (covering withdrawals, deposits, transfers, and other relevant services), except", "IBFT & ATM withdrawals from other than HBL network."),
        free(None, "Proof of life for pensioners", 25, "2 Pensioner Proof of Life (POL) NIL"))
account("hbl_freelancer", "HBL", C, "freelancers", "name", "not stated", "HBL Freelancer Digital Account", by_name("freelancers"), NO_HOLD, *HBL_RULE,
        free(ISSUE, "PayPak debit card, only the first year. After that the annual fee is taken.", 21, "First-year free issuance of PayPak Debit Card for HBL Mahana Amdan, HBL Haryali, all Asaan variants & Freelancer Digital", "Second year onwards, annual fees shall apply.",
             card="PayPak Chip"), fee_names=["HBL Freelancer Digital Account"])

# ---------- UBL, conventional ----------
FIRST_CARD = "However, the first debit card issuance fee will remain free."
MARK = {"balance": 500000, "basis": MONTHLY}
UROOJ = ("*Note: Waivers can be availed by Urooj account holders who maintain a YTD (year-to-date) average", "balance of PKR 50,000/- or above in their current account relationship balance.")
account("ubl_urooj", "UBL", C, "women", "not stated", "current", "UBL Urooj Current Account", NOT_STATED, NO_HOLD, charge("No minimum balance charges. By the note of page 13 this needs a balance, see \"Unclear\".", 12, "13) UBL Urooj Current Account", "Minimum Balance Charges Free Free", balance=0),
        free(ISSUE, "Classic or Premium debit card: issuance of the first card", 13, FIRST_CARD, card=CLASSIC),
        free(ANNUAL, "Classic or Premium debit card: annual fee", 13, *UROOJ, card=CLASSIC, **UBL_50),
        free(SMS_DIGITAL, "UBL Go Green digital SMS alerts (page 12)", 13, *UROOJ, **UBL_50), free(LOCKER, "Locker rent of the first year, all sizes (page 12)", 13, *UROOJ, **UBL_50),
        perk("Cashback on the installments of a personal loan (2%) and an auto loan (1%), 50% off the front-end load of mutual funds, free insurance of school fees if the customer or the spouse dies", 12,
             "Balance below Rs. 500k of Rs. 500k and Above", "1% Cashback on installment amount", "Mutual Funds Front End Load - 50% discount", "Complimentary Insurance for School - Complimentary", **MARK),
        fee_names=["UBL Urooj Current Account"])
STANDARD = "22) Deposits products where standard charges are applicable"
account("ubl_urooj_saving", "UBL", C, "women", "not stated", "saving", "UBL Urooj Savings Account", NOT_STATED, NO_HOLD, NO_CHARGE, NO_FREE, waiver("The standard charges apply. The PDF gives no own waivers.", 16, STANDARD, "UBL Urooj Savings Account"))
nothing("UBL", C, "senior citizens", "\"UBL Good Citizen Account\" (page 15) depends on the tax status of the customer, not on the age")
account("ubl_minor", "UBL", C, "youth and minors", "name", "not stated", "UBL First Minor Account", by_name("minors"), NO_HOLD, NO_CHARGE,
        free(BOOK, "Cheque book", 15, "19) UBL First Minor Account", "Cheque Book Issuance Free"), free(None, "UBL net banking and app", 15, "19) UBL First Minor Account", "UBL Net Banking / App Free"),
        waiver("Not free: the Classic debit or ATM card on a minor profit account, at the normal fee.", 15, "UBL Classic Debit/ ATM Card issuance on minor profit account As per SOC"), fee_names=["UBL First Minor Account"])
nothing("UBL", C, "students", "page 9 only says that students pay no service fee when they deposit school fees in the account of the school")
PENSIONER = "20) UBL Pensioner Current Account"
account("ubl_pensioner", "UBL", C, "pensioners", "name", "current", "UBL Pensioner Current Account", by_name("pensioners"), NO_HOLD, charge("No minimum balance charges.", 15, PENSIONER, "Minimum Balance Charges Zero", balance=0),
        *online(15, PENSIONER, "Inter Branch Online Transactions - Country Wide Free", text="Online transactions at other branches, in the whole country"), free(DEPOSIT, "Cash deposit at the counter", 15, PENSIONER, "Over the Counter Cash Deposit Free"),
        *[free(s, "Classic or Premium debit card, issuance and annual fee", 15, PENSIONER, "*UBL Classic/Premium Debit Card Issuance/Annual Free", card=CLASSIC) for s in (ISSUE, ANNUAL)],
        *[free(s, t, 15, PENSIONER, q) for s, t, q in ((PAY_ORDER, "Cashier's cheque", "Issuance of Cashiers Cheque ICBC Free"), (BOOK, "Cheque book", "Cheque Book Free"), (CANCEL, "Cancellation of a cashier's cheque", "Cancellation of CC/ CBC Free"),
                                                       (CLEARING, "Clearing of a cheque from another city", "Clean bill for Collection/Intercity Clearing Free"), (DUPLICATE, "Duplicate cashier's cheque", "Duplicate Cashier's Cheque/ CBC Free"),
                                                       ("duplicate statement", "Duplicate statement", "Duplicate Account Statement Free"), (SMS, "UBL Go Green SMS alerts", "UBL Go Green SMS Alerts Free"))],
        fee_names=["UBL Pensioner Current Account"])
account("ubl_pensioner_saving", "UBL", C, "pensioners", "name", "saving", "UBL Pensioner Savings Account", by_name("pensioners"), NO_HOLD, NO_CHARGE, NO_FREE, waiver("The standard charges apply. The PDF gives no own waivers.", 16, STANDARD, "UBL Pensioner Savings Account"))
LANCE = ("*Note: Waivers can be availed by UBL Freelancer Account holders who maintain a YTD (year-to-date) average", "balance of PKR 50,000/- or above in their current account relationship balance.")
account("ubl_freelancer", "UBL", C, "freelancers", "name", "not stated", "UBL Freelancer Account", by_name("freelancers"), NO_HOLD, NO_CHARGE,
        free(ISSUE, "Classic or Premium debit card: issuance of the first card", 13, "14) UBL Freelancer Account", FIRST_CARD, card=CLASSIC), free(ANNUAL, "Classic or Premium debit card: annual fee", 13, "UBL Classic/Premium Debit Card Issuance/Annual* Free Free", *LANCE, card=CLASSIC, **UBL_50),
        *online(13, "Inter Branch Online Transactions - Country Wide Free Free", *LANCE, text="Online transactions at other branches, in the whole country", **UBL_50),
        *[free(s, t, 13, q, *LANCE, **UBL_50) for s, t, q in ((BOOK, "Cheque book", "Cheque Book Free Free"), (SMS, "SMS alerts", "SMS Alerts Free Free"), (OTHER_ATM, "Cash withdrawal at ATMs of other banks", "ATM - Off Us Transactions Free Free"),
                                                              (IBFT[0], "Transfer to another bank with the app or net banking", "Inter Bank Funds Transfer (App/ Net banking) Free Free"),
                                                              ("remittance proceeds certificate", "Certificate for money from another country (E-PRC)", "E-PRC Free Free"))],
        perk("Free insurance for theft of a laptop, mobile or wallet and for hospital after an accident", 13, "Balance below Rs. 500k 500k and above", "Insurance Coverage on Laptop theft, mobile theft,", "wallet and accidental hospitalization", **MARK),
        perk("Cashback on the installments of a personal loan (2%), an auto loan (1%) and an education loan (2%)", 13, "Balance below Rs. 500k 500k and above", "Auto Loan - 1% Cashback on installment amount", "Education Loan - 2% Cashback on installment amount", **MARK),
        fee_names=["UBL Freelancer Account"])

# ---------- UBL Ameen, Islamic ----------
A_UROOJ = ("18) Segment - UBL Ameen Urooj Account", "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date)", "average balance in Current/Saving account of UBL Ameen Urooj Account Segment")
account("ameen_urooj", "UBL", I, "women", "not stated", "current and saving", "UBL Ameen Urooj Account", NOT_STATED, NO_HOLD, NO_CHARGE,
        *[free(s, f"Primary debit card: {t}", 75, *A_UROOJ, "Primary Debit Card Free Free", card=AMEEN_CARD, **UBL_50) for s, t in ((ISSUE, "issuance"), (ANNUAL, "annual fee"))],
        free(BOOK, "Cheque book", 75, *A_UROOJ, "Cheque Book", **UBL_50), free(LOCKER, "Locker rent of the first year, any size", 75, *A_UROOJ, "Locker rental-First year locker rental will be waived irrespective", **UBL_50),
        free(None, "UBL net banking and app", 75, *A_UROOJ, "UBL Net Banking/App Free Free", **UBL_50), free(SMS_DIGITAL, "Digital SMS alerts", 75, *A_UROOJ, "SMS Alerts (Digital) Free Free", **UBL_50),
        free(STATEMENT, "E-statement", 75, *A_UROOJ, "E-Statement Free Free", **UBL_50),
        perk("Lower rental rate for Ameen Drive (up to 1%) and Ameen Address (up to 0.5%), free Takaful of school fees if the customer or the spouse dies, 50% off the front-end load of Al-Ameen Funds", 75,
             "(Additional Benefits on maintaining 500k & Above Monthly Average Balance)", "Discount on Rental Rate for Auto Financing (Ameen Drive)* Upto 1% Upto 1%", "Complimentary Complimentary", **MARK),
        fee_names=["UBL Ameen Urooj Account"])
nothing("UBL", I, "senior citizens", "\"UBL Ameen Good Citizen Account\" (page 77) depends on the tax status of the customer, not on the age")
A_SAVING = ("UBL Ameen Minor Saving Account", "1. Cheque Book Free")
account("ameen_minor", "UBL", I, "youth and minors", "name", "saving", "UBL Ameen Minor Saving Account", by_name("minors"), NO_HOLD, NO_CHARGE, free(BOOK, "Cheque book", 75, *A_SAVING),
        free(ANNUAL, "Primary debit card: annual fee", 75, A_SAVING[0], "Annual Free on maintaining 50,000/- YTD (year-to-date) Avg. Balance", card=AMEEN_CARD, **UBL_50),
        waiver("Not free: the issuance of the debit card, at the normal fee.", 75, A_SAVING[0], "Issuance As per SOC"), waiver("The PDF puts this account in the category of the UBL Ameen Saving Account.", 75, "16) Segment - UBL Ameen Saving Account Category", A_SAVING[0]),
        fee_names=["UBL Ameen Saving Account"])
nothing("UBL", I, "students", "page 62 only says that students pay no service fee when they deposit school fees in the account of the school")
A_PENSION = "17) Segment - UBL Ameen Pensioner Account"
account("ameen_pensioner", "UBL", I, "pensioners", "name", "current and saving", "UBL Ameen Pensioner Current Account and Saving Account", by_name("pensioners"), NO_HOLD, NO_CHARGE,
        *online(75, A_PENSION, "Inter Branch Online Transaction-Country wide Free Free", text="Online transactions at other branches, in the whole country"), free(DEPOSIT, "Cash deposit at the counter", 75, A_PENSION, "Over the Counter Cash Deposit Free Free"),
        *[free(s, "Debit card (PayPak, VISA Premium or Master Premium), issuance and annual fee", 75, A_PENSION, "ATM Issuance and Annual Fee (PayPak/VISA Premium/Master Premium) Free Free", card=AMEEN_CARD) for s in (ISSUE, ANNUAL)],
        *[free(s, t, 75, A_PENSION, q) for s, t, q in ((PAY_ORDER, "Ameen cashier's cheque", "Issuance of Ameen Cashier’s Cheque Free Free"), (BOOK, "Cheque book", "Cheque Book Free Free"), (CANCEL, "Cancellation of a cashier's cheque", "Cancelation of Ameen Cashier’s Cheque Free Free"),
                                                       (DUPLICATE, "Duplicate cashier's cheque", "Duplicate Ameen Cashier’s Cheque Free Free"), ("duplicate statement", "Duplicate statement", "Duplicate Account Statement Free Free"),
                                                       (SMS, "UBL Go Green SMS alerts", "UBL Go Green SMS Alert Free Free"))], fee_names=["UBL Ameen Pensioner Account"])
A_LANCE = ("19) Segment – UBL Ameen Freelancer Account", "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date) average balance", "in Current/Saving account of UBL Ameen Freelancer Account Segment")
account("ameen_freelancer", "UBL", I, "freelancers", "name", "current and saving", "UBL Ameen Freelancer Account", by_name("freelancers"), NO_HOLD, NO_CHARGE,
        *[free(s, f"Primary debit card: {t}", 76, *A_LANCE, q, card=AMEEN_CARD, **UBL_50) for s, t, q in ((ISSUE, "issuance", "Issuance Free"), (ANNUAL, "annual fee", "Annual Free*"))],
        *[free(s, t, 76, *A_LANCE, q, **UBL_50) for s, t, q in ((BOOK, "Cheque book", "Cheque Book Free"), (IBFT[0], "Transfer to another bank with a digital channel", "Inter Bank Fund Transfer (Digital Channel) Free*"),
                                                               (SMS, "SMS alerts, branch and digital", "SMS Alerts (Branch Banking & ADCs) Free*"), (OTHER_ATM, "Transactions at ATMs of other banks", "ATM off Us Transactions Free*"),
                                                               ("remittance proceeds certificate", "Certificate for money from another country (E-PRC)", "E-PRC (Proceed Realization Certificate) Free*"))],
        perk("Lower prices for tax help (Befiler) and co-working space", 76, *A_LANCE, "Tax Facilitation (Befiler) *Discounted Rates**", "Co-working Space *Discounted Rates**", **UBL_50),
        perk("Free Takaful for mobile, laptop, wallet and health, up to 1% discount on Ameen Drive", 76, "Additional Benefits: on maintaining PKR 500,000 or above Monthly Average Balance", "Auto Financing (Ameen Drive) Up to 1% Discount", "Takaful Coverage (Mobile, Laptop, Wallet & Health) Free", **MARK),
        fee_names=["UBL Ameen Freelancer Account"])

# ---------- MCB, conventional ----------
ANY = "Cash deposit, cash withdrawal and transfer at other branches, within the city and to another city"
BOOK_1 = "Cheque Book 1st Free Cheque Book only (10 leaves)"
PAYPAKS = ("PayPak Classic", "PayPak Gold")
NAYAB, NAYAB_CARD = "**MCB Nayab Current Account", "MCB Nayab Visa Debit Card"
NAYAB_ROWS = [*online(19, "Intra City & Inter City (Deposit, Withdrawal and Free Fund Transfer)", text=ANY)]
NAYAB_100, NAYAB_1M = {"balance": 100000, "basis": MONTHLY}, {"balance": 1000000, "basis": MONTHLY}
TIERS = "Monthly Avg. Bal. Req. Upto Rs. 100,000 Rs. 100,000 to <1,000,000 Rs. 1,000,000 and above"
account("mcb_nayab_saving", "MCB", C, "women", "not stated", "saving", "MCB Nayab Savings Account", NOT_STATED, hold("No minimum balance.", 19, "**MCB Nayab Savings Account", "Minimum Balance Requirement NIL", balance=0), NO_CHARGE, *NAYAB_ROWS,
        free(BOOK, FIRST_TEXT, 19, BOOK_1), free(PAY_ORDER, "1 banker's cheque per month", 19, "Banker's Cheque Free (1 / month)"),
        *[free(s, "Balance confirmation and account maintenance certificate", 19, "Bank Certificate Free (Account Maintenance & Balance Confirmation Certificate)") for s in CERTIFICATES], free(None, "MCB Live", 19, "MCB Live Free"),
        *[free(ISSUE, "PayPak Classic or PayPak Gold debit card, only the issuance", 19, "1- Free Issuance only on PayPak Classic & PayPak Gold", card=c) for c in PAYPAKS],
        lower(ISSUE, "Visa Nayab debit card: 50% off the issuance fee.", 19, "2- *50% discount (issuance only) on Exclusive Visa Nayab Debit Card", card=NAYAB_CARD), fee_names=["MCB Nayab Savings Account"])
account("mcb_nayab_current", "MCB", C, "women", "not stated", "current", "MCB Nayab Current Account", NOT_STATED, NO_HOLD, NO_CHARGE, *NAYAB_ROWS,
        free(BOOK, "The first cheque book of 10 leaves, and 1 cheque book per month", 19, "Initial Cheque book Free - 10 Leaves only", "Cheque book Free (1/ month) Free (1/ month) Unlimited"), free(PAY_ORDER, "2 banker's cheques per month", 19, "Banker’s Cheque Free (2/month) Free (10/month) Unlimited"),
        *[free(s, "Balance confirmation and account maintenance certificate", 19, "Bank Certificate Free (Account Maintenance and Balance Confirmation Certificate)") for s in CERTIFICATES], free(None, "MCB Live", 19, "MCB Live Free"),
        free(SMS, "SMS alerts for counter transactions", 19, "OTC SMS Alerts Free"), *[free(ISSUE, "PayPak Classic or PayPak Gold debit card, issuance", 19, NAYAB, "1. Free Issuance of 1. Free Issuance, annual 1. Free Issuance, annual", card=c) for c in PAYPAKS],
        lower(ISSUE, "Visa Nayab debit card: 50% off the issuance fee, below a monthly average balance of Rs. 1,000,000.", 19, "2. *50% discount 2. *50% discount 2. Free Issuance, annual", card=NAYAB_CARD),
        free(PAY_ORDER, "10 banker's cheques per month", 19, TIERS, "Banker’s Cheque Free (2/month) Free (10/month) Unlimited", **NAYAB_100),
        *[free(ANNUAL, "PayPak Classic or PayPak Gold debit card, annual and renewal fee", 19, TIERS, "& renewal on PayPak", card=c, **NAYAB_100) for c in PAYPAKS],
        lower(LOCKER, "Small locker: 60% off the rent of the first year (balance of Rs. 100,000 to below 1,000,000)", 19, TIERS, "60% discount on the rent", "(for first year rent only)", **NAYAB_100),
        free(PAY_ORDER, "Banker's cheques without limit", 19, TIERS, "Banker’s Cheque Free (2/month) Free (10/month) Unlimited", **NAYAB_1M), free(BOOK, "Cheque books without limit", 19, TIERS, "Cheque book Free (1/ month) Free (1/ month) Unlimited", **NAYAB_1M),
        *[free(s, "Visa Nayab debit card, issuance, annual and renewal fee", 19, TIERS, "2. Free Issuance, annual", "& renewal on Exclusive", card=NAYAB_CARD, **NAYAB_1M) for s in (ISSUE, ANNUAL)],
        free(LOCKER, "Small locker, only the rent of the first year", 19, TIERS, "Free issuance on small", "Locker rent for first year", **NAYAB_1M), lower("locker key deposit", "Locker key deposit: 50% off", 19, TIERS, "50% discount on locker", **NAYAB_1M),
        fee_names=["MCB Nayab Current Account"])

HALF = "50% waiver (Being Trade Discount, as per Bank’s Policy) from actual charges will be applied on"
HALVES = lambda page: [lower(s, t, page, HALF, q) for s, t, q in ((PAY_ORDER, "Banker's cheque (pay order and demand draft): 50% off", "Bankers Cheque (PO & DD)"), (BOOK, "Cheque book: 50% off", "Issuance of Cheque Book"),
                                                                   (LOCKER, "One small locker: 50% off, if one is available", "Small size locker (One per customer max, subject to availability)."), (ISSUE, "Visa Silver and Visa Gold debit card: 50% off", "Visa Silver & Visa Gold Card."))]
OLD = "Intra City & Inter City (Deposit, Withdrawal and Fund Transfer) - Free"
GRID_42 = "5 Pensioners (MCB / Non-MCB), Senior Citizen (with age of 65 years or more)"
account("mcb_senior", "MCB", C, "senior citizens", "name", "current and saving", "MCB Senior Citizens Account (Current and Savings)", by_name("senior citizens"), NO_HOLD, NO_CHARGE,
        *online(21, "U MCB Senior Citizens Account (Current and Savings)", OLD, text=ANY), *HALVES(21),
        waiver("Page 42 gives the same waivers to senior citizens of 65 years or more. The PDF does not say that this is also the age to open this account.", 42, GRID_42, "-Intercity / Intracity Cash Withdrawal / Deposit / Transfer - Free"), fee_names=["MCB Senior Citizens Account"])
YOUNG = "X **MCB Young Account (Current and Savings)"
for key, kind, n in (("mcb_young_current", "current", 2), ("mcb_young_saving", "saving", 1)):
    name = f"MCB Young {'Current' if n == 2 else 'Savings'} Account"
    account(key, "MCB", C, "youth and minors", "name", kind, name, by_name("young people"), hold("No minimum balance.", 21, YOUNG, "Minimum Balance Requirement NIL", balance=0), NO_CHARGE, *online(21, YOUNG, "(Deposit, Withdrawal and Free Free Fund Transfer)", text=ANY),
            *([free(BOOK, FIRST_TEXT, 21, YOUNG, "Cheque book 1st Free Cheque Book only (10 leaves) As per SOBC")] if n == 2 else []), free(PAY_ORDER, f"{n} banker's cheque{'s' if n > 1 else ''} per month", 21, YOUNG, "Banker’s Cheque Free (2/month) Free (1/month)"),
            *[free(s, "PayPak Classic or PayPak Gold debit card: " + ("issuance, annual and renewal fee" if n == 2 else "only the issuance"), 21, YOUNG, "1-Free Issuance, Annual / Renewal of 1-Free Issuance only of PayPak", card=c) for c in PAYPAKS for s in ((ISSUE, ANNUAL) if n == 2 else (ISSUE,))],
            lower(ISSUE, "MCB Young Visa debit card: 50% off the issuance fee.", 21, "2-50% discount on Exclusive MCB Young 2-50% discount on Exclusive MCB Young", "Visa Debit Card (Issuance only) Visa Debit Card (Issuance only)", card="MCB Young Visa Debit Card"), fee_names=["MCB Young Account", name])
SEEN = {"seen_in_picture": True}
TEEN = "**MCB Teenager Account (Current & Savings)"
account("mcb_teenager", "MCB", C, "youth and minors", "name", "current and saving", "MCB Teenager Account (Current and Savings)", by_name("teenagers"), hold("No minimum balance.", 22, TEEN, "Minimum Balance Requirement Nil", balance=0, **SEEN), NO_CHARGE,
        *online(22, TEEN, "Intra City & Inter City (Deposit, Withdrawal and Fund Transfer) Free", text=ANY, **SEEN), *[free(s, "PayPak Classic debit card, issuance and annual fee", 22, TEEN, "Free PayPak Classic Card (Issuance & Annual)", card="PayPak Classic", **SEEN) for s in (ISSUE, ANNUAL)],
        free(ISSUE, "Visa Silver debit card, only the issuance", 22, TEEN, "Visa Silver Card (Free Issuance only)", card="Visa Silver", **SEEN), lower(ANNUAL, "Visa Silver debit card: 50% off the annual fee.", 22, TEEN, "50% discount on Visa Silver Card Annual Fee", card="Visa Silver", **SEEN),
        lower(SMS, "SMS alerts for counter transactions: Rs. 135 per month.", 22, TEEN, "OTC SMS Alerts Rs. 135/- per month", **SEEN), waiver("Not offered: cheque book, credit or overdraft, banker's cheque.", 22, TEEN, "Cheque Book N/A", "Credit or Overdraft Facility N/A", "Banker's Cheque N/A", **SEEN),
        fee_names=["MCB Teenager Account"])
FUN = {"balance": 50000, "basis": MONTHLY}
account("mcb_fun_club", "MCB", C, "youth and minors", "not stated", "current", "MCB Fun Club Account", NOT_STATED, NO_HOLD, NO_CHARGE,
        free(ISSUE, "Fun Club debit card: issuance, if the balance is there in the month of the issuance. Only the current account.", 24, "Debit Card issuance fee will not be recovered from MCB Fun Club current account customers on maintaining", "an average account balance of Rs. 50,000 in the month of debit card issuance.", card="MCB Fun Club Debit Card", **FUN),
        free(ANNUAL, "Fun Club debit card: annual fee, if the balance is there in the month before the fee is due. Only the current account.", 24, "not be recovered from MCB Fun Club current account customers on maintaining an average account balance", "of Rs. 50,000 in the month prior to when their annual debit card fee is due.", card="MCB Fun Club Debit Card", **FUN),
        fee_names=["MCB Fun Club Account"])
P50 = "(c) Following accounts are exempt from levy of Rs.50/- (or equivalent) p.m."
account("mcb_student", "MCB", C, "students", "PDF", "not stated", "MCB: accounts of students (no product name)", who("Students. The PDF gives no age or other rule.", 16, P50, "iv) Students"), NO_HOLD, charge("No monthly service charge, whatever the balance.", 16, P50, "iv) Students", balance=0), NO_FREE)
account("mcb_pensioner", "MCB", C, "pensioners", "name", "current and saving", "MCB Pensioners Account (Current and Savings)", by_name("pensioners"), NO_HOLD, NO_CHARGE, *online(20, "T MCB Pensioners Account (Current and Savings)", OLD, text=ANY), *HALVES(20),
        waiver("Page 42 gives the same waivers to all pensioners, of MCB and of others.", 42, GRID_42, "-Intercity / Intracity Cash Withdrawal / Deposit / Transfer - Free"),
        waiver("Accounts for the salary or pension of the Government pay no monthly service charge.", 16, P50, "i) Accounts maintained by Employees of Govt / Semi-Govt. Institutions for Salary, Pension & Benevolent"), fee_names=["MCB Pensioners Account"])
PKR = "Q **MCB Freelancer Pak Rupee Account (Current & Savings)"
for key, kind, n in (("mcb_freelancer_current", "current", 2), ("mcb_freelancer_saving", "saving", 1)):
    name = f"MCB Freelancer Pak Rupee {'Current' if n == 2 else 'Savings'} Account"
    account(key, "MCB", C, "freelancers", "name", kind, name, by_name("freelancers"), hold("No minimum balance.", 20, PKR, "Minimum Balance Requirement NIL NIL", balance=0), NO_CHARGE, *online(20, PKR, "(Deposit, Withdrawal and Free Free Fund Transfer)", text=ANY),
            free(BOOK, FIRST_TEXT, 20, PKR, BOOK_1), free(PAY_ORDER, f"{n} banker's cheque{'s' if n > 1 else ''} per month", 20, PKR, "Banker's Cheque Free (2/month) Free (1/month)"),
            *[free(s, "PayPak Classic or PayPak Gold debit card: " + ("issuance, annual and renewal fee" if n == 2 else "only the issuance"), 20, PKR, "1- Free Issuance annual & renewal" if n == 2 else "1- Free Issuance only on PayPak", card=c) for c in PAYPAKS for s in ((ISSUE, ANNUAL) if n == 2 else (ISSUE,))],
            *([free(ISSUE, "Visa Gold debit card, only the issuance", 20, PKR, "2- Free (issuance only) on Visa Gold Debit Card", card="Visa Gold")] if n == 2 else []), fee_names=["MCB Freelancer Pak Rupee Account", name])
FX = "R MCB Freelancer ESFCA & MCB IT / ITES ESFCA"
account("mcb_freelancer_fcy", "MCB", C, "freelancers", "name", "foreign currency", "MCB Freelancer Exporter Special Foreign Currency Account (USD, GBP, EUR)", by_name("freelancers"), hold("No minimum balance.", 20, FX, "Minimum Balance Requirement NIL NIL Inward Remittance", balance=0), NO_CHARGE,
        free("outward transfer fee, from FCY account", "Transfer to another country. Charges of the other banks are still taken.", 20, FX, "Outward Remittance *Free", "b) *MCB Bank does not levy any processing charges on outward remittance transactions."), fee_names=["MCB Freelancer Exporter Special Foreign Currency Account"])

# ---------- Allied, conventional ----------
KHANUM = ("Allied Khanum", "Eligibility Individuals/Firms Female Individuals Female Individuals")
KH_SAME = [lower(LOCKER, "Normal locker: 50% off the rent of the first year, if one is available.", 6, "(d) Allied Khanum Account holders can avail a 50% discount on Conventional Locker Rent (first year only) subject to availability ."),
           free("card perk", "Golootloo discounts with the debit card", 25, "2- Golootloo discounts through debit card"), perk("1% lower markup on consumer loans", 25, "3- Special 1% discount on markup on loans")]
ZERO = "Account Maintenance No Charges No Charges No Charges"
KH_MIN = hold("\"No Minimum Balance requirement\". The page is about free services; it does not say if this is also the rule for opening the account.", 25, "No Minimum Balance requirement. No Minimum Balance requirement. No Minimum Balance requirement.", balance=0)
ON = (("Online Cash Deposit", DEPOSIT, "Cash deposit at other branches"), ("Online Cash Withdrawal", WITHDRAW, "Cash withdrawal at other branches"), ("Online A/C to A/C Transfer", TRANSFER, "Transfer between Allied accounts at the branch"))
KH_NAMES = ["Allied Khanum Account (Current and Saving)"]
account("abl_khanum_current", "ABL", C, "women", "PDF", "current", "Allied Khanum Current Account (Regular/Asaan)", who("Female individuals.", 25, *KHANUM), KH_MIN, charge("No monthly service charge.", 25, ZERO, balance=0),
        *[free(s, t, 25, f"{q} Current account Free Free As per SOC") for q, s, t in ON], *KH_SAME, waiver("Not free: the debit card and the cheque book, at the normal fees.", 25, "Issuance of Cheque Book As per SOC As per SOC As per SOC", "following debit card"), fee_names=[*KH_NAMES, "Allied Khanum Current Account"])
account("abl_khanum_saving", "ABL", C, "women", "PDF", "saving", "Allied Khanum Saving Account (Regular/Asaan)", who("Female individuals.", 25, *KHANUM), KH_MIN, charge("No monthly service charge.", 25, ZERO, balance=0), *KH_SAME,
        waiver("Not free: online deposit, withdrawal and transfer, the debit card and the cheque book, at the normal fees.", 25, "Online Cash Deposit Current account Free Free As per SOC", "Issuance of Cheque Book As per SOC As per SOC As per SOC"), fee_names=KH_NAMES)
LOW = "Fee For Additional Benefits"
for key, kind, amount, insured, hospital, n in (("abl_senior_current", "current", 50000, "500,000", "6,000", 0), ("abl_senior_saving", "saving", 100000, "300,000", "1,000", 1)):
    need, name = {"balance": amount, "basis": AVERAGE}, f"Allied Senior Citizen {'Saving' if n else 'Current'} Account"
    head = ("Average Balance for free services Average Balance for free services", "Rs.50,000 Rs.100,000")
    below = {"balance": amount, "basis": MONTHLY}
    account(key, "ABL", C, "senior citizens", "PDF", kind, f"{name} (Regular/Asaan)", who("Individuals of 55 years or above.", 24, "Eligibility Individuals (55 or above) Individuals (55 or above)"), NO_HOLD, charge("No service charge (account maintenance).", 24, "Account Maintenance No Charges No Charges", balance=0),
            charge(f"Rs. 140 per month plus taxes, \"Fee for Additional Benefits\", if the monthly average balance is below Rs. {amount:,}.", 24, LOW, "Rs. 140/- p.m. (exclusive of all taxes)", "Rs. 50,000/- Rs. 100,000/-", **below),
            free(ANNUAL, "UPI & PayPak Classic debit card, only the annual charges of the first year", 24, "First Year Annual Charges Free only on", "UPI & PayPak Classic", card="UPI & PayPak Classic"),
            *[free(s, t + (": 2 per month" if n else ""), 24, *head, f"{q} Free 2 FREE TRANSACTION PER MONTH", **need) for q, s, t in ON],
            perk(f"Medical health card, insurance for accidental death and disability up to Rs. {insured}, hospital cover of Rs. {hospital} per day. Below the balance the bank takes the Rs. 140 per month.", 24, LOW, "1-Free Medical Health Card", f"Insurance Upto Rs {insured}/- Insurance", f"{hospital.replace(',', '')}/- per day",
                 "Rs. 50,000/- Rs. 100,000/-", **below), fee_names=[name])
AGES = ((10000, "18 to 25", "Rs.10,000(18-25)", "Rs. 10,000/- ( 18-25years )"), (50000, "26 to 35", "Rs.50,000(26-35)", "Rs. 50,000/- (26-35years )"))
account("abl_youth", "ABL", C, "youth and minors", "PDF", "not stated", "Allied Youth / Youth Asaan Account", who("Individuals of 18 to 35 years.", 23, "Allied Youth/Youth Asaan", "Individuals(18-35)"), NO_HOLD, charge("No service charge (account maintenance).", 23, "Account Maintenance As per SOC No Charges", balance=0),
        *[charge(f"Age {age}: Rs. 50 per month (taxes included), \"Fee for Additional Benefits\", if the monthly average balance is below Rs. {amount:,}.", 23, LOW, "Rs. 50/- p.m. (Inclusive of all Taxes)", limit, balance=amount, basis=MONTHLY) for amount, age, _, limit in AGES],
        *[free(s, f"Age {age}: {t[0].lower()}{t[1:]}", 23, "Average Balance for free services", need, q, balance=amount, basis=AVERAGE) for amount, age, need, _ in AGES for q, s, t in ON],
        *[perk(f"Age {age}: mobile app Vouch 365, insurance for accidental death and disability up to Rs. 500,000. Below the balance the bank takes the Rs. 50 per month.", 23, LOW, "1-Free Mobile App (Vouch 365)", "Insurance Upto Rs 500,000/-", limit, balance=amount, basis=MONTHLY) for amount, age, _, limit in AGES],
        fee_names=["Allied Youth / Youth Asaan Account"])
A_EXEMPT = "Following Accounts are exempt from levy of service charges"
account("abl_rising_star", "ABL", C, "youth and minors", "not stated", "not stated", "Allied Rising Star category (Pocket Money Account)", NOT_STATED, NO_HOLD, charge("No monthly service charge.", 15, A_EXEMPT, "vii) Allied Rising Star Product Category Accounts", balance=0),
        *[free(s, "Debit card of the Pocket Money Account, only the first year", 13, "g) Free first year annual/issuance fee for Debit Card in Pocket Money Account of Allied Rising Star category.", card="All cards") for s in (ISSUE, ANNUAL)], fee_names=["Allied Pocket Money Account (Allied Rising Star)"])
account("abl_student", "ABL", C, "students", "PDF", "not stated", "Allied: accounts of students (no product name)", who("Students. The PDF gives no age or other rule.", 15, A_EXEMPT, "iv) Students"), NO_HOLD, charge("No monthly service charge, whatever the balance.", 15, A_EXEMPT, "iv) Students", balance=0), NO_FREE)
A_PEN = ("I) Accounts maintained by employees of Govt./Semi-Govt.Institutions for Salary, Pension and Benevolent Funds purpose", "including widows/children of deceased government employees eligible for receiving family pension/benevolent funds")
account("abl_pension", "ABL", C, "pensioners", "PDF", "not stated", "Allied: pension accounts of the Government (no product name)", who("Accounts for the pension of the Government or half-government institutions, also for widows and children with a family pension.", 15, *A_PEN), NO_HOLD,
        charge("No monthly service charge, whatever the balance.", 15, A_EXEMPT, *A_PEN, balance=0), NO_FREE)
A_CARD = "h) Free first year annual/issuance fee for UPI Paypak Classic Debit Card for Allied Freelancer category accounts."
FL_WHO = who("\"Individuals/Firms\". The PDF does not say more; only the name says that it is for freelancers.", 25, "Allied Freelancer Account", "Eligibility Individuals/Firms Female Individuals")
for key, kind in (("abl_freelancer_current", "current"), ("abl_freelancer_saving", "saving")):
    account(key, "ABL", C, "freelancers", "name", kind, f"Allied Freelancer Account, {kind} (category {'1037' if kind == 'current' else '6040'})", FL_WHO, KH_MIN, charge("No monthly service charge.", 25, ZERO, balance=0),
            *([free(s, t, 25, f"{q} Current account Free") for q, s, t in ON] if kind == "current" else []), *[free(s, "UPI & PayPak Classic debit card, only the first year", 13, A_CARD, card="UPI & PayPak Classic") for s in (ISSUE, ANNUAL)],
            free(None, "Internet banking", 25, "2. Free Access to Internet Banking"), *([] if kind == "current" else [waiver("Not free: online deposit, withdrawal and transfer, at the normal fees.", 25, "For Saving variants Charges will be applied")]), fee_names=["Allied Freelancer Account"])

# ---------- Meezan, Islamic ----------
nothing("MEEZAN", I, "women", "the PDF names only a card (\"Women First Card\") and a \"Women First Segment\"",
        waiver("There is a Meezan VISA Women First Card. The PDF does not say which account it needs.", 14, "Women First Card 500 3,500"), waiver("Car Ijarah: no processing fee for the \"Women First Segment\".", 20, "Fee Free for Women First Segment"))
account("meezan_senior", "MEEZAN", I, "senior citizens", "name", "not stated", "Meezan Senior Citizen Account", by_name("senior citizens"), NO_HOLD, NO_CHARGE,
        free(ISSUE, "VISA Gold debit card, ISSUANCE of the first card only", 16, "3. For Meezan Senior Citizen Accounts", "- No charges on VISA Gold Debit Card issuance: (Valid for first card only).", card="Visa Gold Card"), free(SMS, "Branch SMS alerts", 15, "Free service for Meezan Senior Citizen & Asaan Student Account"),
        waiver("Charged: the annual, replacement and supplementary fees of the debit card, and all other debit cards, at the normal fees.", 16, "3. For Meezan Senior Citizen Accounts", "- For rest of the debit cards, charges will be applicable as per prevailing SOC."), fee_names=["Meezan Senior Citizen Account"])
nothing("MEEZAN", I, "youth and minors", "the PDF names only a card (\"Kids & Teens Card\")", waiver("Meezan VISA Kids & Teens Card: the issuance is free. The PDF does not say which account it needs.", 14, "Kids & Teens Card Free 1,250"))
account("meezan_student", "MEEZAN", I, "students", "name", "asaan", "Meezan Asaan Student Account", by_name("students"), NO_HOLD, NO_CHARGE, free(SMS, "Branch SMS alerts", 15, "Free service for Meezan Senior Citizen & Asaan Student Account"),
        waiver("Meezan VISA Student Card: issuance and annual fee are free. The PDF does not say which account it needs.", 14, "Student Card Free Free"), fee_names=["Meezan Asaan Student Account"])
nothing("MEEZAN", I, "pensioners")
nothing("MEEZAN", I, "freelancers")

UNCLEAR = [
    ("UBL", C, "Urooj and Freelancer: in the tables only some lines have a star, but the note on page 13 speaks of \"waivers\" in general for a year-to-date average of Rs. 50,000. The review puts all of them under the balance, only the issuance of the first card is always free. Some of these services are free for all UBL accounts on page 9.",
     [(13, UROOJ[0]), (13, LANCE[0])]),
    ("UBL", C, "Pensioner Current Account: the debit card line has a star, but page 15 has no note for it.", [(15, "*UBL Classic/Premium Debit Card Issuance/Annual Free")]),
    ("UBL", I, "Ameen Urooj: in the table on page 75 the words of the locker line (\"100% discount on 1st year rental\") stand partly in the cheque book line. The review reads: cheque book free, locker rent free in the first year.", [(75, "Cheque Book *100% discount on *100% discount on")]),
    ("ABL", C, "Youth and Senior Citizen: the PDF asks a balance \"for free services\" and takes a monthly \"Fee for Additional Benefits\" below it. It does not say exactly which lines are the free services and which are the additional benefits. The review puts the online services and the insurance under the balance.",
     [(24, "Average Balance for free services"), (23, LOW)]),
    ("ABL", C, "Freelancer debit card: page 25 has the issuance free and also the annual charges of the first year; page 13 says \"Free first year annual/issuance fee\".", [(25, "1. Free Debit Card"), (25, "First Year Annual Charges Free only on"), (13, A_CARD)]),
    ("MCB", C, "Senior citizens: page 21 gives no age for the account. Page 42 gives the same waivers from 65 years.", [(21, "U MCB Senior Citizens Account (Current and Savings)"), (42, GRID_42)]),
    ("HBL", C, "\"HBL Nisa\" on pages 16 and 18 can mean all Nisa accounts or only one of them. The review keeps these lines apart.", [(16, "Note: 50% waiver for HBL Nisa Accountholders"), (18, FIRST_BOOK[1])]),
]
# Names in the PDFs that sound like one of the groups, but the PDF does not say it, or says something else: not put in a group
NAMES = [("UBL", 15, "UBL Good Citizen Account", "the free services depend on the tax status (filer or non-filer)"), ("UBL", 16, "UBL Zindagi Savings Account", "the PDF does not say for whom"), ("UBL", 77, "UBL Ameen Good Citizen Account", "the free services depend on the tax status"),
         ("UBL", 74, "UBL Ameen Zindagi Account", "the PDF does not say for whom"), ("UBL", 74, "UBL Ameen Esaar Account", "the PDF does not say for whom")]
