"""Answers of Part A (groups card and upkeep), read by Claude Code on the PDF pages. No API was used.

One call of add() = one row. extract_banks_partA.py proves every row on the page, see there how `source` is written.
    add(page, service, fee, source, ...)
fee: "free", "actual", "no" (not offered), "35" (Rupees), "USD 5", "1%" (a fee rate, never a discount), "unknown" (a discount on a fee that the PDF does not give)
"""
import re

# group card
ISSUE, ANNUAL, REPLACE = "card issuance fee", "card annual fee", "card replacement fee"
SUPP, SUPP_REPLACE = "supplementary card fee", "supplementary card replacement fee"
LOW = "card fee when the balance is not kept"
DELIVERY = "card delivery fee"
DISPUTE = "disputed transaction (arbitration) fee"
SHOP = "purchase in Pakistan (POS / online)"
LIMIT = "temporary card limit increase"
TOKEN = "digital card token fee"
PERK = "card perk"
# group upkeep
SERVICE = "account service charge"
MEMBER = "priority banking membership fee"
BENEFITS = "monthly fee for account benefits"
COUNTER = "extra counter transaction fee"
CLOSE = "account closing"
WAKE = "dormant account reactivation"
SMS, SMS_DIGITAL = "SMS alerts, branch transactions", "SMS alerts, digital transactions"
BOOK, BOOK_SEND, BOOK_KEEP = "cheque book", "cheque book delivery", "cheque book safekeeping and destruction"
DUPLICATE, STATEMENT = "duplicate statement", "regular or e-statement"
BALANCE, MAINTAIN, CERTIFICATE = "balance confirmation certificate", "account maintenance certificate", "other bank certificate"
STANDING = "standing instruction"
COPY = "copy of paid cheque or old record"
APP = "mobile or WhatsApp banking subscription"
PROOF = "proof of life for pensioners"
LOCKER, KEY, SECURITY = "locker annual fee", "locker key deposit", "locker security deposit instead of annual fee"
BREAK, OPERATOR = "locker breaking charge", "locker operator change"
KEY_NEW = "locker key replacement"

CARD_SERVICES = [ISSUE, ANNUAL, REPLACE, SUPP, SUPP_REPLACE, LOW, DELIVERY, DISPUTE, SHOP, LIMIT, TOKEN, PERK]
UPKEEP_SERVICES = [SERVICE, MEMBER, BENEFITS, COUNTER, CLOSE, WAKE, SMS, SMS_DIGITAL, BOOK, BOOK_SEND, BOOK_KEEP,
                   DUPLICATE, STATEMENT, BALANCE, MAINTAIN, CERTIFICATE, STANDING, COPY, APP, PROOF, LOCKER, KEY, SECURITY,
                   BREAK, OPERATOR, KEY_NEW]
# Every bank must have an answer for these: a general row, or a not_found row made by the program.
CORE = {**{s: "card" for s in (ISSUE, ANNUAL, REPLACE, SUPP, DISPUTE, SHOP)},
        **{s: "upkeep" for s in (SERVICE, CLOSE, SMS, SMS_DIGITAL, BOOK, DUPLICATE, BALANCE, MAINTAIN, STANDING,
                                 LOCKER, KEY, BREAK)}}
# Only this bank gets a not_found row, because its PDF gives the fee for a special account only.
CORE_OF_BANK = {"MCB": {KEY_NEW: "upkeep"}}
# Why a not_found row deserves a look.
WHY = {
    ("HBL", ISSUE): "PDF pages 20-21 only have an annual fee; the notes speak of issuance charges but give no amount",
    ("HBL", DISPUTE): "PDF page 15 has it only for credit cards (US$ 500)",
    ("HBL", MAINTAIN): "PDF page 18 has a bank certificate for visa etc. (Rs. 470), and Prestige clients get this one free",
    ("UBL", "conventional", DISPUTE): "PDF page 47 has it only for credit cards (USD 500)",
    ("UBL", SERVICE): "the PDF only says zero minimum balance charges for some named accounts",
    ("MCB", KEY_NEW): "PDF page 41 has it only on the free list for Privilege Banking",
    ("ABL", SMS_DIGITAL): "PDF page 16 only has SMS alerts for counter transactions",
}

# Account codes. The first line is in the account_type table. The second line is NOT there yet: ask before loading.
ASAAN, SOHNI, FREELANCER, ROSHAN, NRAN, ROSHAN_BUSINESS, PREMIUM, SALARY, BRANCHLESS = (
    "asaan", "sohni_dharti", "freelancer", "roshan_digital", "nran", "roshan_business", "premium", "salary", "branchless")
SENIOR, WOMEN, YOUTH, BUSINESS, NAMED = "senior_citizen", "women", "youth", "business", "named_account"
NEW_ACCOUNT_TYPES = [
    (SENIOR, "Senior Citizen or Pensioner Account", "Senior citizens and pensioners"),
    (WOMEN, "Women Account", "Women"),
    (YOUTH, "Student, Child or Youth Account", "Students, children and young adults"),
    (BUSINESS, "Business Account", "Shops, firms and companies"),
    (NAMED, "Other named bank product", "Only the product in bank_product_name"),
]

FREQUENCY = {ISSUE: "one_time", ANNUAL: "yearly", REPLACE: "per_card", SUPP: "yearly", SUPP_REPLACE: "per_card",
             LOW: "monthly", DELIVERY: "per_card", DISPUTE: "per_case", SHOP: "per_transaction",
             LIMIT: "per_request", TOKEN: "per_card", PERK: "per_visit", SERVICE: "monthly", MEMBER: "monthly",
             BENEFITS: "monthly", COUNTER: "per_transaction", CLOSE: "one_time", WAKE: "one_time", SMS: "monthly",
             SMS_DIGITAL: "monthly", BOOK: "per_leaf", BOOK_SEND: "per_cheque_book", BOOK_KEEP: "per_leaf",
             DUPLICATE: "per_statement", STATEMENT: "per_statement", BALANCE: "per_certificate",
             MAINTAIN: "per_certificate", CERTIFICATE: "per_certificate", STANDING: "per_transaction",
             COPY: "per_item", APP: "monthly", PROOF: "per_transaction", LOCKER: "yearly", KEY: "one_time", SECURITY: "one_time",
             BREAK: "one_time", OPERATOR: "one_time", KEY_NEW: "per_item"}

# Rules of a whole account that stand far from the fee line
SALARY_ACTIVE = "Only for salary-active accounts (PDF page 27)."
WORK_RULE = "^p27:Waivers and exemptions on HBL @Work accounts, as outlined in the SOBC, apply exclusively to salary-active accounts"
FIRST_MONTH = "In the first month after the opening of the account, the balance must be at least Rs. 200,000 at the time of the transaction."
PLUS_RULE = "^In the first month of opening an account, customer will be eligible for a waiver of the above services if account balance is at least PKR 200,000 at the time of the transaction"
FREE_ANYWAY = "The waiver of this account needs a year-to-date average balance of Rs. 50,000 or above (PDF page 13)."  # without bal: the normal fee is free too
WITH_50K = "With a year-to-date average balance of Rs. 50,000 or above (PDF page 13), otherwise the normal fee."
NOT_CLEAR = "It is not fully clear if this balance rule covers this service: the star of the rule stands only at the debit card (PDF page 13)."
FREELANCER_RULE = ("^Note: Waivers can be availed by UBL Freelancer Account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/- or above "
                   "in their current account relationship balance")
UROOJ_RULE = "^p13:Note: Waivers can be availed by Urooj account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/- or above in their current account relationship balance"

rows, now = [], {}


def account(code=None, product=None, section=None):
    """All following rows are for this account. account() = normal accounts again.
    section = "p12:heading": rows of that page are looked for below this heading."""
    page, _, heading = (section or "").partition(":")
    now.update(account=code, product=product, page=page and int(page[1:]), heading=heading)


def add(page, service, fee, source, note=None, card=None, bal=None, freq=None, tax=None, look=None,
        nth=0, gap=3, kind="debit", up_to=False, product=None, base=None):
    """bal = balance that is needed to get the free service, or to escape the fee. look = why a person should check.
    base = the row with the list fee, if this fee comes from it: its words are added to the evidence."""
    is_card = service in CARD_SERVICES
    if now["account"]:
        note = " ".join(filter(None, [f"Only for {product or now['product']}.", note]))
    if now["heading"] and now["page"] == page:
        source = f">{now['heading']} | {source}"
    rows.append(dict(page=page, category="card" if is_card else "upkeep", service=service, fee=fee, source=source,
                     note=note, card=(card or "All cards") if is_card else None, card_type=kind if is_card else None,
                     balance=bal, frequency=freq or FREQUENCY[service], tax=tax, review=look, nth=nth, gap=gap,
                     up_to=up_to, account=now["account"], product=product or now["product"], base=base))


def rows_of(bank):
    rows.clear()
    account()
    {"MEEZAN": meezan, "MCB": mcb, "UBL": ubl, "ABL": allied, "HBL": hbl}[bank]()
    other_pages(bank)
    if bank == "ABL":  # note (i) on PDF page 13
        for r in rows:
            if r["service"] in (REPLACE, SUPP_REPLACE):
                r["note"] = " ".join(filter(None, [r["note"], "The annual fee of the replaced card is taken pro rata (PDF page 13)."]))
    return list(rows)


def other_pages(bank):
    """Lines that stand far from the account pages of the bank, mostly on the foreign exchange pages."""
    account()
    abroad = "Foreign currency account."
    if bank == "MCB":
        add(14, STANDING, "240", "1 Standing instructions fee will be recovered | Upto Rs. 240/- per transaction | ^in addition to the usual charges on remittances",
            "The usual charges for the remittance are added, if any.", up_to=True)
        add(40, STANDING, "USD 6", "2 Standing Instructions charges In foreign | US$ 6/- per instruction", abroad)
        add(13, COPY, "250", "(g) Duplicate advice requested by the customer | Rs. 250/- per advice | ^(if more than 6 months old)",
            "For a duplicate advice, if it is more than 6 months old.")
        add(17, COUNTER, "300", "21 Cheque-Less Cash Withdrawal Transaction | Rs. 300/- per transaction | ^(3 transactions per day)",
            "For a cash withdrawal by biometric, without a cheque. The PDF adds: 3 transactions per day.",
            look="the PDF does not say if '3 transactions per day' is a limit or a free number")
        add(40, CERTIFICATE, "1,200", "6 Issuance of Business performance & / or any | Upto Rs. 1,200/- | ^other certificate not covered in SOBC",
            "For a business performance certificate, or any other certificate that has no own fee in the PDF.", up_to=True,
            look="stands on the international banking page")
    if bank == "UBL":
        for page in (57, 90):
            add(page, STANDING, "USD 5", "7) Standing instructions charge in Foreign Currency A/c | USD 5/- or equivalent per transaction", f"{abroad} Or the same value.")
    if bank == "ABL":
        add(20, STANDING, "USD 5", "6 Standing Instructions Fee in Foreign Currency | US$ 5 per transaction or its equivalent in other currencies | ^Plus correspondent Bank Charges",
            f"{abroad} Or the same value. The charges of the transaction and of the correspondent bank are added.")
    if bank == "HBL":
        add(6, STANDING, "USD 6", "7 Standing Instruction Charges in | US$ 6/- per transaction plus actual remittance charges as applicable", f"{abroad} The normal remittance charges are added.")


def listed(service, card=None, words=""):
    """List fees of normal accounts that were already added."""
    found = [r for r in rows if not r["account"] and r["service"] == service and (card is None or r["card"] == card)
             and re.search(words, r["note"] or "")]
    assert found, (service, card, words)
    return found


def cut(page, service, off, source, base, note=None, card=None, **more):
    """A discount: one row for each list fee, with the amount that the customer pays. percent stays empty.
    The list fee stays in the evidence."""
    for b in base:
        amount = float(b["fee"].replace(",", "")) * (100 - off) / 100
        which = "" if card else b["note"].split(". ")[0].rstrip(".") + "."
        add(page, service, f"{amount:,.10g}", source, " ".join(filter(None, [
            which, f"This is the amount after a {off}% discount on the list fee of Rs. {b['fee']} (PDF page {b['page']}).", note])),
            card, freq=b["frequency"], base=b, **more)


UNKNOWN = "so the amount is not known. This does not mean it is free."


# ---------------------------------------------------------------- Meezan

