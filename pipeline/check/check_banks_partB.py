"""Checks data/extracted/structured_banks_partB.json (groups transfer_atm and penalty) against facts read by hand
from the PDF pages. No database, no API.

    python -m pipeline.check.check_banks_partB
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict

from pipeline.extract.extract_banks_partA import AMOUNTS, BANKS, COLUMNS, CON, ISL, OUT, clean, open_pages, squash
from pipeline.extract.extract_banks_partB import CSV_FILE, JSON_FILE, build
from pipeline.rows.banks_partB_rows import (AGENT_IN, AGENT_OUT, AGENT_SEND, ASK_OTHER, ASK_OWN, ATM_OTHER, ATM_OWN, BIO, BOUNCE, BOUNCE_COUNTER, BOUNCE_OUT,
                                            CDM, CHEQUE, CLEAR_CITY, CLEAR_FCY, CLEAR_SAME, CNIC_APP, CNIC_BRANCH, DECLINED, DEPOSIT, DRAFT, FAILED,
                                            IBFT_APP, IBFT_ATM, IBFT_BRANCH, LATE_LOCKER, MINI, MOVE_SERVICES, OWN_APP, OWN_ATM, OWN_BRANCH, OWN_PHONE,
                                            PENALTY_SERVICES, PO, PO_CANCEL, PO_COPY, PO_SEND, RAAST_APP, RAAST_ATM, RAAST_BRANCH, RTGS, SLIP_OTHER,
                                            SLIP_OWN, STOP, STOP_PO, WITHDRAW)

ACCOUNTS = {"branchless", "asaan", "sohni_dharti", "freelancer", "roshan_digital", "nran", "roshan_business", "premium", "salary",
            "senior_citizen", "women", "youth", "business", "named_account"}
# Fixed by hand after reading the PDF: id -> set of fields that no longer have the value of the program
HAND_FIXED = {}

# ---------------------------------------------------------------- facts, typed by hand from the PDF pages
# "service+service: fee fee; ...". A fee: 35 (Rupees), USD_5, 0.1%, free, no (not offered), none (not found).
# ">500" = at least, "<200" = at most, "@50000" = waiver_balance, "x3" = three rows with this fee.
SHORT = {"atm": ATM_OWN, "1link": ATM_OTHER, "ask": ASK_OWN, "ask1link": ASK_OTHER, "slip": SLIP_OWN, "slip1link": SLIP_OTHER, "mini": MINI,
         "bio": BIO, "cdm": CDM, "own": OWN_BRANCH, "ownapp": OWN_APP, "ownatm": OWN_ATM, "ownphone": OWN_PHONE, "ibft": IBFT_BRANCH,
         "ibftapp": IBFT_APP, "ibftatm": IBFT_ATM, "raast": RAAST_BRANCH, "raastapp": RAAST_APP, "raastatm": RAAST_ATM, "rtgs": RTGS,
         "cnic": CNIC_BRANCH, "cnicapp": CNIC_APP, "in": DEPOSIT, "out": WITHDRAW, "cheque": CHEQUE, "po": PO, "cancel": PO_CANCEL,
         "copy": PO_COPY, "send": PO_SEND, "draft": DRAFT, "city": CLEAR_CITY, "same": CLEAR_SAME, "fcy": CLEAR_FCY, "agentin": AGENT_IN,
         "agentout": AGENT_OUT, "agentsend": AGENT_SEND, "stop": STOP, "stoppo": STOP_PO, "bounce": BOUNCE, "counter": BOUNCE_COUNTER,
         "back": BOUNCE_OUT, "declined": DECLINED, "late": LATE_LOCKER, "failed": FAILED}

UBL_BOTH = ("po: freex2; in+out+cheque: free; own: freex2; city+same: free; ibft: 200; ibftapp+ibftatm: 0.1%<200; raastapp+raastatm: free; "
            "1link: 35; atm: free; ask1link: 4.67; declined: 7 100; ownatm+bio: free; slip: 4; slip1link: 4.67; fcy+rtgs: free; "
            "stop+stoppo: 600 USD_10 GBP_6 EUR_7 AED_35 SAR_35; bounce: 1000 USD_5 GBP_3 EUR_4 AED_20 SAR_20; counter+failed: none; ")
FCY_TENTH = "USD_0.1%>5 GBP_0.1%>3 EUR_0.1%>4 CNY_0.1%>20"
GENERAL = {
    ("MEEZAN", ISL):
        "atm: free; 1link: 35; ask1link: 4.67; slip: 4.67x2; slip1link: 4.67; declined: 99; ibftapp+ibftatm: 0.1%<200; bio: 20x2 75; cnicapp: 100; "
        "bounce+counter: 625; fcy: free; same: 500; city: 300; stop: 300 600; rtgs: freex2; draft: 200 0.1%>500; po: free; cancel: 375; "
        "stoppo: 375x2; copy: 300; own+ownapp+ibft+raastapp+in+out+late+failed: none",
    ("MCB", CON):
        "po: 600 975 0.2%>975<10000 0.5%<25; copy: 500 1000; cancel: 500 650; in+out+own: free; cheque: freex2; stop: 700; late: 250 400 600; "
        "bounce: 800; counter: free; same: 319; city: 319; fcy: 639; back: 491 319 639; rtgs: 220; raast+raastatm+raastapp: free; 1link: 35; "
        "ask1link: 4.67; slip+slip1link: 4.67; ibftatm+ibftapp: 0.1%<200; mini: 5; bio: 18; cnicapp: 45 90 130 170 225 260 300 350 400 490; "
        "atm+ownapp+ibft+declined+failed: none",
    ("UBL", CON): UBL_BOTH + "cancel+copy+ownapp: free; late: 10%",
    ("UBL", ISL): UBL_BOTH + "cancel: free 750; back: free; ownapp+copy+late: none",
    ("ABL", CON):
        "po: 500 900 0.2%>1500 0.5%<25 free@250000 free@500000 free@750000; cancel: 500 600 0.5%<25 free@250000 free@500000 free@750000; "
        "copy: 500 600 0.5%<25 free@250000 free@500000 free@750000; rtgs: freex2; out: freex4 20 500 0.12%<3000 USD_5 GBP_3 EUR_4 JPY_400; "
        "in: freex4 600 0.12%<3000 USD_5 GBP_3 EUR_4 JPY_400; own: freex4 0.1%>600<3000 USD_3 GBP_2 EUR_2 JPY_300; "
        "cheque: free 0.1%>300<1000 0.1%>600<3000 free@250000 free@500000 free@750000; raast+raastapp: free; cnic: 250; cnicapp: 200; "
        "fcy: 550 USD_5; back: 650 USD_6; late: 10%x2; atm+ask+ownatm+ownapp+counter: free; 1link: 35; ask1link: 5.29; ibftatm+ibftapp: 0.1%<200; bio: 15; "
        "slip+slip1link: 4.67; declined: 90; ownphone: 50x2; stop: 750 1200 USD_10; failed: 200; bounce: 1000 1300 USD_5; same: 625 800; "
        "city: 625 800 0.25%>300<5000 0.25%>500<10000; ibft: none",
    ("HBL", CON):
        f"po: 750@50000 0.5%<25; cancel+copy: 750; send: 250; in: freex3 625 {FCY_TENTH}; out: 100 560 0.18% freex2 {FCY_TENTH}; "
        f"cheque: freex2 400; own: freex2 {FCY_TENTH}; ibft+ibftatm+ibftapp: 0.1%<200; rtgs: freex2; fcy+city: 350; same+back: 500; late: 10%; "
        "stop: 1000 USD_15; bounce: 1000 USD_6; counter: 575; atm+ask+ownatm+cdm+ownphone+ownapp: free; 1link: 35; slip: 3.13; "
        "slip1link+ask1link: 4.67; mini: 5; bio: 15; raastapp+declined+failed: none"}

WORKS = "in+out+own+city+1link+po: free"
FREE7 = "in+out+own+po+cancel+city+copy: free"
PRIVILEGE = "stop+po+in+out+own+same+cancel: 1@2000000"
SPECIAL = {
    ("MEEZAN", ISL, "premium", "Meezan Premium Banking"): "cancel+city+same+bounce+counter+stop: free@3000000",
    ("MEEZAN", ISL, "named_account", "Meezan Plus Account"): "city+stop+cancel: free@200000",
    ("MEEZAN", ISL, "named_account", "Meezan Smart"): "bio: 10",
    ("MCB", CON, "salary", "MCB Salary Club Current Account"): "in+out+own+po: free",
    ("MCB", CON, "salary", "MCB Salary Club Savings Account"): "in+out+own+po: free",
    ("MCB", CON, "salary", "MCB Works Basic Current"): "in+out+own+city: free",
    ("MCB", CON, "salary", "MCB Works Classic Current"): WORKS,
    ("MCB", CON, "salary", "MCB Works Classic Plus Current"): WORKS,
    ("MCB", CON, "salary", "MCB Works Premium Current"): WORKS,
    ("MCB", CON, "business", "MCB Smart Business Account"): "in+out+own+po+cancel: free",
    ("MCB", CON, "named_account", "MCB Nayab Savings Account"): "in+out+own+po: free",
    ("MCB", CON, "named_account", "MCB Nayab Current Account"): "in+out+own: free; po: free free@100000 free@1000000",
    ("MCB", CON, "freelancer", "MCB Freelancer Pak Rupee Current Account"): "in+out+own+po: free",
    ("MCB", CON, "freelancer", "MCB Freelancer Pak Rupee Savings Account"): "in+out+own+po: free",
    ("MCB", CON, "sohni_dharti", "MCB Sohni Dharti Remittance Current Account"): "out+own+po: free",
    ("MCB", CON, "senior_citizen", "MCB Pensioners Account"): "in+out+own: free; po: 300 487.5 0.1%>487.5<5000",
    ("MCB", CON, "senior_citizen", "MCB Senior Citizens Account"): "in+out+own: free; po: 300 487.5 0.1%>487.5<5000",
    ("MCB", CON, "roshan_digital", "MCB Roshan Digital Account"): "ibftapp+ibftatm+ibft+city+out+own+cheque+po: free",
    ("MCB", CON, "asaan", "MCB Direct Asaan Digital Accounts"): "in+out+own: free",
    ("MCB", CON, "youth", "MCB Young Current Account"): "in+out+own+po: free",
    ("MCB", CON, "youth", "MCB Young Savings Account"): "in+out+own+po: free",
    ("MCB", CON, "premium", "MCB Privilege Banking"): PRIVILEGE,
    ("MCB", CON, "named_account", "MCB Motherland Accounts"): "in+out+own+po: 1",
    ("UBL", CON, "named_account", "UBL Mukammal Current Account"): FREE7,
    ("UBL", CON, "named_account", "UBL Digital Mukammal Account"): FREE7,
    ("UBL", CON, "freelancer", "UBL Freelancer Account"): "in+out+own: free; 1link+ibftapp: free@50000",
    ("UBL", CON, "sohni_dharti", "UBL Sohni Dharti Remittance Current Account"): "in+out+own+po+cancel+copy: free",
    ("UBL", CON, "business", "UBL Business Partner"): "in+out+own+po+cancel+city+copy: free@250000",
    ("UBL", CON, "business", "UBL Business Partner Plus"): FREE7,
    ("UBL", CON, "named_account", "UBL Good Citizen Account (tax filers)"): FREE7 + "; cheque: free",
    ("UBL", CON, "senior_citizen", "UBL Pensioner Current Account"): FREE7,
    ("UBL", CON, "premium", "UBL Signature Priority Banking"):
        "po+cancel+in+cheque+own+out+city+stop+1link+stoppo+back+ibftapp+ibftatm+ibft+same+fcy: free@3000000",
    ("UBL", CON, "salary", "UBL @ Work Current Account (salary below PKR 25,000)"): "in+out+own: freex2",
    ("UBL", CON, "salary", "UBL @ Work Current Plus Account (salary PKR 25,000 or more)"): "in+out+own: freex2; po+copy+1link+ibftapp+ibftatm: free",
    ("UBL", CON, "salary", "UBL @ Work Saving Account (salary PKR 25,000 or more)"): "in+out+own: free",
    ("UBL", CON, "branchless", "UBL Omni Wallet"):
        "ownapp: freex2; agentsend: freex2 90x2 100 120 130 140 150 170 190 225; ownatm+own+ibftapp+ibftatm+atm+ask+cdm: free; 1link: 23.44; "
        "declined: 5 2.5 3.13; agentin: 0.5%<100 50 70x6 80 130 150x5 170 185 250x2 500 200 300 100x4; agentout: 100 125 150 200",
    ("UBL", ISL, "named_account", "UBL Ameen Mukammal Account"): "in+out+own+po+cancel+city+copy: free@50000",
    ("UBL", ISL, "business", "UBL Ameen Business Accounts (AFIDA, APA, ABA, AIA)"): FREE7,
    ("UBL", ISL, "senior_citizen", "UBL Ameen Pensioner Account"): "in+out+own+po+cancel+copy: free",
    ("UBL", ISL, "freelancer", "UBL Ameen Freelancer Account"): "ibftapp+1link: free@50000",
    ("UBL", ISL, "sohni_dharti", "UBL Ameen Sohni Dharti Remittance Account"): "in+out+own+po+cancel+copy: free@50000",
    ("UBL", ISL, "named_account", "UBL Ameen Good Citizen Account"):
        "in+out+own+po+cancel+city+copy: free@50000; ibftapp: 0.05%<100@50000 free@500000; 1link: free@500000",
    ("UBL", ISL, "salary", "UBL Ameen @ Work UBL Ameen Employee Banking Account"): "in+out+own+po+cancel+copy+1link+ibftapp+ibftatm+ibft: free",
    ("UBL", ISL, "premium", "UBL Ameen Signature Priority Banking"):
        "po+cancel+in+cheque+own+out+city+stop+stoppo+back+ibftapp+ibftatm+ibft+same+fcy+atm+1link: free",
    ("ABL", CON, "roshan_digital", "Allied Roshan Digital Account / Simplified-Low Income RDA"): "ibftapp+ibftatm: free",
    ("ABL", CON, "roshan_business", "Allied NRP Business Value Account / Foreign Currency Business Value Account"): "ibftapp+ibftatm: free",
    ("ABL", CON, "named_account", "Allied Basic Banking Account"): "atm: free",
    ("ABL", CON, "business", "Allied Business Account"): "in+out+own: free; cheque+po+cancel+copy+city: free@25000",
    ("ABL", CON, "salary", "Allied Salary Management Account (Current)"): "in+out+own+ibftapp: free",
    ("ABL", CON, "named_account", "Allied Express Account"): "in: no; out+own: free",
    ("ABL", CON, "youth", "Allied Youth / Youth Asaan Account"): "in+out+own: free@10000 free@50000",
    ("ABL", CON, "senior_citizen", "Allied Senior Citizen Current Account"): "in+out+own: free@50000",
    ("ABL", CON, "senior_citizen", "Allied Senior Citizen Saving Account"): "in+out+own: free@100000",
    ("ABL", CON, "freelancer", "Allied Freelancer Account"): "in+out+own: free",
    ("ABL", CON, "women", "Allied Khanum Current Account"): "in+out+own: free",
    ("HBL", CON, "named_account", "HBL Freedom Account"): "po+cancel+in+out+cheque+ibft+ibftatm+ibftapp+city+stop+bounce: free@50000",
    ("HBL", CON, "named_account", "HBL Haryali Account"): "po: free@50000; cancel+in+out+cheque+city: free",
    ("HBL", CON, "named_account", "HBL ReadyCash"): "in+out+cheque+city: free",
    ("HBL", CON, "women", "HBL Nisa Plus Current Account"): "po+cancel+stop: free",
    ("HBL", CON, "salary", "HBL @Work Account"): "po+in+out+cheque+own+ibft+ibftatm+ibftapp+1link: free",
    ("HBL", CON, "senior_citizen", "HBL accounts of senior citizens"): "out: free",
    ("HBL", CON, "youth", "HBL student accounts"): "out: free",
    ("HBL", CON, "business", "HBL Pay Business Banking"): "rtgs: 50; ownapp: 20; ibftapp: 75",
    ("HBL", CON, "premium", "HBL Prestige"):
        "ownapp+po+cancel+copy+send+in+out+cheque+own+stop+bounce+counter+ibftapp+ibftatm+ibft+same+rtgs: free@5000000; late: 10%x2",
    ("HBL", CON, "premium", "HBL Premium"): "in+out+po: free@2000000",
    ("HBL", CON, "premium", "HBL Preferred"): "in+out+po: free@500000",
    ("HBL", CON, "senior_citizen", "HBL Konnect Pension account"): "agentout+agentin+agentsend+ownapp+atm: free",
    ("HBL", CON, "branchless", "HBL Konnect"):
        "agentsend: 10 30 60 78 96 108 126 144 156 186 204; agentout: 5 10 17 38 64 91 112 133 200 280 310 343 448 553; "
        "agentin: 30x2 35 48 55 65 70 120 150 180 210 240 270 0.5%; ownapp: freex2; ibftapp: 0.1%<200; atm: 12 25 40 50 60 75 90 100 125 150; "
        "1link: 35; slip+ask: 3.13; slip1link+ask1link: 4.67; bio: 15; raastapp: free",
}

# Tables with one fee for each amount: first amount, then "last amount=fee" of every line. (bank, page, service, words of the note)
SLABS = {
    ("MCB", 25, CNIC_APP, "sent with MCB Live"): "1 1000=45 2500=90 4000=130 6000=170 8000=225 10000=260 13000=300 16000=350 20000=400 25000=490",
    ("UBL", 37, AGENT_IN, "table 2"): "1 1000=50 | 10001 20000=70 25000=80 50000=130 70000=150 100000=170 250000=185 400000=250 500000=500",
    ("UBL", 37, AGENT_IN, "table 4"): "1 25000=150 100000=200 200000=250 300000=300",
    ("UBL", 37, AGENT_SEND, "From a person to an account"):
        "1 1000=90 2500=90 4000=100 6000=120 8000=130 10000=140 13000=150 15000=170 20000=190 25000=225",
    ("UBL", 37, AGENT_OUT, "From the wallet"): "1 25000=100 40000=125 70000=150 100000=200",
    ("UBL", 37, AGENT_IN, "UBL Wiz Card"):
        "1 1000=70 2500=70 4000=70 6000=70 8000=70 10000=100 13000=100 15000=100 20000=100 25000=150 40000=150 60000=150",
    ("HBL", 23, AGENT_SEND, "account at another bank"):
        "1 1000=30 2500=60 4000=78 6000=96 8000=108 10000=126 13000=144 15000=156 20000=186 25000=204",
    ("HBL", 24, AGENT_OUT, "From the wallet"):
        "1 200=5 500=10 1000=17 2500=38 4000=64 6000=91 8000=112 10000=133 13000=200 20000=280 25000=310 30000=343 40000=448 100000=553",
    ("HBL", 24, AGENT_IN, "normal HBL account"):
        "1 1000=30 2500=30 4000=35 6000=48 8000=55 10000=65 13000=70 15000=120 20000=150 25000=180 30000=210 40000=240 50000=270",
    ("HBL", 25, ATM_OWN, "free monthly limit"): "1 500=12 1000=25 2500=40 4000=50 6000=60 8000=75 10000=90 13000=100 16000=125 20000=150",
}

# condition_note must say this, so that the number is not misread. (bank, service, words of product, fee, pattern)
MUST_SAY = [
    ("MEEZAN", STOP, None, "300", r"one cheque"), ("MEEZAN", STOP, None, "600", r"more than one cheque"),
    ("MEEZAN", DRAFT, None, "0.1%>500", r"over Rs. 100,000"), ("MEEZAN", RTGS, None, None, r"suspended"),
    ("MEEZAN", BIO, None, "75", r"without a card"), ("MEEZAN", PO_CANCEL, "Premium", None, r"Rs. 3 million.*else the normal fee"),
    ("MCB", PO, None, "600", r"from the account"), ("MCB", PO, None, "975", r"in cash.*Up to Rs. 200,000"),
    ("MCB", PO, None, "0.5%<25", r"school.*whichever is less"), ("MCB", LATE_LOCKER, None, None, r"per month"),
    ("MCB", PO, "Salary Club Current", None, r"3 free per month.*Rs. 600"), ("MCB", PO, "Salary Club Savings", None, r"1 free per month.*Rs. 600"),
    ("MCB", PO, "Smart Business", None, r"5 free per month.*Rs. 600"), ("MCB", PO, "Sohni Dharti", None, r"2 free per month.*Rs. 600"),
    ("MCB", PO, "Freelancer Pak Rupee Current", None, r"2 free per month"), ("MCB", PO, "Freelancer Pak Rupee Savings", None, r"1 free per month"),
    ("MCB", PO, "Young Current", None, r"2 free per month"), ("MCB", PO, "Young Savings", None, r"1 free per month"),
    ("MCB", PO, "Nayab Current", "free@100000", r"100,000 to below 1,000,000: 10 per month, else 2"),
    ("MCB", STOP, "Privilege", "1@2000000", r"minimum of Rs. 1.*Rs. 2 million"),
    ("UBL", LATE_LOCKER, None, None, r"yearly locker rent.*30 days"), ("UBL", STOP, None, "600", r"account in PKR.*series of cheques"),
    ("UBL", ATM_OTHER, "UBL Freelancer", None, r"Rs. 50,000 or above, else Rs. 35"),
    ("UBL", ATM_OTHER, "Ameen Freelancer", None, r"Rs. 50,000 or above, else Rs. 35"),
    ("UBL", IBFT_APP, "Ameen Good Citizen", "free@500000", r"500,000 or above and only for tax filers, else"),
    ("UBL", IBFT_APP, "Ameen Good Citizen", "0.05%<100@50000", r"Free up to Rs. 25,000 per month.*50% discount.*only for tax filers"),
    *[("UBL", PO, f"Ameen {name}", None, r"Rs. 50,000 or above, else the normal fee, which is also free") for name in ("Mukammal", "Sohni", "Good Citizen")],
    ("UBL", PO, "UBL Business Partner", "free@250000", r"Rs. 250,000 or above: 5 per month, else"),
    ("UBL", BOUNCE_OUT, "Signature Priority", None, r"cheque that you wrote yourself"),
    ("ABL", PO, None, "500", r"Current account"), ("ABL", PO, None, "900", r"Saving account"),
    *[("ABL", s, None, f"free@{n}000", rf"^Free only with a monthly average balance of Rs. {n},000.*current account: {many}, else ")
      for s, two, four in ((CHEQUE, "2 per month", "4 per month"), (PO, "3 per month", "6 per month"), (PO_CANCEL, "1 per month", "2 per month"),
                           (PO_COPY, "1 per month", "2 per month")) for n, many in ((250, two), (500, four), (750, "no limit"))],
    ("MCB", CHEQUE, None, "free", r"MCB cheque between MCB branches.*PDF page 16|deposited for clearing at a remote branch.*PDF page 16"),
    *[("MCB", s, None, fee, r"Clearing of other banks' cheques through NIFT. MCB cheques between MCB branches are free \(PDF page 13\)")
      for s, fee in ((CLEAR_SAME, "319"), (CLEAR_CITY, "319"), (BOUNCE_OUT, "491"), (BOUNCE_OUT, "319"))],
    ("HBL", RTGS, "Pay Business", None, r"On the HBL Pay Business Banking platform"),
    ("ABL", STOP, None, "750", r"Current account"), ("ABL", STOP, None, "1200", r"Saving account"),
    ("ABL", BOUNCE, None, "1300", r"Saving account.*at fault"), ("ABL", FAILED, None, "200", r"customer made the error"),
    ("ABL", DEPOSIT, "Senior Citizen Saving", None, r"100,000: 2 per month, else the fee"), ("ABL", DEPOSIT, "Express", "no", r"Not Applicable"),
    ("HBL", PO, None, "750@50000", r"Conventional Current Account pays nothing.*50,000"), ("HBL", DEPOSIT, None, "625", r"another city"),
    ("HBL", WITHDRAW, None, "560", r"another city, up to Rs. 500,000"), ("HBL", WITHDRAW, None, "0.18%", r"another city, over Rs. 500,000"),
    ("HBL", WITHDRAW, "senior citizens", None, r"Within the city"), ("HBL", LATE_LOCKER, None, None, r"yearly locker rent.*30 days"),
    ("HBL", PO, "Prestige", None, r"Rs. 5 million.*else the normal fee"), ("HBL", RTGS, "Pay Business", None, r"On top of the State Bank charge"),
    ("HBL", AGENT_SEND, "Konnect", "30", r"Rs. 10 agent transfer charge is added"), ("HBL", ATM_OWN, "Konnect", None, r"Rs. 200,000.*Rs. 30,000|Only for HBL Konnect Pension account"),
]

# The PDF gives these fees without a channel. (bank, PDF page, words of product): services. No other row may say it.
NO_CHANNEL = "The PDF does not name the channel."
ALL_IBFT = [IBFT_APP, IBFT_ATM, IBFT_BRANCH]
UNNAMED = {
    ("MEEZAN", 15, ""): [IBFT_APP, IBFT_ATM, CNIC_APP], ("MEEZAN", 13, ""): [RTGS, RTGS], ("MCB", 17, ""): [RTGS, RAAST_BRANCH],
    ("MCB", 24, ""): [IBFT_ATM, RAAST_ATM], ("MCB", 21, "MCB Roshan Digital Account"): ALL_IBFT, ("UBL", 11, ""): [RTGS], ("UBL", 72, ""): [RTGS],
    ("UBL", 20, "UBL Signature Priority Banking"): ALL_IBFT, ("UBL", 77, "UBL Ameen @ Work UBL Ameen Employee Banking Account"): ALL_IBFT,
    ("UBL", 79, "UBL Ameen Signature Priority Banking"): ALL_IBFT, ("ABL", 1, ""): [RTGS], ("ABL", 2, ""): [RTGS],
    ("ABL", 14, "Allied Roshan Digital Account / Simplified-Low Income RDA"): [IBFT_APP, IBFT_ATM],
    ("ABL", 14, "Allied NRP Business Value Account / Foreign Currency Business Value Account"): [IBFT_APP, IBFT_ATM],
    ("ABL", 22, "Allied Salary Management Account (Current)"): [IBFT_APP], ("HBL", 8, ""): [RTGS, RTGS], ("HBL", 29, "HBL Prestige"): [*ALL_IBFT, RTGS],
    ("HBL", 25, "HBL Konnect"): [RAAST_APP],
}
# The PDF contradicts itself. (bank, pages of the rows, words of product, services or None = all, fee or None, number of rows,
# what every condition_note must say, words that must be on these PDF pages). No other row may say it.
ONLINE = (DEPOSIT, WITHDRAW, OWN_BRANCH)
PRIVILEGE = (r"PDF page 41 .*'Free Banking Facilities'.*Rs\. 1 per facility.*same page",)
CLASHES = [
    ("MCB", (16,), None, (CLEAR_FCY,), "639", 1, (r"Rs\. 639 on PDF page 16", r"up to Rs\. 300 .*PDF page 40"), {16: "639", 40: "Upto Rs. 300/- plus courier"}),
    ("MCB", (16,), None, (BOUNCE_OUT,), "639", 1, (r"Rs\. 639 on PDF page 16", r"up to Rs\. 450 .*PDF page 40"), {16: "639", 40: "Upto Rs. 450/- plus courier"}),
    ("MCB", (41,), "Privilege", None, None, 7, PRIVILEGE, {41: "Minimum Charges of Rs.1/-"}),
    ("MCB", (42,), "Motherland", ONLINE, None, 3, (r"Rs\. 1 per service on PDF page 42", r"free for all accounts on PDF page 13"), {42: "minimum charge for Rs. 1/-", 13: "Funds Transfer / MCB Cheques Free"}),
    ("UBL", (10,), None, (IBFT_APP,), None, 1, (r"0\.1% or Rs\. 200 above Rs\. 25,000 per month on PDF page 10", r"free from Rs\. 1 to 50,000 .*PDF page 38"), {10: "0.1% of the transaction amount", 38: "Inter Bank Fund Transfers 1 50,000 Free"}),
    ("UBL", (40,), None, (IBFT_ATM,), None, 1, (r"0\.1% or Rs\. 200 above Rs\. 25,000 per month on PDF pages 10 and 40", r"free from Rs\. 1 to 50,000 .*PDF page 38"), {40: "0.1% of transaction amount", 38: "USSD, Netbanking & ATM"}),
    ("UBL", (19, 20), "UBL Signature", None, None, 16, (r"PKR 3 million on PDF page 19", r"Rs\. 50,000 on PDF page 20"), {19: "PKR 3 Million Quarterly", 20: "balance of Rs.50,000 or above"}),
    ("UBL", (36,), "Omni", (IBFT_APP,), None, 1, (r"free from Rs\. 1 to 50,000 on PDF page 36", r"0\.1% or Rs\. 200 above Rs\. 25,000 .*PDF page 38"), {38: "Above Aggregate Monthly Limit (Rs. 25,000) 0.1%"}),
    ("UBL", (36,), "Omni", (IBFT_ATM,), None, 1, (r"free from Rs\. 1 to 50,000 on PDF page 36", r"0\.1% or Rs\. 200 above Rs\. 25,000 .*PDF pages 10 and 40"), {9: "ATM, Digital Application & NetBanking", 10: "Above Aggregate Monthly Limit", 40: "0.1% of transaction amount"}),
    ("UBL", (62, 63), None, (PO_CANCEL,), None, 2, (r"free on PDF page 62 .*pay order", r"Rs\. 750 on PDF page 63 .*PO"), {62: "Payorder", 63: "DD/MT/PO Cancellation Charges Rs. 750/-"}),
    ("UBL", (77,), "Good Citizen", (*ONLINE, PO, PO_CANCEL, PO_COPY), "free@50000", 6, (r"'No requirement'.*PDF page 77.*Rs\. 50,000 .*same page",), {77: "Balance Requirement No requirement"}),
    ("ABL", (23,), "Youth", ONLINE, "free@10000", 3, (r"Rs\. 10,000 on PDF page 23", r"free .*without a balance on PDF page 2"), {23: "Rs.10,000(18-25)", 2: "For Current Categories Account: Free"}),
    ("ABL", (23,), "Youth", ONLINE, "free@50000", 3, (r"Rs\. 50,000 on PDF page 23", r"free .*without a balance on PDF page 2"), {23: "Rs.50,000(26-35)", 2: "For Current Categories Account: Free"}),
    ("ABL", (24,), "Senior Citizen Current", ONLINE, None, 3, (r"Rs\. 50,000 on PDF page 24", r"free .*without a balance on PDF page 2"), {24: "Rs.50,000", 2: "For Current & IBG Categories Account: Free"}),
    *[("HBL", (23,), "Pay Business", (service,), fee, 1, (rf"Rs\. {fee} includes FED/ST .*PDF page 22", r"PDF page 23 says YES"), {22: "CHANNELS (Charges are inclusive of FED/ST)", 23: f"Rs. {fee}/-"})
      for service, fee in ((RTGS, "50"), (OWN_APP, "20"), (IBFT_APP, "75"))],
    ("HBL", (24,), "Konnect", (AGENT_IN,), "0.5%", 1, (r"0\.5% plus tax on PDF page 24", r"PDF page 23 .*include FED/ST"), {24: "0.5% of Deposit Amount plus tax", 23: "HBL Konnect (Charges are inclusive of FED/ST)"}),
    ("HBL", (25,), "Konnect", (ASK_OWN,), "3.13", 1, (r"Rs\. 3\.13 .*PDF page 25", r"PDF page 22 has it free"), {25: "Balance Inquiry - HBL Konnect Wallet Account NIL", 22: "HBL Card on HBL ATMs Nil"}),
]
# UBL PDF page 37 has two tables with one title: (table, first amount of the row): (own fee, fees of the other table for the same amounts)
TWO_TABLES = {
    (2, 1): (50, [150]), (2, 10001): (70, [150]), (2, 20001): (80, [150]), (2, 25001): (130, [200]), (2, 50001): (150, [200]), (2, 70001): (170, [200]),
    (2, 100001): (185, [250, 300]), (2, 250001): (250, [300]), (2, 400001): (500, []),
    (4, 1): (150, [50, 70, 80]), (4, 25001): (200, [130, 150, 170]), (4, 100001): (250, [185]), (4, 200001): (300, [185, 250]),
}
MISPRINTS = {("UBL", 37, AGENT_SEND, "150"): r"PDF page 37: the slab starts with '0 00\.'\. It is read as 10,001",
             ("UBL", 37, AGENT_OUT, "200"): r"PDF page 37: the slab starts with '70,0001'\. It is read as 70,001"}

# not_found needs silence: these words must not be on any page of that line. The pages in the list were read and are about something else.
IBFT = r"(?i)\bIBFT\b|inter.?bank funds?"
FAIL = r"(?i)\bfail|unsuccessful|un-?executed"
LATE = r"(?i)late (payment|fee|charge)"
OTHER_BRANCH = r"(?i)online (cash|deposit|withdraw)|(remote|other|any) branch|cash deposit"
SILENCE = {
    ("MEEZAN", ISL, OWN_BRANCH): (r"(?i)online (funds? )?transfer|inter.?branch|account to account", []),
    ("MEEZAN", ISL, OWN_APP): (r"(?i)online (funds? )?transfer|inter.?branch|account to account|within meezan", []),
    ("MEEZAN", ISL, IBFT_BRANCH): (IBFT, [15, 22]),  # 15 ADC services, 22 e-banking for companies
    ("MEEZAN", ISL, RAAST_APP): (r"(?i)raast", []),
    ("MEEZAN", ISL, DEPOSIT): (OTHER_BRANCH, []),
    ("MEEZAN", ISL, WITHDRAW): (OTHER_BRANCH, []),
    ("MEEZAN", ISL, LATE_LOCKER): (LATE, []),
    ("MEEZAN", ISL, FAILED): (FAIL, []),
    ("MCB", CON, ATM_OWN): (r"(?i)MCB ATM\b|on-us", [24, 25]),  # receipt fee; foreign card, mini statement, biometric
    ("MCB", CON, OWN_APP): (r"(?i)MCB (live|mobile)", [4, 15, 19, 25, 26]),  # contents; SMS; named accounts; IBFT and CNIC; credit card
    ("MCB", CON, IBFT_BRANCH): (IBFT, [17, 21, 24, 25, 42]),  # Raast; Roshan; ATM; app; staff
    ("MCB", CON, DECLINED): (r"(?i)declin|reject", [24]),  # international only
    ("MCB", CON, FAILED): (FAIL, []),
    ("UBL", CON, BOUNCE_COUNTER): (r"(?i)counter", [12, 14, 15, 22, 25]),  # cash deposit of named accounts; guarantees
    ("UBL", CON, FAILED): (FAIL, [20, 34]),  # Signature balance; share offers
    ("UBL", ISL, OWN_APP): (r"(?i)account to account|UBL to UBL|funds? transfer", [62, 63, 72, 76, 77, 79, 82, 89]),  # branch, RTGS, IBFT, Signature at a branch, ATM, abroad
    ("UBL", ISL, PO_COPY): (r"(?i)duplicate.{0,14}cashier|cashier.{0,60}duplicate", [62, 74, 75, 76, 77]),  # 62 has no charge; named accounts
    ("UBL", ISL, BOUNCE_COUNTER): (r"(?i)counter", [67, 75, 77]),  # guarantees; cash deposit of named accounts
    ("UBL", ISL, LATE_LOCKER): (LATE, []),
    ("UBL", ISL, FAILED): (FAIL, []),
    ("ABL", CON, IBFT_BRANCH): (IBFT, [2, 12, 13, 14, 22]),  # Raast; ATM; limits and myABL; Roshan; salary account
    ("HBL", CON, RAAST_APP): (r"(?i)raast", [21, 25]),  # shops; Konnect wallet
    ("HBL", CON, DECLINED): (r"(?i)declin|reject", [19]),  # dividend warrants
    ("HBL", CON, FAILED): (FAIL, [3, 14]),  # bills; loans
}
PRINTED_BY_EYE = {("MCB", 13): 11, ("MCB", 14): 12, ("MCB", 15): 13}  # a drawing and not text in the PDF, read on the page image
EYE = {("MCB", 21, "MCB Direct Asaan Digital Accounts", s) for s in (DEPOSIT, WITHDRAW, OWN_BRANCH)}  # the word NIL is a drawing
UP_TO = sorted([("MCB", 13, PO, "0.5%<25"), ("MCB", 16, BOUNCE, "800"), ("ABL", 1, PO, "0.5%<25"), ("ABL", 1, PO_CANCEL, "0.5%<25"),
                ("ABL", 1, PO_COPY, "0.5%<25"), ("HBL", 8, IBFT_BRANCH, "0.1%<200"), ("HBL", 22, IBFT_ATM, "0.1%<200"),
                ("HBL", 23, IBFT_APP, "0.1%<200"), ("HBL", 25, IBFT_APP, "0.1%<200")])
# One PDF line can give a fee in two groups. These lines were read; the fee is the same in Pakistan and abroad, or for a cheque and a draft.
SHARED = {("MEEZAN", 14, DECLINED), ("ABL", 12, DECLINED), ("UBL", 40, DECLINED), ("UBL", 82, DECLINED), ("ABL", 14, STOP), ("MEEZAN", 18, PO_CANCEL)}
SPECIAL_WORDS = (r"(?i)@ ?work|prestige|roshan|\bRDA\b|freelancer|sohni|\bNRAN\b|konnect|omni|senior|pension|student|teens|"
                 r"nisa|khanum|urooj|women|signature priority|privilege|nayab|mukammal|good citizen")

# ---------------------------------------------------------------- checks

if not JSON_FILE.exists():
    sys.exit("structured_banks_partB.json not found. Run extract_banks_partB.py first.")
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
        text = "" if r["currency"] == "PKR" else r["currency"] + "_"
        text += f"{num(r['percent'])}%" if r["percent"] is not None else num(r["fixed_amount"] or 0)
        text += "".join(f"{sign}{num(r[f])}" for f, sign in (("min_amount", ">"), ("max_amount", "<")) if r[f] is not None)
    else:
        text = {"free": "free", "at_actual": "actual", "not_offered": "no", "not_found": "none"}[r["status"]]
    return text + (f"@{num(r['waiver_balance'])}" if r["waiver_balance"] is not None else "")


def spread(text):
    """'in+out: free 35x2' -> {service: Counter}"""
    out = {}
    for part in filter(str.strip, text.split(";")):
        names, _, fees = part.partition(":")
        wanted = Counter()
        for fee in fees.split():
            many = re.search(r"x(\d+)$", fee)
            wanted[fee[:many.start()] if many else fee] += int(many[1]) if many else 1
        for name in names.strip().split("+"):
            assert SHORT[name] not in out, f"{name} is written twice"
            out[SHORT[name]] = wanted
    return out


def differ(want, got):
    return "; ".join(f"{k}: PDF {dict(want.get(k, {}))}, row {dict(got.get(k, {}))}" for k in {**want, **got} if want.get(k) != got.get(k))


general, special = defaultdict(lambda: defaultdict(Counter)), defaultdict(lambda: defaultdict(Counter))
for r in rows:
    line = r["bank_code"], r["product_line"]
    where = special[*line, r["account_type"], r["bank_product_name"]] if r["account_type"] else general[line]
    where[r["service_name"]][fee_of(r)] += 1

# 1. Facts
for line, text in GENERAL.items():
    want = spread(text)
    show(want == general[line], f"{line[0]} {line[1]}: {sum(n for c in want.values() for n in c.values())} general fees", differ(want, general[line]))
show(set(general) == set(GENERAL), "General rows only for the six bank lines")
for bank in BANKS:
    names = [k for k in {**SPECIAL, **special} if k[0] == bank]
    wrong = [f"{k[3]} ({k[2]}): {differ(spread(SPECIAL[k]) if k in SPECIAL else {}, special[k])}" for k in names
             if k not in SPECIAL or spread(SPECIAL[k]) != special[k]]
    show(not wrong, f"{bank}: fees of {len(names)} special accounts", " || ".join(wrong))
wrong = []
for (bank, page, service, words), text in SLABS.items():
    want, start = [], 0
    for word in text.split():
        last, _, fee = word.partition("=")
        if fee:
            want.append((start, int(last), fee))
            start = int(last) + 1
        elif word != "|":  # a gap that is in the PDF
            start = int(word)
    got = []
    for r in rows:
        slab = re.search(r"Rs\. ([\d,]+) to ([\d,]+)", r["condition_note"] or "")
        if slab and (r["bank_code"], r["pdf_page"], r["service_name"]) == (bank, page, service) and words in r["condition_note"]:
            ends = [int(n.replace(",", "")) for n in slab.groups()]
            got.append((*ends, fee_of(r)))
    if got != want:
        wrong.append(f"{bank} p{page} {service} ({words}): {set(want) ^ set(got) or 'other order'}")
show(not wrong, f"{len(SLABS)} tables by amount: every step has its own row, its limits and its fee", "; ".join(wrong))
mute = []
for bank, service, words, fee, pattern in MUST_SAY:
    hits = [r for r in rows if r["bank_code"] == bank and r["service_name"] == service and (fee is None or fee_of(r) == fee)
            and (words in (r["bank_product_name"] or "") if words else not r["account_type"]) and r["status"] != "not_found"]
    if not hits:
        mute.append(f"no row for {bank} {service} {words} {fee}")
    mute += [f"#{r['id']} {bank} {service} must say '{pattern}'" for r in hits if not re.search(pattern, r["condition_note"] or "", re.I | re.S)]
show(not mute, f"The {len(MUST_SAY)} important conditions are in condition_note", "; ".join(mute))
got = defaultdict(list)
for r in rows:
    if NO_CHANNEL in (r["condition_note"] or ""):
        got[r["bank_code"], r["pdf_page"], r["bank_product_name"] or ""].append(r["service_name"])
odd = [k for k in {**UNNAMED, **got} if sorted(UNNAMED.get(k, [])) != sorted(got.get(k, []))]
show(not odd, f"'{NO_CHANNEL}' is in the {sum(map(len, UNNAMED.values()))} rows without a channel and in no other", str(odd))
said, wrong = {r["id"] for r in rows if "The PDF contradicts itself:" in (r["condition_note"] or "")}, []
for bank, at, words, services, fee, count, patterns, _ in CLASHES:
    hits = [r for r in rows if r["bank_code"] == bank and r["pdf_page"] in at and (words in (r["bank_product_name"] or "") if words else not r["account_type"])
            and (services is None or r["service_name"] in services) and (fee is None or fee_of(r) == fee)]
    if len(hits) != count:
        wrong.append(f"{bank} p{at} {words}: {len(hits)} rows, not {count}")
    for r in hits:
        after = (r["condition_note"] or "").partition("The PDF contradicts itself:")[2]
        wrong += [f"#{r['id']} must say '{p}'" for p in patterns if not re.search(p, after)]
        said.discard(r["id"])
tables = {}
for r in rows:
    own = re.search(r"table ([24]), Rs\. ([\d,]+) to .*The PDF contradicts itself: PDF page 37 has Rs\. (\d+) in this table, but the other table (.*)", r["condition_note"] or "")
    if own and (r["bank_code"], r["pdf_page"], r["service_name"]) == ("UBL", 37, AGENT_IN):
        tables[int(own[1]), int(own[2].replace(",", ""))] = (int(own[3]), [int(n) for n in re.findall(r"Rs\. (\d+) for Rs\.", own[4])])
        if num(r["fixed_amount"]) != own[3]:
            wrong.append(f"#{r['id']} has another fee than its note")
        said.discard(r["id"])
if tables != TWO_TABLES:
    wrong.append(f"UBL p37: {[k for k in {**TWO_TABLES, **tables} if TWO_TABLES.get(k) != tables.get(k)]}")
show(not wrong and not said, f"The {sum(c[5] for c in CLASHES) + len(TWO_TABLES)} rows where the PDF contradicts itself say so, with both figures and pages, and no other",
     "; ".join(wrong + [f"#{i} is not in the list" for i in sorted(said)]))
found = {(r["bank_code"], r["pdf_page"], r["service_name"], fee_of(r)): r["condition_note"] for r in rows if "Printing error" in (r["condition_note"] or "")}
show(set(found) == set(MISPRINTS) and all(re.search(MISPRINTS[k], v) for k, v in found.items()), f"{len(MISPRINTS)} printing errors are explained", str(found))
# a second sum that does not use the program: list fee of the normal account, minus the discount, is the amount of the row
wrong, discounts = [], 0
LISTED = defaultdict(set)
for r in rows:
    if not r["account_type"] and r["status"] == "charged":
        LISTED[r["bank_code"], r["product_line"], r["service_name"]].add((r["pdf_page"], r["percent"], r["fixed_amount"], r["min_amount"], r["max_amount"]))
for r in rows:
    said = re.search(r"after a (\d+)% discount on the list fee of .*?\(PDF page (\d+)\)", r["condition_note"] or "")
    if said:
        discounts += 1
        full = tuple(None if r[f] is None else round(r[f] * 100 / (100 - int(said[1])), 6) for f in ("percent", "fixed_amount", "min_amount", "max_amount"))
        if (int(said[2]), *full) not in LISTED[r["bank_code"], r["product_line"], r["service_name"]]:
            wrong.append(f"#{r['id']}")
    elif r["status"] == "charged" and re.search(r"(?i)\d% (discount|waiver|waived)", f"{r['condition_note']} {r['evidence']}"):
        wrong.append(f"#{r['id']} has a discount but no list fee")
show(not wrong and discounts == 7, f"{discounts} discounts: the amount is the list fee minus the discount", ", ".join(wrong))
up = sorted((r["bank_code"], r["pdf_page"], r["service_name"], fee_of(r)) for r in rows if r["is_up_to"])
show(up == UP_TO, "'Up to' is marked on the fees that say so and on no other", str(set(up) ^ set(UP_TO)))

# 2. Proof in the PDF
IGNORE = {"id", "is_checked", "fix_note"}
bad, lost, printed, quoted, text = [], [], [], [], {}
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
        # a second proof that does not use the positions: the words of the evidence are on the pages it names
        on_page = squash(" ".join([text[bank][r["pdf_page"]]] + [text[bank][int(n)] for n in re.findall(
            r"PDF page (\d+)", (r["condition_note"] or "") + (r["review_note"] or "") + (r["evidence"] or "")) if int(n) in text[bank]]))
        words = re.sub(r"\[PDF page \d+\]|\[read on the page image\].*", "", clean(r["evidence"])).split()
        gone = [w for w in words if squash(w) not in on_page]
        if gone:
            lost.append(f"#{r['id']} p{r['pdf_page']} {gone}")
    whole = squash(" ".join(text[bank].values()))
    quoted += [f"#{r['id']}" for r in mine for q in re.findall(r"(?<!\w)['\"]([^'\"]{6,})['\"](?!\w)", r["condition_note"] or "") if squash(q) not in whole]
    for page in sorted({r["pdf_page"] for r in mine if r["pdf_page"]}):
        number = page - BANKS[bank]["offset"]
        if PRINTED_BY_EYE.get((bank, page)) != number and not re.search(rf"(?<!\d)0?{number}(?!\d)", text[bank][page]):
            printed.append(f"{bank} PDF page {page}: no {number}")
show(not bad, "Every row is the one that the PDF gives again", "; ".join(bad[:20]))
show(not lost, "The words of every evidence are on its page", "; ".join(lost[:20]))
eye = {(r["bank_code"], r["pdf_page"], r["bank_product_name"], r["service_name"]) for r in rows if "[read on the page image]" in (r["evidence"] or "")}
show(eye == EYE, f"Only {len(EYE)} rows use a word that is a drawing in the PDF", str(eye ^ EYE))
show(not quoted, "Quoted words in condition_note are in the PDF", ", ".join(quoted))
show(not printed, "The printed page number is on every page used", "; ".join(printed))
gone = [f"{c[0]} p{p}: {words}" for c in CLASHES for p, words in c[7].items() if squash(clean(words)) not in squash(text[c[0]][p])]
show(not gone, "The figures of every contradiction are on the PDF pages that it names", "; ".join(gone))
missing = {(r["bank_code"], r["product_line"], r["service_name"]) for r in rows if r["status"] == "not_found"}
show(missing == set(SILENCE), f"not_found: only the {len(SILENCE)} fees that were searched", str(missing ^ set(SILENCE)))
loud = []
for (bank, line, service), (pattern, other) in SILENCE.items():
    span = [n for n in text[bank] if bank != "UBL" or (n >= 60) == (line == ISL)]
    loud += [f"{bank} {line} {service}: p{n} '{m[0]}'" for n in span if n not in other for m in [re.search(pattern, text[bank][n])] if m]
show(not loud, "The PDF is silent about every not_found fee", "; ".join(loud))

# 3. Rules
ids = lambda test: ", ".join(f"#{r['id']}" for r in rows if test(r))  # noqa: E731


def none(name, test):
    found = ids(test)
    show(not found, name, found[:600])


def note(r):
    return r["condition_note"] or ""


none("No charged row without a number", lambda r: r["status"] == "charged" and (r["percent"] is None) == (r["fixed_amount"] is None))
none("No other row with a number", lambda r: r["status"] != "charged" and any(r[f] is not None for f in ("percent", *AMOUNTS)))
none("Every row except not_found has a page and proof", lambda r: r["status"] != "not_found" and not (r["pdf_page"] and r["evidence"]))
none("not_found is for normal accounts and says that it does not mean free",
     lambda r: r["status"] == "not_found" and (r["account_type"] or "does not mean it is free" not in note(r)))
none("Only agreed service names, in the right group", lambda r: r["service_name"] not in
     {"transfer_atm": MOVE_SERVICES, "penalty": PENALTY_SERVICES}.get(r["category_code"], []))
none("Every transfer names one channel (branch, app or internet, ATM, phone banking, agent)", lambda r: "transfer" in r["service_name"] and not re.search(
     r"(, (branch|app or internet|ATM|phone banking)|at an agent)$", r["service_name"]))
none("Card columns are empty", lambda r: r["card_name"] or r["card_type"])
none("Special rows: known account_type, a product, note starts 'Only for'", lambda r: r["account_type"] and not (
     r["account_type"] in ACCOUNTS and r["bank_product_name"] and note(r).startswith("Only for")))
none("Every named_account row has the name of one product", lambda r: r["account_type"] == "named_account" and (
     not (r["bank_product_name"] or "").strip() or re.search(r" / |, | and ", r["bank_product_name"])))
none("General rows have no product name and do not say 'Only for'", lambda r: not r["account_type"] and (
     r["bank_product_name"] or re.search(r"(?i)\bonly for (the )?(\w+ )*(account|accounts|customers|holders)\b", note(r))))
none("General rows do not talk about a special account", lambda r: not r["account_type"] and r["status"] != "not_found"
     and re.search(SPECIAL_WORDS, re.sub(r"(?i)not for [^.]*\.", "", note(r))))
none("Free with a balance: waiver_balance and 'Free only with ... else ...' always go together", lambda r: r["status"] == "free" and (
     (r["waiver_balance"] is not None) != bool(re.search(r"Free only with .*\belse\b", note(r)))))
none("A balance that takes away a fee is explained", lambda r: r["status"] != "free" and r["waiver_balance"] is not None and not re.search(
     r"(?i)pays nothing with|needs a|average balance", note(r)))
none("IBFT at 0.1%: at most Rs. 200, and the free Rs. 25,000 per month is in the note", lambda r: r["service_name"] in (IBFT_BRANCH, IBFT_APP, IBFT_ATM)
     and r["percent"] is not None and ("Free up to Rs. 25,000 per month." not in note(r) or r["max_amount"] != r["percent"] * 2000 or r["min_amount"] is not None))
none("A free number per month in the proof is also in the note", lambda r: any(
     not re.search(rf"\b{n}\b[^.]*per month", note(r)) for n in re.findall(r"(?i)Free \((\d+)/month\)$|(\d+) FREE (?:TRANSACTION )?PER MONTH", r["evidence"] or "")
     for n in n if n))
none("Tax note has a page and no rate", lambda r: r["tax_note"] and (re.search(r"\d\s*%", r["tax_note"]) or "PDF page" not in r["tax_note"]))
none("Free rows have no tax note", lambda r: r["status"] in ("free", "not_offered", "not_found") and r["tax_note"])
none("Charged rows say if tax is extra or included", lambda r: r["status"] == "charged" and not r["tax_note"])
none("filled_by is claude-code", lambda r: r["filled_by"] != "claude-code")
ticks = {r["is_checked"] for r in rows}
show(ticks == {False} or (ticks == {True} and bool(CHECK_NOTE)), "is_checked is the same in all rows, and if true, the file says how it was checked", str(ticks))
print(f"       is_checked = {sorted(ticks)}. {CHECK_NOTE or ''}")
twice = [k for k, n in Counter((r["bank_code"], r["product_line"], r["account_type"], r["bank_product_name"], r["service_name"],
                                fee_of(r), r["condition_note"]) for r in rows).items() if n > 1]
show(not twice, "No duplicates", str(twice[:5]))
clash = defaultdict(set)
for r in rows:
    clash[r["bank_code"], r["product_line"], r["account_type"], r["bank_product_name"], r["service_name"], r["currency"], r["condition_note"]].add(fee_of(r))
show(not any(len(v) > 1 for v in clash.values()), "Two fees for the same thing always have a different condition", str([k for k, v in clash.items() if len(v) > 1][:5]))

# 4. The loaded groups
loaded = {name: json.loads((OUT / f"structured_banks_{name}.json").read_text(encoding="utf-8"))["rows"] for name in ("g1", "g2", "partA")}
show([len(v) for v in loaded.values()] == [98, 124, 1188], "The loaded groups have 98, 124 and 1188 rows", str({k: len(v) for k, v in loaded.items()}))
again = {r["service_name"] for v in loaded.values() for r in v} & {r["service_name"] for r in rows}
show(not again, "No service of groups 1, 2 or Part A is used again", str(again))


def words_of(r):
    return set(re.findall(r"\w+", (r["evidence"] or r["original_text"] or "").lower()))


same = set()
for r in rows:
    for o in loaded["g1"] + loaded["g2"]:
        if all(r[f] == o[f] for f in ("bank_code", "pdf_page", "status", "percent", "fixed_amount", "currency")) and r["pdf_page"] and (
                r["account_type"] or None) == (o["account_type"] or None):
            a, b = words_of(r), words_of(o)
            if len(a & b) >= 0.8 * min(len(a), len(b)):
                same.add((r["bank_code"], r["pdf_page"], r["service_name"]))
show(same == SHARED, f"Only {len(SHARED)} PDF lines are also used in group 1 or 2, for another service", str(same ^ SHARED))

show([r["id"] for r in rows] == list(range(1, len(rows) + 1)), "ids run from 1 without a gap")
with CSV_FILE.open(encoding="utf-8-sig", newline="") as f:
    show(list(csv.DictReader(f)) == [{c: "" if r[c] is None else str(r[c]) for c in COLUMNS} for r in rows], "CSV is the same as JSON")

print()
for bank in BANKS:
    n = Counter(r["category_code"] for r in rows if r["bank_code"] == bank)
    print(f"{bank:<7} transfer_atm {n['transfer_atm']:>4}   penalty {n['penalty']:>4}   together {sum(n.values()):>4}")
print(f"{len(rows)} rows, {fails} checks failed.")
sys.exit(1 if fails else 0)
