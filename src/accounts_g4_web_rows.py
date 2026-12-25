"""Group 4, part B: what the bank websites say about the accounts of step 1 and part A. Read by hand from the pages, no LLM API.

These facts are kept apart from the PDF facts: they show the terms of the day in CHECKED, the PDFs are for January to June 2027, and the PDF
always wins. Only: who the account is for, the deposit or balance needed to open it, the limits of Asaan accounts, and three questions.
No fee amounts. The text of each quoted page is in data/raw_web (first line = address, second line = date). That folder is only on the PC of the
user, not in git, because it holds whole pages of the banks. The check needs it.

A row of WEB belongs to an account of the PDF files by "key". "web_name" = the name on the website, if one PDF account has several pages or
if only the website has the account. Each fact has a source: SAVED (page read by the program and saved), READ_BY_ME (page read by the user, who gave
the text) or SEARCH (web search, page not opened, so there are no words of the page). HBL, MCB and Allied refuse automated access: what
nobody has looked up for their accounts gets the status "not_opened", not "not_found".
"""
CHECKED = "2026-12-25"
SAVED, READ_BY_ME, SEARCH = "website", "website, read by me", "web search, page not opened"
ALLIED_LIST = "https://www.abl.com/personal/accounts/"
READ = {  # address: (bank, the words that the user read there)
    ALLIED_LIST: ("ABL", "Designed specifically for individuals who may not have formal income documentation, this account makes banking simple, accessible, and inclusive. With no minimum balance requirement "
                  "and zero service charges, it's the ideal solution for unbanked or underbanked individuals in Pakistan."),
}
ABL_ASAAN_PAGE, ABL_MINIMUM, ABL_COMPARED = "https://www.abl.com/personal/accounts/current/allied-asaan-account/", "https://www.abl.com/minimum-balance-pakistani-banks/", "https://www.abl.com/islamic/islamic-vs-conventional-banking/"
MCB_ASAAN_PAGE, HBL_ISLAMIC_PAGE = "https://www.mcb.com.pk/personal/deposit-accounts/current-deposit/mcb-asaan-account", "https://www.hbl.com/islamic/islamic-accounts/islamic-current/hbl-islamic-asaanaccount"
RULES = [  # of the user
    "No fee rows from websites. \"Zero service charges\" is only a claim of the bank. It does not mean that cards or cheque books are free.",
    "Where the website and the PDF differ, chat answers use the PDF.",
    "Web search facts are never shown in a chat answer, as long as nobody has opened the page.",
    "\"not checked, the site refused access\" is said with these words, never as \"not found\" or \"does not exist\".",
    "The Rs. 25,000 minimum balance of the Allied current account (website) is never shown in a chat answer.",
    "The \"not found\" rows of the PDF files stay as they are.",
    "HBL and Allied also have Islamic accounts, but their Islamic fee schedules are not in the data. Chat answers say \"Islamic fees for this bank are not in my data\", never that the bank has no Islamic account.",
]
SITES = {"HBL": "https://www.hbl.com/", "UBL": "https://www.ubldigital.com/", "MCB": "https://www.mcb.com.pk/", "ABL": "https://www.abl.com/", "MEEZAN": "https://www.meezanbank.com/"}
REFUSED = {  # bank: (what happened, pages for the user). The addresses are not checked, because the sites can not be opened by a program.
    "HBL": ("a bot check answers with error 403", ["https://www.hbl.com/personal/accounts", "https://www.hbl.com/personal/accounts/hbl-nisa/hbl-nisa-asaan-account",
                                                   "https://www.hbl.com/personal/accounts/hbl-nisa/hbl-nisa-plus-current-account", "https://www.hbl.com/personal/accounts/current/hbl-freelancer-digital-account",
                                                   "https://www.hbl.com/personal/accounts/hbl-digital-accounts/hbl-freelancer-account", HBL_ISLAMIC_PAGE]),
    "MCB": ("a bot check answers with error 403", ["https://www.mcb.com.pk/personal/deposit-accounts", "https://www.mcb.com.pk/personal/deposit-accounts/current-deposit",
                                                   MCB_ASAAN_PAGE, "https://www.mcb.com.pk/personal/deposit-accounts/savings-deposit/fun-club-banking-for-kids",
                                                   "https://www.mcb.com.pk/privilege/privilege-deposit-accounts/privilege-current-deposit/mcb-salary-club-current-account",
                                                   "https://www.mcb.com.pk/assets/documents/K16-NCB-Nayab-Current-and-MCB-Nayab-Savings-Account.pdf"]),
    "ABL": ("a bot check answers with error 403", [ABL_ASAAN_PAGE, ABL_MINIMUM, ABL_COMPARED, "https://www.abl.com/personal-banking/everyday-accounts/khanum-asaan-account/",
                                                   "https://www.abl.com/personal/accounts/allied-khanum-services/",
                                                   "https://www.abl.com/wp-content/uploads/2025/08/Deposit-Products-Mapping-%E2%80%93-Conventional-vs.-Islamic.pdf"]),
}
CLOSED = ["https://www.ubldigital.com/portals/0/Pdf/Employee-Banking-Account-T&Cs-(Conventional).pdf", "https://www.ubldigital.com/portals/0/Pdf/Employee-Banking-Account-T&Cs-(UBL-Ameen).pdf",
          "https://www.ubldigital.com/portals/0/pdf/Key-Fact-Statements-Conventional-Banking.xlsx", "https://www.ubldigital.com/portals/0/pdf/Key-Fact-Statement-Ameen-Banking.xlsx"]