def meezan():
    visa = [("Student Card", 0, "free", "free", YOUTH), ("Kids & Teens Card", 0, "free", "1,250", YOUTH),
            ("Women First Card", 0, "500", "3,500", WOMEN), ("Classic Card", 0, "3,500", "3,500", None),
            ("Gold Card", 0, "4,500", "4,500", None), ("Platinum Card", 0, "12,000", "12,000", None),
            ("Infinite Card", 0, "50,000", "50,000", None), ("Premium Infinite Metal Card", 0, "100,000", "100,000", PREMIUM)]
    master = [("Classic Card", 1, "3,500", "3,500", None), ("Titanium Card", 0, "5,000", "5,000", None),
              ("World Card", 0, "30,000", "30,000", None), ("FCY Debit Card", 0, "USD 15", "USD 15", None)]
    need = {"Infinite Card": "Only issued with a first deposit or an average monthly balance of at least PKR 1,000,000 "
                             "(PDF page 16).",
            "World Card": "Only issued with a first deposit or an average monthly balance of at least PKR 500,000 "
                          "(PDF page 16)."}
    cards = [("Visa", *c) for c in visa] + [("Mastercard", *c) for c in master]
    cards.append(("", "Meezan PayPak Debit Card", 0, "2,500", "2,500", None))
    for brand, label, nth, issue, annual, code in cards:
        name = {"FCY Debit Card": "FCY Debit Card", "Meezan PayPak Debit Card": "PayPak"}.get(label, f"{brand} {label}")
        account(code, f"Meezan {name}" if code else None)
        look = "the PDF names the card, not the account it belongs to" if code in (YOUTH, WOMEN) else None
        show = {"free": "Free"}
        add(14, ISSUE, issue, f"{label} | #1 {show.get(issue, issue)} | @Issuance Fee", need.get(label), name, nth=nth, look=look)
        add(14, ANNUAL, annual, f"{label} | {show.get(annual, annual)} | @Annual Fee*",
            " ".join(filter(None, ["Only on activated cards.", need.get(label)])), name, nth=nth, look=look)
        line = "100,000 100,000" if "Metal" in label else f"{label} {show.get(issue, issue)} {show.get(annual, annual)}"
        add(14, REPLACE, annual, f"^{line} | Card Replacement Charges | Same as Annual Charges*",
            "The PDF says: same as the annual charges.", name, look=look)
        if label != "FCY Debit Card":
            add(14, SUPP, annual, f"^{line} | Supplementary Card Charges | Same as Annual Charges",
                "The PDF says: same as the annual charges.", name, look=look)
    account()
    add(14, SUPP, "no", "^FCY Debit Card USD 15 USD 15 | ^*No supplementary card option for FCY MasterCard Debit Card | "
        "Supplementary Card Charges", "The PDF says that this card has no supplementary card.", "FCY Debit Card")
    charge = "a charge card is not a debit card and not called a credit card in the PDF; kept here, decide if it belongs to group 8"
    for service, label, fee in ((ISSUE, "Primary Card", "12,000"), (ANNUAL, "Primary Card", "12,000"),
                                (SUPP, "Supplementary Card", "6,000"), (REPLACE, "Replacement", "6,000")):
        head = "Issuance Fee" if service in (ISSUE, REPLACE) else "Annual Fee*"
        add(14, service, fee, f"^Meezan VISA Charge Card | {label} | {fee} | @{head}",
            "The PDF shows this amount as issuance and as annual fee.", "Visa Charge Card", kind="charge", look=charge)
    add(14, TOKEN, "free", "Debit Card Digital Token Fee | Free")
    add(14, SHOP, "free", "Purchase Domestic | Free")
    add(15, DISPUTE, "USD 500", "Arbitration charges / false charge back | USD 500/- or PKR equivalent per case",
        "Per case, or the same value in PKR. For local and international transactions.")
    add(15, DELIVERY, "200", "Express Card Delivery Fee | Rs.200/-", "For express delivery.")
    one = "One free primary card per account. Annual, replacement and supplementary card fees are the normal ones."
    account(NAMED, "Meezan Digital Accounts (MDA)")
    for card, text in (("Visa Classic Card", "VISA Classic"), ("Mastercard Classic Card", "Mastercard Classic"), ("PayPak", "PayPak")):
        add(15, ISSUE, "free", "^1. For Meezan Digital Accounts (MDA) | No charges on Debit Card issuance: Customer can select "
            f"any one card from VISA Classic, Mastercard Classic, or PayPak | ^{text}", one, card)
    add(15, DELIVERY, "free", "^1. For Meezan Digital Accounts (MDA) | ^No charges on Debit Card issuance | along with free delivery",
        "For the one free primary card.")
    for code, product in ((NAMED, "Meezan Rupee Current Account"), (ASAAN, "Meezan Asaan Current Account")):
        account(code, product)
        for card in ("Visa Classic Card", "Visa Gold Card", "Mastercard Classic Card", "PayPak"):
            add(16, ISSUE, "free", "^2. For Meezan Rupee Current Account and Asaan Current Account holders | No charges on Debit "
                "Card issuance: Customer can select any one card from VISA Classic, VISA Gold, Mastercard Classic, or PayPak Card",
                one, card)
        add(16, SMS, "free", "^2. For Meezan Rupee Current Account and Asaan Current Account holders | No charges on SMS Alerts "
            "subscription (1st time only)", "Only for the first subscription.")
    account(SENIOR, "Meezan Senior Citizen Account")
    add(16, ISSUE, "free", "^3. For Meezan Senior Citizen Accounts | No charges on VISA Gold Debit Card issuance: (Valid for "
        "first card only)", "First card only. Annual, replacement and supplementary card fees are the normal ones.",
        "Visa Gold Card")
    free_sms = "^Branch Banking SMS Alerts | Free service for Meezan Senior Citizen & Asaan Student Account"
    add(15, SMS, "free", free_sms)
    account(YOUTH, "Meezan Asaan Student Account")
    add(15, SMS, "free", free_sms)
    account()

    # branch banking
    add(15, SMS, "250", "Branch Banking SMS Alerts | Rs. 250/- Per month Individual & Sole-Prop. A/c",
        "PKR account of a person or sole proprietor.")
    add(15, SMS, "USD 0.70", "Subscription FCY Accounts | USD 0.70 or eqv. - Per month Individual & Sole-Prop. A/c",
        "Foreign currency account of a person or sole proprietor, or the same value.", gap=12)
    account(BUSINESS, "Meezan Company Account")
    add(15, SMS, "600", "Subscription PKR Accounts | Rs. 600/- Per month Company Account", "PKR account.")
    account(BUSINESS, "Meezan corporate and partnership accounts")
    add(15, SMS, "USD 1.50", "Subscription FCY Accounts | USD 1.50 or eqv. - Per month Corporates & Partnership A/c",
        "Foreign currency account, or the same value.")
    account()
    add(15, SMS_DIGITAL, "free", "Digital Transactions SMS / Push | Free", "SMS, push and in-app notifications.")
    add(12, STANDING, "250", "Standing Instruction Fee | Rs. 250/- per execution",
        "Per execution. The usual charges for the remittance are added, if any.")
    add(12, COPY, "50", "Providing duplicate Debit/Credit | Rs. 50/- per item", "For a duplicate debit or credit advice.")
    add(12, CERTIFICATE, "100", "Issuance of Performance Certificate | Rs. 100/- per item",
        "For a performance certificate or the verification of a statement (not for EE and EF forms).")
    add(12, BALANCE, "375", "Balance confirmation to Auditors | Rs. 375/- (Flat)", "For auditors.",
        look="the PDF gives this fee only for auditors; for the customer the Rs. 300 line 'any type of certificate' may apply; "
             "PDF page 10 has Rs. 600 for the same thing, in the list for financing customers")
    add(12, CLOSE, "free", "Account Closure | NIL")
    anycert = "Any type of certificate issued | Rs. 300/- per certificate"
    add(12, CERTIFICATE, "300", anycert, "For any certificate on the business with the bank.")
    add(12, MAINTAIN, "300", anycert, "The PDF has no own line for this certificate, only one fee for any type of certificate.",
        look="taken from the line 'any type of certificate'")
    add(12, CERTIFICATE, "free", "Any type of certificate issued | No charges will be applied if certificate issued for Zakat or "
        "Withholding Tax deducted at source", "For a certificate on Zakat or withholding tax.", gap=16)
    head, saving = ">Cheque Book Issuance", "Saving A/C /"
    add(12, BOOK, "free", f"{head} | Current A/C | Free | @Premium", "Current account.", gap=2)
    add(12, BOOK, "25", f"{head} | {saving} | Rs.25 per leaf", "Saving account and remunerative current account.", gap=12)
    account(PREMIUM, "Meezan Premium Banking")
    add(12, BOOK, "free", f"{head} | Current A/C | #2 Free", "Current account.", gap=2)
    add(12, BOOK, "free", f"{head} | Remunerative | #1 Free", "Saving account and remunerative current account.", gap=2)
    account(NAMED, "Meezan Plus Account")
    add(12, BOOK, "free", f"{head} | Remunerative | #2 Free", "Saving account and remunerative current account.", gap=2)
    account()
    head = ">Cheque Book Safekeeping &"
    when = "If the account is closed before collection, or the book is not collected within 60 days."
    add(12, BOOK_KEEP, "7", f"{head} | Current A/C | #1 Rs.7 per", f"Current account. {when}", gap=8)
    add(12, BOOK_KEEP, "free", f"{head} | Remunerative | Free", f"Saving account and remunerative current account. {when}",
        look="odd but printed so: free for normal saving accounts, Rs. 7 for Premium and Plus")
    account(PREMIUM, "Meezan Premium Banking")
    add(12, BOOK_KEEP, "7", f"{head} | Current A/C | #2 Rs.7 per", f"Current account. {when}", gap=8)
    add(12, BOOK_KEEP, "7", f"{head} | Remunerative | #1 Rs.7 per", f"Saving account and remunerative current account. {when}",
        gap=8)
    account(NAMED, "Meezan Plus Account")
    add(12, BOOK_KEEP, "7", f"{head} | Remunerative | #2 Rs.7 per", f"Saving account and remunerative current account. {when}",
        gap=8)
    account()
    add(12, DUPLICATE, "25", "Duplicate Statement of Account | Rs. 25/- per item")
    add(13, KEY, "5,000", "Key Deposit – Refundable | Rs. 5,000/- one time", "Refundable.")
    for size, fee in (("Small", "6,000"), ("Medium", "7,500"), ("Large", "9,000")):
        add(13, LOCKER, fee, f"{size} Locker Rent | Rs. {fee}/- per annum", f"{size} locker.")
    add(13, BREAK, "actual", "Locker breaking charges | At actual")
    for label, fee, note in (("Up to 01-year-old", "200", "Up to 1 year old."),
                             ("Over 01 year & below 03 years old", "300", "Over 1 year and below 3 years old."),
                             ("03 years old and above", "500", "3 years old and above.")):
        add(13, COPY, fee, f"^Retrieval of Old Records | {label} | Rs. {fee}/- per cheque / voucher",
            f"Old record, per cheque or voucher. {note}")

    # premium
    account(PREMIUM, "Meezan Premium Banking")
    ways = {"Visa Infinite Card": ("15", 15_000_000, "Average monthly balance: Rs. 15 million in checking accounts, or Rs. 20 million "
                                   "with term deposits, or Rs. 50 million with Naya Pakistan Certificates from the Roshan account. "
                                   "Partners of a Premium firm: Rs. 45 million.",
                                   "1. Meezan Visa Infinite Card charges are waived for Premium Customers maintaining average monthly "
                                   "balance of Rs.15 million", "4. Meezan Visa Debit Card Issuance, Replacement and Annual fee"),
            "Mastercard World Card": ("5", 5_000_000, "Average monthly balance: Rs. 5 million in checking accounts, or Rs. 7 million "
                                      "with term deposits, or Rs. 25 million with Naya Pakistan Certificates from the Roshan account. "
                                      "Partners of a Premium firm: Rs. 15 million.",
                                      "2. Meezan MasterCard World Card charges are waived for Premium Customer maintaining average "
                                      "monthly balance of Rs.5 million",
                                      "3. Meezan MasterCard Debit Card Issuance, Replacement and Annual fee")}
    for card, (_, bal, note, text, line) in ways.items():
        for service in (ISSUE, ANNUAL, REPLACE):
            add(17, service, "free", f"^Free Basic Banking Services | {text} | ^{line}", note, card, bal,
                look="the PDF line names the whole Visa or MasterCard debit range, with the balance rule of this card" )
    add(14, REPLACE, "free", "*Complimentary for Meezan VISA Infinite Debit Card (Premium customers)",
        "PDF page 14 gives no balance here, PDF page 17 asks for an average balance of Rs. 15 million or more.", "Visa Infinite Card",
        look="page 14 has no balance condition, page 17 has one")
    add(17, SUPP, "free", "^Free Basic Banking Services | 6. Issuance, replacement and annual fee for one (1) Supplementary debit card",
        "One supplementary card: issuance, replacement and annual fee. More cards at the normal fee.")
    add(17, SMS, "free", "^Free Basic Banking Services | 5. SMS Alerts Service")
    certs = "^b. Free Branch Banking Services | 3. Issuance of Banking Certificates such as Balance confirmation, WHT, Profit Payment, etc"
    add(18, BALANCE, "free", certs)
    add(18, CERTIFICATE, "free", certs, "For example withholding tax and profit payment.")
    add(18, DUPLICATE, "free", "^b. Free Branch Banking Services | 7. Duplicate Statement")
    add(18, BOOK, "free", "^b. Free Branch Banking Services | 9. Premium Branded Cheque Book", "Premium branded cheque book.")
    add(18, LOCKER, "free", "^b. Free Branch Banking Services | 10. Locker Annual Fee")
    add(18, BOOK_SEND, "free", "^b. Free Branch Banking Services | 12. Cheque Book and Debit Card International Courier Charges for "
        "Roshan Digital Customers", "International courier for cheque book and debit card of Roshan Digital customers.")
    add(18, DELIVERY, "free", "^b. Free Branch Banking Services | 12. Cheque Book and Debit Card International Courier Charges for "
        "Roshan Digital Customers", "International courier for debit card and cheque book of Roshan Digital customers.")
    for fee, card, text, note, look in (
            ("1,000", "Mastercard Platinum Card", "on Meezan MasterCard Platinum Card will be levied if the relationship status of the "
             "customer", "If the customer is no longer Premium.", "the fee table on PDF page 14 has no MasterCard Platinum, only VISA Platinum"),
            ("2,500", "Mastercard World Card", "on Meezan MasterCard World Card will be levied if Premium Customer not maintaining",
             "If the balance for this card is not kept (PDF page 17).", None),
            ("4,150", "Visa Infinite Card", "on Meezan Visa Infinite Card will be levied if Premium Customer not maintaining",
             "If the balance for this card is not kept (PDF page 17).", None)):
        add(18, LOW, fee, f"Monthly Fee of Rs. {fee} {text}", note, card, look=look)

    # Meezan Plus
    account(NAMED, "Meezan Plus Account")
    plus = [("PayPak", "Meezan PayPak Debit Card", "Meezan PayPak Debit Card"),
            ("Visa Silver Card", "Meezan Visa Silver Debit Card", "Meezan VISA Silver Debit Card"),
            ("Mastercard Classic Card", "Meezan Master Classic Debit Card", "Meezan Master Classic Debit Card"),
            ("Visa Gold Card", "Meezan Visa Gold Debit Card", "Meezan VISA– Gold Debit Card")]
    add(19, SMS_DIGITAL, "free", "Meezan Plus Account – SMS Alert (ADC – Digital Alerts Only) | Free")
    rule = "^Following waivers can be availed by Meezan Plus account holders who maintain monthly average balance of Rs.200,000 or above**"
    keep = "With a monthly average balance of Rs. 200,000 or above in the previous month."
    for card, first, second in plus:
        add(19, ISSUE, "free", f">Debit Card Issuance of following Cards will be offered without charges*: | {first} | Free",
            "One primary card only. The annual fee is charged, unless the balance is kept.", card)
        add(19, ANNUAL, "free", f"{rule} | >Annual Fee of Debit Cards: | {second} | Free | {PLUS_RULE}", f"{keep} {FIRST_MONTH}", card, 200_000)
    for service, label in ((SMS, "Meezan Plus Accounts SMS Alert (all transactions)"),
                           (BALANCE, "Balance Confirmation / Account Maintenance Certificate"),
                           (MAINTAIN, "Balance Confirmation / Account Maintenance Certificate"),
                           (DUPLICATE, "Duplicate Statement of Account")):
        add(19, service, "free", f"{rule} | {label} | Free | {PLUS_RULE}", f"{keep} {FIRST_MONTH}", bal=200_000)

    account(ROSHAN, "Meezan Roshan Digital Account")
    year = ("Free for the first year, only for customers who sent money into their PKR Roshan account. "
            "The normal annual fee is charged from the second year.")
    for page, card, label in ((19, "Visa Classic Card", "Classic Card"), (19, "Visa Gold Card", "Gold Card"),
                              (19, "Visa Platinum Card", "Platinum Card"), (20, "Mastercard Titanium Card", "Titanium Card")):
        add(page, ISSUE, "free", f"{label} | Free for first year2", year, card)
    add(19, BOOK, "free", "Cheque Book Issuance | Current Account - Free", "Current account.")
    add(19, BOOK, "25", "Cheque Book Issuance | Savings Account - Rs. 25/- per leaf", "Saving account, not for Premium Banking customers.",
        gap=14)
    add(20, DUPLICATE, "free", "Duplicate Statement of Account | Free")
    add(20, MAINTAIN, "free", "Account Maintenance Certificate | Free")
    add(20, BALANCE, "free", "Balance Confirmation Certificate | Free")
    add(20, BOOK_SEND, "6,000", "International Courier Charges | Rs. 6,000/-", "International courier.", freq="per_item",
        look="the PDF does not say what is sent; PDF page 18 speaks of cheque book and debit card")
    account(NAMED, "Meezan Smart")
    smart = "the PDF does not explain the account 'Meezan Smart'; it stands next to a payroll product"
    add(22, ANNUAL, "500", "Meezan Smart PayPak Card | Rs. 500/- per annum", None, "Meezan Smart PayPak Card", look=smart)
    add(22, REPLACE, "250", "PayPak Card Replacement Charges | Rs. 250/-", None, "Meezan Smart PayPak Card", look=smart)


# ---------------------------------------------------------------- MCB

