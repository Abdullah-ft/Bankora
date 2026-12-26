"""Checks data/extracted/structured_banks_partA.json (groups card and upkeep) against facts read by hand
from the PDF pages. No database, no API.

    python -m pipeline.check.check_banks_partA
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict

from pipeline.extract.extract_banks_partA import (AMOUNTS, BANKS, COLUMNS, CON, CSV_FILE, FILLED_BY, IMAGE_PAGES, ISL, JSON_FILE, build, clean,
                                                  open_pages, squash)
from pipeline.rows.banks_partA_rows import (ANNUAL, APP, BALANCE, BENEFITS, BOOK, BOOK_KEEP, BOOK_SEND, BREAK, CARD_SERVICES,
                                            CERTIFICATE, CLOSE, COPY, CORE, COUNTER, DELIVERY, DISPUTE, DUPLICATE, ISSUE, KEY, KEY_NEW, LIMIT,
                                            LOCKER, LOW, MAINTAIN, MEMBER, NEW_ACCOUNT_TYPES, OPERATOR, PERK, PROOF, REPLACE, SECURITY, SERVICE,
                                            SHOP, SMS, SMS_DIGITAL, STANDING, STATEMENT, SUPP, SUPP_REPLACE, TOKEN, UPKEEP_SERVICES,
                                            WAKE)

OLD_ACCOUNTS = {"branchless", "asaan", "sohni_dharti", "freelancer", "roshan_digital", "nran", "roshan_business",
                "premium", "salary"}
NEW_ACCOUNTS = {"senior_citizen", "women", "youth", "business", "named_account"}
# Fixed by hand after reading the PDF: id -> set of fields that no longer have the value of the program
HAND_FIXED = {}

# ---------------------------------------------------------------- facts, typed by hand from the PDF pages
# How a fee is written: "3500" Rupees, "USD 15", "50%", free, actual, no (not offered), none (not found);
# "@50000" behind it = waiver_balance. Several fees of the same thing are in a list.

FOUR = (ISSUE, ANNUAL, REPLACE, SUPP)


def grid(cards, services=FOUR):
    """{card: "issue annual replace supplementary"}, "-" = the PDF has no such fee -> {(service, card): [fees]}"""
    return {(s, card): [fee.replace("_", " ")] for card, fees in cards.items()
            for s, fee in zip(services, fees.split()) if fee != "-"}


def fcy(service, card, *triples):
    return {(service, f"Visa Debit Card Foreign Currency - {card}"): [f"{c} {n}" for c, n in zip(("USD", "GBP", "EUR"), triples)]}


UBL_UPKEEP = {
    (DELIVERY, "All cards"): ["free"], BOOK_SEND: ["free"], SECURITY: ["75000", "100000", "125000", "160000"],
    KEY: ["3500", "4000", "5000", "6500"], BREAK: ["actual"], STATEMENT: ["free"] * 3, DUPLICATE: ["35"], BALANCE: ["free"],
    MAINTAIN: ["free"], COPY: ["50", "200"], STANDING: ["325", "USD 5"], CERTIFICATE: ["free"] * 2, SMS_DIGITAL: ["free"],
    SMS: ["250"], (DISPUTE, "All cards"): ["none"], (SHOP, "All cards"): ["none"], SERVICE: ["none"], CLOSE: ["none"]}

GENERAL = {
    ("MEEZAN", ISL): {
        **grid({"Visa Classic Card": "3500 3500 3500 3500", "Visa Gold Card": "4500 4500 4500 4500",
                "Visa Platinum Card": "12000 12000 12000 12000", "Visa Infinite Card": "50000 50000 50000 50000",
                "Mastercard Classic Card": "3500 3500 3500 3500", "Mastercard Titanium Card": "5000 5000 5000 5000",
                "Mastercard World Card": "30000 30000 30000 30000", "FCY Debit Card": "USD_15 USD_15 USD_15 no",
                "PayPak": "2500 2500 2500 2500", "Visa Charge Card": "12000 12000 6000 6000"}),
        (TOKEN, "All cards"): ["free"], (SHOP, "All cards"): ["free"], (DISPUTE, "All cards"): ["USD 500"],
        (DELIVERY, "All cards"): ["200"], SMS: ["250", "USD 0.7"], SMS_DIGITAL: ["free"], STANDING: ["250"],
        COPY: ["50", "200", "300", "500"], CERTIFICATE: ["100", "300", "free"], BALANCE: ["375"], CLOSE: ["free"],
        MAINTAIN: ["300"], BOOK: ["free", "25"], BOOK_KEEP: ["7", "free"], DUPLICATE: ["25"], KEY: ["5000"],
        LOCKER: ["6000", "7500", "9000"], BREAK: ["actual"], SERVICE: ["none"]},
    ("MCB", CON): {
        **grid({"PayPak Classic": "2500 2500 1250 -", "PayPak Gold": "2500 2500 1250 -", "Visa Silver": "3500 3500 1750 3500",
                "Visa Gold": "4500 4500 2250 4500", "Visa Gold Local": "4500 4500 2250 4500",
                "Visa Gold Plus": "4500 4500 2250 4500", "Visa Platinum": "14000 14000 7000 8000",
                "Visa Signature": "- 12000@2000000 - -"}),
        (DISPUTE, "All cards"): ["USD 600"], LOCKER: ["8000", "10000", "12000", "16000"],
        KEY: ["16000", "20000", "24000", "32000"], SECURITY: ["80000", "100000", "140000", "190000"], BREAK: ["actual"],
        DUPLICATE: ["35"], BOOK: ["24", "38"], SMS_DIGITAL: ["free"], SMS: ["250"], SERVICE: ["free"], BALANCE: ["350"],
        MAINTAIN: ["350"], CLOSE: ["free"], STANDING: ["240", "USD 6"], COPY: ["250"], COUNTER: ["300"],
        CERTIFICATE: ["1200"], KEY_NEW: ["none"], (SHOP, "All cards"): ["none"]},
    ("UBL", CON): {
        **grid({"UBL VISA Premium Plus Debit Card": "4000 4000 2000 2500", "UBL Mastercard Premium Debit Card": "3000 3000 2000 1500",
                "UBL VISA Premium Debit Card": "3000 3000 2000 1500", "UBL UnionPay Debit Card": "2500 2500 2000 1500",
                "UBL PayPak Debit Card": "2000 2000 2000 1200", "UBL Mastercard WIZ Virtual Debit Card": "600 - - -"}),
        **UBL_UPKEEP, BOOK: ["free", "free", "11", "14.3", "8.25"],
        LOCKER: ["6000", "8000", "10000", "12000", "9000", "12000", "15000", "18000"]},
    ("UBL", ISL): {
        **grid({"UBL Ameen VISA Premium Plus Debit Card": "4000 4000 2000 2500",
                "UBL Ameen Mastercard Premium Debit Card": "3000 3000 2000 1500",
                "UBL Ameen VISA Premium Debit Card": "3000 3000 2000 1500", "UBL Ameen PayPak Debit Card": "2000 2000 2000 1200"}),
        **UBL_UPKEEP, BOOK: ["free", "free", "11", "14.3", "8.25"], LOCKER: ["7500", "10000", "12500", "15500"]},
    ("ABL", CON): {
        **grid({"UPI PayPak Basic": "2200 2200 1200 -", "UPI & PayPak Classic": "2900 2900 1300 -",
                "UPI & PayPak Classic Plus": "2900 2900 1300 -", "UPI & PayPak Gold & Visa Sapphire": "3200 3200 1550 -",
                "UPI Platinum": "5000 5000 1650 -", "Visa Classic": "3400 3400 1650 -",
                "Visa Platinum & Visa Sapphire 200": "6000 6000 1650 3300 1650", "Visa Premium": "21000 21000 2500 15000 2500",
                "Virtual Debit Card": "free free 500 -", "Visa Infinite": "free@5000000 free@5000000 5000 free@3000000 5000",
                "Visa Debit Card Foreign Currency - Infinite": "free@5000000 free@5000000 - free@3000000 -"}, (*FOUR, SUPP_REPLACE)),
        **fcy(ISSUE, "Classic", 12, 10, 12), **fcy(ANNUAL, "Classic", 12, 10, 12), **fcy(REPLACE, "Classic", 6, 6, 6),
        **fcy(ISSUE, "Platinum", 25, 20, 25), **fcy(ANNUAL, "Platinum", 25, 20, 25), **fcy(REPLACE, "Platinum", 8, 8, 8),
        **fcy(ISSUE, "Premium", 75, 55, 65), **fcy(ANNUAL, "Premium", 75, 55, 65), **fcy(REPLACE, "Premium", 10, 10, 10),
        **fcy(REPLACE, "Infinite", 18, 14, 17), **fcy(SUPP, "Platinum", 15, 10, 15), **fcy(SUPP_REPLACE, "Platinum", 6, 6, 6),
        **fcy(SUPP, "Premium", 55, 40, 45), **fcy(SUPP_REPLACE, "Premium", 10, 10, 10), **fcy(SUPP_REPLACE, "Infinite", 18, 14, 17),
        **{(LOW, f"{card}{who}"): [fee] for card in ("Visa", "Visa Debit Card Foreign Currency -") for who, fee in (
            (" Premium", "3000@3000000"), (" Infinite", "8000@5000000"),
            (" Premium (supplementary)", "3000@1000000"), (" Infinite (supplementary)", "8000@3000000"))},
        (DISPUTE, "All cards"): ["actual"], (SHOP, "All cards"): ["free"], (SHOP, "Visa Debit Card Foreign Currency"): ["1%"],
        (PERK, "Visa debit cards"): ["USD 32"], (DELIVERY, "All cards"): ["free"],
        **{(LIMIT, c): [n] for c, n in (("UPI PayPak Basic / Asaan", "200"), ("Classic / Classic Plus", "250"), ("Gold / Sapphire", "300"),
                                        ("Platinum / Sapphire 200", "400"), ("Visa Premium", "600"), ("Visa Infinite", "1000"))},
        LOCKER: ["7500@1000000", "9500@1000000", "11500@1000000", "14500@1000000", "9000", "11000", "14500", "18000",
                 "30000@5000000", "35000@5000000", "40000@5000000"],
        SECURITY: ["60000", "75000", "110000", "180000", "75000", "105000", "135000", "220000", "400000", "500000", "600000"],
        KEY: ["3500", "4000", "5500", "10000", "10000", "10000"], BREAK: ["6000", "10000", "10000", "10000"],
        APP: ["free", "free", "30", "150", "300"], BOOK: ["35", "45", "USD 5"], STANDING: ["300", "500", "USD 5"],
        BALANCE: ["400", "600"], MAINTAIN: ["550", "600"], CERTIFICATE: ["free"], CLOSE: ["free", "free"],
        SERVICE: ["free", "free", "USD 2@500", "GBP 2@500", "EUR 2@500", "JPY 300@50000", "USD 5@500", "GBP 5@500", "EUR 5@500", "JPY 500@50000"],
        DUPLICATE: ["35"], STATEMENT: ["600", "80", "40", "20", "free"], COPY: ["200", "500", "750"], SMS: ["250", "425"],
        BOOK_SEND: ["300"], BOOK_KEEP: ["7"], OPERATOR: ["300"], COUNTER: ["100"], SMS_DIGITAL: ["none"]},
    ("HBL", CON): {
        **grid({"PayPak Chip": "2200 600 free", "Visa Chip": "3250 850 550", "MasterCard Standard": "3250 850 550",
                "MasterCard Gold": "3800 1200 no", "UnionPay & PayPak Co-Badge": "3000 850 3000", "UnionPay Chip": "2700 850 550",
                "UnionPay Chip Gold": "3500 1000 3500", "Visa Chip USD": "USD_15 USD_5 no", "MasterCard Titanium": "3000 700 900",
                "MasterCard World": "22000 2000 no"}, (ANNUAL, REPLACE, SUPP)),
        **{(SHOP, c): ["free"] for c in ("PayPak Chip", "Visa Chip", "MasterCard Standard", "MasterCard Gold", "UnionPay & PayPak Co-Badge",
                                         "UnionPay Chip", "UnionPay Chip Gold", "MasterCard Titanium", "MasterCard World")},
        (SHOP, "Visa Chip USD"): ["1%"], (ISSUE, "All cards"): ["none"], (DISPUTE, "All cards"): ["none"],
        STANDING: ["350", "250", "USD 6"], LOCKER: ["9300", "12000", "16000", "18000", "40000"], KEY: ["6000", "7500", "10000", "50000"],
        BREAK: ["6250", "6000"], OPERATOR: ["300"], SERVICE: ["free"] * 3, BOOK: ["40@50000"], COPY: ["50", "200", "500", "1000"],
        BOOK_SEND: ["185"], DUPLICATE: ["free"], CERTIFICATE: ["free", "470"], BALANCE: ["500"], CLOSE: ["free"],
        SMS: ["325@50000"], SMS_DIGITAL: ["free"], APP: ["free", "50"], MAINTAIN: ["none"]},
}

# Special accounts: (bank, line, code, name of the bank product): what must be there, any order.
# "service: fee fee ..." The card is not repeated here. x3 = three times.
short = {"issue": ISSUE, "annual": ANNUAL, "replace": REPLACE, "supp": SUPP, "low": LOW, "delivery": DELIVERY, "shop": SHOP,
         "limit": LIMIT, "perk": PERK, "service": SERVICE, "member": MEMBER, "benefits": BENEFITS, "counter": COUNTER,
         "close": CLOSE, "wake": WAKE, "sms": SMS, "digital": SMS_DIGITAL, "book": BOOK, "send": BOOK_SEND, "keep": BOOK_KEEP,
         "duplicate": DUPLICATE, "statement": STATEMENT, "balance": BALANCE, "maintain": MAINTAIN, "certificate": CERTIFICATE, "app": APP, "proof": PROOF,
         "standing": STANDING, "copy": COPY, "locker": LOCKER, "key": KEY, "newkey": KEY_NEW, "break": BREAK}
UBL_FCY = ("issue: USD_15 GBP_12 EUR_14 AED_56 SAR_57 CNY_75; annual: USD_15 GBP_12 EUR_14 AED_56 SAR_57 CNY_75; "
           "replace: USD_10 GBP_10 EUR_10 AED_35 SAR_35 CNY_45")
SENIORS = "book: 12 19; locker: 4000; issue: 1750 2250; annual: 1750 2250"
SPECIAL = {
    ("MEEZAN", ISL, "youth", "Meezan Visa Student Card"): "issue: free; annual: free; replace: free; supp: free",
    ("MEEZAN", ISL, "youth", "Meezan Visa Kids & Teens Card"): "issue: free; annual: 1250; replace: 1250; supp: 1250",
    ("MEEZAN", ISL, "women", "Meezan Visa Women First Card"): "issue: 500; annual: 3500; replace: 3500; supp: 3500",
    ("MEEZAN", ISL, "premium", "Meezan Visa Premium Infinite Metal Card"): "issue: 100000; annual: 100000; replace: 100000; supp: 100000",
    ("MEEZAN", ISL, "named_account", "Meezan Digital Accounts (MDA)"): "issue: freex3; delivery: free",
    ("MEEZAN", ISL, "asaan", "Meezan Asaan Current Account"): "issue: freex4; sms: free",
    ("MEEZAN", ISL, "senior_citizen", "Meezan Senior Citizen Account"): "sms: free; issue: free",
    ("MEEZAN", ISL, "youth", "Meezan Asaan Student Account"): "sms: free",
    ("MEEZAN", ISL, "business", "Meezan Company Account"): "sms: 600",
    ("MEEZAN", ISL, "business", "Meezan corporate and partnership accounts"): "sms: USD_1.5",
    ("MEEZAN", ISL, "premium", "Meezan Premium Banking"):
        "issue: free@15000000 free@5000000; annual: free@15000000 free@5000000; replace: free@15000000 free@5000000 free; supp: free; "
        "sms: free; balance: free; certificate: free; duplicate: free; book: freex3; locker: free; send: free; low: 1000 2500 4150; "
        "keep: 7x2; delivery: free",
    ("MEEZAN", ISL, "named_account", "Meezan Plus Account"):
        "digital: free; issue: freex4; annual: free@200000x4; sms: free@200000; balance: free@200000; maintain: free@200000; duplicate: free@200000; book: free; keep: 7",
    ("MEEZAN", ISL, "roshan_digital", "Meezan Roshan Digital Account"):
        "issue: freex4; book: free 25; duplicate: free; maintain: free; balance: free; send: 6000",
    ("MEEZAN", ISL, "named_account", "Meezan Smart"): "annual: 500; replace: 250",
    ("MCB", CON, "youth", "MCB Fun Club Account"): "issue: 1000@50000; annual: 1000@50000; replace: 1000",
    ("MCB", CON, "asaan", "MCB Asaan Account"): "sms: 135",
    ("MCB", CON, "named_account", "MCB One Current Account"): "service: 50@10000",
    ("MCB", CON, "business", "MCB Business Account"): "service: 50@10000",
    ("MCB", CON, "business", "MCB Smart Business Account"):
        "service: 50@10000; book: freex2; statement: free; sms: free; duplicate: free",
    ("MCB", CON, "named_account", "MCB Enhanced Savings Account"): "service: 50@10000",
    ("MCB", CON, "named_account", "MCB 365 Gold Savings Account"): "service: 50@10000",
    ("MCB", CON, "salary", "MCB Salary Club Current Account"):
        "issue: freex2; annual: freex2; book: free; certificate: free",
    ("MCB", CON, "salary", "MCB Salary Club Savings Account"):
        "issue: freex2; book: free; certificate: free",
    ("MCB", CON, "salary", "MCB Works Basic Current"):
        "issue: freex2; annual: freex2; book: free",
    ("MCB", CON, "salary", "MCB Works Classic Current"):
        "issue: free; annual: free; book: free; sms: free",
    ("MCB", CON, "salary", "MCB Works Classic Plus Current"):
        "issue: free; annual: free; book: free; sms: free; locker: 7200 9000 10800 14400",
    ("MCB", CON, "salary", "MCB Works Premium Current"):
        "issue: free; annual: free; book: free; sms: free; locker: 6000 7500 9000 12000",
    ("MCB", CON, "named_account", "MCB Nayab Savings Account"):
        "book: free; balance: free; maintain: free; issue: freex2 2250; annual: 4500; replace: 2250; app: free",
    ("MCB", CON, "named_account", "MCB Nayab Current Account"):
        "app: free; book: freex2 free@1000000; balance: free; maintain: free; sms: free; issue: freex2 2250 free@1000000; annual: 4500 free@100000x2 free@1000000; replace: 2250; locker: 3200@100000 free@1000000; key: 8000@1000000 10000@1000000 12000@1000000 16000@1000000",
    ("MCB", CON, "youth", "MCB Young Account"): "issue: 2250 freex2; annual: 4500; replace: 2250",
    ("MCB", CON, "youth", "MCB Young Current Account"): "book: free; annual: freex2",
    ("MCB", CON, "named_account", "MCB Teenager Account"): "sms: 135; annual: 1750 free; issue: freex2",
    ("MCB", CON, "freelancer", "MCB Freelancer Pak Rupee Account"): "book: free; issue: freex2",
    ("MCB", CON, "freelancer", "MCB Freelancer Pak Rupee Current Account"): "annual: freex2; issue: free",
    ("MCB", CON, "sohni_dharti", "MCB Sohni Dharti Remittance Current Account"): "book: free; sms: free; issue: freex2; annual: freex2",
    ("MCB", CON, "senior_citizen", "MCB Pensioners Account"): SENIORS,
    ("MCB", CON, "senior_citizen", "MCB Senior Citizens Account"): SENIORS,
    ("MCB", CON, "roshan_digital", "MCB Roshan Digital Account"): "issue: free; book: free; send: USD_25; delivery: USD_25; duplicate: free; maintain: free; balance: free",
    ("MCB", CON, "asaan", "MCB Direct Asaan Digital Accounts"): "issue: free",
    ("MCB", CON, "premium", "MCB Privilege Banking"):
        "book: 1@2000000; sms: 1@2000000; duplicate: 1@2000000; standing: 1@2000000; maintain: 1@2000000; balance: 1@2000000; "
        "locker: 1@2000000; newkey: 1@2000000; issue: 1@2000000; annual: 1@2000000; replace: 1@2000000; low: 12000",
    ("MCB", CON, "asaan", "MCB Asaan Remittance Account"): "issue: freex2; annual: freex2",
    ("MCB", CON, "named_account", "MCB Motherland Accounts"): "book: 1; annual: 1",
    ("UBL", CON, "premium", "UBL VISA Infinite card holders"): "issue: 45000; annual: 45000; replace: 2000; supp: 45000",
    ("UBL", CON, "premium", "UBL Signature Master card holders"): "issue: 25000; annual: 25000; replace: 2000; supp: 25000",
    ("UBL", CON, "women", "UBL VISA Urooj card holders"): "issue: 3000; annual: 3000; replace: 2000; supp: 1500",
    ("UBL", CON, "freelancer", "UBL VISA Freelancer card holders"): "issue: 3000; annual: 3000; replace: 2000; supp: 1500",
    ("UBL", CON, "business", "UBL VISA FCY Business card holders"): UBL_FCY,
    **{("UBL", CON, "named_account", product): "service: free; issue: free; annual: free@50000; book: free; duplicate: free@50000; sms: free@50000"
       for product in ("UBL Mukammal Current Account", "UBL Digital Mukammal Account")},
    ("UBL", CON, "asaan", "UBL Asaan Account / Asaan Digital Account / Smart Digital Account"): "service: free",
    ("UBL", CON, "women", "UBL Urooj Current Account"): "service: free; issue: free; annual: free@50000; digital: free; locker: free@50000",
    ("UBL", CON, "freelancer", "UBL Freelancer Account"): "issue: free; annual: free@50000; book: free; sms: free@50000",
    ("UBL", CON, "sohni_dharti", "UBL Sohni Dharti Remittance Current Account"): "issue: free; book: free; sms: free@50000; duplicate: free@50000",
    ("UBL", CON, "business", "UBL Business Partner"): "issue: free@250000; annual: free@250000; book: free@250000; locker: free@250000",
    ("UBL", CON, "business", "UBL Business Partner Plus"): "issue: free; annual: free@50000; book: free; duplicate: free; sms: free",
    ("UBL", CON, "named_account", "UBL Good Citizen Account (tax filers)"): "issue: free; annual: free@50000; book: free; duplicate: free; digital: free",
    ("UBL", CON, "youth", "UBL First Minor Account"): "book: free; app: free",
    ("UBL", CON, "senior_citizen", "UBL Pensioner Current Account"): "service: free; issue: free; annual: free; book: free; duplicate: free; sms: free",
    ("UBL", CON, "named_account", "UBL Zindagi Savings Account"): "book: free; issue: free; annual: free; statement: free",
    ("UBL", CON, "premium", "UBL Signature Priority Banking"):
        "locker: free@3000000; key: free@3000000; issue: free@3000000x3; annual: free@3000000x3; supp: free@3000000x3; replace: free@3000000x3; "
        "book: free@3000000; maintain: free@3000000; duplicate: free@3000000; sms: free@3000000",
    ("UBL", CON, "salary", "UBL @ Work Current Account (salary below PKR 25,000)"): "statement: free; issue: free; annual: free; digital: free; app: free",
    ("UBL", CON, "salary", "UBL @ Work Current Plus Account (salary PKR 25,000 or more)"): "statement: free; issue: free; annual: free; digital: free; book: free; app: free",
    ("UBL", CON, "salary", "UBL @ Work Saving Account (salary PKR 25,000 or more)"): "statement: free; app: free",
    ("UBL", CON, "branchless", "UBL Omni Wallet"): "issue: 900x4 750x4; annual: 900x4 1000x4; replace: 900x4 750x4; wake: 100",
    ("UBL", ISL, "premium", "UBL Ameen VISA Infinite card holders"): "issue: 45000; annual: 45000; replace: 2000; supp: 45000",
    ("UBL", ISL, "women", "UBL Ameen VISA Urooj card holders"): "issue: 3000; annual: 3000; replace: 2000; supp: 1500",
    ("UBL", ISL, "freelancer", "UBL Ameen VISA Freelancer card holders"): "issue: 3000; annual: 3000; replace: 2000; supp: 1500",
    ("UBL", ISL, "business", "UBL Ameen VISA FCY Business card holders"): UBL_FCY,
    ("UBL", ISL, "named_account", "UBL Ameen Mukammal Account"):
        "book: free@50000; issue: free@50000; annual: free@50000; duplicate: free@50000; sms: free@50000",
    ("UBL", ISL, "named_account", "UBL Ameen Esaar Account"):
        "book: free@50000; issue: free@50000; annual: free@50000",
    ("UBL", ISL, "named_account", "UBL Ameen Zindagi Account"):
        "book: free; issue: free; annual: free",
    ("MEEZAN", ISL, "named_account", "Meezan Rupee Current Account"): "issue: freex4; sms: free",
    ("UBL", ISL, "named_account", "UBL Ameen Saving Account"): "book: free; annual: free@50000",
    ("UBL", ISL, "asaan", "UBL Ameen Asaan Account"):
        "book: free",
    ("UBL", ISL, "business", "UBL Ameen Business Accounts (AFIDA, APA, ABA, AIA)"):
        "book: free",
    ("UBL", ISL, "business", "UBL Ameen Premium Account (APA) and Business Account (ABA)"):
        "annual: free@50000",
    ("UBL", ISL, "senior_citizen", "UBL Ameen Pensioner Account"):
        "issue: free; annual: free; book: free; duplicate: free; sms: free",
    ("UBL", ISL, "women", "UBL Ameen Urooj Account"):
        "issue: free@50000; annual: free@50000; digital: free@50000; statement: free@50000; book: free@50000; locker: free@50000; app: free@50000",
    ("UBL", ISL, "named_account", "UBL Ameen Good Citizen Account"):
        "issue: free@50000; annual: free@50000; duplicate: free@50000; book: free@50000",
    ("UBL", ISL, "salary", "UBL Ameen @ Work UBL Ameen Employee Banking Account"):
        "issue: free; annual: free; replace: free; statement: free; book: free; digital: free; app: free",
    ("UBL", ISL, "freelancer", "UBL Ameen Freelancer Account"): "book: free@50000; issue: free@50000; annual: free@50000; sms: free@50000",
    ("UBL", ISL, "named_account", "UBL Ameen Daily Munafa Account"): "book: free; annual: free@50000",
    ("UBL", ISL, "sohni_dharti", "UBL Ameen Sohni Dharti Remittance Account"):
        "book: free@50000; issue: free@50000; annual: free@50000; sms: free@50000; duplicate: free@50000",
    ("UBL", ISL, "premium", "UBL Ameen Signature Priority Banking"):
        "member: 3000@3000000 USD_10 EUR_8 GBP_7 AED_35 SAR_35; locker: free; key: free; book: free; maintain: free; duplicate: free; sms: free; "
        "issue: free; annual: free; replace: free; supp: free",
    ("ABL", CON, "women", "Allied Khanum Account"): "locker: 3750 4750 5750 7250x2 4500 5500 9000",
    ("ABL", CON, "named_account", "Allied Express Account"):
        "service: free; book: free; annual: freex2; locker: 3750 4750 5750 7250x2 4500 5500 9000",
    ("ABL", CON, "business", "Allied Business Debit Card holders"): "issue: 5000 10000; annual: 5000 10000; replace: 1650 2500; limit: 500 1000",
    ("ABL", CON, "youth", "Allied Pocket Money Account (Allied Rising Star)"): "issue: free; annual: free",
    ("ABL", CON, "freelancer", "Allied Freelancer Account"):
        "service: free; issue: free; annual: free; app: free",
    ("ABL", CON, "roshan_digital", "Allied Roshan Digital Account / Simplified-Low Income RDA"):
        "book: free; send: free; delivery: free; service: free; sms: free; balance: free; maintain: free; close: free",
    ("ABL", CON, "roshan_business", "Allied NRP Business Value Account / Foreign Currency Business Value Account"):
        "book: free; send: free; service: free; sms: free; balance: free; maintain: free; close: free",
    ("ABL", CON, "business", "Allied Business Account"): "service: 50@50000; book: free free@25000",
    ("ABL", CON, "named_account", "Allied current accounts other than the regular Current Account"): "service: 50@25000",
    ("ABL", CON, "named_account", "Allied saving products other than the Regular Saving Account"): "service: 50@10000",
    ("ABL", CON, "named_account", "Allied Basic Banking Account"): "counter: free 50",
    ("ABL", CON, "salary", "Allied Salary Management Account"):
        "service: free",
    ("ABL", CON, "salary", "Allied Salary Management Account (Current)"):
        "issue: free; annual: free",
    ("ABL", CON, "youth", "Allied Youth / Youth Asaan Account"): "service: free; benefits: 50@10000 50@50000",
    ("ABL", CON, "senior_citizen", "Allied Senior Citizen Current Account"): "service: free; annual: free; benefits: 140@50000",
    ("ABL", CON, "senior_citizen", "Allied Senior Citizen Saving Account"): "service: free; annual: free; benefits: 140@100000",
    ("ABL", CON, "women", "Allied Khanum Account (Current and Saving)"):
        "service: free; perk: free",
    ("HBL", CON, "business", "HBL business customers"):
        "issue: freex2; annual: free 11000; supp: free 11000; replace: 1000 2500; shop: freex2",
    ("HBL", CON, "named_account", "eBanc by HBL (Overseas Savings Account)"): "issue: freex2",
    ("HBL", CON, "women", "HBL Nisa Plus Current Account / Nisa Saving Account"): "issue: freex2",
    ("HBL", CON, "named_account", "HBL Mahana Amdan"): "issue: free; book: free",
    ("HBL", CON, "named_account", "HBL Haryali Account"): "issue: free; book: free@50000; sms: free@50000",
    ("HBL", CON, "asaan", "HBL Asaan Accounts (all variants)"): "issue: free",
    ("HBL", CON, "freelancer", "HBL Freelancer Digital Account"): "issue: free",
    ("HBL", CON, "named_account", "HBL iD"): "issue: free",
    ("HBL", CON, "named_account", "HBL Rutba"): "issue: free; book: free",
    ("HBL", CON, "youth", "HBL Rise (Youth Proposition)"): "issue: free",
    ("HBL", CON, "named_account", "HBL Freedom Account"): "issue: free@50000; annual: free@50000; book: free@50000; sms: free@50000; counter: 34.8@50000",
    ("HBL", CON, "salary", "HBL @Work Account"): "issue: free; annual: free; book: free; certificate: free; sms: free",
    ("HBL", CON, "named_account", "HBL Money Club"): "issue: free; annual: free; book: free",
    ("HBL", CON, "named_account", "HBL ReadyCash"): "issue: free; annual: free",
    ("HBL", CON, "women", "HBL Nisa Asaan Account"): "annual: none",
    ("HBL", CON, "branchless", "HBL Konnect"): "annual: 1100 1500x5 500 125 500 2700; issue: 500 1100; replace: 600 800; service: free; proof: free",
    ("HBL", CON, "senior_citizen", "HBL pension accounts"): "proof: free",
    ("HBL", CON, "salary", "HBL @Work Debit Card (Konnect)"): "annual: 1500",
    ("HBL", CON, "women", "HBL Nisa Account"): "locker: 4650 6000 8000 9000 20000; book: free",
    ("HBL", CON, "named_account", "HBL accounts other than the regular PLS Saving Account and the Conventional Current Account"): "service: 50@50000",
    ("HBL", CON, "salary", "HBL @Work Account (Current and Saving)"): "service: free",
    ("HBL", CON, "asaan", "HBL Asaan Account"): "service: free; counter: free",
    ("HBL", CON, "youth", "HBL student accounts"): "service: free",
    ("HBL", CON, "named_account", "HBL Basic Banking Account"): "service: free; counter: 58",
    ("HBL", CON, "senior_citizen", "HBL accounts of senior citizens"): "service: free",
    ("HBL", CON, "salary", "HBL @Work Current Account"): "service: 50@200000",
    ("HBL", CON, "named_account", "HBL Value Account"): "counter: 58",
    ("HBL", CON, "named_account", "HBL Daily Progressive Account"): "counter: 58",
    ("HBL", CON, "branchless", "HBL Branchless Banking Account"): "book: free",
    ("HBL", CON, "named_account", "HBL CNY Account"): "book: free",
    ("HBL", CON, "premium", "HBL Prestige"):
        "member: 8000@5000000; statement: freex2; book: free; copy: freex2; duplicate: free; maintain: free; balance: free; close: free; "
        "certificate: freex2; standing: free; sms: free; issue: freex2; annual: freex2; replace: freex2; shop: free 1%; "
        "locker: free 15000 20000 40000 45000 50000; key: 35000 50000 60000 70000 100000; break: 20000 50000",
    ("HBL", CON, "premium", "HBL Premium"): "book: free@2000000; issue: free@2000000; annual: free@2000000 11000@2000000; locker: 4650@2000000 6000@2000000 8000@2000000 9000@2000000 20000@2000000",
    ("HBL", CON, "premium", "HBL Preferred"):
        "book: free@500000; issue: none@500000; annual: 1900@500000; replace: 600@500000; locker: 6975@500000 9000@500000 12000@500000 13500@500000 30000@500000",
    ("HBL", CON, "roshan_digital", "HBL Roshan Digital Account (RDA)"):
        "book: free; statement: free; sms: free; service: free; issue: freex2",
    ("HBL", CON, "roshan_business", "HBL Roshan Digital Business Account"):
        "book: free; statement: free; sms: free; service: free; issue: no",
    ("HBL", CON, "nran", "HBL Non-Resident Rupee Account-Non Repatriable (NRAN)"):
        "book: free; statement: free; sms: free; service: free; issue: free",
    ("HBL", CON, "sohni_dharti", "HBL Sohni Dharti Remittance Account (SDRA)"): "book: free; statement: free; sms: free; service: free; issue: free",
}

# condition_note must say this, so that the number is not misread. (bank, service, words of product or card, fee, pattern)
MUST_SAY = [
    ("MEEZAN", ISSUE, "Rupee Current", None, r"^Only for"),
    ("MEEZAN", ISSUE, "Meezan Plus", None, r"one primary card.*annual fee is charged"),
    ("MEEZAN", ISSUE, "Roshan Digital", None, r"first year"),
    ("MEEZAN", BOOK, "Roshan Digital", "25", r"saving"),
    ("MCB", ISSUE, "Salary Club Savings", None, r"only the issuance"),
    ("MCB", LOCKER, "Nayab Current", None, r"small locker.*first year only"),
    ("MCB", SERVICE, "MCB One Current", None, r"below Rs. 10,000"),
    ("MCB", BOOK, "Smart Business", None, r"10 leaves|per month"),
    ("MCB", STANDING, None, "240", r"usual charges for the remittance"),
    ("UBL", ANNUAL, "Mukammal", None, r"50,000"),
    ("UBL", ISSUE, "Ameen Freelancer", None, r"50,000 or above, otherwise the normal fee"),
    ("UBL", LOCKER, "Ameen Urooj", None, r"first year only"),
    ("UBL", ISSUE, "Ameen @ Work", None, r"50 employees"),
    ("UBL", ISSUE, "UBL Freelancer Account", None, r"first card"),
    ("ABL", SERVICE, None, "USD 2@500", r"below USD 500.*not for roshan"),
    ("ABL", SERVICE, None, "JPY 500@50000", r"frozen.*below JPY 50,000"),
    ("ABL", SERVICE, "Allied Business Account", None, r"below Rs. 50,000"),
    *[("ABL", s, None, f"free@{n}", rf"^Free only with.*{a}.*current account or Rs. {b} million in an? (FCY )?saving account.*else Rs. 8,000 per month")
      for s, n, a, b in ((ISSUE, 5000000, "Rs. 5 million", 10), (ANNUAL, 5000000, "Rs. 5 million", 10), (SUPP, 3000000, "Rs. 3 million", 5))],
    ("ABL", LOW, None, None, r"monthly average|on top of"),
    ("ABL", LOCKER, "Khanum", None, r"first year only"),
    ("ABL", ANNUAL, "Express", None, r"first year"),
    ("ABL", ISSUE, "Allied Freelancer", None, r"first year"),
    ("ABL", COUNTER, "Basic Banking", "free", r"2 withdrawals and 2 deposits"),
    ("ABL", DUPLICATE, None, "35", r"6 months"),
    ("HBL", ISSUE, "Roshan Digital Account (RDA)", None, r"first year only"),
    ("HBL", ISSUE, "NRAN", None, r"first card only"),
    ("HBL", BOOK, "Roshan Digital Account (RDA)", None, r"only the first.*non-resident"),
    ("HBL", SMS, "Roshan Digital Account (RDA)", None, r"non-resident"),
    ("HBL", BOOK, None, "40@50000", r"50,000"),
    ("HBL", SMS, None, "325@50000", r"50,000"),
    ("HBL", ANNUAL, "MasterCard Business Classic", "free", r"list fee of Rs. 8,000.*100% waived"),
    ("HBL", ANNUAL, "MasterCard Business World", "11000", r"50% discount on the list fee of Rs. 22,000"),
    ("HBL", ANNUAL, "Nisa Asaan", None, r"50% discount.*amount is not known.*not mean it is free"),
    ("HBL", ISSUE, "HBL Preferred", None, r"50% discount.*amount is not known.*not mean it is free"),
    ("ABL", SERVICE, None, "free", r"^Regular (Current|Saving) Account in Rupees.*only from (current accounts|saving products) other than the regular one"),
    ("HBL", MEMBER, "Prestige", None, r"5 million|5,000,000|5 M"),
]
# not_found needs silence: these words must not be on these pages (None = every page of that line, second list = pages
# that were read and are about something else: MCB 41 Privilege Banking, 24 purchase abroad, 25 shops; UBL 38 shops, 40 declined payment,
# 43 loan, 47 credit card, 12 15 22 77 named accounts; HBL 15 credit card, 28 heading, 29 32 33 special accounts).
SILENCE = {
    ("MEEZAN", ISL, SERVICE): (r"(?i)account maintenance (fee|charge)|minimum balance charge|below minimum balance|non[- ]maintenance", []),
    ("MCB", CON, SHOP): (r"(?i)\bPOS\b|point of sale|e-?commerce", [24, 25]),
    ("MCB", CON, KEY_NEW): (r"(?i)key replacement|(lost|loss of|duplicate|new) (locker )?key|key (is )?lost", [41]),
    ("UBL", CON, DISPUTE): (r"(?i)arbitration|charge ?back", [38, 47]),
    ("UBL", ISL, DISPUTE): (r"(?i)arbitration|charge ?back", []),
    ("UBL", CON, SHOP): (r"(?i)(domestic|local) (POS|purchase|e-?commerce)", [40]),
    ("UBL", ISL, SHOP): (r"(?i)(domestic|local) (POS|purchase|e-?commerce)", []),
    ("UBL", CON, SERVICE): (r"(?i)below minimum balance|minimum balance charge|account maintenance charge|service charges? on non", [12, 15, 22, 43]),
    ("UBL", ISL, SERVICE): (r"(?i)below minimum balance|minimum balance charge|account maintenance charge|service charges? on non", [77]),
    ("UBL", CON, CLOSE): (r"(?i)(closing|closure) of (the )?account|account clos(ing|ure) (charge|fee)", []),
    ("UBL", ISL, CLOSE): (r"(?i)(closing|closure) of (the )?account|account clos(ing|ure) (charge|fee)", []),
    ("ABL", CON, SMS_DIGITAL): (r"(?i)digital (sms|transaction alert)|sms.{0,30}digital", []),
    ("HBL", CON, ISSUE): (r"(?i)debit card issuance (fee|charge)", [28, 29, 32, 33]),
    ("HBL", CON, DISPUTE): (r"(?i)arbitration", [15]),
    ("HBL", CON, MAINTAIN): (r"(?i)account maintenance certificate|maintenance certificate", [29]),
}
PRINTED_BY_EYE = {("MCB", 13): 11, ("MCB", 14): 12, ("MCB", 15): 13, ("MCB", 22): 20}  # a drawing and not text in the PDF, read on the page image
UP_TO = [("MCB", 14, STANDING, "240"), ("MCB", 40, CERTIFICATE, "1200")]
SPECIAL_WORDS = (r"(?i)@ ?work|prestige|roshan|\bRDA\b|freelancer|sohni|\bNRAN\b|konnect|omni|senior|pension|student|teens|"
                 r"nisa|khanum|urooj|women|signature priority|privilege|nayab|mukammal|good citizen")
SPECIAL_OK = r"(?i)not for [^.]*\.|students going abroad|student visa|visa signature"

# ---------------------------------------------------------------- checks

if not JSON_FILE.exists():
    sys.exit("structured_banks_partA.json not found. Run extract_banks_partA.py first.")
data = json.loads(JSON_FILE.read_text(encoding="utf-8"))
rows, CHECK_NOTE = data["rows"], data.get("check_note")
fails = 0


def show(ok, name, detail=""):
    global fails
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f": {detail}" if detail and not ok else ""))


def num(n):
    return f"{n:g}" if abs(n) < 1e5 else f"{n:.0f}"


def fee_of(r):
    """The row in the short writing of the facts."""
    if r["status"] == "charged":
        text = (f"{num(r['percent'])}%" if r["percent"] is not None else
                ("" if r["currency"] == "PKR" else r["currency"] + " ") + num(r["fixed_amount"] or 0))
        text += "".join(f" {f}={num(r[f])}" for f in ("min_amount", "max_amount") if r[f] is not None)
    else:
        text = {"free": "free", "at_actual": "actual", "not_offered": "no", "not_found": "none"}[r["status"]]
    return text + (f"@{num(r['waiver_balance'])}" if r["waiver_balance"] is not None else "")


def spread(text):
    """'issue: free 50%x2' -> {service: Counter}"""
    out = {}
    for part in text.split(";"):
        name, _, fees = part.partition(":")
        wanted = Counter()
        for fee in fees.split():
            many = re.search(r"x(\d+)$", fee)
            wanted[(fee[:many.start()] if many else fee).replace("_", " ")] += int(many[1]) if many else 1
        out[short[name.strip()]] = wanted
    return out


def differ(want, got):
    return "; ".join(f"{k}: PDF {dict(want.get(k, {}))}, row {dict(got.get(k, {}))}" for k in {**want, **got}
                     if want.get(k) != got.get(k))


general, special = defaultdict(lambda: defaultdict(Counter)), defaultdict(lambda: defaultdict(Counter))
for r in rows:
    line = r["bank_code"], r["product_line"]
    if r["account_type"]:
        special[*line, r["account_type"], r["bank_product_name"]][r["service_name"]][fee_of(r)] += 1
    else:
        key = (r["service_name"], r["card_name"]) if r["category_code"] == "card" else r["service_name"]
        general[line][key][fee_of(r)] += 1

# 1. Facts
for line, facts in GENERAL.items():
    want = {k: Counter(v) for k, v in facts.items()}
    show(want == general[line], f"{line[0]} {line[1]}: {sum(map(len, facts.values()))} general fees", differ(want, general[line]))
show(set(general) == set(GENERAL), "General rows only for the six bank lines")
for bank in BANKS:
    names = [k for k in {**SPECIAL, **special} if k[0] == bank]
    wrong = [f"{k[3]} ({k[2]}): {differ(spread(SPECIAL[k]) if k in SPECIAL else {}, special[k])}" for k in names
             if k not in SPECIAL or spread(SPECIAL[k]) != special[k]]
    show(not wrong, f"{bank}: fees of {len(names)} special accounts", " || ".join(wrong))
mute = []
for bank, service, words, fee, pattern in MUST_SAY:
    hits = [r for r in rows if r["bank_code"] == bank and r["service_name"] == service and (fee is None or fee_of(r) == fee)
            and ((words in f"{r['bank_product_name']} {r['card_name']}") if words else not r["account_type"])]
    if not hits:
        mute.append(f"no row for {bank} {service} {words} {fee}")
    mute += [f"#{r['id']} {bank} {service} must say '{pattern}'" for r in hits
             if not re.search(pattern, r["condition_note"] or "", re.I | re.S)]
show(not mute, f"The {len(MUST_SAY)} important conditions are in condition_note", "; ".join(mute))
# percent is only a fee rate. Every row that has one is here, typed by hand.
RATES = {("ABL", 11, SHOP, 1.0), ("HBL", 20, SHOP, 1.0), ("HBL", 30, SHOP, 1.0)}
rates = Counter((r["bank_code"], r["pdf_page"], r["service_name"], r["percent"]) for r in rows if r["percent"] is not None)
show(rates == Counter(RATES), "percent is only a fee rate (the three 1% fees), never a discount", str(rates - Counter(RATES)))
# 31 rows of MCB, 16 of Allied, 20 of HBL, counted by hand
# a second sum that does not use the program: list fee of the normal account, minus the discount, is the amount of the row
wrong, discounts = [], 0
LISTED = defaultdict(set)
for r in rows:
    if not r["account_type"] and r["status"] == "charged" and r["currency"] == "PKR":
        LISTED[r["bank_code"], r["service_name"]].add((r["pdf_page"], r["fixed_amount"]))
LISTED["HBL", ANNUAL].add((20, 22000))  # MasterCard Business World, read on the page image
LISTED["HBL", SUPP].add((20, 22000))
for r in rows:
    said = re.search(r"after a (\d+)% discount on the list fee of Rs\. ([\d,]+) \(PDF page (\d+)\)", r["condition_note"] or "")
    if said:
        discounts += 1
        less, full = int(said[1]), int(said[2].replace(",", ""))
        if (r["fixed_amount"] or 0) * 100 != full * (100 - less) or (int(said[3]), full) not in LISTED[r["bank_code"], r["service_name"]]:
            wrong.append(f"#{r['id']}")
    elif r["status"] == "charged" and re.search(r"(?i)\d% (discount|waiver|waived|fee waiver)", f"{r['condition_note']} {r['evidence']}"):
        wrong.append(f"#{r['id']} has a discount but no list fee")
show(not wrong and discounts == 31 + 16 + 20, f"{discounts} discounts: the amount is the list fee minus the discount", ", ".join(wrong))

up = sorted((r["bank_code"], r["pdf_page"], r["service_name"], fee_of(r)) for r in rows if r["is_up_to"])
show(up == UP_TO, "'Up to' is marked on the fees that say so and on no other", str(set(up) ^ set(UP_TO)))

# 2. Proof in the PDF
IGNORE = {"id", "is_checked", "fix_note"}
bad, lost, printed, quoted, text, image_rows = [], [], [], [], {}, []
for bank in BANKS:
    pages = open_pages(bank)
    text[bank] = {n: clean(p.text) for n, p in pages.items()}
    mine, again = [r for r in rows if r["bank_code"] == bank], build(bank, pages)
    if len(mine) != len(again):
        bad.append(f"{bank}: {len(mine)} rows, the PDF gives {len(again)}")
    for r, new in zip(mine, again):
        changed = [f for f in COLUMNS if f not in IGNORE | HAND_FIXED.get(r["id"], set()) and r[f] != new[f]]
        if changed or r["problem"] or new["problem"]:
            bad.append(f"#{r['id']} {', '.join(changed) or r['problem'] or new['problem']}")
        if (r["status"] == "not_found" and not r["evidence"]) or r["pdf_page"] not in text[bank] or not r["evidence"]:
            continue  # a missing page or proof is reported by its own check below
        if (bank, r["pdf_page"]) in IMAGE_PAGES:
            image_rows.append(r)  # no text on this page to compare with
            continue
        # a second proof that does not use the positions: the words of the evidence are on the pages it names
        on_page = squash(" ".join([text[bank][r["pdf_page"]]] + [text[bank][int(n)] for n in re.findall(
            r"PDF page (\d+)", (r["condition_note"] or "") + (r["review_note"] or "") + (r["evidence"] or "")) if int(n) in text[bank]]))
        gone = [w for w in re.sub(r"\[PDF page \d+\]", "", clean(r["evidence"])).split() if squash(w) not in on_page]
        if gone:
            lost.append(f"#{r['id']} p{r['pdf_page']} {gone}")
    whole = squash(" ".join(text[bank].values()))
    quoted += [f"#{r['id']}" for r in mine for q in re.findall(r"(?<!\w)['\"]([^'\"]{6,})['\"](?!\w)", r["condition_note"] or "")
               if squash(q) not in whole and q not in CARD_SERVICES + UPKEEP_SERVICES]
    for page in sorted({r["pdf_page"] for r in mine if r["pdf_page"]}):
        number = page - BANKS[bank]["offset"]
        if PRINTED_BY_EYE.get((bank, page)) != number and not re.search(rf"(?<!\d)0?{number}(?!\d)", text[bank][page]):
            printed.append(f"{bank} PDF page {page}: no {number}")
show(not bad, "Every row is the one that the PDF gives again", "; ".join(bad[:20]))
show(not lost, "The words of every evidence are on its page", "; ".join(lost[:20]))
show([(r["bank_code"], r["bank_product_name"], r["service_name"], fee_of(r)) for r in image_rows] == [("MCB", "MCB Teenager Account", SMS, "135"), ("MCB", "MCB Teenager Account", ANNUAL, "1750"),
      ("MCB", "MCB Teenager Account", ISSUE, "free"), ("MCB", "MCB Teenager Account", ANNUAL, "free"), ("MCB", "MCB Teenager Account", ISSUE, "free")],
     "Only the five agreed rows come from a page without text", str(len(image_rows)))
show(not quoted, "Quoted words in condition_note are in the PDF", ", ".join(quoted))
show(not printed, "The printed page number is on every page used", "; ".join(printed))
missing = {(r["bank_code"], r["product_line"], r["service_name"]) for r in rows if r["status"] == "not_found" and not r["account_type"]}
show(missing == set(SILENCE), f"not_found: only the {len(SILENCE)} fees that were searched", str(missing ^ set(SILENCE)))
loud = []
for (bank, line, service), (pattern, other) in SILENCE.items():
    span = [n for n in text[bank] if bank != "UBL" or (n >= 60) == (line == ISL)]
    loud += [f"{bank} {line} {service}: p{n} '{m[0]}'" for n in span if n not in other
             for m in [re.search(pattern, text[bank][n])] if m]
show(not loud, "The PDF is silent about every not_found fee", "; ".join(loud))

# 3. Rules
ids = lambda test: ", ".join(f"#{r['id']}" for r in rows if test(r))  # noqa: E731


def none(name, test):
    found = ids(test)
    show(not found, name, found[:600])


none("No charged row without a number", lambda r: r["status"] == "charged" and r["percent"] is None and r["fixed_amount"] is None)
none("No other row with a number", lambda r: r["status"] != "charged" and any(r[f] is not None for f in ("percent", *AMOUNTS)))
none("Every row except not_found has a page and proof", lambda r: r["status"] != "not_found" and not (r["pdf_page"] and r["evidence"]))
none("not_found says that it does not mean free", lambda r: r["status"] == "not_found" and "does not mean it is free" not in r["condition_note"])
none("Only agreed service names, in the right group", lambda r: r["service_name"] not in
     {"card": CARD_SERVICES, "upkeep": UPKEEP_SERVICES}.get(r["category_code"], []))
none("Card rows have a card, other rows have none", lambda r: (r["category_code"] == "card") != bool(r["card_name"] and r["card_type"]))
none("No credit card", lambda r: r["card_type"] == "credit" or re.search(r"(?i)credit card", f"{r['card_name']} {r['bank_product_name']}"))
none("Special rows: known account_type, a product, note starts 'Only for'", lambda r: r["account_type"] and not (
     r["account_type"] in OLD_ACCOUNTS | NEW_ACCOUNTS and r["bank_product_name"] and (r["condition_note"] or "").startswith("Only for")))
none("Every named_account row has the name of one product", lambda r: r["account_type"] == "named_account" and (
     not (r["bank_product_name"] or "").strip() or (re.search(r" / |, | and ", r["bank_product_name"]) and "other than" not in r["bank_product_name"])))
none("General rows have no product name and do not say 'Only for'", lambda r: not r["account_type"] and (
     r["bank_product_name"] or re.search(r"(?i)\bonly for (the )?(\w+ )*(account|accounts|customers|holders)\b", r["condition_note"] or "")))
costly = {(r["bank_code"], r["card_name"].replace(" (supplementary)", "")) for r in rows if r["service_name"] == LOW and not r["account_type"]}
none("A free card that costs a monthly fee below a balance shows this balance and the fee", lambda r: r["status"] == "free"
     and r["service_name"] in (ISSUE, ANNUAL, SUPP) and not r["account_type"] and (r["bank_code"], r["card_name"]) in costly
     and not (r["waiver_balance"] and re.search(r"^Free only with.*else Rs\. [\d,]+ per month", r["condition_note"] or "")))
none("General rows do not talk about a special account", lambda r: not r["account_type"] and r["status"] != "not_found" and re.search(
     SPECIAL_WORDS, re.sub(SPECIAL_OK, "", f"{r['card_name'] or ''} {r['condition_note'] or ''}")))
show({c[0] if isinstance(c, tuple) else c["code"] for c in NEW_ACCOUNT_TYPES} == NEW_ACCOUNTS, "New account codes are the five approved ones")
none("Tax note has a page and no rate", lambda r: r["tax_note"] and (re.search(r"\d\s*%", r["tax_note"]) or "PDF page" not in r["tax_note"]))
none("Free rows have no tax note", lambda r: r["status"] in ("free", "not_offered", "not_found") and r["tax_note"])
none("Stop payment is left for group 7", lambda r: re.search(r"(?i)stop payment", r["service_name"] + (r["evidence"] or "")))
none("filled_by is claude-code", lambda r: r["filled_by"] != "claude-code")
ticks = {r["is_checked"] for r in rows}
show(ticks == {False} or (ticks == {True} and bool(CHECK_NOTE)), "is_checked is the same in all rows, and if true, the file says how it was checked", str(ticks))
print(f"       is_checked = {sorted(ticks)}. {CHECK_NOTE or ''}")
twice = [k for k, n in Counter((r["bank_code"], r["product_line"], r["account_type"], r["bank_product_name"], r["service_name"], r["card_name"],
                                fee_of(r), r["condition_note"]) for r in rows).items() if n > 1]
show(not twice, "No duplicates", str(twice[:5]))
clash = defaultdict(set)
for r in rows:
    clash[r["bank_code"], r["product_line"], r["account_type"], r["bank_product_name"], r["service_name"], r["card_name"], r["currency"],
          r["condition_note"]].add(fee_of(r))
show(not any(len(v) > 1 for v in clash.values()), "Two fees for the same thing always have a different condition",
     str([k for k, v in clash.items() if len(v) > 1][:5]))
show([r["id"] for r in rows] == list(range(1, len(rows) + 1)), "ids run from 1 without a gap")
with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
    show(list(csv.DictReader(f)) == [{c: "" if r[c] is None else str(r[c]) for c in COLUMNS} for r in rows], "CSV is the same as JSON")

print()
for bank in BANKS:
    n = Counter(r["category_code"] for r in rows if r["bank_code"] == bank)
    print(f"{bank:<7} card {n['card']:>4}   upkeep {n['upkeep']:>4}   together {sum(n.values()):>4}")
print(f"{len(rows)} rows, {fails} checks failed.")
sys.exit(1 if fails else 0)