WEB = {}  # key: [row]
ONLY_WEB = [{"key": "hbl_islamic_asaan", "bank": "HBL", "line": "islamic", "type": "asaan", "name": "HBL Islamic Asaan Current Account"}]  # accounts that no PDF file has


def _row(kind, status, text, page=None, quote=(), web_name=None, source=SAVED):
    """page = the name of a saved page, or an address. for_chat = False: only for the review, a chat answer must never show it"""
    return {"kind": kind, "status": status, "text": text, "page": page, "quote": list(quote), "web_name": web_name, "for_chat": True, "source": READ_BY_ME if page in READ else source}


def searched(kind, address, text, name=None):
    return {**_row(kind, "found", text, address, (), name, SEARCH), "for_chat": False}


def who(page, text, *quote, name=None):
    return _row("who_for", "found", text, page, quote, name)


def opens(page, text, *quote, name=None):
    return _row("open", "found", text, page, quote, name)


def limit(page, text, *quote, name=None):
    return _row("limit", "found", text, page, quote, name)


def missing(kind, why, name=None):
    return _row(kind, "not_found", f"not found{f': {why}' if why else ''}", None, (), name)


def web(key, *rows):
    WEB[key] = list(rows)


def same(rows, name):
    """The same words for another account that the page names too"""
    return [{**r, "web_name": name} for r in rows]


# ---------- UBL, conventional ----------
ONLINE = "ubl-open-a-bank-account-online"
NEW = "Only for new customers of the bank."
MUKAMMAL, DIGITAL_MUKAMMAL = "UBL Mukammal Current Account", "UBL Digital Mukammal Account"
web("ubl_current", who("ubl-ubl-mukammal-current-account", "All individuals and all entities.", "All Individuals", "All Entities", name=MUKAMMAL),
    missing("open", "the page names no opening deposit", MUKAMMAL),
    who(ONLINE, "Residents of Pakistan with a valid CNIC. Proof of occupation and of income is needed.", "No Limits on Balance or Transactions Eligibility Pakistan Residents with Valid CNIC Documents Required Valid ID Document (CNIC) Proof of Occupation Proof of Income", name=DIGITAL_MUKAMMAL),
    opens(ONLINE, "No minimum balance. The page does not name an opening deposit.", "completely digitally. Product Features No Minimum Balance Requirement", name=DIGITAL_MUKAMMAL))
web("ubl_saving", missing("who_for", "the page does not say it"), missing("open", "the page names no deposit or balance"))
ASAAN, ASAAN_DIGITAL, SMART = "ubl-ubl-asaan-account", "ubl-ubl-asaan-digital-account", "ubl-ubl-smart-account"
BOTH_DIGITAL = [
    who(ASAAN_DIGITAL, f"Resident Pakistanis of 18 years or more with a valid CNIC. {NEW}", "All Pakistani individuals, aged 18+.", "Resident Pakistanis with a valid CNIC can request to open UBL Asaan Digital Account.",
        "No, you need to be a new customer to be eligible to apply for this account.", "You can apply for a Conventional or Islamic Current account using this service."),
    opens(ASAAN_DIGITAL, "No initial deposit and no minimum balance.", "No Initial Deposit", "No Minimum Balance"),
    limit(ASAAN_DIGITAL, "Highest balance: the page says PKR 3 million in one place and PKR 1,000,000 in another, see \"Conflicts\". Debit per month: PKR 1,000,000.", "Maximum balance limit of PKR 3 Million",
          "A maximum credit balance limit of PKR 1,000,000 is allowed for Asaan Digital Account.", "Monthly debit limit of PKR 1,000,000 is allowed for Asaan Digital Account.")]
BOTH_SMART = [
    who(SMART, "Resident Pakistanis of 18 years or more with a valid CNIC and a mobile number that is registered to it. Not for people who already have a UBL account. One account per person.",
        "All Pakistani residents, aged 18 and over are eligible to open a Smart Account.", "No, you cannot open a UBL Smart Account if you already have an account with UBL.", "No, you can only have a single UBL Smart Account.",
        "You can apply for a Conventional or an Islamic variant of the UBL Smart Account."),
    opens(SMART, "No initial deposit and no minimum balance.", "No initial deposit", "No minimum balance"),
    limit(SMART, "Highest balance PKR 3,000,000, debit per month PKR 1,000,000.", "The maximum credit balance limit is PKR 3,000,000.", "The monthly debit limit is PKR 1,000,000.")]