def mcb():
    seen = "the card names stand in the picture of the heading, not in the text; read by eye on the page"
    for i, card in enumerate(("PayPak Classic", "PayPak Gold"), 1):
        for service, label, fee in ((ISSUE, "(a) Issuance Fee", "2,500"), (ANNUAL, "(b) Renewal / Annual", "2,500"),
                                    (REPLACE, "(c) Replacement", "1,250")):
            add(24, service, fee, f">MCB (Paypak Classic / Paypak Gold Card) | {label} | #{i} Rs. {fee}/-", None, card, look=seen)
    visa = [("Visa Silver", "Rs. 3,500/-", "Rs. 3,500/-", "Rs. 1,750/-"), ("Visa Gold", "#1 4,500/-", "#1 4,500/-", "#1 2,250/-"),
            ("Visa Gold Local", "#2 4,500/-", "#2 4,500/-", "#2 2,250/-"), ("Visa Gold Plus", "#3 4,500/-", "#3 4,500/-", "#3 2,250/-"),
            ("Visa Platinum", "14,000/-", "8,000/-", "7,000/-")]
    for card, main, supp, again in visa:
        for service, label, text in ((ISSUE, "(a) Issuance Fee", main), (ANNUAL, "(b) Renewal / Annual", main),
                                          (SUPP, "(c) Supplementary Card (Issuance/Renewal/Annual)", supp),
                                          (REPLACE, "(d) Replacement", again)):
            fee = re.search(r"[\d,]+(?=/-)", text)[0]
            add(24, service, fee, f">MCB (VISA Debit Card) | {label} | {text}",
                "For issuance, renewal and annual fee." if service == SUPP else None, card, look=seen)
    add(24, ANNUAL, "12,000", "Quarterly Debit Card Fee | Rs. 12,000/- per quarter | ^MCB Visa Signature Debit Card Charges are waived for "
        "maintaining quarterly average total deposits relationship with the Bank of Rs. 2 Million in CA or Rs. 5 Million in Total deposit",
        "Taken every quarter. Waived with a quarterly average of Rs. 2 million in current accounts or Rs. 5 million in total deposits.",
        "Visa Signature", 2_000_000, "quarterly")
    account(YOUTH, "MCB Fun Club Account")
    fun = "the PDF does not say who the Fun Club is for (it is filed under youth)"
    waiver = ("^Debit Card issuance fee will not be recovered from MCB Fun Club current account customers on maintaining an average "
              "account balance of Rs. 50,000")
    label = "(a) Annual / Issuance Fee | Rs. 1,000/-"
    add(24, ISSUE, "1,000", f"{label} | {waiver}", "Not charged on a current account with an average balance of Rs. 50,000 in the "
        "month of issuance.", "MCB Fun Club Debit Card", 50_000, look=fun)
    add(24, ANNUAL, "1,000", f"{label} | {waiver}", "Not charged on a current account with an average balance of Rs. 50,000 in the "
        "month before the fee is due.", "MCB Fun Club Debit Card", 50_000, look=fun)
    add(24, REPLACE, "1,000", "(b) Replacement Charges | Rs. 1,000/-", None, "MCB Fun Club Debit Card", look=fun)
    account()
    add(24, DISPUTE, "USD 600", "Arbitration Charges for Disputed Transactions | US$ 600/- or equivalent Pak rupee",
        "Or the same value in Rupees.")

    sizes = ("Small", "Medium", "Large", "Extra Large")
    for i, (size, rent, deposit, instead) in enumerate(zip(sizes, ("8,000", "10,000", "12,000", "16,000"),
                                                           ("16,000", "20,000", "24,000", "32,000"),
                                                           ("80,000", "100,000", "140,000", "190,000")), 1):
        add(15, LOCKER, rent, f">(a) Option No. 1 | Annual Fee Rented Locker | Rs. {rent}/- | @{size}",
            f"{size} locker, option 1. A security deposit is also taken.")
        add(15, KEY, deposit, f">(a) Option No. 1 | Security Deposit (Non-Remunerative) | Rs. {deposit}/-",
            f"{size} locker, option 1: security deposit next to the annual fee. Refundable, no profit is paid on it.",
            look="the PDF calls it security deposit, not key deposit")
        add(15, SECURITY, instead, f">(b) Option No. 2 with No Locker Fee | Security Deposit (Non-Remunerative) | Rs. {instead}/-",
            f"{size} locker, option 2: no annual fee, only an initial rent of Rs. 1. Refundable, no profit is paid on it.")
    add(15, BREAK, "actual", "( c) Breaking Charges | At Actual")
    add(15, DUPLICATE, "35", "Charges for issuance of Duplicate / Photostat | Rs. 35/- or equivalent for FCY | ^(Inclusive of FED / ST)",
        "Not for the half-yearly statements.", tax="incl")
    add(15, BOOK, "24", "Current Account | Rs. 24/- per leaf or equivalent for FCY", "Current account.")
    add(15, BOOK, "38", "Saving Account | Rs. 38/- per leaf or equivalent for FCY", "Saving account.")
    add(15, SMS_DIGITAL, "free", "-All Digital Transactions | Free of cost", gap=14)
    add(15, SMS, "250", "Other Accounts | Rs. 250/- per month")
    account(ASAAN, "MCB Asaan Account")
    add(15, SMS, "135", "Asaan Account | Rs. 135/- per month")
    account()
    add(16, SERVICE, "free", "(a) No Service Charges on regular current and savings accounts", "Regular current and saving accounts.")
    for code, product, label in ((NAMED, "MCB One Current Account", "MCB One Current Account"),
                                 (BUSINESS, "MCB Business Account", "b) Business Account"),
                                 (BUSINESS, "MCB Smart Business Account", "MCB Smart Business Account"),
                                 (NAMED, "MCB Enhanced Savings Account", "Enhanced Savings Account"),
                                 (NAMED, "MCB 365 Gold Savings Account", "365 Gold Savings Account")):
        account(code, product)
        add(16, SERVICE, "50", f"^Service Charges Rs. 50/- per month (inclusive of FED / ST) | {label} | Rs. 10,000/-",
            "Only if the monthly average balance is below Rs. 10,000. Not for salary and pension accounts of government staff, "
            "Zakat, students, MCB staff and deceased accounts.", bal=10_000, tax="incl")
    account()
    add(16, BALANCE, "350", "Balance Confirmation Certificates - LCY / FCY | Rs. 350/- per certificate or equivalent for FCY",
        "For customers, not for auditors.", gap=14)
    add(16, MAINTAIN, "350", "Account Maintenance Certificates - LCY / FCY | Rs. 350/- per certificate or equivalent for FCY",
        "For financial institutions, embassies, companies and government agencies.", gap=14)
    add(16, CLOSE, "free", "Account Closing Charges - LCY / FCY | Free")

    # salary products
    more = "First book of 10 leaves, more books free on request."
    paypak = ("Classic", "Gold")
    for product, col, text in (("MCB Salary Club Current Account", 1, "Free Issuance / Annual / Renewal"),
                               ("MCB Salary Club Savings Account", 2, "Free Issuance only")):
        account(SALARY, product, "p18:**MCB Salary Club Account (Current and Savings)")
        for kind in paypak:
            source = f"Debit Card Paypak {kind} | {text}"
            add(18, ISSUE, "free", source, None if col == 1 else "Only the issuance is free.", f"PayPak {kind}")
            if col == 1:
                add(18, ANNUAL, "free", source, None, f"PayPak {kind}")
        add(18, BOOK, "free", "Cheque book | Free - (Initial Cheque Book of 10 "
            "Leaves, Subsequent", more, gap=6)
        add(18, CERTIFICATE, "free", "Bank certificate | Free")
    works = [("Basic Current", "up to Rs. 50,000", ("PayPak Classic", "PayPak Gold"), "Free PayPak"),
             ("Classic Current", "Rs. 50,001 to 150,000", ("Visa Silver",), "Free Visa Silver Debit Card"),
             ("Classic Plus Current", "Rs. 150,001 to 300,000", ("Visa Silver",), "Free Visa Silver Debit Card"),
             ("Premium Current", "Rs. 300,001 and above", ("Visa Gold",), "Free Visa Gold Debit")]
    for name, pay, cards, text in works:
        account(SALARY, f"MCB Works {name}", "p18:**MCB Works")
        for card in cards:
            for service in (ISSUE, ANNUAL):
                add(18, service, "free", f"Debit Card | {text}", f"Salary {pay}. Issuance, annual and renewal fee.", card, gap=25)
        add(18, BOOK, "free", "Cheque book | Free - (Initial Cheque Book of 10 Leaves, Subsequent Free Issuance as per "
            "Customer Request", f"Salary {pay}. {more}")
        if name != "Basic Current":
            add(18, SMS, "free", "OTC SMS Alerts | Free", f"Salary {pay}.")
    for name, off in (("Classic Plus Current", 10), ("Premium Current", 25)):
        account(SALARY, f"MCB Works {name}", "p18:**MCB Works")
        cut(18, LOCKER, off, f"Locker Facility | {off}% discount on", listed(LOCKER), gap=6)
    account(BUSINESS, "MCB Smart Business Account", "p18:**MCB Smart Business Account")
    add(18, BOOK, "free", "Initial Cheque book | Free - 10 Leaves only", "First cheque book, 10 leaves.")
    add(18, BOOK, "free", "v) Cheque Book | Free cheque book issuance, 1 per month", "One cheque book per month.")
    add(18, STATEMENT, "free", "E-Statement | Free", "E-statement.")
    add(18, SMS, "free", "viii) OTC SMS Alerts | Free")
    add(18, DUPLICATE, "free", "Duplicate Bank Statement | Free")

    first_book, both = "Only the first cheque book, 10 leaves.", "Account maintenance and balance confirmation certificate."
    account(NAMED, "MCB Nayab Savings Account", "p19:**MCB Nayab Savings Account")
    nayab = "the PDF does not say who Nayab is for"
    add(19, BOOK, "free", "Cheque Book | 1st Free Cheque Book only (10 leaves)", first_book, look=nayab)
    for service in (BALANCE, MAINTAIN):
        add(19, service, "free", "Bank Certificate | Free (Account Maintenance & Balance Confirmation Certificate)", both, look=nayab)
    add(19, APP, "free", "MCB Live | Free", "MCB Live, the app of the bank.", look=nayab)
    for kind in paypak:
        add(19, ISSUE, "free", "Free Issuance only on PayPak Classic & PayPak Gold", "Only the issuance is free.", f"PayPak {kind}", look=nayab)
    gold = ("^*MCB Nayab Visa Debit Card Issuance / Annual / Renewal / Replacement fee where applicable will be charged "
            "as per Visa Gold Debit Card Price")
    same = "The PDF says: as per the Visa Gold debit card price (PDF page 24)."
    prices = ((ANNUAL, "(b) Renewal / Annual Rs. 3,500/- 4,500/-", "4,500"), (REPLACE, "(d) Replacement Rs. 1,750/- 2,250/-", "2,250"))
    cut(19, ISSUE, 50, f"*50% discount (issuance only) on Exclusive Visa Nayab Debit Card | {gold}", listed(ISSUE, "Visa Gold"),
        "Only for the issuance. List fee as for the Visa Gold card.", "MCB Nayab Visa Debit Card", look=nayab)
    for service, words, fee in prices:
        add(19, service, fee, f"{gold} | ^p24:{words}", same, "MCB Nayab Visa Debit Card", look=nayab)
    account(NAMED, "MCB Nayab Current Account", "p19:**MCB Nayab Current Account")
    add(19, BOOK, "free", "Initial Cheque book | Free - 10 Leaves only", "First cheque book, 10 leaves.", look=nayab)
    add(19, BOOK, "free", "Cheque book | #1 Free (1/ month)", "One cheque book per month, with a monthly average balance below Rs. 1,000,000.",
        nth=1, look=nayab)
    add(19, BOOK, "free", "Cheque book | Unlimited | ^Rs. 1,000,000 and above | ^Free (1/ month)",
        "No limit on cheque books, with a monthly average balance of Rs. 1,000,000 and above.", bal=1_000_000, nth=1, look=nayab)
    for service in (BALANCE, MAINTAIN):
        add(19, service, "free", "Bank Certificate | Free (Account Maintenance and Balance Confirmation Certificate)", both, look=nayab)
    add(19, APP, "free", "MCB Live | Free", "MCB Live, the app of the bank.", look=nayab)
    add(19, SMS, "free", "OTC SMS Alerts | Free", look=nayab)
    tier = {100_000: "^Rs. 100,000 to <1,000,000", 1_000_000: "^Rs. 1,000,000 and above"}
    for kind in paypak:
        add(19, ISSUE, "free", "1. Free Issuance of PayPak Classic & PayPak Gold", "At any balance.", f"PayPak {kind}", look=nayab)
        add(19, ANNUAL, "free", f"{tier[100_000]} | ^Free Issuance, annual & renewal on PayPak Classic & PayPak Gold",
            "With a monthly average balance of Rs. 100,000 or above.", f"PayPak {kind}", 100_000, look=nayab)
    cut(19, ISSUE, 50, f"2. *50% discount (issuance only) on Exclusive Visa Nayab Debit Card | {gold}", listed(ISSUE, "Visa Gold"),
        "Only for the issuance, with a monthly average balance below Rs. 1,000,000. List fee as for the Visa Gold card.",
        "MCB Nayab Visa Debit Card", look=nayab)
    for service, words, fee in prices:
        add(19, service, fee, f"{gold} | ^p24:{words}", same + (
            " Free with a monthly average balance of Rs. 1,000,000 and above." if service == ANNUAL else ""), "MCB Nayab Visa Debit Card", look=nayab)
    for service in (ISSUE, ANNUAL):
        add(19, service, "free", f"{tier[1_000_000]} | ^Free Issuance, annual & renewal on Exclusive Visa Nayab Debit Card",
            "With a monthly average balance of Rs. 1,000,000 and above.", "MCB Nayab Visa Debit Card", 1_000_000, look=nayab)
    cut(19, LOCKER, 60, f"{tier[100_000]} | ^60% discount on the rent of small Locker issuance (for first year rent only)",
        listed(LOCKER, words="Small"), "First year only, with a monthly average balance of Rs. 100,000 to below 1,000,000.", bal=100_000, look=nayab)
    add(19, LOCKER, "free", f"{tier[1_000_000]} | ^Free issuance on small Locker rent for first year only.",
        "Small locker, first year only, with a monthly average balance of Rs. 1,000,000 and above.", bal=1_000_000, look=nayab)
    cut(19, KEY, 50, f"{tier[1_000_000]} | ^50% discount on locker Key deposit", listed(KEY),
        "With a monthly average balance of Rs. 1,000,000 and above.", bal=1_000_000,
        look=f"the PDF does not say for which locker size, so all sizes are here; PDF page 15 calls it security deposit; {nayab}")
    account(YOUTH, "MCB Young Account", "p21:**MCB Young Account (Current and Savings)")
    for service, words, fee in prices:
        add(21, service, fee, "*MCB Young Visa Debit Card Issuance / Annual / Renewal / Replacement fee where applicable will be charged "
            f"as per Visa Gold Debit Card Price | ^p24:{words}", same, "MCB Young Visa Debit Card")
    for kind in paypak:
        add(21, ISSUE, "free", "1-Free Issuance, Annual / Renewal of PayPak Classic & PayPak "
            "Gold | ^1-Free Issuance only of PayPak Classic & PayPak Gold", "Current and saving account.", f"PayPak {kind}")
    cut(21, ISSUE, 50, "2-50% discount on Exclusive MCB Young Visa Debit Card (Issuance only) | ^*MCB Young Visa Debit Card Issuance / Annual / "
        "Renewal / Replacement fee where applicable will be charged as per Visa Gold Debit Card Price", listed(ISSUE, "Visa Gold"),
        "Only for the issuance. List fee as for the Visa Gold card.", "MCB Young Visa Debit Card")
    account(YOUTH, "MCB Young Current Account", "p21:**MCB Young Account (Current and Savings)")
    add(21, BOOK, "free", "Cheque book | 1st Free Cheque Book only (10 leaves)", first_book)
    for kind in paypak:
        add(21, ANNUAL, "free", "1-Free Issuance, Annual / Renewal of PayPak Classic & PayPak Gold", None, f"PayPak {kind}")

    account(NAMED, "MCB Teenager Account")
    add(22, SMS, "135", "image:**MCB Teenager Account (Current & Savings): OTC SMS Alerts: Rs. 135/- per month",
        "Current and saving account.", look="PDF page 22 has no text layer: typed from the page image")
    cut(22, ANNUAL, 50, "image:**MCB Teenager Account (Current & Savings): Debit Card: 50% discount on Visa Silver Card Annual Fee",
        listed(ANNUAL, "Visa Silver"), "The amount is computed: Rs. 3,500 list fee (page 24) minus the 50% discount (page 22). Current and saving account.",
        "Visa Silver", look="PDF page 22 has no text layer: typed from the page image")
    teen = "image:**MCB Teenager Account (Current & Savings): Debit Card: "
    for service in (ISSUE, ANNUAL):
        add(22, service, "free", teen + "Free PayPak Classic Card (Issuance & Annual)", "Current and saving account.", "PayPak Classic",
            look="PDF page 22 has no text layer: typed from the page image")
    add(22, ISSUE, "free", teen + "Visa Silver Card (Free Issuance only)", "Current and saving account. Only the issuance is free.", "Visa Silver",
        look="PDF page 22 has no text layer: typed from the page image")
    account(FREELANCER, "MCB Freelancer Pak Rupee Account", "p20:**MCB Freelancer Pak Rupee Account (Current & Savings)")
    add(20, BOOK, "free", "Cheque Book | 1st Free Cheque Book only (10 leaves)", first_book)
    for kind in paypak:
        add(20, ISSUE, "free", "1- Free Issuance annual & renewal on PayPak Classic & PayPak Gold | ^1- Free Issuance only on PayPak "
            "Classic & PayPak Gold", "Current and saving account.", f"PayPak {kind}")
    account(FREELANCER, "MCB Freelancer Pak Rupee Current Account")
    for kind in paypak:
        add(20, ANNUAL, "free", "1- Free Issuance annual & renewal on PayPak Classic & PayPak Gold", None, f"PayPak {kind}")
    add(20, ISSUE, "free", "2- Free (issuance only) on Visa Gold Debit Card", "Only the issuance is free.", "Visa Gold")
    account(SOHNI, "MCB Sohni Dharti Remittance Current Account", "p20:**Sohni Dharti Remittance Current Account")
    add(20, BOOK, "free", "Cheque Book | 1st Free Cheque Book only (10 leaves)", first_book)
    add(20, SMS, "free", "OTC SMS Alerts | Free")
    for kind in paypak:
        for service in (ISSUE, ANNUAL):
            add(20, service, "free", "Free PayPak Classic & PayPak Gold (issuance, annual & renewal)", None, f"PayPak {kind}")

    for page, product, title in ((20, "MCB Pensioners Account", "T MCB Pensioners Account (Current and Savings)"),
                                 (21, "MCB Senior Citizens Account", "U MCB Senior Citizens Account (Current and Savings)")):
        account(SENIOR, product)
        off = f"^{title[2:]} | 50% waiver (Being Trade Discount, as per Bank’s Policy) from actual charges"
        age = "PDF page 42 gives the same to senior citizens from 65 years, pensioners and physically handicapped persons."
        cut(page, BOOK, 50, f"{off} | ^Issuance of Cheque Book", listed(BOOK), age)
        cut(page, LOCKER, 50, f"{off} | ^Small size locker (One per customer max, subject to availability)", listed(LOCKER, words="Small"),
            "One small locker per customer, if available. " + age)
        for card in ("Visa Silver", "Visa Gold"):
            for service in (ISSUE, ANNUAL):
                cut(page, service, 50, f"{off} | ^Visa Silver & Visa Gold Card", listed(service, card), age, card,
                    look="the PDF does not say which card fees (issuance, annual, replacement) get the waiver")

    account(ROSHAN, "MCB Roshan Digital Account", "p21:**MCB Roshan Digital Account")
    add(21, ISSUE, "free", "Debit Card Issuance | Free", "The normal annual fee is charged.")
    add(21, BOOK, "free", "Cheque Book Issuance | Free")
    add(21, BOOK_SEND, "USD 25", "International Courier Charges | US$ 25 or equivalent",
        "International courier for cheque book, debit card or credit card.", freq="per_item")
    add(21, DELIVERY, "USD 25", "International Courier Charges | US$ 25 or equivalent",
        "International courier for debit card, credit card or cheque book.", freq="per_item")
    add(21, DUPLICATE, "free", "Duplicate Bank Statement | Free")
    add(21, MAINTAIN, "free", "Account Maintenance Certificate | Free")
    add(21, BALANCE, "free", "Balance Confirmation Certificate | Free")
    account(ASAAN, "MCB Direct Asaan Digital Accounts", "p21:MCB Direct")
    add(21, ISSUE, "free", "Debit Card | First issuance of Visa Silver Debit Card is Free & subsequent Annual Fee will be charged",
        "First card only. The normal annual fee is charged after that.", "Visa Silver", gap=8)

    account(PREMIUM, "MCB Privilege Banking")
    one = ("^Minimum Charges of Rs.1/- (or equivalent in FCY) per facility to be recovered from privilege | ^Quarterly average Current "
           "deposit account balance of Rs. 2 Million and above")
    note = ("The PDF lists it as free, but a minimum of Rs. 1 per facility is taken. Needs a quarterly average of Rs. 2 million in "
            "current accounts or Rs. 5 million in total deposits.")
    look = "the PDF says 'Free' in the heading and Rs. 1 in the footnote"
    for service, label, card in ((BOOK, "Cheque book Issuance", None), (SMS, "SMS Alert", None), (DUPLICATE, "Duplicate Statements", None),
                                 (STANDING, "Standing Instructions", None), (MAINTAIN, "Account Maintenance Certificate", None),
                                 (BALANCE, "Balance Confirmation Certificate", None), (LOCKER, "Locker Facility", None), (KEY_NEW, "Locker Key Replacement", None),
                                 *((s, "**MCB Visa Signature Debit Card (Issuance / Renewal / Replacement)", "Visa Signature")
                                   for s in (ISSUE, ANNUAL, REPLACE))):
        add(41, service, "1", f"^Free Banking Facilities* | {one} | {label}", note, card, 2_000_000, freq="per_facility", look=look)
    add(41, LOW, "12,000", "**Quarterly Signature Debit Card Fee of Rs. 12,000/- will be charged / recovered in case of non-maintenance of "
        "required average deposit balance mentioned above", "If the balance for Privilege Banking is not kept.", "Visa Signature", freq="quarterly")
    account(ASAAN, "MCB Asaan Remittance Account")
    for kind in paypak:
        for service in (ISSUE, ANNUAL):
            add(42, service, "free", "PayPak Gold and PayPak Classic Debit cards are free with MCB Asaan Remittance Account", None, f"PayPak {kind}",
                look="the PDF only says 'free', so both issuance and annual fee are marked free")
    account(NAMED, "MCB Motherland Accounts")
    one = "^A minimum charge for Rs. 1/- per service, to be recovered for the following items"
    add(42, BOOK, "1", f"{one} | -Initial cheque book of 10 leaves", "First cheque book of 10 leaves.", freq="per_cheque_book")
    add(42, ANNUAL, "1", f"{one} | -Annual Fee on First Visa Gold Debit Card (First year only)", "First card, first year only.", "Visa Gold")


# ---------------------------------------------------------------- UBL

def ubl_cards(page, table, heads, prefix, special):
    for label, fees in table:
        code = special.get(label)
        account(code, f"{label.replace(' Debit Card', '').replace('UBL ', 'UBL ')} card holders" if code else None)
        look = "the card is made for a special account, so account_type is set" if code else None
        if code == WOMEN:
            look += "; the PDF does not say in words that Urooj is for women"
        for service, head, fee in zip((ISSUE, ANNUAL, REPLACE, SUPP), heads, fees):
            if fee:
                add(page, service, fee, f"{label} | {'Rs.' if fee == '4,000' and page == 81 else 'PKR'} {fee} | @{head}", None, label,
                    look=look, gap=5)
    account(BUSINESS, "UBL Ameen VISA FCY Business card holders" if page == 81 else "UBL VISA FCY Business card holders")
    for currency, first, again in (("USD", 15, 10), ("GBP", 12, 10), ("EUR", 14, 10), ("AED", 56, 35), ("SAR", 57, 35), ("CNY", 75, 45)):
        for service, head, fee in ((ISSUE, heads[0], first), (ANNUAL, heads[1], first), (REPLACE, heads[2], again)):
            add(page, service, f"{currency} {fee}", f"{prefix} | {currency} {fee}/- | @{head}", f"For an account in {currency}.",
                "UBL Ameen VISA FCY Business Debit Card" if page == 81 else "UBL VISA FCY Business Debit Card", gap=45,
                look="the card is made for business accounts, so account_type is set")
    account()


YTD = "With a year-to-date average balance of Rs. 50,000 or above, otherwise the normal fee."
STAR = "the page note on the Rs. 50,000 balance is marked with a star and this line has none, so no balance is set"


def ubl():
    ubl_cards(41, [
        ("UBL VISA Infinite Debit Card", ("45,000", "45,000", "2,000", "45,000")),
        ("UBL Signature Master Debit Card", ("25,000", "25,000", "2,000", "25,000")),
        ("UBL VISA Premium Plus Debit Card", ("4,000", "4,000", "2,000", "2,500")),
        ("UBL Mastercard Premium Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL VISA Premium Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL VISA Urooj Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL VISA Freelancer Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL UnionPay Debit Card", ("2,500", "2,500", "2,000", "1,500")),
        ("UBL PayPak Debit Card", ("2,000", "2,000", "2,000", "1,200")),
        ("UBL Mastercard WIZ Virtual Debit Card", ("600", None, None, None)),
    ], ("Primary Card-", "Annual Fee", "Replacement", "Supplementary"), "UBL VISA FCY Business Debit Card**",
        {"UBL VISA Infinite Debit Card": PREMIUM, "UBL Signature Master Debit Card": PREMIUM,
         "UBL VISA Urooj Debit Card": WOMEN, "UBL VISA Freelancer Debit Card": FREELANCER})
    add(59, DELIVERY, "free", "Courier Charges for Account | Free", "Courier for the debit card, cheque book and welcome pack.", gap=12)
    add(59, BOOK_SEND, "free", "Courier Charges for Account | Free", "Courier for the cheque book, debit card and welcome pack.", gap=12)
    add(9, BOOK, "free", "^Cost of Issuance of all currency cheque books | For PLS Accounts | Free", "PLS (saving) accounts, all currencies.")
    add(9, BOOK, "free", "^Cost of Issuance of all currency cheque books | For all other Accounts | Free", "All other accounts, all currencies.")
    ubl_books(11)
    sizes = ("Small", "Medium", "Large", "Extra Large")
    for size, current, saving in zip(sizes, ("6,000", "8,000", "10,000", "12,000"), ("9,000", "12,000", "15,000", "18,000")):
        add(10, LOCKER, current, f">Option No. 1 Annual Fee/ | Current: | PKR {current}/- | @{size}",
            f"{size} locker, current account. A key deposit is also taken.", gap=5)
        add(10, LOCKER, saving, f">Option No. 1 Annual Fee/ | Saving: | PKR {saving}/- | @{size}",
            f"{size} locker, saving account. A key deposit is also taken.", gap=5)
    ubl_deposits(10, "Option No. 2 Security Deposit")
    add(10, BREAK, "actual", "Breaking Charges | At actual")
    add(11, STATEMENT, "free", "Delivery of Statement of account (Mandatory) | Free", "The mandatory statement.")
    add(11, STATEMENT, "free", "Delivery of Physical statement (excluding regulatory statements) | Free", "Delivery of a paper statement.")
    add(11, DUPLICATE, "35", "Duplicate/On-Demand Statement of Account | Rs. 35/- per statement | ^(Charges are inclusive of Sales Tax/FED)", tax="incl")
    for service in (BALANCE, MAINTAIN):
        add(11, service, "free", "Issuance of Balance/Account maintenance | Free", "On request of the customer.")
    add(12, COPY, "50", "Within 1 year | Rs. 50/-", "Copy of a paid cheque or credit voucher, within 1 year.")
    add(12, COPY, "200", "Above 1 year | Rs. 200/-", "Copy of a paid cheque or credit voucher, above 1 year.")
    add(17, STANDING, "325", "25)Standing instructions fee to be recovered in addition to the usual | Rs. 325/- per transaction",
        "Added to the usual charges for the remittance.", gap=14)
    add(17, CERTIFICATE, "free", "Statement of Profit Earned & WHT / Zakat Deduction | Free", "Statement of profit, withholding tax and Zakat.")
    add(17, CERTIFICATE, "free", "Charges for verification of account balance to third party | Free",
        "Check of the account balance by embassies and other offices for a visa.")
    digital = "All digital transactions (including all transactions related to digital/branchless/self service chanel/"
    add(42, SMS_DIGITAL, "free", f"^SMS Alert / Notification Charges | {digital} | ^mobile/internet/ ubl digital, etc) are free", "PKR and foreign currency accounts.",
        look="group 5; the PDF prints the PKR and FCY lines next to one text")
    add(42, SMS, "250", "^Non digital/branch related sms (for other than | digital transactions) Rs. 250 + FED per month",
        "Taken every month, no matter how many SMS are sent.")
    add(42, STATEMENT, "free", "E-Statement | Free", "E-statement.")

    # accounts with waivers
    for product in ("UBL Mukammal Current Account", "UBL Digital Mukammal Account"):  # one row per product, so each name is found
        named(12, NAMED, product, "UBL Classic/Premium Debit Card Issuance/Annual*",
              [(SERVICE, "Minimum Balance Charges", "Zero", 0, None), (BOOK, "Cheque Book", "Free", 0, None),
               (DUPLICATE, "*Duplicate Account Statement", "Free", 0, 50_000), (SMS, "*UBL Go Green SMS Alerts", "Free", 0, 50_000)],
              "^Note: *Waivers can be availed by Mukammal accountholders who maintain a YTD (year-to-date) average balance of Rs.50,000",
              title="UBL Mukammal Current Account / Digital Mukammal Account")
    account(ASAAN, "UBL Asaan Account / Asaan Digital Account / Smart Digital Account",
            "p12:UBL Asaan Account / Asaan Digital Account / Smart Digital Account")
    add(12, SERVICE, "free", "Minimum Balance Charges | #1 Zero", "No minimum balance charges.")
    named(12, WOMEN, "UBL Urooj Current Account", "Issuance/Annual*",
          [(SERVICE, "Minimum Balance Charges", "#1 Free", 0, None), ],
          "^p13:Note: Waivers can be availed by Urooj account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/-",
          "#1 Free")
    # the star of the balance rule stands at both columns of this table, so it is for every line
    add(12, SMS_DIGITAL, "free", f"UBL Go Green Digital SMS Alerts | #1 Free | {UROOJ_RULE}", f"{FREE_ANYWAY} Free for normal accounts too (PDF page 42).",
        look="the PDF does not say in words that Urooj is for women")
    add(12, LOCKER, "free", f"Locker Rent | 1st year rent is zero on lockers of | {UROOJ_RULE}", f"First year only, all sizes. {WITH_50K}", bal=50_000,
        look="the PDF does not say in words that Urooj is for women")
    named(13, FREELANCER, "UBL Freelancer Account", "UBL Classic/Premium Debit Card Issuance/Annual*",
          [], "^Note: Waivers can be availed by UBL Freelancer Account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/-",
          "#1 Free")
    add(13, BOOK, "free", f"Cheque Book | #1 Free | {FREELANCER_RULE}", f"{FREE_ANYWAY} {NOT_CLEAR} Free for normal accounts too (PDF page 9).", look=STAR)
    add(13, SMS, "free", f"SMS Alerts | #1 Free | {FREELANCER_RULE}", f"{WITH_50K} {NOT_CLEAR}", bal=50_000, look=STAR)
    account(SOHNI, "UBL Sohni Dharti Remittance Current Account", "p13:UBL Sohni Dharti Remittance Current Account")
    rule = "^Note: *Waivers can be availed by UBL Sohni Dharti Remittance account holders who maintain a YTD (year-to-date) average balance of Rs.50,000"
    add(13, ISSUE, "free", "Issuance of Pay Pak Debit Card | Free", None, "UBL PayPak Debit Card")
    add(13, BOOK, "free", "Cheque Book | Free")
    add(13, SMS, "free", f"Go Green SMS | Free* | {rule}", YTD, bal=50_000)
    add(13, DUPLICATE, "free", f"Duplicate Account Statement | Free* | {rule}", YTD, bal=50_000)
    account(BUSINESS, "UBL Business Partner", "p14:BUSINESS PARTNER")
    rule = "^Waiver Per Month Applicable On Avg. Balance of Rs. 250,000/- & above"
    note = "With a monthly average balance of Rs. 250,000 or above. The branch manager decides case by case."
    card = "UBL Classic / Premium debit cards"
    for service in (ISSUE, ANNUAL):
        add(14, service, "free", f"UBL Classic/Premium Debit Card Issuance & Annual* | Free | {rule}", note, card, 250_000)
    add(14, BOOK, "free", f"Issuance of Cheque Books | Free | {rule}", note, bal=250_000)
    add(14, LOCKER, "free", f"Locker Rent | Free* | {rule}", f"{note} One locker of any size, first year, if available.", bal=250_000)
    named(14, BUSINESS, "UBL Business Partner Plus", "UBL Classic/Premium Debit Card Issuance/Annual*",
          [(BOOK, "Cheque Book", "Free", 0, None), (DUPLICATE, "Duplicate Account Statement", "Free", 0, None),
           (SMS, "UBL Go Green SMS Alerts", "Free", 0, None)],
          "^Note: Waivers can be availed by Business Partner Plus account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/-",
          title="BUSINESS PARTNER PLUS")
    named(15, NAMED, "UBL Good Citizen Account (tax filers)", "UBL Classic/Premium Debit Card Issuance/Annual*",
          [(BOOK, "- Cheque Book", "#1 Free", 0, None), (DUPLICATE, "- Duplicate Account statement", "#1 Free", 0, None),
           (SMS_DIGITAL, "- UBL Go Green digital SMS Alerts", "#1 Free", 0, None)],
          "^Note: Waivers can be availed by Good Citizen account holders who maintain a YTD (year-to-date) average balance of PKR 50,000/-",
          "#1 Free", extra="Only for tax filers. Non-filers pay the normal fee.",
          title="UBL Good Citizen Account")
    account(YOUTH, "UBL First Minor Account", "p15:UBL First Minor Account")
    add(15, BOOK, "free", "Cheque Book Issuance | Free")
    add(15, APP, "free", "UBL Net Banking / App | Free", "UBL net banking and app.")
    account(SENIOR, "UBL Pensioner Current Account", "p15:UBL Pensioner Current Account")
    add(15, SERVICE, "free", "Minimum Balance Charges | Zero", "No minimum balance charges.")
    for service in (ISSUE, ANNUAL):
        add(15, service, "free", "*UBL Classic/Premium Debit Card Issuance/Annual | Free", None, card,
            look="the line has a star, but there is no note under this table")
    add(15, BOOK, "free", "Cheque Book | Free")
    add(15, DUPLICATE, "free", "Duplicate Account Statement | Free")
    add(15, SMS, "free", "UBL Go Green SMS Alerts | Free")
    account(NAMED, "UBL Zindagi Savings Account", "p16:UBL Zindagi Savings Account")
    add(16, BOOK, "free", "Cheque Book Issuance | Free")
    for service in (ISSUE, ANNUAL):
        add(16, service, "free", "UBL Classic/Premium Debit Card Issuance/Annual | Free", None, card)
    add(16, STATEMENT, "free", "E-Statement | Free", "E-statement.")

    account(PREMIUM, "UBL Signature Priority Banking")
    need = "Needs a quarterly average of PKR 3 million in a current account."
    clash = "PDF page 20 also speaks of a year-to-date average of Rs. 50,000 for the waivers, which does not fit the PKR 3 million"
    rule = "^Any Local Currency Current Account PKR 3 Million Quarterly"
    add(19, LOCKER, "free", f"Lockers Annual Fee & Key Deposit | Free | {rule}", need, bal=3_000_000, look=clash)
    add(19, KEY, "free", f"Lockers Annual Fee & Key Deposit | Free | {rule}", need, bal=3_000_000, look=clash)
    for name, label in (("UBL VISA Infinite Debit Card", "Visa Infinite Debit Card - Basic, | Free on maintaining Signature"),
                        ("UBL Signature Master Debit Card", "Signature Debit Master Card - Basic, | Free on maintaining Signature"),
                        ("UBL Classic / Premium debit cards", "Classic / Premium Debit Card allowed on Signature | Free")):
        for service in (ISSUE, ANNUAL, SUPP, REPLACE):
            add(19, service, "free", f"{label} | {rule}", need, name, 3_000_000, gap=10,
                look=f"the PDF says 'Basic, Supplementary & Replacement' and does not name issuance or annual fee; {clash}")
    add(19, BOOK, "free", f"Issuance of all Currency Cheque Books | Free | {rule}", need, bal=3_000_000, look=clash)
    for service, label in ((MAINTAIN, "14) Account Maintenance Certificate"), (DUPLICATE, "15) On Demand / Duplicate Statement of Account"),
                           (SMS, "17) SMS Alerts")):
        add(20, service, "free", f"{label} | Free | ^p19:{rule[1:]}", need, bal=3_000_000, look=clash)

    for product, services in (("UBL @ Work Current Account (salary below PKR 25,000)", (STATEMENT, ISSUE, ANNUAL, SMS_DIGITAL, APP)),
                                   ("UBL @ Work Current Plus Account (salary PKR 25,000 or more)",
                                    (STATEMENT, ISSUE, ANNUAL, SMS_DIGITAL, BOOK, APP)),
                                   ("UBL @ Work Saving Account (salary PKR 25,000 or more)", (STATEMENT, APP))):
        account(SALARY, product, "p22:" + product.split(" (")[0])
        for service in services:
            label = {STATEMENT: "E-Statements", SMS_DIGITAL: "UBL Go Green Digital SMS Alerts", BOOK: "Cheque Book", APP: "Internet Banking & Bill Payment"}.get(
                service, "Issuance/Annual Fee on Classic/Premium Debit Card")
            add(22, service, "free", f"{label} | Free", {STATEMENT: "E-statement.", APP: "Internet banking and bill payment."}.get(service),
                card if service in (ISSUE, ANNUAL) else None)

    account(BRANCHLESS, "UBL Omni Wallet")
    for name in ("PayPak", "Visa", "Master", "UPI"):
        for service, title, agent, app in ((ISSUE, "Debit Card Issuance Fee", "900", "750"),
                                                            (ANNUAL, "Debit Card Annual Fee", "900", "1000"),
                                                            (REPLACE, "Debit Card Replacement Fee", "900", "750")):
            label = f">{title} | UBL Omni {name} Card"
            add(36, service, agent, f"{label} | Rs. {agent}/-", "At an Omni agent.", f"UBL Omni {name} Card")
            add(36, service, app, f"{label} | #1 Rs. {app}/-", "In the customer app." if service == ANNUAL else
                "In the customer app or through the contact center.", f"UBL Omni {name} Card")
    add(36, WAKE, "100", "Dormancy Removal - Wallet Account | Rs. 100", "At an Omni agent.")

    ameen()


def named(page, code, product, card_line, others, rule, free="Free", extra=None, title=None):
    """A UBL account with a grid of waivers: the card line is for issuance and for annual*."""
    account(code, product, f"p{page}:{title or product}")
    women = "the PDF does not say in words that Urooj is for women" if code == WOMEN else None
    source = f"{card_line} | {free} | {rule}"
    say = lambda *parts: " ".join(filter(None, parts)) or None
    look = lambda *parts: "; ".join(filter(None, [*parts, women])) or None
    card = "UBL Classic / Premium debit cards"
    add(page, ISSUE, "free", source, say("The first card is always free. More cards need a year-to-date average balance of Rs. 50,000 "
                                         "or above.", extra), card, look=look())
    add(page, ANNUAL, "free", source, say(YTD, extra), card, 50_000, look=look())
    for service, label, text, nth, bal in others:
        add(page, service, "free", f"{label} | {text}" + (f" | {rule}" if bal else ""),
            say(YTD if bal else None, extra), bal=bal, nth=nth, look=look(None if bal or "Minimum" in label else STAR))


def ubl_books(page):
    for label, fee in (("Size 9.5’’ x 3.75’’", "11.00"), ("Size 9’’ x 12’’ A4 Size", "14.30"), ("Size 2.85’’ x 8.5’’", "8.25")):
        add(page, BOOK, fee, f"^(Including All Taxes) | {label} | Rs. {fee}/-{'Per Cheque' if fee == '11.00' and page == 11 else ''}",
            f"Customized cheque book on order, {label.lower().replace('’’', ' inch')}.", tax="incl", freq="per_leaf")


def ubl_deposits(page, label):
    for size, instead, key in zip(("Small", "Medium", "Large", "Extra Large"), ("75,000", "100,000", "125,000", "160,000"),
                                  ("3,500", "4,000", "5,000", "6,500")):
        add(page, SECURITY, instead, f"{label} | {instead}/- | @{size}", f"{size} locker, option 2: no annual fee. A key deposit is also taken."
            + (" Refundable." if page == 10 else ""), gap=14)
        add(page, KEY, key, f"Key Deposit (One time only) | {key}/- | @{size}", f"{size} locker. Refundable.")