web("ubl_asaan", who(ASAAN, "Resident individuals with Pakistani nationality only. One Asaan account per CNIC, single or joint. Not for people who already have a UBL account.",
                     "UBL Asaan Accounts are meant for resident individuals having Pakistani Nationality only", "One CNIC holder is entitled to One UBL Asaan Account (either as single or jointly operated)",
                     "existing UBL Accountholder cannot open a UBL Asaan account (in either single or joint account category).", name="UBL Asaan Account"),
    opens(ASAAN, "Initial deposit of Rs. 100.", "pay initial deposit as low as Rs. 100", name="UBL Asaan Account"),
    limit(ASAAN, "Highest balance PKR 3,000,000, debit PKR 1,000,000 per month. Remittances from abroad and profit may go above it.", "Maximum Credit Balance: PKR 3,000,000", "Debit Limit: PKR 1,000,000 per month",
          "a. Credit transactions beyond total credit balance limits in case of inward remittances", "b. Credit of any profit/ return on deposit in the Asaan Account beyond total credit balance limits", name="UBL Asaan Account"),
    *same(BOTH_DIGITAL, "UBL Asaan Digital Account"), *same(BOTH_SMART, "UBL Smart Account"))
for key in ("ubl_salary_current", "ubl_salary_plus", "ubl_salary_saving"):
    web(key, missing("who_for", "the page \"Employee Banking\" speaks to employers and names neither the three @ Work accounts nor a salary"), missing("open", "the page names no deposit or balance"))
UROOJ, UROOJ_FAQ = "ubl-ubl-urooj-account", "ubl-urooj-faqs"
web("ubl_urooj", who(UROOJ_FAQ, "Women only, above 18 years. Joint accounts only with other women.", "UBL Urooj account is a type of current account designed exclusively for women",
                     "Yes, joint accounts can be opened with women.", "this account can only be opened with women who are above eighteen years of age."),
    opens(ONLINE, "No minimum balance. The page does not name an opening deposit.", "UBL Urooj Account is a one of a kind current account specially designed for Women Product Features Free debit card No minimum balance requirement"))
web("ubl_urooj_saving", who(UROOJ, "Women.", "account designed specially to empower women", "This account is also available in Savings variant, with the below features:"),
    opens(UROOJ, "No minimum balance. The page does not name an opening deposit.", "This account is also available in Savings variant, with the below features: Avail the UBL Urooj debit card No Minimum balance requirement"))
ZINDAGI = "UBL Zindagi Account (the PDF does not say for whom it is)"
web("ubl_conventional_no_senior_citizens", who("ubl-ubl-zindagi-account", "Individuals of 60 years or above. In a joint account the first holder must be 60 or above.",
                                               "All Individuals (single and joint account holders) of age 60 years or above are eligible for this scheme.", "primary account holder should be aged 60 years or above.", name=ZINDAGI),
    opens("ubl-ubl-zindagi-account", "PKR 100. No minimum or maximum balance after that.", "This account can be opened with minimum PKR 100/-.", "There is no minimum or maximum balance limit for this account.", name=ZINDAGI))
MINOR = "ubl-ubl-first-minor-savings-account"
web("ubl_minor", who(MINOR, "Children from one day to 18 years. The father, the mother or a guardian named by a court opens it.", "UBL First Account can be opened for any child aged between one day and 18 years",
                     "in the name of the father or mother or a court-appointed guardian and the minor"),
    opens(MINOR, "PKR 100.", "UBL First Account can be opened with a minimum amount of PKR 100/-."))
web("ubl_conventional_no_students", missing("who_for", "the list of deposit accounts names no account for students"), missing("open", ""))
for key in ("ubl_pensioner", "ubl_pensioner_saving"):
    web(key, missing("who_for", "the list of deposit accounts names no pensioner account; only UBL Ameen has a page for it"), missing("open", ""))
FREELANCER, FREELANCER_DIGITAL = "UBL Freelancer Account", "UBL Freelancer Digital Account"
web("ubl_freelancer", who("ubl-ubl-freelancer-account", "Freelancers: individuals who live in Pakistan, provide online services to clients abroad, are not employed by one organization and are paid from abroad.",
                          "Freelancers mean individuals, resident in Pakistan, who provide online services, including IT and IT enabled services to international clients", "without being employed by a single organization, and who receive payment for such services from abroad.", name=FREELANCER),
    missing("open", "the page names a balance only for free services, not for the opening", FREELANCER),
    who(ONLINE, "Only for freelancers who are new customers of the bank.", "Only Available for Freelancers and New Customers", name=FREELANCER_DIGITAL),
    opens(ONLINE, "No minimum balance. The page does not name an opening deposit.", "A PKR/ FCY current account for freelancers to receive money from anywhere in the world. Product Features No Minimum Balance Requirement", name=FREELANCER_DIGITAL))

# ---------- UBL Ameen, islamic ----------
AMEEN = "ubl-ameen-mukammal-current-account"
web("ameen_current", who(AMEEN, "Individuals and companies.", "aims to provide the necessary tools to individuals, and corporate customers"),
    opens(AMEEN, "Rs. 100. No minimum balance after that.", "Account can be opened with Rs 100/-", "No minimum Balance requirement"))