def ameen():
    account()
    ubl_cards(81, [
        ("UBL Ameen VISA Infinite Debit Card", ("45,000", "45,000", "2,000", "45,000")),
        ("UBL Ameen VISA Premium Plus Debit Card", ("4,000", "4,000", "2,000", "2,500")),
        ("UBL Ameen Mastercard Premium Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL Ameen VISA Premium Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL Ameen VISA Urooj Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL Ameen VISA Freelancer Debit Card", ("3,000", "3,000", "2,000", "1,500")),
        ("UBL Ameen PayPak Debit Card", ("2,000", "2,000", "2,000", "1,200")),
    ], ("Issuance Fee", "Annual Fee", "Replacement Fee", "Supplementary Fee"), "UBL Ameen VISA FCY Business Debit Card",
        {"UBL Ameen VISA Infinite Debit Card": PREMIUM, "UBL Ameen VISA Urooj Debit Card": WOMEN,
         "UBL Ameen VISA Freelancer Debit Card": FREELANCER})
    add(92, DELIVERY, "free", "Courier Charges for Account | Free", "Courier for the debit card, cheque book and welcome pack.", gap=12)
    add(92, BOOK_SEND, "free", "Courier Charges for Account | Free", "Courier for the cheque book, debit card and welcome pack.", gap=12)
    add(62, BOOK, "free", "^Cost of Issuance of all currency cheque books | For PLS Accounts | Free", "PLS (saving) accounts, all currencies.")
    add(62, BOOK, "free", "^Cost of Issuance of all currency cheque books | For all other Accounts | Free", "All other accounts, all currencies.")
    ubl_books(73)
    for size, fee in zip(("Small", "Medium", "Large", "Extra Large"), ("7,500", "10,000", "12,500", "15,500")):
        add(65, LOCKER, fee, f"Option 1: Annual Fee/ Rented Locker | {fee}/- | @{size}", f"{size} locker. A key deposit is also taken.", gap=16)
    ubl_deposits(65, "Option 2: Security Deposit")
    add(65, BREAK, "actual", "Breaking Charges | At Actual")
    add(72, STATEMENT, "free", "Delivery of Statement of account (Mandatory) | Free", "The mandatory statement.")
    add(72, STATEMENT, "free", "Delivery of Physical statement (excluding | Free", "Delivery of a paper statement.")
    add(72, DUPLICATE, "35", "Duplicate/On-Demand Statement of Account | Rs. 35/- per statement | ^(Charges are inclusive of Sales Tax/FED)", tax="incl")
    for service in (BALANCE, MAINTAIN):
        add(73, service, "free", "Issuance of Balance/Account maintenance certificate | Free", "On request of the customer.")
    add(73, COPY, "50", "Within 1 year | Rs. 50/-", "Copy of a paid cheque or credit voucher, within 1 year.")
    add(73, COPY, "200", "Above 1 year | Rs. 200/-", "Copy of a paid cheque or credit voucher, above 1 year.")
    add(72, STANDING, "325", "Standing instructions fee to be recovered in | Rs. 325/- per attempt",
        "Per attempt, added to the usual charges for the remittance.")
    add(72, CERTIFICATE, "free", "Statement of Profit Earned & WHT / Zakat | Free", "Statement of profit, withholding tax and Zakat.")
    add(72, CERTIFICATE, "free", "Charges for verification of account balance | Free",
        "Check of the account balance by embassies and other offices for a visa.")
    add(82, SMS_DIGITAL, "free", "^SMS Alert / Notification Charges | ^All digital transactions | internet/UBL digital, etc.) are free",
        "PKR and foreign currency accounts.")
    add(82, SMS, "250", "^Non digital/branch related | transactions) Rs. 250 + FED", "Taken every month, no matter how many SMS are sent.")
    add(82, STATEMENT, "free", "E-statement | Free", "E-statement.")

    cards = "UBL Ameen PayPak / VISA Premium / Mastercard Premium"

    def grid(page, code, product, lines, rule=None, note=None, look=None, title=None):
        account(code, product, f"p{page}:{title or product}")
        for service, label, text, nth in lines:
            is_card = service in (ISSUE, ANNUAL, REPLACE)
            source = f"{label} | {text}" + (f" | {rule}" if rule else "")
            add(page, service, "free", source, " ".join(filter(None, [YTD if rule else None, note])) or None, cards if is_card else None,
                50_000 if rule else None, nth=nth, look=look)

    grid(74, NAMED, "UBL Ameen Mukammal Account", [
        (BOOK, "1. Cheque Book", "#1 Free", 0), (ISSUE, "Issuance", "#1 Free", 0), (ANNUAL, "Annual", "#1 Free*", 0),
        (DUPLICATE, "8. Duplicate Account Statement", "#1 Free*", 0), (SMS, "9. Go Green SMS Alerts", "#1 Free*", 0)],
        "^Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD")
    grid(74, NAMED, "UBL Ameen Esaar Account", [
        (BOOK, "Cheque Book", "Free", 0), (ISSUE, "Issuance", "Free", 0), (ANNUAL, "Annual", "Free*", 0)],
        "^Note: Above free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date) average balance")
    grid(74, NAMED, "UBL Ameen Zindagi Account", [
        (BOOK, "Cheque Book", "Free", 0), (ISSUE, "Debit/ATM Card Issuance & Annual Charges (PayPak/VISA Premium/Master Premium)", "Free", 0),
        (ANNUAL, "Debit/ATM Card Issuance & Annual Charges (PayPak/VISA Premium/Master Premium)", "Free", 0)])
    grid(74, ASAAN, "UBL Ameen Asaan Account", [(BOOK, "Cheque Book", "#1 Free", 0)])
    grid(74, BUSINESS, "UBL Ameen Business Accounts (AFIDA, APA, ABA, AIA)", [(BOOK, "Cheque Book", "Free", 0)],
         title="UBL Ameen Business Accounts")
    account(BUSINESS, "UBL Ameen Premium Account (APA) and Business Account (ABA)", "p74:UBL Ameen Business Accounts")
    add(74, ANNUAL, "free", "Annual | Free on maintaining 50,000/- YTD (year-to-date) Avg. Balance", YTD, cards, 50_000)
    account(NAMED, "UBL Ameen Saving Account")
    minor = "The PDF gives the same for the UBL Ameen Minor Saving Account."
    add(75, BOOK, "free", "1. Cheque Book | Free", minor)
    add(75, ANNUAL, "free", "Annual | Free on maintaining 50,000/- YTD (year-to-date) Avg. Balance",
        f"{YTD} {minor}", cards, 50_000)
    line = "ATM Issuance and Annual Fee (PayPak/VISA Premium/Master Premium)"
    grid(75, SENIOR, "UBL Ameen Pensioner Account", [
        (ISSUE, line, "#1 Free", 0), (ANNUAL, line, "#1 Free", 0), (BOOK, "Cheque Book", "#1 Free", 0),
        (DUPLICATE, "Duplicate Account Statement", "#1 Free", 0), (SMS, "UBL Go Green SMS Alert", "#1 Free", 0)])
    slip = "the values of this table stand one line too high from 'Issuance' to 'Locker rental'; read as issuance, annual, cheque book free"
    rule = "^Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date)"
    grid(75, WOMEN, "UBL Ameen Urooj Account", [
        (ISSUE, "Issuance", "#1 Free", 0), (ANNUAL, "Annual", "#1 Free*", 0),
        (SMS_DIGITAL, "SMS Alerts (Digital)", "#1 Free", 0), (STATEMENT, "E-Statement", "#1 Free", 0)], rule,
        look=f"{slip}; the PDF does not say in words that Urooj is for women")
    account(WOMEN, "UBL Ameen Urooj Account", "p75:UBL Ameen Urooj Account")
    add(75, BOOK, "free", f"^Cheque Book | Annual | #1 Free* | {rule}", YTD, bal=50_000, look=f"{slip}")
    add(75, LOCKER, "free", f"Locker rental-First year locker rental will be waived irrespective of locker size | ^1st year rental | {rule}",
        f"First year only, any size. {YTD}", bal=50_000, look=f"{slip}")
    add(75, APP, "free", f"UBL Net Banking/App | #1 Free | {rule}", f"UBL net banking and app. {YTD}", bal=50_000)
    grid(76, FREELANCER, "UBL Ameen Freelancer Account", [
        (BOOK, "Cheque Book", "Free", 0), (ISSUE, "Issuance", "Free", 0), (ANNUAL, "Annual", "Free*", 0),
        (SMS, "SMS Alerts (Branch Banking & ADCs)", "Free*", 0)], rule + " average balance")
    grid(76, NAMED, "UBL Ameen Daily Munafa Account", [(BOOK, "Cheque Book", "Free", 0)])
    add(76, ANNUAL, "free", "Annual | Free on maintaining 50,000/- YTD (year-to-date)", YTD, cards, 50_000)
    account(SOHNI, "UBL Ameen Sohni Dharti Remittance Account", "p76:Ameen Sohni Dharti Remittance Account")
    for service, label, text, nth in ((BOOK, "Cheque Book", "Free", 0), (ISSUE, "Issuance Fee", "Free", 0), (ANNUAL, "Annual Fee", "Free*", 0),
                                      (SMS, "Go Green SMS", "Free*", 0), (DUPLICATE, "Duplicate Account Statement", "Free*", 0)):
        add(76, service, "free", f"{label} | {text} | {rule}", YTD, "UBL Ameen PayPak Debit Card", 50_000, nth=nth)
    filer = "Only for tax filers. Non-filers pay the normal fee."
    rule = "^Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date) average balance"
    grid(77, NAMED, "UBL Ameen Good Citizen Account", [
        (ISSUE, "Issuancet", "#1 Free", 0), (ANNUAL, "Annual", "#1 Free*", 0), (DUPLICATE, "8. Duplicate Account statement", "#1 Free", 0)],
        rule, filer)
    grid(77, NAMED, "UBL Ameen Good Citizen Account", [(BOOK, "3. Cheque Book", "#1 Free", 0)], rule, "Tax filers and non-filers.")
    line = "Issuance/Annual/Replacement Fee on Debit Cards"
    grid(77, SALARY, "UBL Ameen @ Work UBL Ameen Employee Banking Account", [
        (ISSUE, line, "#1 Free", 0), (ANNUAL, line, "#1 Free", 0), (REPLACE, line, "#1 Free", 0), (STATEMENT, "E-Statement", "#1 Free", 0),
        (BOOK, "Issuance of Cheque Book", "#1 Free", 0), (SMS_DIGITAL, "Digital SMS Alert Charges", "#1 Free", 0)],
        note="For companies with at least 50 employees.")
    add(77, APP, "free", "Net Banking | #1 Free", "Net banking. For companies with at least 50 employees.")

    account(PREMIUM, "UBL Ameen Signature Priority Banking")
    rule = "^Waived on maintaining PKR 3 million monthly average balance in UBL Ameen"
    add(79, MEMBER, "3,000", f"1) Signature Membership Fee | PKR 3,000/- monthly | {rule}",
        "Waived with a monthly average balance of PKR 3 million in the Signature current or saving account.", bal=3_000_000)
    for currency, fee in (("USD", 10), ("EUR", 8), ("GBP", 7), ("AED", 35), ("SAR", 35)):
        add(79, MEMBER, f"{currency} {fee}", f"1) Signature Membership Fee | {"EURO" if currency == "EUR" else currency} {fee}/-",
            f"For an account in {currency}. Waived with a monthly average balance of PKR 3 million.", gap=75,
            look="the PDF gives the waiver balance only in PKR")
    for service, label in ((LOCKER, "6) Lockers Annual Fee & Key Deposit"), (KEY, "6) Lockers Annual Fee & Key Deposit"),
                           (BOOK, "9) Issuance of all Currency Cheque Books"), (MAINTAIN, "13) Account Maintenance Certificate"),
                           (DUPLICATE, "14) On Demand / Duplicate Statement of Account"), (SMS, "16) SMS Alerts")):
        add(79, service, "free", f"{label} | Free")
    for service in (ISSUE, ANNUAL, REPLACE, SUPP):
        add(79, service, "free", "17) UBL Ameen VISA Infinite Debit Card Issuance/ | Free", "Issuance, annual, replacement and supplementary fee.",
            "UBL Ameen VISA Infinite Debit Card")


# ---------------------------------------------------------------- Allied