web("ameen_saving", missing("who_for", "the page does not say it"), opens("ubl-ameen-saving-account", "No minimum balance. The page does not name an opening deposit.", "No minimum balance requirement."))
AMEEN_ASAAN = "ubl-ameen-asaan-account"
web("ameen_asaan", who(AMEEN_ASAAN, "All individuals. Only one Asaan account per CNIC, single or joint.", "Eligibility Criteria: All individuals", "Only one Asaan category Account (single or joint) per CNIC shall be allowed to be opened in UBL branch.",
                       name="UBL Ameen Asaan Account (current and saving)"),
    opens(AMEEN_ASAAN, "Initial deposit of PKR 100. No minimum balance after that.", "initial deposit of PKR 100/-", "No minimum balance requirement", name="UBL Ameen Asaan Account (current and saving)"),
    limit(AMEEN_ASAAN, "Highest balance PKR 3,000,000, debit PKR 1,000,000 per month.", "Total Credit Balance Limit (Any time) PKR 3,000,000 Total Debit Limit (Per month) PKR 1,000,000", name="UBL Ameen Asaan Account (current and saving)"),
    *same(BOTH_DIGITAL, "UBL Asaan Digital Account, Islamic"), *same(BOTH_SMART, "UBL Smart Account, Islamic"))
AT_WORK = "ubl-ubl-ameen-employee-banking"
web("ameen_salary", who(AT_WORK, "Employees with a payroll account whose employer has an arrangement with UBL Ameen @ Work.", "employees having a Payroll account under the arrangement of UBL Ameen@Work"),
    opens(AT_WORK, "No minimum balance. The page does not name an opening deposit.", "No Minimum Balance Requirement"))
AMEEN_UROOJ = "ubl-ubl-ameen-urooj-account"
web("ameen_urooj", who(AMEEN_UROOJ, "Women only. The page says \"resident women\" in one place and \"either Resident or NRP\" in another, see \"Conflicts\". In a joint account the first holder must be a woman, the second can be a man.",
                       "Exclusively for Resident Women Individuals only.", "Pakistani females (either Resident or NRP) are eligible to open this account", "the primary accountholder must be female and secondary accountholder can either be Male or Female."),
    opens(AMEEN_UROOJ, "No minimum balance. The page does not name an opening deposit.", "No Minimum Balance Requirement"))
AMEEN_ZINDAGI = "UBL Ameen Zindagi Account (the PDF does not say for whom it is)"
web("ubl_islamic_no_senior_citizens", who("ubl-ameen-zindagi-account", "Individuals of 60 years or above. In a joint account the first holder must be 60 or above.",
                                          "All individuals (single and joint account holders) aged 60 years & above are eligible for this scheme.", "at least the primary account holder should be aged 60 years or above.", name=AMEEN_ZINDAGI),
    opens("ubl-ameen-zindagi-account", "PKR 100. No minimum or maximum balance after that.", "The account can be opened with minimum initial deposit of PKR 100/-.", "There is no minimum or maximum balance limit for this account.", name=AMEEN_ZINDAGI))
AMEEN_MINOR = "ubl-ameen-minor-saving-account"
web("ameen_minor", who(AMEEN_MINOR, "Children under 18 years. A parent or a guardian named by a court opens it.", "designed specifically for junior/children under the age of 18 years",
                       "can be opened on behalf of a minor by a parent or a Court appointed Guardian."),
    opens(AMEEN_MINOR, "No minimum balance. The page does not name an opening deposit.", "No minimum balance requirement"))
web("ubl_islamic_no_students", missing("who_for", "the list of Ameen accounts names no account for students"), missing("open", ""))
PENSION = "ubl-ubl-ameen-pensioners-account"
web("ameen_pensioner", who(PENSION, "Employees of the Government or half-government organizations, only to receive a pension. No joint account, one account per person.", "Employees of Govt. & Semi Government organizations for receiving pensions only.",
                           "Joint Account shall not be allowed. Only one pensioner account can be opened across the bank."),
    opens(PENSION, "No initial deposit and no minimum balance.", "No initial deposit would be required for opening of Ameen Pensioner Account.", "No minimum balance requirement"))
web("ameen_freelancer", who("ubl-ubl-ameen-freelancer-account", "Individuals who work as freelancers only.", "Exclusively for all individuals working as freelancers only."),
    missing("open", "the page names a balance only for free services, not for the opening"))

# ---------- Meezan, islamic ----------
CURRENT, SAVING = "meezan-rupee-current-account", "meezan-rupee-savings-account"
STATE = "Employees of Government or semi-Government institutions for salary and pension purposes"
NO_DEPOSIT = "* No initial deposit would be required for opening of accounts for"
web("meezan_current", who(CURRENT, "Individuals, sole proprietors, partnerships and limited companies. Freelancers too, with proof of income.", "Meezan Current Account can be opened by Individuals, Sole-Proprietorships, Partnerships and Limited Companies.",
                          "Freelancers can also open this account, subject to satisfactory proof of income document."),
    opens(CURRENT, "Rs. 100. No initial deposit for freelancers, people who receive Zakat, students, and employees of the Government for salary or pension (also widows and children with a family pension).",
          "Minimum Investment for Opening a Rupee Current Account is Rs. 100/- *", f"{NO_DEPOSIT}: Freelancers Mustahkeen of Zakat Students {STATE}"))