def allied():
    sizes = ("Small", "Medium", "Large", "Extra Large")
    current = list(zip(sizes, ("7,500", "9,500", "11,500", "14,500"), ("60,000", "75,000", "110,000", "180,000")))
    saving = list(zip(sizes, ("9,000", "11,000", "14,500", "18,000"), ("75,000", "105,000", "135,000", "220,000")))
    for kind, table, bal in (("current", current, 1_000_000), ("saving", saving, None)):
        for part, (size, rent, instead) in zip(("(a) Upto 0.40 cft - Small", "(b) From 0.41 to 0.80 cft", "(c) From 1.36 to 1.75 cft",
                                              "(d) From 2.01 to 2.50 cft"), table):
            label = "For Current Account holder" if bal else "For Savings Account holder" if size == "Extra Large" else "For Saving Account holder"
            free = " | ^p6:(b) One locker (Conventional) is free for customer maintaining 1.00 M average Annual balance in Current Account" if bal else ""
            add(5, LOCKER, rent, f">{part} | {label} | Rs. {rent}/- p.a.{free}", f"{size} locker, {kind} account. A key deposit is also taken."
                + (" One locker is free with an average annual balance of Rs. 1 million in the current account." if bal else ""),
                bal=bal)
            add(5, SECURITY, instead, f">{part} | {label} | Rs.{instead}/-", f"{size} locker, {kind} account: instead of the annual rent. It includes the "
                "key deposit and is refundable.")
    for label, fee, size in (("Small", "3,500", "Small"), ("Medium", "4,000", "Medium"), ("Large/Extra Large", "5,500", "Large or extra large")):
        add(5, KEY, fee, f"{label} Rs.{fee}/- (Flat)", f"{size} locker. Refundable.")
    add(5, BREAK, "6,000", "Locker Break Opening Charges | Rs. 6,000/- or actual which ever is higher", "Or the actual cost if that is higher.")
    rule = "^p6:(c) One locker (Digital) is free for customer maintaining average annual balances: | ^p6:In Current Account: 5 M | ^p6:In Saving Account: 10 M"
    for size, rent, instead in (("Small", "30,000", "400,000"), ("Medium", "35,000", "500,000"), ("Large", "40,000", "600,000")):
        add(5, LOCKER, rent, f"^DIGITAL LOCKERS | ^{size} Rs.{rent}/- Rs.{instead}/- | Rs.{rent}/- | {rule}", f"{size} digital locker. One digital locker is free with an average "
            "annual balance of Rs. 5 million in the current account or Rs. 10 million in the saving account.", bal=5_000_000)
        add(5, SECURITY, instead, f"^DIGITAL LOCKERS | ^{size} Rs.{rent}/- Rs.{instead}/- | Rs.{instead}/-", f"{size} digital locker: instead of the annual rent. It includes the "
            "key deposit and is refundable.")
        add(5, KEY, "10,000", f"^Digital Locker - Key Deposit | {size} Rs.10,000/-", f"{size} digital locker. Refundable.")
        add(6, BREAK, "10,000", f"^Digital Locker - Break Opening Charges | {size} Rs.10,000/- or actual whichever is higher",
            f"{size} digital locker. Or the actual cost if that is higher.")
    for code, product, words in ((WOMEN, "Allied Khanum Account", "(d) Allied Khanum Account holders can avail a 50% discount on Conventional Locker "
                                  "Rent (first year only) subject to availability"),
                                 (NAMED, "Allied Express Account", "(e) Allied Express Account holders can avail a 50% discount on Conventional Locker "
                                  "Rent (first year only) subject to availability")):
        account(code, product)
        cut(6, LOCKER, 50, words, listed(LOCKER, words="^(?!.*digital)"), "Normal (not digital) locker, first year only, if available.")
    account()

    # cards: page, name, how many labels stand above it on the page, first and annual fee, replacement fee, more
    yearly, again = "Annual Fee / Issuance Fee / Renewal Fee", "Card Replacement Fee"
    one = "One fee for issuance, annual and renewal, taken in advance."

    def card(page, name, fee, replace, heading, supp=False, gap=3, code=None, note=None, words=None, bal=None, keep=None):
        account(code, "Allied Business Debit Card holders" if code else None)
        look = "the PDF names the card, not the account" if code else None
        text = "Free" if fee == "free" else words or fee
        for service in ((SUPP,) if supp else (ISSUE, ANNUAL)):
            add(page, service, fee, f">{heading} | {yearly} | {text}" + (f" | {keep}" if keep else ""), " ".join(filter(None, [note, one] if keep else [one, note])),
                name, bal, gap=gap, look=read_or if name == "Visa Infinite" and not supp else look)
        if replace:
            add(page, SUPP_REPLACE if supp else REPLACE, replace, f">{heading} | {again} | {replace}", None, name, look=look)
        account()

    premium = ("A monthly fee of Rs. 3,000 is added when the balance is not kept.")
    # "Free" is only true with this balance. The balance and the Rs. 8,000 are in the evidence of every free Infinite row.
    islamic = "On an Islamic current account the monthly fee is not charged, but the card is blocked after 2 months without the balance."
    read_or = "the PDF says 'Rs. 5 million in current and Rs. 10 million in saving'; read as one or the other"
    infinite = ("Free only with a monthly average balance of Rs. 5 million in a current account or Rs. 10 million in a saving account (Islamic saving: "
                f"Rs. 5 million), else Rs. 8,000 per month. {islamic}")
    infinite_2 = ("Free only with an additional monthly average balance, on top of the one for the primary card, of Rs. 3 million in a current account or "
                  f"Rs. 5 million in a saving account (Islamic: Rs. 3 million), else Rs. 8,000 per month. {islamic}")
    keep_10 = ("^In case monthly average balance Rs. 5 million in current and Rs. 10 million in saving account [for IBG Rs. 5 million in Saving] is not "
               "maintained, Rs. 8,000 per month shall be charged")
    keep_11 = ("^Current Account, PKR 5 million in a Conventional Savings Account, or PKR 3 million in an Islamic | ^The monthly fee of PKR 8,000 will be charged "
               "where this additional")
    keep_11f = ("^In case monthly average balance Rs. 5 million in FCY current and Rs. 10 million in FCY saving account [for IBG Rs. 5 million in FCY Saving] is "
                "not maintained, Rs. 8,000 per month shall be charged")
    keep_12f = ("^PKR 3 million equivalent in an FCY Conventional Current Account | ^PKR 5 million equivalent in an FCY Conventional Savings Account | "
                "^A monthly fee of PKR 8,000 will apply if the required additional balance is not maintained")
    card(9, "UPI PayPak Basic", "2,200", "1,200", "(a) Basic Debit Card", words="Rs. 2,200/-")
    for nth, name, fee, replace, heading in (
            (0, "UPI & PayPak Classic", "2,900", "1,300", "(b) UPI & PayPak Classic"),
            (1, "UPI & PayPak Classic Plus", "2,900", "1,300", "(c) UPI & PayPak Classic Plus"),
            (2, "UPI & PayPak Gold & Visa Sapphire", "3,200", "1,550", "(d) UPI & PayPak Gold & Visa Sapphire"),
            (3, "UPI Platinum", "5,000", "1,650", "(e) UPI Platinum Debit Card"),
            (4, "Visa Classic", "3,400", "1,650", "2 Allied Visa Debit Cards - Primary | >(a) Classic"),
            (5, "Visa Platinum & Visa Sapphire 200", "6,000", "1,650", "(b) Platinum Debit Card & Visa Sapphire 200"),
            (6, "Visa Premium", "21,000", "2,500", "(c) Premium Debit Card"),
            (7, "Virtual Debit Card", "free", "500", "(d) Virtual Debit Card"),
            (8, "Visa Infinite", "free", "5,000", "(f) Infinite Debit Card"),
            (9, "Business Debit Card (Standard)", "5,000", "1,650", "(g) Business Debit Card (Standard)"),
            (10, "Business Debit Card (Signature)", "10,000", "2,500", "(h) Business Debit Card (Signature)")):
        words = {"Visa Classic": "Rs. 3,400/-", "UPI Platinum": "Rs. 5,000/-"}.get(name)
        card(10, name, fee, None, heading, gap=90 if name == "Visa Infinite" else 3, words=words or (f"Rs.{fee}/-" if nth in (5, 6) else
             f"Rs. {fee}" if nth > 8 else f"Rs. {fee}/-"), code=BUSINESS if "Business" in name else None,
             note={"Visa Premium": premium, "Visa Infinite": infinite}.get(name), **(
                 dict(bal=5_000_000, keep=keep_10) if name == "Visa Infinite" else {}))
        account(BUSINESS if "Business" in name else None, "Allied Business Debit Card holders" if "Business" in name else None)
        add(10, REPLACE, replace, f">{heading} | {again} | Rs {replace}", None, name,
            look="the PDF names the card, not the account" if "Business" in name else None)
    account()
    add(10, LOW, "3,000", "If the Monthly average balance of Rs. 3 million is not maintained in the Savings Account (SA) [for IBG Rs. 2 million in "
        "Saving], the bank will charge a fee of Rs. 3,000 per month", "Needs a monthly average of Rs. 3 million in the saving account (Islamic "
        "banking group: Rs. 2 million). The card is blocked if the yearly average is below Rs. 2 million (Islamic: Rs. 1.5 million).", "Visa Premium", 3_000_000)
    add(10, LOW, "8,000", "In case monthly average balance Rs. 5 million in current and Rs. 10 million in saving account [for IBG Rs. 5 million in "
        "Saving] is not maintained, Rs. 8,000 per month shall be charged", "Needs a monthly average of Rs. 5 million in the current or Rs. 10 million in "
        "the saving account (Islamic saving: Rs. 5 million). Not charged on an Islamic current account. The card is blocked after 3 months (Islamic current: 2 months).",
        "Visa Infinite", 5_000_000, look="the PDF says 'Rs. 5 million in current and Rs. 10 million in saving'; read as one or the other")
    add(10, DISPUTE, "actual", "Arbitration charges (in case of false charge back - | At Actual", "For a false charge back on an international transaction.", gap=12)
    card(10, "Visa Platinum & Visa Sapphire 200", "3,300", None, "3 Allied Visa Debit Cards - Supplementary | >(a) Platinum Debit Card & Visa Sapphire 200",
         True, words="Rs.3,300/-")
    add(10, SUPP_REPLACE, "1,650", f">3 Allied Visa Debit Cards - Supplementary | >(a) Platinum Debit Card & Visa Sapphire 200 | {again} | Rs 1,650/-", None, "Visa Platinum & Visa Sapphire 200")
    card(10, "Visa Premium", "15,000", None, "3 Allied Visa Debit Cards - Supplementary | >(b) Premium Debit Card", True, 90, note=premium, words="Rs.15,000/-")
    add(10, SUPP_REPLACE, "2,500", f">3 Allied Visa Debit Cards - Supplementary | >(b) Premium Debit Card | {again} | Rs.2,500/-", None, "Visa Premium")
    more = "For each supplementary card. The balance comes on top of the one for the primary card."
    add(10, LOW, "3,000", "If an additional monthly average balance of PKR 1 million per Premium Supplementary Debit Card | ^charge a fee of Rs. 3,000 per month "
        "till next Annual/Renewal fee date", f"{more} It must be in a saving account.", "Visa Premium (supplementary)", 1_000_000)
    card(11, "Visa Infinite", "free", None, "(c) Infinite Debit Card", True, 90, note=infinite_2, bal=3_000_000, keep=keep_11)
    add(11, SUPP_REPLACE, "5,000", f">(c) Infinite Debit Card | {again} | Rs. 5,000", None, "Visa Infinite")
    add(11, LOW, "8,000", "Current Account, PKR 5 million in a Conventional Savings Account, or PKR 3 million in an Islamic | ^The monthly fee of PKR 8,000 will be "
        "charged where this additional", f"{more} Conventional current: PKR 3 million, conventional saving: PKR 5 million, Islamic: PKR 3 million. Not charged on an "
        "Islamic current account.", "Visa Infinite (supplementary)", 3_000_000)

    fcy = "Visa Debit Card Foreign Currency"
    note = "The same fee is taken for an upgrade or downgrade."

    def foreign(page, name, fees, heading, supp=False, extra=None):
        for currency, fee in zip(("USD", "GBP", "EUR"), fees):
            word = "Euro" if currency == "EUR" else currency
            for service in ((SUPP,) if supp else (ISSUE, ANNUAL)):
                add(page, service, f"{currency} {fee}", f">{heading} | {yearly} | {word} Account - {word} {fee}",
                    " ".join(filter(None, [f"For an account in {currency}.", one, extra])), f"{fcy} - {name}", gap=14)

    updown = "Card Replacement Fee /Upgrade / Downgrade Fee"
    foreign(11, "Classic", (12, 10, 12), "(a) Visa Classic Card")
    foreign(11, "Platinum", (25, 20, 25), "(b) Visa Platinum Card")
    foreign(11, "Premium", (75, 55, 65), "(c ) Visa Premium Card", extra=premium)
    foreign(11, "Platinum", (15, 10, 15), "5 Visa Debit Card Foreign Currency- Supplementary | >(a) Visa Platinum Card", True)
    for name, fees, heading in (("Classic", (6, 6, 6), "(a) Visa Classic Card"), ("Platinum", (8, 8, 8), "(b) Visa Platinum Card"),
                                ("Premium", (10, 10, 10), "(c ) Visa Premium Card")):
        swap(11, REPLACE, name, fees, f">{heading} | {updown}", note)
    swap(11, REPLACE, "Infinite", (18, 14, 17), ">(d ) Visa Infinite Card | Card Replacement Fee / Downgrade Fee", "The same fee is taken for a downgrade.")
    swap(11, SUPP_REPLACE, "Platinum", (6, 6, 6), f">(a) Visa Platinum Card | {again}", None)
    for service in (ISSUE, ANNUAL):
        add(11, service, "free", f">(d ) Visa Infinite Card | {yearly} | Free | {keep_11f}", f"{infinite.replace('a current', 'an FCY current').replace('a saving', 'an FCY saving')} {one}",
            f"{fcy} - Infinite", 5_000_000, gap=60, look=read_or)
    add(11, LOW, "3,000", "If the Monthly average balance of Rs. 3 million is not maintained in the respective Savings Account (SA) [for IBG Rs. 2 million in Saving], "
        "the bank will charge a fee of Rs. 3,000 per month", "Taken in foreign currency of the same value. Needs a monthly average of Rs. 3 million in the saving account "
        "(Islamic: Rs. 2 million).", f"{fcy} - Premium", 3_000_000)
    add(11, LOW, "8,000", "In case monthly average balance Rs. 5 million in FCY current and Rs. 10 million in FCY saving account [for IBG Rs. 5 million in FCY Saving] is not "
        "maintained, Rs. 8,000 per month shall be charged", "Needs a monthly average of Rs. 5 million in the FCY current or Rs. 10 million in the FCY saving account (Islamic "
        "saving: Rs. 5 million). Not charged on an Islamic FCY current account.", f"{fcy} - Infinite", 5_000_000,
        look="the PDF says 'Rs. 5 million in FCY current and Rs. 10 million in FCY saving'; read as one or the other")
    add(11, SHOP, "1%", "For Local Transaction | 1% of transaction amount", "Currency conversion fee for a transaction in Pakistan with a foreign currency card.", fcy)
    foreign(12, "Premium", (55, 40, 45), "Sr. No. Description", True, extra=premium)
    swap(12, SUPP_REPLACE, "Premium", (10, 10, 10), again, None)
    add(12, SUPP, "free", f">c Visa Infinite Card | {yearly} | Free | {keep_12f}", f"{infinite_2.replace('a current', 'an FCY current').replace('a saving', 'an FCY saving')} {one}",
        f"{fcy} - Infinite", 3_000_000)
    swap(12, SUPP_REPLACE, "Infinite", (18, 14, 17), f">c Visa Infinite Card | {updown}", note)
    add(12, LOW, "3,000", "If an additional monthly average FCY balance equivalent to PKR 1 million per Premium | ^the bank will charge a fee of Rs. 3,000 per month till next "
        "Annual/Renewal fee", f"{more} It must be in an FCY saving account.", f"{fcy} - Premium (supplementary)", 1_000_000)
    add(12, LOW, "8,000", "PKR 3 million equivalent in an FCY Conventional Current Account | ^A monthly fee of PKR 8,000 will apply if the required additional balance is not maintained",
        f"{more} FCY conventional current: PKR 3 million, conventional saving: PKR 5 million, Islamic: PKR 3 million. Not charged on an Islamic current account.",
        f"{fcy} - Infinite (supplementary)", 3_000_000)
    add(12, PERK, "USD 32", "VISA Airport companion | USD 32/- per visit", "Airport lounge service Visa Airport Companion, per visit.", "Visa debit cards",
        look="the PDF does not say which cards have it or what it includes")
    add(12, SHOP, "free", "Charges on Purchase Transactions (Domestic) | Free (Off Net)")
    add(12, DELIVERY, "free", "ATM/Debit Card Delivery At Home/Office | Free", "Delivery at home or office.")
    for name, fee, text in (("UPI PayPak Basic / Asaan", "200", "Basic / Asaan 200"), ("Classic / Classic Plus", "250", "Classic / Classic Plus 250"),
                            ("Gold / Sapphire", "300", "Gold / Sapphire 300"), ("Platinum / Sapphire 200", "400", "Platinum / Sapphire 200 400"),
                            ("Visa Premium", "600", "Premium 600"), ("Visa Infinite", "1000", "Infinite 1000")):
        add(13, LIMIT, fee, f"^Temporary Limit Enhancement Fee on Debit Card | {text}", "Through ATM or myABL.", name)
    account(BUSINESS, "Allied Business Debit Card holders")
    for name, fee in (("Standard", "500"), ("Signature", "1000")):
        add(13, LIMIT, fee, f"^Temporary Limit Enhancement Fee on Debit Card | Business {name} {fee}", "Through ATM or myABL.", f"Business Debit Card ({name})")
    first = "Free for the first year."
    account(YOUTH, "Allied Pocket Money Account (Allied Rising Star)")
    for service in (ISSUE, ANNUAL):
        add(13, service, "free", "g) Free first year annual/issuance fee for Debit Card in Pocket Money Account of Allied Rising Star category", first)
    account(FREELANCER, "Allied Freelancer Account")
    for service in (ISSUE, ANNUAL):
        add(13, service, "free", "h) Free first year annual/issuance fee for UPI Paypak Classic Debit Card for Allied Freelancer category accounts", first,
            "UPI & PayPak Classic")
    account()

    for name, fee in (("Essential", "30"), ("Plus", "150"), ("Rewards", "300")):
        add(14, APP, fee, f"^myABL WhatsApp Banking(Monthly | {name} Package: Rs. {fee} plus applicable tax", f"WhatsApp Banking, {name} package.")
    add(13, APP, "free", "myABL Registration Charges | Free", "myABL internet and app banking, registration.")
    add(13, APP, "free", "myABL Annual Subscription Charges | Free", "myABL internet and app banking, yearly subscription.", freq="yearly")
    certs = "Balance confirmation/Account maintenance certificate | Free"
    for code, product, section in (
            (ROSHAN, "Allied Roshan Digital Account / Simplified-Low Income RDA", "p14:Roshan Digital Account / Simplified-Low Income RDA"),
            (ROSHAN_BUSINESS, "Allied NRP Business Value Account / Foreign Currency Business Value Account",
             "p14:NRP Business Value Account/Foreign Currency Business Value Account")):
        account(code, product, section)
        for service, label in ((BOOK, "Cheque Book"), (BOOK_SEND, "Cheque Book Dispatch Charges"), (SERVICE, "Account Maintenance Charges"),
                               (SMS, "SMS Alert Charges"), (BALANCE, None), (MAINTAIN, None), (CLOSE, "Account Closing Charges")):
            add(14, service, "free", f"{label} | Free" if label else certs, "For customers, not for auditors." if not label else None)
        if code == ROSHAN:
            add(14, DELIVERY, "free", "Debit Card Dispatch Charges | Free")
    account()
    add(14, BOOK, "35", "Issuance of Cheque Book | Rs. 35/- Flat per leaf for Current Account (excluding ABA)",
        "Current account, not for the Allied Business Account. Dispatch charges are added.")
    add(14, BOOK, "45", "Issuance of Cheque Book | Rs. 45/- Flat per leaf for PLS Account", "PLS (saving) account. Dispatch charges are added.", gap=14)
    add(14, BOOK, "USD 5", "Issuance of Cheque Book | FCY Accounts, US $ 5 per cheque book of 25 leaf", "Foreign currency account, per book of 25 leaves, or the same "
        "value. Dispatch charges are added.", gap=30, freq="per_cheque_book")
    add(14, STANDING, "300", "Standing Instructions Fee | Rs.300/- per transaction for Current Account except deduction of loan installments",
        "Current account. Not for loan installments. The charges of the transaction are added.")
    add(14, STANDING, "500", "Standing Instructions Fee | Rs.500/- per transaction for Saving Account except deduction of loan installments",
        "Saving account. Not for loan installments. The charges of the transaction are added.", gap=14)
    for service, label, cur, sav in ((BALANCE, "Balance Confirmation", "400", "600"), (MAINTAIN, "Account Maintenance", "550", "600")):
        add(15, service, cur, f"{label} | Rs. {cur}/- Per certificate for Current Account", "Current account.")
        add(15, service, sav, f"{label} | Rs. {sav}/- Per certificate ror Saving Account", "Saving account.", gap=8)
    add(15, CERTIFICATE, "free", "Withholding Tax Certificate | Free", "Withholding tax certificate.")
    add(15, CLOSE, "free", "^Account closing processing charges | Local Currency Account | Free", "Local currency account.", gap=5)
    add(15, CLOSE, "free", "^Account closing processing charges | (b) Foreign Currency Account | Free", "Foreign currency account.", gap=5)
    exempt = ("Not for salary and pension accounts of government staff, Zakat, students, ABL staff, deceased, Rising Star and Freelancer accounts.")
    for code, product, label, bal in ((BUSINESS, "Allied Business Account", "Allied Business Account Rs. 50,000/-", 50_000),
                                      (NAMED, "Allied current accounts other than the regular Current Account", "ii) Current Accounts(other Rs.25,000/-", 25_000),
                                      (NAMED, "Allied saving products other than the Regular Saving Account", "iii) Saving Products (other Rs.10,000/-", 10_000)):
        account(code, product)
        look = "PDF page 22 asks this account for Rs. 25,000 for the free services, page 15 for Rs. 50,000" if code == BUSINESS else None
        add(15, SERVICE, "50", f"^Service Charges on all Accounts where minimum monthly average balance falls below: | ^{label} | Rs. 50 p.m (including FED)",
            f"Only if the monthly average balance is below Rs. {bal:,}. {exempt}", bal=bal, tax="incl", look=look)
    account()
    add(15, SERVICE, "free", "^Service Charges on all Accounts where minimum monthly average balance falls below: | ^ii) Current Accounts(other Rs.25,000/- than "
        "the regular Current account,(where required)", "Regular Current Account in Rupees. The PDF takes the service charge only from current accounts other than the regular one.")
    add(15, SERVICE, "free", "^Service Charges on all Accounts where minimum monthly average balance falls below: | ^iii) Saving Products (other Rs.10,000/- than "
        "Regular Saving Accounts)", "Regular Saving Account in Rupees. The PDF takes the service charge only from saving products other than the regular one.")
    for title, start, fees in (("New FCY account", "I) New FCY A/C", (2, 2, 2, 300)), ("Frozen account", "ii) On Frozen A/Cs.", (5, 5, 5, 500))):
        for currency, word, bal, fee in zip(("USD", "GBP", "EUR", "JPY"), ("USD", "GBP", "Euro", "JPY"), (500, 500, 500, 50_000), fees):
            add(15, SERVICE, f"{currency} {fee}", f">{start} | {word} {bal:,}/- | {word} {fee}/- p.m.", f"{title} in {currency}, only if the average balance of the "
                f"month is below {currency} {bal:,}. Not for Roshan Digital Accounts.", bal=bal, look="waiver_balance is in the currency of the account")
    account(NAMED, "Allied Basic Banking Account")
    add(15, COUNTER, "free", "I) 02 withdrawals & 02 deposits through branch | I) No Charges", "2 withdrawals and 2 deposits at the branch counter per month.")
    add(15, COUNTER, "50", "ii) Additional transactions | ii) Rs.50/- each for every withdrawal / deposit", "Each more withdrawal or deposit at the branch counter.")
    account()
    add(15, DUPLICATE, "35", "^Printing of duplicate /additional Statement of | For the period of 6 Months | Rs. 35/( including FED)", "For 6 months. Another Rs. 35 for each "
        "additional period of up to 6 months.", tax="incl")
    for label, fee in (("daily", "600"), ("weekly", "80"), ("fortnightly", "40"), ("monthly", "20")):
        add(15, STATEMENT, fee, f"^Electronic Statement of Account (e-SOA) Charge | For {label} | Rs.{fee}/Month", f"E-statement sent {label}.", freq="monthly")
    add(15, STATEMENT, "free", "Half Yearly (Regulatory) | Free", "E-statement every half year (regulatory).")
    for label, fee, note_ in (("Upto one year old:", "200", "up to 1 year old"), ("Above one to five year old:", "500", "above 1 to 5 years old"),
                              ("Above five year old:", "750", "above 5 years old")):
        add(16, COPY, fee, f"^Photocopy of paid Cheques provided to customer | {label} Rs. {fee}/- per cheque", f"Copy of a paid cheque, {note_}.")
    add(16, SMS, "250", "SMS Alerts for Counter Transactions | Rs.250/- per month for each Current Account", "Current account.")
    add(16, SMS, "425", "SMS Alerts for Counter Transactions | Rs.425/- per month for each Savings Account", "Saving account.", gap=14)
    add(16, BOOK_SEND, "300", "Cheque Book Delivery Charges at customers mailing | Rs. 300/- Flat Per Cheque Book", "Delivery to the customer's address on written request. "
        "Dispatch charges are added.")
    add(16, BOOK_KEEP, "7", "Cheque Book Safekeeping & Destruction Charges (if not | Rs. 7/- leaf", "If the book is not collected within 60 days.", gap=8)
    add(16, OPERATOR, "300", "Addition of New Locker Mandate | Rs. 300/- Flat per mandate", "New locker mandate.")
    add(16, COUNTER, "100", "Chequeless Biometric transaction | Rs. 100/- per Transaction", "For a counter transaction by biometric, without a cheque. Added to the "
        "charges of the service.", gap=30)

    # fee exemption grid
    classic = "UPI & PayPak Classic"
    account(BUSINESS, "Allied Business Account")
    add(22, BOOK, "free", "First Cheque Book of 10 Leaves - Free.", "First cheque book of 10 leaves.")
    add(22, BOOK, "free", "^Subsequent issuance of cheque book shall be free, if minimum balance requirement is maintained | Rs. 25,000/- in previous month",
        "Every next cheque book, with an average balance of Rs. 25,000 in the previous month.", bal=25_000)
    account(SALARY, "Allied Salary Management Account")
    maintenance = "^Account Maintenance | Charges (Service Charges)"
    add(22, SERVICE, "free", f"{maintenance} | No Charges | @ALLIED SALARY MANAGEMENT", gap=8)
    account(SALARY, "Allied Salary Management Account (Current)")
    for service in (ISSUE, ANNUAL):
        add(22, service, "free", "Free for life UPI & Paypak Classic - Current Account Variants only.", "Free for life.", classic)
    account(NAMED, "Allied Express Account")
    add(22, SERVICE, "free", f"{maintenance} | No Charges | @ALLIED EXPRESS", gap=12)
    add(22, BOOK, "free", "First Cheque Book of 10 Leaves - Free. | ^Subsequent issuance of cheque book shall be as per SOC",
        "First cheque book of 10 leaves. The next ones at the normal fee.")
    for name in (classic, "Visa Classic"):
        add(22, ANNUAL, "free", f"First Year Annual Charges Free only on following debit Card. | ^{name}", first, name)
    account(YOUTH, "Allied Youth / Youth Asaan Account")
    add(23, SERVICE, "free", f"{maintenance} | No Charges", gap=8)
    for bal, ages in (("10,000", "18-25"), ("50,000", "26-35")):
        add(23, BENEFITS, "50", f"^Fee For Additional Benefits | Rs. 50/- p.m. (Inclusive of all Taxes) | ^Rs. {bal}/- {'( ' if ages == '18-25' else '('}{ages}",
            f"Age {ages} years, only if the monthly average balance is below Rs. {bal}. The benefits are the Vouch 365 app and accident insurance.",
            bal=int(bal.replace(",", "")), tax="incl")
    for product, bal, head in (("Allied Senior Citizen Current Account", "50,000", "Allied Senior Citizen Current"),
                               ("Allied Senior Citizen Saving Account", "100,000", "Allied Senior Citizen Saving Account")):
        account(SENIOR, product)
        add(24, SERVICE, "free", f"{maintenance} | No Charges | @{head}", gap=8)
        add(24, ANNUAL, "free", f"First Year Annual Charges Free only on following debit card | ^UPI & PayPak Classic | @{head}", first, classic)
        add(24, BENEFITS, "140", f"^Fee For Additional Benefits | Rs. 140/- p.m. (exclusive of all taxes) | ^Rs. {bal}/- | @{head}",
            f"Only if the monthly average balance is below Rs. {bal}. The benefits are a health card, accident insurance and hospital cover.",
            bal=int(bal.replace(",", "")))
    account(FREELANCER, "Allied Freelancer Account")
    add(25, SERVICE, "free", f"{maintenance} | No Charges | @Allied Freelancer Account", gap=8)
    add(25, APP, "free", "^Allied Freelancer Account | ^2. Free Access to Internet Banking", "Internet banking, current and saving account. Free for normal accounts too (PDF page 13).")
    account(WOMEN, "Allied Khanum Account (Current and Saving)")
    add(25, SERVICE, "free", f"{maintenance} | No Charges | @Current Account(Regular/Asaan)", gap=8)
    add(25, PERK, "free", "^No Charges | 2- Golootloo discounts through debit card", "Golootloo discounts when paying with the debit card.", freq="none",
        look="a perk, not a fee; the PDF gives no price")
    account()