ASAAN_LIMIT = "Highest balance Rs. 3,000,000, debit Rs. 1,000,000 per month."
MEEZAN_ASAAN, ASAAN_CURRENT, ASAAN_SAVING, DIGITAL_ASAAN = "meezan-digital-asaan-account", "Meezan Asaan Current Account", "Meezan Asaan Savings Account", "Meezan Digital Asaan Account (current and savings)"
LIMITED = "customers who have limited proof of source of income"
web("meezan_asaan", who("meezan-asaan-current-account", "Residents with Pakistani nationality only, for customers with limited proof of income.", LIMITED, "(Meezan Asaan Current Account is meant for resident individuals having Pakistani nationality only)", name=ASAAN_CURRENT),
    opens("meezan-asaan-current-account", "Rs. 100.", "Minimum investment required to open an account is Rs. 100/-", name=ASAAN_CURRENT),
    limit("meezan-asaan-current-account", ASAAN_LIMIT, "Maximum credit balance limit is Rs. 3,000,000/-", "Monthly debit limit of Rs. 1,000,000/-", name=ASAAN_CURRENT),
    who("meezan-asaan-savings-account", "Residents with Pakistani nationality only, for customers with limited proof of income.", LIMITED, "(Meezan Asaan Savings Account is meant for resident individuals having Pakistani nationality only)", name=ASAAN_SAVING),
    opens("meezan-asaan-savings-account", "Rs. 100.", "Minimum investment required to open an account is Rs. 100/-", name=ASAAN_SAVING),
    limit("meezan-asaan-savings-account", f"{ASAAN_LIMIT} Remittances from abroad may go above the balance.", "Restriction on withdrawals amount above Rs. 1,000,000/- per month", "Restriction on Maximum credit balance limit of Rs. 3,000,000/-",
          "*Maximum credit limit not valid in case of Inward Remittance.", name=ASAAN_SAVING),
    who(MEEZAN_ASAAN, f"Resident Pakistanis. {NEW} One account per customer.", "specifically designed for Resident Pakistanis", "Only One Digital Asaan Account will be offered per customer. This account is being offered to new customers only.", name=DIGITAL_ASAAN),
    opens(MEEZAN_ASAAN, "No initial deposit.", "No initial deposit requirement", name=DIGITAL_ASAAN),
    limit(MEEZAN_ASAAN, ASAAN_LIMIT, "Maximum credit balance limit of PKR 3,000,000", "Monthly debit limit of PKR 1,000,000", name=DIGITAL_ASAAN))
PLUS = "meezan-plus-account"
web("meezan_plus", who(PLUS, "Individuals, sole proprietors, partnerships and companies.", "ideal for Individuals, Sole Proprietorships, Partnerships, and Companies."),
    opens(PLUS, "Rs. 1,000.", "Minimum investment required for account opening is Rs. 1,000/-"))
web("meezan_saving", who(SAVING, "Individuals, sole proprietors, partnerships and limited companies. Freelancers too, with proof of income.", "Meezan Rupee Saving Account can be opened by Individuals and businesses including Sole Proprietorships, Partnerships and Limited Companies.",
                         "Freelancers can also open this account, subject to satisfactory proof of income document.", name="Meezan Rupee Savings Account"),
    opens(SAVING, "Rs. 100. No initial deposit for people who receive Zakat, students, and employees of the Government for salary or pension (also widows and children with a family pension).",
          "Minimum investment required is Rs. 100/- *", f"{NO_DEPOSIT} (i) Mustahkeen of Zakat (ii) Students (iii) {STATE}", name="Meezan Rupee Savings Account"))
PAYROLL = "meezan-payroll-partner"
web("meezan_salary", who(PAYROLL, "Employees whose employer pays the salaries through Meezan Payroll Partner.", "An Exclusive Digital Employee Banking Solution", "Quick digital transfer of salaries to employee accounts", name="Meezan Payroll Partner"),
    opens(PAYROLL, "No minimum balance. The page does not name an opening deposit.", "A salary account with no minimum balance requirement", name="Meezan Payroll Partner"))
WOMEN = "meezan-women-account"
web("meezan_islamic_no_women", who(WOMEN, "Resident Pakistani women only.", "a dedicated bank account exclusively offered to Resident Pakistani women.", name="Meezan Women First Account"),
    opens(WOMEN, "100 of the currency of the account (PKR, USD, GBP or EUR). No minimum balance after that.", "Minimum investment required for account opening is 100 PKR/USD/GBP/EURO", "No minimum balance requirement", name="Meezan Women First Account"))
SENIOR = "meezan-senior-citizen-account"
web("meezan_senior", who(SENIOR, "Pakistani nationals of 60 years or above, also widows and differently-abled persons of any age. Pakistanis who live abroad can open it too, with their own rules. One account per CNIC.", "Senior Citizens of age 60 years and above",
                         "Widows (irrespective of age)", "Differently-abled persons (irrespective of age)", "Non-Resident Pakistanis (NRPs) may also open this account", "An individual can open only one account (1 account per CNIC either singly or jointly)."),
    opens(SENIOR, "No minimum balance. The page does not name an opening deposit.", "No minimum balance requirement"))
KIDS, TEENS = "Meezan Kids Club Account", "Meezan Teens Club Account"
web("meezan_islamic_no_youth_and_minors", who("meezan-kids-club-account", "Children under 12 years.", "Specifically for kids under the age of 12 years", name=KIDS), opens("meezan-kids-club-account", "Rs. 500.", "Open your account with Rs 500/- only", name=KIDS),
    who("meezan-teens-club-account", "Teenagers of 12 to 18 years.", "Specially for teens of 12 to 18 years of age", name=TEENS), opens("meezan-teens-club-account", "Rs. 1,000.", "Open your account with Rs. 1000/- only", name=TEENS))
STUDENT = "meezan-digital-asaan-student-account"
web("meezan_student", who(STUDENT, "Students of 18 to 24 years.", "designed exclusively for students aged 18-24"), opens(STUDENT, "No initial deposit.", "No initial deposit requirement"),
    limit(STUDENT, "Highest balance PKR 3,000,000, debit PKR 1,000,000 per month.", "Maximum Credit Balance Limit of PKR 3,000,000", "Monthly Debit Limit of PKR 1,000,000"))
web("meezan_islamic_no_pensioners", missing("who_for", "the list of accounts names no pensioner account"), opens(CURRENT, "No pensioner account. The Rupee Current Account needs no initial deposit if a Government employee opens it for a pension.", STATE, name="Meezan Rupee Current Account"))
FREE_WEB, DIGITAL_FREE = "Meezan Freelancer Account (current and savings, PKR and foreign currency)", "Meezan Digital Freelancer Account (current and savings)"
web("meezan_islamic_no_freelancers", who("meezan-freelancer-accounts", "Freelancers only.", "has been designed exclusively for freelancers", name=FREE_WEB), missing("open", "the page names no deposit or balance", FREE_WEB),
    who("meezan-digital-freelancer-account", f"Pakistanis who live in Pakistan and provide digital or online services. {NEW} One account per customer.", "Resident individual Pakistanis, who are engaged in provision of any digital/online services",
        "This account is offered only to New to Bank customers. Only one Digital Freelancer Account will be offered per customer.", name=DIGITAL_FREE),
    opens("meezan-digital-freelancer-account", "No initial deposit.", "No initial deposit requirement", name=DIGITAL_FREE))

# ---------- HBL, MCB and Allied: read by the user, or from a web search ----------
ABL_ASAAN = "Allied Asaan Account"
web("abl_asaan", who(ALLIED_LIST, "Individuals who may have no formal papers about their income, people in Pakistan without a bank account or with little access to banks.",
                     "Designed specifically for individuals who may not have formal income documentation", "unbanked or underbanked individuals in Pakistan", name=ABL_ASAAN),
    searched("who_for", ABL_ASAAN_PAGE, "Residents with a CNIC or SNIC.", ABL_ASAAN),
    opens(ALLIED_LIST, "No minimum balance.", "With no minimum balance requirement", name=ABL_ASAAN),
    searched("open", ABL_ASAAN_PAGE, "No minimum balance.", ABL_ASAAN), searched("open", ABL_MINIMUM, "Opening deposit PKR 100.", ABL_ASAAN),
    searched("variant", ABL_ASAAN_PAGE, "Current and saving, conventional.", ABL_ASAAN),
    _row("claim", "found", "\"zero service charges\". This is only the claim of the bank. It does not mean that cards or cheque books are free.", ALLIED_LIST, ["zero service charges"], ABL_ASAAN))
web("abl_current", searched("open", ABL_MINIMUM, "Opening deposit PKR 1,000."),
    searched("open", ABL_COMPARED, "Minimum balance Rs. 25,000 for the conventional current account. It differs from the PDF and from another page of the site, see \"Conflicts\"."))
web("abl_basic", searched("open", ABL_MINIMUM, "Opening deposit PKR 1,000."))
web("mcb_asaan", searched("open", MCB_ASAAN_PAGE, "Opening deposit PKR 100. No minimum balance."))
web("hbl_islamic_asaan", searched("who_for", HBL_ISLAMIC_PAGE, "Resident Pakistanis only."), searched("open", HBL_ISLAMIC_PAGE, "Opens with Rs. 100."))

# ---------- the three questions ----------
QUESTIONS = [  # (question, bank, status, answer, [(page, quote)])
    ("Does Allied have an Asaan account?", "ABL", "found", "Yes, by the website, read by me. By a web search it has a current and a saving variant (page not opened). The PDF names Asaan only as a variant of the Youth, Senior Citizen and Khanum accounts.",
     [(ALLIED_LIST, "Designed specifically for individuals who may not have formal income documentation, this account makes banking simple, accessible, and inclusive.")]),
    ("Does Meezan have a salary account?", "MEEZAN", "found", "Yes, by the website: \"Meezan Payroll Partner\". It works through the employer; the page does not say that a person can open it alone. The PDF names only \"Meezan Payroll Partner (MPP)\".",
     [(PAYROLL, "A salary account with no minimum balance requirement")]),
    ("Which type is Meezan Plus, current or saving?", "MEEZAN", "decided", "Current remunerative, decided by the user from the website. The page of the account calls it a \"current remunerative account\", which is a current account that pays profit (Mudarabah). The list of accounts puts it "
     "under \"Special Savings Accounts\". The PDF does not say the type.",
     [(PLUS, "This comprehensive, current remunerative account is based on the Islamic principle of Mudarabah"), ("meezan-bank-accounts", "Special Savings Accounts"), ("meezan-bank-accounts", "Meezan Plus Account Learn More")]),
]