def swap(page, service, name, fees, label, note):
    """Replacement fee of the Allied foreign currency cards."""
    for currency, fee in zip(("USD", "GBP", "EUR"), fees):
        word = "Euro" if currency == "EUR" else currency
        add(page, service, f"{currency} {fee}", f"{label} | {word} Account - {word} {fee}",
            " ".join(filter(None, [f"For an account in {currency}.", note])), f"Visa Debit Card Foreign Currency - {name}", gap=20)


# ---------------------------------------------------------------- HBL

def hbl():
    annual = [("PayPak Chip", "Rs. 2,200/-", "Rs. 600/-"), ("Visa Chip", "Rs. 3,250/-", "Rs. 850/-"), ("MasterCard Standard", "Rs. 3,250/-", "Rs. 850/-"),
              ("MasterCard Gold", "Rs. 3,800/-", "Rs. 1,200/-"), ("MasterCard Business Classic", "8,000/-", "1,000/-"),
              ("UnionPay & PayPak Co-Badge", "Rs. 3,000/-", "Rs. 850/-"), ("UnionPay Chip", "Rs. 2,700/-", "Rs. 850/-"),
              ("UnionPay Chip Gold", "Rs. 3,500/-", "Rs. 1,000/-"), ("Visa Chip USD", "US$ 15/-", "US$ 5/-"),
              ("MasterCard Titanium", "Rs. 3,000/-", "Rs. 700/-"), ("MasterCard World", "Rs. 22,000/-", "Rs. 2,000/-"),
              ("MasterCard Business World", "Rs. 22,000/-", "Rs. 2,500/-")]
    money = lambda t: ("USD " if "US$" in t else "") + re.search(r"[\d,]+", t)[0]
    firm = "PDF page 21 note (vii): this card is only for business customers"
    business = lambda name: account(BUSINESS if "Business" in name else None, "HBL business customers" if "Business" in name else None)
    no_supp = ("MasterCard Gold", "Visa Chip USD", "MasterCard World")  # N/A in the supplementary list
    for name, fee, again in annual:
        business(name)
        if "Business" not in name:  # PDF page 21 waives the annual fee of the business cards, see there
            add(20, ANNUAL, money(fee), f">Annual fee (Primary) | {name} - {fee}", None, name)
        add(20, REPLACE, money(again), f">Card Replacement fee | {name} - {again}", "The same fee is taken for a card upgrade (PDF page 21)." if name in no_supp else
            "The same fee is taken for a supplementary card, and for a card upgrade (PDF page 21).", name,
            look=f"{firm}" if "Business" in name else None)
        shop = "1% of Transaction Amount" if name == "Visa Chip USD" else "NIL"
        written = "Union Pay Chip" if name == "UnionPay Chip" else name
        add(20, SHOP, "1%" if name == "Visa Chip USD" else "free", f">POS Transaction fee per transaction | {written} - {shop}", None, name,
            look=f"{firm}" if "Business" in name else None)
    account()
    for name, fee, _ in annual:
        if name in ("UnionPay & PayPak Co-Badge", "UnionPay Chip Gold"):
            add(20, SUPP, money(fee), f">Annual fee (Primary) | {name} - {fee} | ^Same charges applicable on Supplementary Cards except where mentioned",
                "Annual fee. The PDF says: same as the primary card, except where another fee is mentioned.", name,
                look="this card is not in the supplementary list, so the general line 'Same charges applicable' is used")
    account()
    for name, fee in (("PayPak Chip", "Nil"), ("Visa Chip", "Rs. 550/-"), ("MasterCard Standard", "Rs. 550/-"), ("MasterCard Gold", "N/A"),
                      ("UnionPay Chip", "Rs. 550/-"), ("Visa Chip USD", "N/A"), ("MasterCard Titanium", "Rs. 900/-"), ("MasterCard World", "N/A")):
        add(20, SUPP, {"Nil": "free", "N/A": "no"}.get(fee) or money(fee), f">Annual fee (Supplementary) | {name} - {fee}",
            "The PDF says N/A, so there is no supplementary card." if fee == "N/A" else "Annual fee.", name,
            look="N/A is read as: not offered" if fee == "N/A" else None)
    account(BUSINESS, "HBL business customers")
    # The list fee of page 20 stays in the evidence. The row has what the customer pays after note (vii) of page 21.
    price = {name: dict(page=20, source=f">Annual fee (Primary) | {name} - {fee}", nth=0, gap=3, fee=money(fee), frequency="yearly", note="")
             for name, fee, _ in annual}
    classic, world = "MasterCard Business Classic", "MasterCard Business World"
    line = "- Master Business Classic: The Issuance and Annual fee is 100% waived."
    waived = "The list fee of Rs. 8,000 a year (PDF page 20) is 100% waived."
    more = "^p20:Same charges applicable on Supplementary Cards except where mentioned"
    extra = "For a supplementary card. The PDF says: same charges as the primary card."
    unsure = "the PDF does not say in words that the waiver of PDF page 21 is also for supplementary cards; the list fee is Rs. "
    add(21, ISSUE, "free", line, "100% waived.", classic)
    add(21, ANNUAL, "free", line, waived, classic, base=price[classic])
    add(21, SUPP, "free", f"{line} | {more}", f"{extra} {waived}", classic, base=price[classic], look=unsure + "8,000")
    line = "- Master Business World: The Issuance is 100% waived and Annual fees is 50% charged."
    add(21, ISSUE, "free", line, "100% waived.", world)
    cut(21, ANNUAL, 50, line, [price[world]], None, world)
    cut(21, SUPP, 50, f"{line} | {more}", [price[world]], extra, world, look=unsure + "22,000")
    account()
    first = "Free for the first year. The normal annual fee is charged from the second year."
    offers = [
        (NAMED, "eBanc by HBL (Overseas Savings Account)", ("MasterCard Standard", "Visa Chip"), "(i) Issuance charges of Mastercard and Visa Standard for eBanc by HBL "
         "(Overseas Savings Account) Account holders are waived for the first year.", first, "'Visa Standard' is read as the Visa Chip card"),
        (WOMEN, "HBL Nisa Plus Current Account / Nisa Saving Account", ("HBL Classic (Master) Debit Card", "HBL Gold (Master) Debit Card"),
         "(ii) HBL Nisa Plus Current Account and Nisa Saving Account customers are entitled to choose either of the two cards HBL Classic (Master) Debit Card and HBL Gold "
         "(Master) Debit Card at the time of account opening. The issuance charges are waived off for the first year", f"One of the two cards. {first}", None)]
    line = "(iii) First-year free issuance of PayPak Debit Card for HBL Mahana Amdan, HBL Haryali, all Asaan variants & Freelancer Digital Account."
    offers += [(code, product, ("PayPak Chip",), line, first, None) for code, product in (
        (NAMED, "HBL Mahana Amdan"), (NAMED, "HBL Haryali Account"), (ASAAN, "HBL Asaan Accounts (all variants)"), (FREELANCER, "HBL Freelancer Digital Account"))]
    line = "(iv) For HBL iD and HBL Rutba, Classic variant debit card is free for first year."
    offers += [(NAMED, product, ("Classic debit card",), line, first, "the PDF does not say which card 'Classic variant' is, or who the account is for")
               for product in ("HBL iD", "HBL Rutba")]
    offers += [(YOUTH, "HBL Rise (Youth Proposition)", ("Rise Debit Card (MasterCard Classic, PayPak Classic)",),
                "(xii) Rise Debit Card (MasterCard Classic and PayPak Classic) for Youth Proposition is free for first year.", first, None)]
    for code, product, cards, words, note, look in offers:
        account(code, product)
        for name in cards:
            add(21, ISSUE, "free", words, note, name, look=look)
    account(NAMED, "HBL Freedom Account")
    for service in (ISSUE, ANNUAL):
        add(21, service, "free", "(v) Free Debit Card (Classic variant) for HBL Freedom Account on maintaining PKR 50,000 or above monthly average balance",
            "With a monthly average balance of PKR 50,000 or above.", "Classic debit card", 50_000,
            look="the PDF only says 'free', so issuance and annual fee are both marked free")
    for code, product, name, words in ((SALARY, "HBL @Work Account", "Classic debit card", "(vi) Free Classic Debit Card for HBL @Work Customers (Current, Saving & FCY)"),
                                       (NAMED, "HBL Money Club", "HBL Money Club Debit Card", "(viii) Free HBL Money Club Debit Card for Money Club customers"),
                                       (NAMED, "HBL ReadyCash", "Visa debit card", "(x) Free Visa Debit Card for ReadyCash customers")):
        account(code, product)
        for service in (ISSUE, ANNUAL):
            add(21, service, "free", words, "Only for salary-active accounts (PDF page 27)." if code == SALARY else None, name,
                look="the PDF only says 'free', so issuance and annual fee are both marked free")
    account(WOMEN, "HBL Nisa Asaan Account")
    add(21, ANNUAL, "unknown", "(ix) 50% Waiver on Nisa Assan Classic customers", f"50% discount, but the PDF does not say on which fee or on which card of the fee "
        f"table, {UNKNOWN}", "Classic debit card", look="taken as the annual fee; if 'Classic' is the MasterCard Standard, the list fee is Rs. 3,250")
    account()
    add(21, SMS_DIGITAL, "free", "SMS Alert Charges | Free", "SMS alerts of the debit card.")

    # Konnect
    account(BRANCHLESS, "HBL Konnect")
    incl = "^p23:HBL Branchless Banking/ HBL Konnect (Charges are inclusive of FED/ST)"
    limit = lambda t: f"Free cash withdrawal at HBL ATMs up to Rs. {t} per month."
    for name, fee, note in (("Agent Debit Card", "1,100", "For Konnect agents."), ("Konnect Debit Card 1500", "1,500", limit("200,000")),
                            ("Konnect Islamic Debit Card 1500", "1,500", limit("200,000")),
                            ("Konnect Rise Debit Card", "1,500", "Waived for the first year. " + limit("200,000")),
                            ("Konnect Rise Islamic Debit Card", "1,500", limit("200,000")), ("SCO Debit Card", "1,500", limit("200,000")),
                            ("Kissan Card for Punjab Agri", "500", limit("30,000"))):
        look = ("the first-year waiver is printed only for the 'Konnect Rise Debit Card'" if "Rise Islamic" in name else
                "an Islamic card in the conventional PDF, product_line follows the PDF" if "Islamic" in name else None)
        add(26, ANNUAL, fee, f"{name} | Rs. {fee} per Debit Card | {incl}", note, name, tax="incl", look=look)
    for name, one, later in (("Kissan Card for KPK Agri", "500", "125"), ("Kissan Card for Balochistan Agri", "1,100", "500")):
        look = "the first amount is a subscription charge" if one == "500" else "the PDF does not name the first amount; read as the charge of the first year"
        add(26, ISSUE, one, f"{name} | Rs. {one} per Debit Card | {incl}", f"First year. {limit('30,000')}", name, tax="incl", look=look, gap=8)
        add(26, ANNUAL, later, f"{name} | Rs. {later} per Debit Card | ^Annual Charges (from 2nd Year onwards): | {incl}", f"From the second year. {limit('30,000')}", name,
            tax="incl", gap=32)
    add(26, ANNUAL, "2,700", "Agent Co-badge Debit Card | Rs . 2700 + FED per Debit Card", f"For Konnect agents. {limit('100,000')}", "Agent Co-badge Debit Card", gap=8)
    add(26, REPLACE, "600", f"Card Replacement Charges | (i) Rs. 600/- for all cards except Agent Co-badge Debit Card | {incl}", "All Konnect cards except the Agent Co-badge card.",
        "All Konnect cards", tax="incl", gap=8)
    add(26, REPLACE, "800", "Card Replacement Charges | (ii) Rs. 800/- plus FED for Agent Co-badge Debit Card", None, "Agent Co-badge Debit Card", gap=8)
    add(25, SERVICE, "free", "Account Maintenance | NIL", "Account maintenance. No average minimum balance is required.")
    add(25, PROOF, "free", "^General Services | Pensioner Proof of Life (POL) | NIL")
    account(SALARY, "HBL @Work Debit Card (Konnect)")
    add(26, ANNUAL, "1,500", f"HBL @Work Debit Card | Rs. 1,500/- per Debit Card | {incl}", f"No charge in the first year. {limit('200,000')}", "HBL @Work Debit Card", tax="incl",
        look="stands in the Konnect card list, but PDF page 21 gives @Work customers a free Classic card")
    account()

    # upkeep
    add(16, STANDING, "350", "Standing Order/Balance Order | Rs. 350/- per transaction except deduction of loan installments",
        "Not for loan installments. The normal remittance charges are added.")
    add(16, STANDING, "250", "Amendment of Current Standing | Rs. 250/- Flat", "To change a standing order.", freq="per_change")
    for size, fee in (("Small", "9,300"), ("Medium", "12,000"), ("Large", "16,000"), ("Extra Large", "18,000"), ("Cubicle Locker", "40,000")):
        add(16, LOCKER, fee, f"^Safe Deposit Lockers Fee | {size} Rs. {fee}/- Flat per annum", f"{size.replace(' Locker', '')} locker. A key deposit is taken for a new locker.")
    for size, fee in (("Small Rs.", "6,000"), ("Medium Rs.", "7,500"), ("Large/Extra Large Rs.", "10,000"), ("Cubicle Locker Rs.", "50,000")):
        add(16, KEY, fee, f"^Key Deposit (Will apply at the time of issuance of new locker). | {size}{'' if 'Cub' in size else ' '}{fee}/- Flat", f"{size[:-4].replace(' Locker', '')} locker, when a new locker is given.", tax="no")
    add(16, BREAK, "6,250", "For Small, Medium, Large & Extra | Rs. 6,250/- per Locker or actual cost whichever is higher", "Small to extra large locker. Or the actual cost if "
        "that is higher.")
    add(16, BREAK, "6,000", "Cubicle Locker | Rs.6,000/- per Locker or actual cost whichever is higher", "Cubicle locker. Or the actual cost if that is higher.", nth=2)
    add(16, OPERATOR, "300", "Addition of New Locker Operator | Rs. 300/-", "New locker operator.")
    account(WOMEN, "HBL Nisa Account")
    cut(16, LOCKER, 50, "50% waiver for HBL Nisa Accountholders on Safe Deposit Lockers Fee (annual fee) for the first year", listed(LOCKER), "First year only.")
    account()
    rule = "^Applicable where the monthly average balance is less than Rs. 50,000/- on all Current and Savings accounts other than regular PLS Saving Accounts and Conventional Current Accounts"
    exempt = "^Following categories of Accounts are exempt from recovery of “Service Charges”:"
    add(17, SERVICE, "free", f"{exempt} | 9) Regular PLS Saving Accounts", "Regular PLS Saving Account.")
    add(17, SERVICE, "free", f"{exempt} | 10) Conventional Current Accounts", "Conventional Current Account.")
    add(17, SERVICE, "free", "Service Charges on FC Savings & | Free", "Foreign currency saving and current accounts.")
    account(NAMED, "HBL accounts other than the regular PLS Saving Account and the Conventional Current Account")
    add(17, SERVICE, "50", f"Service Charges | Rs. 50/- Flat (including FED/ST) to be recovered on monthly basis | {rule} | ^6) Accounts in Unclaimed categories | "
        "^7) Accounts of School Management Committee (SMCs) duly constituted by Education Deptt, Govt. of Sindh | ^8) Nominated accounts against all types of Term Deposits | "
        "^11) Special Non-Chequeing Accounts of Exporters (Account Type-CP)",
        "Only if the monthly average balance is below Rs. 50,000. Not for salary and pension accounts of government staff, senior citizens, handicapped persons, Zakat, "
        "students, deceased, loan servicing, @Work, Asaan and Basic Banking accounts. Also not for unclaimed accounts, accounts of School Management Committees (Government of "
        "Sindh), accounts nominated for term deposits, and special non-chequeing accounts of exporters. The page does not name HBL Nisa, HBL Rutba, HBL Money Club and "
        "HBL Freelancer Digital, so it does not say if they pay.", bal=50_000, tax="incl")
    for code, product, words in ((SALARY, "HBL @Work Account (Current and Saving)", "12) HBL @Work Accounts (Current & Saving)"), (ASAAN, "HBL Asaan Account", "13) HBL Asaan Accounts"),
                                 (YOUTH, "HBL student accounts", "3) Accounts of Students"), (NAMED, "HBL Basic Banking Account", "14) Basic Banking Accounts"),
                                 (SENIOR, "HBL accounts of senior citizens", "senior citizens or physically handicapped")):
        account(code, product)
        add(17, SERVICE, "free", f"{exempt} | {words}" + (f" | {WORK_RULE}" if code == SALARY else ""),
            "No service charge" + (f", but see the Rs. 50 rule for missing salary. {SALARY_ACTIVE}" if code == SALARY else "."),
            look=None)
    account(SALARY, "HBL @Work Current Account")
    add(17, SERVICE, "50", "Service Charges on HBL @Work Account | Rs. 50/- (including FED/ST) will be applicable, in case the salary is not credited to HBL @Work Current account for 3 months "
        "and the average balance falls below Rs. 200,000/-", "Only if no salary came in for 3 months and the average balance is below Rs. 200,000.", bal=200_000, tax="incl")
    for product in ("HBL Value Account", "HBL Basic Banking Account"):
        account(NAMED, product)
        add(18, COUNTER, "58", "Transaction Charges on Value | Rs. 58/- (inclusive of FED/ST) per debit transaction to be charged if more than 2 customer-",
            "For each debit transaction after the first 2 in a month. ATM, digital and system transactions do not count.", tax="incl",
            look="the PDF does not say if the first 2 transactions are then charged too")
    account(NAMED, "HBL Daily Progressive Account")
    add(18, COUNTER, "58", "Transaction charges on Daily | Rs. 58/- (inclusive of FED/ST) per debit transaction will be levied and recovered daily", "Each debit transaction, on top of the "
        "normal charges. System transactions do not count.", tax="incl")
    account(NAMED, "HBL Freedom Account")
    add(18, COUNTER, "34.8", "HBL Freedom Account | For the month in which the average monthly balance is below Rs. 50,000/-, cumulative transactions Charge @ Rs. 34.8/- (inclusive of FED/ST) "
        "per transaction", "Each debit transaction of a month with an average balance below Rs. 50,000. Taken at month end.", bal=50_000, tax="incl")
    account(ASAAN, "HBL Asaan Account")
    add(18, COUNTER, "free", "Transaction Charges on HBL Asaan | Free")
    account()
    book = "Cheque Book Issuance Charges | Rs. 40/- Flat per leaf"
    who = ("^HBL Freedom Account, HBL Haryali Account, and HBL Conventional Current Account on maintaining PKR 50,000 or above monthly average balance, and Branchless Banking Account "
           "Holders are exempted from these charges")
    add(18, BOOK, "40", f"{book} | {who}", "A Conventional Current Account pays nothing with a monthly average balance of PKR 50,000 or above.", bal=50_000,
        look="the waiver balance is only for the Conventional Current Account, not for a PLS saving account")
    for code, product, bal in ((NAMED, "HBL Freedom Account", 50_000), (NAMED, "HBL Haryali Account", 50_000), (BRANCHLESS, "HBL Branchless Banking Account", None)):
        account(code, product)
        add(18, BOOK, "free", who[1:], "With a monthly average balance of PKR 50,000 or above." if bal else None, bal=bal)
    ten = ("Only first Cheque Book of 10 leaves is free for HBL @Work (Current, Saving & FCY), HBL Nisa, HBL Mahana Amdan, HBL Money Club, HBL Rutba, and CNY accounts")
    for code, product in ((SALARY, "HBL @Work Account"), (WOMEN, "HBL Nisa Account"), (NAMED, "HBL Mahana Amdan"), (NAMED, "HBL Money Club"),
                          (NAMED, "HBL Rutba"), (NAMED, "HBL CNY Account")):
        account(code, product)
        work = code == SALARY
        add(18, BOOK, "free", ten + (f" | {WORK_RULE}" if work else ""), "Only the first cheque book of 10 leaves. The next ones at the normal fee." + (f" {SALARY_ACTIVE}" if work else ""))
    account()
    for label, fee, note in (("(i) Up to One year", "50", "up to 1 year old"), ("(ii) Above one year up to five years", "200", "above 1 to 5 years old"),
                             ("(iii) Above five years", "500", "above 5 years old")):
        add(18, COPY, fee, f"^Photocopy of the paid cheques | {label} Rs.{fee}/- Flat Per cheque", f"Copy of a paid cheque, {note}.")
    add(19, COPY, "1,000", "For any enquiry requested by | Rs. 1,000/- Flat", "Enquiry on transactions older than 3 years.")
    add(18, BOOK_SEND, "185", "Delivery of Cheque Book by | Rs. 185/- Flat", "By registered mail or courier.")
    add(18, DUPLICATE, "free", "Duplicate Statements for all types of | Free")
    add(18, CERTIFICATE, "free", "Verification of Accounts/ Bank | Free for: -", "Verification of accounts and statements for students going abroad, embassies, schools and licensing bodies.")
    add(18, CERTIFICATE, "470", "Bank Certificate for the purpose of | Rs. 470/- Flat per certificate", "Bank certificate for a visa etc.")
    add(19, BALANCE, "500", "Confirmation of balances to Auditors | Rs. 500/- Flat", "For auditors.", look="the PDF gives this fee only for auditors, not for the customer")
    add(19, CLOSE, "free", "Closure of Account Charges | Free")
    whom = "^p20:9) Freedom Account, HBL Haryali and Conventional Current Account on maintaining PKR 50,000 or above monthly average balance"
    add(19, SMS, "325", f"SMS Alert Charges for over-the- | Monthly Subscription of Rs. 325/- per month | {whom}", "A Conventional Current Account pays nothing with a monthly average balance of "
        "PKR 50,000 or above.", bal=50_000, look="the waiver balance is only for the Conventional Current Account, not for a PLS saving account")
    for product in ("HBL Freedom Account", "HBL Haryali Account"):
        account(NAMED, product)
        add(20, SMS, "free", "^Following categories of Accounts are exempt from recovery of “SMS Alert Charges”: | " + whom.split(":", 1)[1],
            "With a monthly average balance of PKR 50,000 or above.", bal=50_000)
    account(SALARY, "HBL @Work Account")
    add(20, SMS, "free", "^Following categories of Accounts are exempt from recovery of “SMS Alert Charges”: | 8) HBL @Work", "Only for salary-active accounts (PDF page 27).")
    add(18, CERTIFICATE, "free", "HBL @Work Accounts are exempted from Bank Certificate Charges", "Bank certificate. Only for salary-active accounts (PDF page 27).")
    account(SENIOR, "HBL pension accounts")
    add(20, PROOF, "free", "Biometric at Branches for proof of | Nil | ^life against pension accounts | ^Biometric at Konnect agent location", "Biometric check at a branch or at a Konnect agent.")
    account()
    add(23, APP, "free", "^HBL Digital Channels (Mobile App/ WhatsApp Banking) | Subscription | Nil", "HBL Mobile App and WhatsApp Banking.")
    add(23, APP, "50", "Additional Device Registration for | Rs. 50/- (inclusive of FED/ST) at the time of registering the additional device",
        "To register a second device in the app. The first device is free. Not for foreign currency and non-resident customers.", freq="per_device", tax="incl")

    # Prestige, Premium, Preferred
    account(PREMIUM, "HBL Prestige")
    need = "Needs a quarterly average of Rs. 5 million in a current account, Rs. 15 million in a saving account, or another way on PDF page 28."
    rule = "^Conventional Current Account Rs. 5,000,000/- or equivalent Foreign Currency Quarterly averages"
    add(28, MEMBER, "8,000", f"Retention/ Membership Fee * | Rs. 8,000/- per quarter | {rule}", f"Only if the balance is not kept. {need}", bal=5_000_000, freq="quarterly")
    add(28, STATEMENT, "free", "b E-Statements | Free", "E-statement.")
    add(28, BOOK, "free", "Cheque Book Issuance Charges | Free")
    for service, label, note in ((COPY, "Photocopy of the paid Cheque", "Copy of a paid cheque."), (DUPLICATE, "Duplicate Statements for all types of", None),
                                 (STATEMENT, "Monthly Bank Statement", "Monthly statement."), (MAINTAIN, "Issuance of Account/ Maintenance", None),
                                 (BALANCE, "Issuance of Balance Confirmation", None), (COPY, "For any enquiry requested by", "Enquiry on transactions older than 3 years."),
                                 (CLOSE, "Account Closure Charges", None), (CERTIFICATE, "Issuance of WHT Certificate", "Withholding tax certificate."),
                                 (CERTIFICATE, "Issuance of Zakat Deduction", "Zakat deduction certificate."), (STANDING, "Standing Instructions", None),
                                 (SMS, "SMS Alert Charges", None), (LOCKER, "Safe Deposit (HBL Regular Lockers)", "Regular locker. The key deposit is charged.")):
        add(29, service, "free", f"{label} | Free", note)
    elite, dollar = ">A HBL Prestige clients will receive the", ">B HBL Prestige clients will receive the"
    for name, head in (("HBL Prestige World Elite Debit Card", elite), ("HBL Visa Debit Card (USD)", dollar)):
        for service, label in ((ISSUE, "Annual Fee/ Issuance Fee"), (ANNUAL, "Annual Fee/ Issuance Fee"), (REPLACE, "Replacement Fee")):
            add(30, service, "free", f"{head} | {label} | Free", None, name)
    add(30, SHOP, "free", elite + " | iii POS Transaction fee per transaction | Free", None, "HBL Prestige World Elite Debit Card", gap=6)
    add(30, SHOP, "1%", dollar + " | iii POS Transaction fee per transaction | 1% of Transaction Amount", None, "HBL Visa Debit Card (USD)", gap=6)
    for kind, title, table, bal, saving, brk in (
            ("Semi-digital", "Prestige Semi Digital Locker", (("Medium", "15,000", "35,000"), ("Large", "20,000", "50,000")), 5_000_000, "15", "20,000"),
            ("Automated", "Prestige Automated Locker", (("Small", "40,000", "60,000"), ("Medium", "45,000", "70,000"), ("Large", "50,000", "100,000")), 20_000_000, "30", "50,000")):
        for size, rent, deposit in table:
            who = f"{kind} locker, {size.lower()}. Needs Rs. {bal // 1_000_000} million in a current or Rs. {saving} million in a saving account."
            source = f">{title} | {size} Rs. {rent}/- Rs. {deposit}/-"
            add(30, LOCKER, rent, source, who, look="the balance is needed to get the locker, it does not make it free", tax="yes")
            add(30, KEY, deposit, source, f"{who} Refundable.", tax="no")
        add(30, BREAK, brk, f">{title} | Locker Breaking Charges | Rs. {brk}/-", f"{kind} locker.")
    account(PREMIUM, "HBL Premium")
    need = "Needs a quarterly average of Rs. 2 million in a current account, Rs. 7 million in a saving account, or another way on PDF page 31."
    rule = "^Conventional Current Account Rs. 2,000,000/- or equivalent Foreign Currency"
    world = ("^100% waiver on issuance charges and annual fee of Master World Debit Card for 1st year and 50% waiver from 2nd year onwards, while the replacement is charged | "
             "Debit Card Annual Fee/ Issuance Fee")
    add(31, BOOK, "free", f"First Cheque Book | Free | {rule}", f"Only the first cheque book. {need}", bal=2_000_000)
    add(31, ISSUE, "free", f"{world} | {rule}", f"Free for the first year. {need}", "MasterCard World", 2_000_000)
    add(31, ANNUAL, "free", f"{world} | {rule}", f"First year only. {need}", "MasterCard World", 2_000_000)
    cut(31, ANNUAL, 50, f"{world} | {rule}", listed(ANNUAL, "MasterCard World"), f"From the second year. {need}", "MasterCard World", bal=2_000_000)
    cut(31, LOCKER, 50, f"Lockers Issuance /Annual Rent | 50% waiver for life | {rule}", listed(LOCKER), f"For life. {need}", bal=2_000_000)
    account(PREMIUM, "HBL Preferred", "p31:Part V HBL PREFERRED")
    need = "Needs a quarterly average of Rs. 500,000 in a current account or Rs. 750,000 in a saving account."
    rule = "^Conventional Current Account Rs. 500,000/- or equivalent Foreign Currency"
    add(31, BOOK, "free", f"First Cheque Book (up to 25 leaves) | Free | {rule}", f"Only the first cheque book, up to 25 leaves. {need}", bal=500_000)
    gold = f"Debit Card Annual Fee/ Issuance Fee | 50% waiver on issuance charges, annual fee and replacement charge of Master Gold Debit Card | {rule}"
    add(31, ISSUE, "unknown", gold, f"50% discount, but the PDF does not give the issuance fee of this card, {UNKNOWN} {need}", "MasterCard Gold", 500_000)
    for service in (ANNUAL, REPLACE):
        cut(31, service, 50, gold, listed(service, "MasterCard Gold"), need, "MasterCard Gold", bal=500_000)
    cut(31, LOCKER, 25, f"Regular Lockers Issuance/ Annual | 25% fee waiver | {rule}", listed(LOCKER), need, bal=500_000,
        look="'Regular Lockers' is read as the lockers of PDF page 16")

    # Roshan, NRAN, Sohni Dharti
    starter = "Only the first (starter) cheque book. The next ones at the normal fee."
    for page, code, product, name in ((32, ROSHAN, "HBL Roshan Digital Account (RDA)", None),
                                      (32, ROSHAN_BUSINESS, "HBL Roshan Digital Business Account", None),
                                      (32, NRAN, "HBL Non-Resident Rupee Account-Non Repatriable (NRAN)", "PayPak Chip"),
                                      (33, SOHNI, "HBL Sohni Dharti Remittance Account (SDRA)", "PayPak Chip")):
        account(code, product, f"p{page}:{product}")
        abroad = "Non-resident Pakistanis only. Residents pay the normal fee." if code in (ROSHAN, SOHNI) else None
        label = "Cheque Book" if code == ROSHAN_BUSINESS else "Instant Starter Cheque Book"
        add(page, BOOK, "free", f"{label} | Free (Subsequent cheque book will be charged as", " ".join(filter(None, [starter, abroad])), gap=8)
        add(page, STATEMENT, "free", "E-Statements | Free", "E-statement.")
        add(page, SMS, "free", "SMS Alert Charges (for over the | Free", abroad)
        add(page, SERVICE, "free", f"Service Charges on {'NRAN' if code == NRAN else 'RDA'} Resident | Free")
        if name:
            add(page, ISSUE, "free", "Debit Card Issuance Charges | First issuance of PayPak Debit Card shall be provided free of charge",
                "First card only. The next issue or a replacement at the normal fee.", name)
    account(ROSHAN, "HBL Roshan Digital Account (RDA)")
    for name in ("MasterCard Standard", "Visa Chip USD"):
        add(32, ISSUE, "free", "Debit Card Issuance Charges | Master Card Standard & Visa Chip USD: Free for First Year only", "Free for the first year only. All other cards at the "
            "normal fee.", name)
    account(ROSHAN_BUSINESS, "HBL Roshan Digital Business Account", "p32:HBL Roshan Digital Business Account")
    add(32, ISSUE, "no", "Debit Card Issuance Charges | N/A", "The PDF says N/A, so there is no debit card.", look="N/A is read as: not offered")
    account()