# ---------- names of part A that belong to no group ----------
NAMES = [  # (bank, line, name, what the website says, [(page, quote)])
    ("UBL", "conventional", "UBL Good Citizen Account", "for people who pay tax (filers) only, not for an age", [("ubl-ubl-good-citizen-account", "This account is for tax filer only")]),
    ("UBL", "islamic", "UBL Ameen Good Citizen Account", "for filers and non-filers, not for an age", [("ubl-ameen-good-citizen-account", "This category includes Non-Filer customers with No Balance Requirement."), ("ubl-ameen-good-citizen-account", "This category includes Active Tax Payer/ Filer customers with No Balance Requirement.")]),
    ("UBL", "islamic", "UBL Ameen Esaar Account", "for all individuals, opens with PKR 100", [("ubl-ubl-ameen-esaar-account", "All individuals (Single or Joint) with valid identity document"), ("ubl-ubl-ameen-esaar-account", "The account can be opened with minimum deposit of PKR 100/-.")]),
]

# ---------- rules of the State Bank ----------
SBP_PDF = "BPRD-2026-CL9-Consolidated-Customer-Onboarding-Framework.pdf"
SBP = [  # (kind, text, PDF page, quotes)
    ("who_for", "Resident Pakistanis.", 18, ["2 Asaan Account (Digital/ In- person) PKR only \uf0b7 Resident Pakistanis"]),
    ("who_for", "The customer declares the residency, the source of income and the owner of the money.", 18, ["Self-declaration regarding residency status, source of income/ funds and beneficial ownership"]),
    ("who_for", "One person can have only one Asaan account in a bank.", 21, ["One individual can open only one Asaan account in a single bank."]),
    ("limit", "Highest balance PKR 3,000,000.", 18, ["Max Credit Balance: PKR 3,000,000 Debit:"]),
    ("limit", "Debit PKR 1,000,000 per month.", 18, ["Debit: PKR 1,000,000/M"]),
    ("limit", "The balance may go above the limit through remittances from abroad and through profit or return on the deposit. Bank charges, taxes and court orders do not count for the debit limit.", 21,
     ["Credit transactions beyond total credit balance limits in case of inward remittances in Asaan Account", "Credit of any profit/ return on deposit in the Asaan Account beyond total credit balance limits",
      "Bank charges, government taxes or levies and instructions issued under any law or from the court will not be subject to debit or withdrawal restriction"]),
    ("limit", "A time deposit that is made through the Asaan account counts for the highest balance.", 21, ["the amount lying in the investment will be clubbed with the credit balance of the account"]),
    ("limit", "No payments to other countries. With a card that works abroad the bank may allow them, within its limits. No commercial remittances.", 18,
     ["Restriction for cross border (outward) transactions. However, in case of card-based accounts having international acceptance, the bank may allow international transactions subject to applicable limits.", "No commercial remittance allowed"]),
    ("limit", "The bank helps to change an Asaan account into a regular account, after more checks.", 21, ["Facilitate conversion of Asaan Account/ Asaan Digital Account into regular account/digital account subject to completion of additional due diligence requirements"]),
]
SBP_OPEN = "not found: the framework names no opening deposit and no minimum balance for Asaan accounts"

# ---------- conflicts, listed and not resolved ----------
CONFLICTS = [  # (kind, bank, line, text, [(website page, quote or None for a web search)], [(PDF bank or "SBP", PDF page, quote)])
    ("PDF and website", "ABL", "conventional", "The website has an Allied Asaan Account. The PDF names Asaan only as a variant of the Youth, Senior Citizen and Khanum accounts.",
     [(ALLIED_LIST, "Designed specifically for individuals who may not have formal income documentation"), (ABL_ASAAN_PAGE, None)], [("ABL", 23, "Allied Youth/Youth Asaan")]),
    ("PDF and website", "ABL", "conventional", "Regular current account: the website says that the conventional current account needs a minimum balance of Rs. 25,000 (web search, page not opened). The PDF has this number only as the limit for the monthly service charge "
     "of current accounts OTHER than the regular one, so the regular current account has no such limit. The PDF names no balance to have the account. Chat answers do not show the number of the website.",
     [(ABL_COMPARED, None)], [("ABL", 15, "ii) Current Accounts(other Rs.25,000/- than the regular Current account,(where required)")]),
    ("Website against itself", "ABL", "conventional", "Conventional current account: one page gives an opening deposit of PKR 1,000, another says that it needs a minimum balance of Rs. 25,000. Both are from a web search, the pages were not opened.",
     [(ABL_MINIMUM, None), (ABL_COMPARED, None)], []),
    ("PDF and website", "MEEZAN", "islamic", "Accounts for women, children, teenagers and freelancers have their own pages on the website. The PDF names only the cards \"Women First Card\" and \"Kids & Teens Card\" and nothing for freelancers.",
     [(WOMEN, "Meezan Women First Account"), ("meezan-kids-club-account", "Meezan Kids Club Account"), ("meezan-teens-club-account", "Meezan Teens Club Account"), ("meezan-freelancer-accounts", "Meezan Freelancer Account")],
     [("MEEZAN", 14, "Women First Card"), ("MEEZAN", 14, "Kids & Teens Card")]),
    ("PDF and website", "UBL", "islamic", "Balance for the free services with a star of the Ameen Mukammal, Urooj and Freelancer accounts: the PDF says Rs. 50,000, the website Rs. 25,000 (year-to-date average). This is not a balance to open the account. It is listed because the numbers differ.",
     [(AMEEN, "Additional Benefits on maintaining Rs: 25,000/- or above YTD average balance"), (AMEEN_UROOJ, "25,000/- or above YTD average balance in Current/Saving account of UBL Ameen Urooj Account Segment"), ("ubl-ubl-ameen-freelancer-account", "maintaining Rs. 25,000/- or above YTD average balance")],
     [("UBL", 74, "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD"), ("UBL", 75, "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date)"),
      ("UBL", 76, "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date) average balance")]),
    ("PDF and website", "UBL", "conventional", "Balance for the extra benefits of Urooj (cashback, school fee insurance): the PDF says Rs. 500,000. The Urooj page of the website says Rs. 500,000 too, but its questions page says Rs. 100,000. Also not a balance to open the account.",
     [(UROOJ, "average balance of Rs.500,000 and above"), (UROOJ_FAQ, "other benefits on maintaining an average balance of Rs.100k & above during the last month")], [("UBL", 12, "Balance below Rs. 500k of Rs. 500k and Above")]),
    ("PDF and website", "UBL", "conventional", "The PDF has a Urooj Savings Account and the Urooj page of the website too. The questions page of the website says that Urooj pays no profit.",
     [(UROOJ, "This account is also available in Savings variant"), (UROOJ_FAQ, "No, profit on deposits will not be paid on UBL Urooj account.")], [("UBL", 16, "UBL Urooj Savings Account")]),
    ("Website against itself", "MEEZAN", "islamic", "Type of Meezan Plus: \"current remunerative account\" on its own page (this is the type that the user chose), under \"Special Savings Accounts\" in the list. PDF page 12 has it in one line for \"Saving A/C / Remunerative Current A/C\", which fits both.",
     [(PLUS, "current remunerative account"), ("meezan-bank-accounts", "Special Savings Accounts")], [("MEEZAN", 12, "remunerative")]),
    ("Website against itself", "UBL", "conventional", "Highest balance of the UBL Asaan Digital Account (also the Islamic one): PKR 3 million at the top of the page, PKR 1,000,000 in its questions, and PKR 1 million on the page \"Open a Bank Account Online\". The State Bank allows up to PKR 3,000,000.",
     [(ASAAN_DIGITAL, "Maximum balance limit of PKR 3 Million"), (ASAAN_DIGITAL, "A maximum credit balance limit of PKR 1,000,000 is allowed for Asaan Digital Account."), (ONLINE, "Maximum Balance limit of PKR 1 Million")], [("SBP", 18, "Max Credit Balance: PKR 3,000,000 Debit:")]),
    ("Website against itself", "UBL", "islamic", "UBL Ameen Urooj: only for \"resident\" women in one place, for women who live abroad too in another.",
     [(AMEEN_UROOJ, "Exclusively for Resident Women Individuals only."), (AMEEN_UROOJ, "Pakistani females (either Resident or NRP) are eligible to open this account")], []),
    ("Website against itself", "UBL", "conventional", "UBL Freelancer: 18 years or more on the page \"Open a Bank Account Online\", but the Freelancer page says that a minor can open an account with a guardian (it stands in the part about the foreign currency account).",
     [(ONLINE, "Freelancers; 18+ years; Pakistani Resident Individuals"), ("ubl-ubl-freelancer-account", "Minor can open an account along with the guardian")], []),
    ("Website against itself", "MEEZAN", "islamic", "Meezan Asaan: only for Pakistani nationals, but the page also accepts an Alien Registration Card and a Pakistan Origin Card.",
     [("meezan-asaan-current-account", "resident individuals having Pakistani nationality only"), ("meezan-asaan-current-account", "Pakistan Origin Card (POC) / Alien Registration Card (ARC)")], []),
    ("Website and State Bank", "UBL", "islamic", "UBL Ameen Asaan: \"All individuals\" on the website. The State Bank allows Asaan accounts only for resident Pakistanis.",
     [(AMEEN_ASAAN, "Eligibility Criteria: All individuals")], [("SBP", 18, "2 Asaan Account (Digital/ In- person) PKR only \uf0b7 Resident Pakistanis")]),
]
