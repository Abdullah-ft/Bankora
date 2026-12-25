# Review: what the bank websites say about the accounts (group 4, part B)

**Website facts, checked on 2026-12-25.** They show the terms of that day. The PDFs are for January to June 2027. If they differ, the PDF wins.
They are kept apart from the PDF facts (`accounts_review.md`, `accounts_groups_review.md`). Nothing is loaded into the database, and there are no fee amounts here.

- "not found" = the pages of the site do not say it. It does not mean free or zero.
- "website, read by me" = the user read the page on 2026-12-25 and gave the text.
- "web search, page not opened" = found by a web search on 2026-12-25. Nobody has opened the page, so there are no words of it.
- No mark = a page that the program read and saved.
- "not checked, the site refused access" = the page may say it, nobody has looked.
- The exact words are in `structured_accounts_g4_web.csv`, column `quote`. The text of each quoted page is in `data/raw_web`, only on the PC of the user and not in git; it is the whole page, so it also contains fees, but none is used here.

## Rules for these facts

- No fee rows from websites. "Zero service charges" is only a claim of the bank. It does not mean that cards or cheque books are free.
- Where the website and the PDF differ, chat answers use the PDF.
- Web search facts are never shown in a chat answer, as long as nobody has opened the page.
- "not checked, the site refused access" is said with these words, never as "not found" or "does not exist".
- The Rs. 25,000 minimum balance of the Allied current account (website) is never shown in a chat answer.
- The "not found" rows of the PDF files stay as they are.
- HBL and Allied also have Islamic accounts, but their Islamic fee schedules are not in the data. Chat answers say "Islamic fees for this bank are not in my data", never that the bank has no Islamic account.

## Pages for you to open

These sites refuse access by a program. Claude Code did not get around it. Nobody has opened the addresses below, so some of them may be old.

**HBL** (a bot check answers with error 403):

- <https://www.hbl.com/personal/accounts>
- <https://www.hbl.com/personal/accounts/hbl-nisa/hbl-nisa-asaan-account>
- <https://www.hbl.com/personal/accounts/hbl-nisa/hbl-nisa-plus-current-account>
- <https://www.hbl.com/personal/accounts/current/hbl-freelancer-digital-account>
- <https://www.hbl.com/personal/accounts/hbl-digital-accounts/hbl-freelancer-account>
- <https://www.hbl.com/islamic/islamic-accounts/islamic-current/hbl-islamic-asaanaccount>

**MCB** (a bot check answers with error 403):

- <https://www.mcb.com.pk/personal/deposit-accounts>
- <https://www.mcb.com.pk/personal/deposit-accounts/current-deposit>
- <https://www.mcb.com.pk/personal/deposit-accounts/current-deposit/mcb-asaan-account>
- <https://www.mcb.com.pk/personal/deposit-accounts/savings-deposit/fun-club-banking-for-kids>
- <https://www.mcb.com.pk/privilege/privilege-deposit-accounts/privilege-current-deposit/mcb-salary-club-current-account>
- <https://www.mcb.com.pk/assets/documents/K16-NCB-Nayab-Current-and-MCB-Nayab-Savings-Account.pdf>

**Allied Bank** (a bot check answers with error 403):

- <https://www.abl.com/personal/accounts/current/allied-asaan-account/>
- <https://www.abl.com/minimum-balance-pakistani-banks/>
- <https://www.abl.com/islamic/islamic-vs-conventional-banking/>
- <https://www.abl.com/personal-banking/everyday-accounts/khanum-asaan-account/>
- <https://www.abl.com/personal/accounts/allied-khanum-services/>
- <https://www.abl.com/wp-content/uploads/2025/08/Deposit-Products-Mapping-%E2%80%93-Conventional-vs.-Islamic.pdf>

**UBL**: the site answers, but its rules for programs (robots.txt) close the folder with these documents. They may say more about the @ Work and pensioner accounts:

- <https://www.ubldigital.com/portals/0/Pdf/Employee-Banking-Account-T&Cs-(Conventional).pdf>
- <https://www.ubldigital.com/portals/0/Pdf/Employee-Banking-Account-T&Cs-(UBL-Ameen).pdf>
- <https://www.ubldigital.com/portals/0/pdf/Key-Fact-Statements-Conventional-Banking.xlsx>
- <https://www.ubldigital.com/portals/0/pdf/Key-Fact-Statement-Ameen-Banking.xlsx>

## Your three questions

**Does Allied have an Asaan account?** Yes, by the website, read by me. By a web search it has a current and a saving variant (page not opened). The PDF names Asaan only as a variant of the Youth, Senior Citizen and Khanum accounts. Words: "Designed specifically for individuals who may not have formal income documentation, this account makes banking simple, accessible, and inclusive." ([page](https://www.abl.com/personal/accounts/), website, read by me).

**Does Meezan have a salary account?** Yes, by the website: "Meezan Payroll Partner". It works through the employer; the page does not say that a person can open it alone. The PDF names only "Meezan Payroll Partner (MPP)". Words: "A salary account with no minimum balance requirement" ([page](https://www.meezanbank.com/payroll-partner/)).

**Which type is Meezan Plus, current or saving?** Current remunerative, decided by the user from the website. The page of the account calls it a "current remunerative account", which is a current account that pays profit (Mudarabah). The list of accounts puts it under "Special Savings Accounts". The PDF does not say the type. Words: "This comprehensive, current remunerative account is based on the Islamic principle of Mudarabah" ([page](https://www.meezanbank.com/plus-account/)); "Special Savings Accounts" ([page](https://www.meezanbank.com/bank-accounts/)); "Meezan Plus Account Learn More" ([page](https://www.meezanbank.com/bank-accounts/)).

## Conflicts (listed, not resolved)

### PDF and website

- **Allied Bank (conventional):** The website has an Allied Asaan Account. The PDF names Asaan only as a variant of the Youth, Senior Citizen and Khanum accounts. Words: "Designed specifically for individuals who may not have formal income documentation" ([page](https://www.abl.com/personal/accounts/), website, read by me); [page](https://www.abl.com/personal/accounts/current/allied-asaan-account/), web search, page not opened; "Allied Youth/Youth Asaan" (PDF page 23).
- **Allied Bank (conventional):** Regular current account: the website says that the conventional current account needs a minimum balance of Rs. 25,000 (web search, page not opened). The PDF has this number only as the limit for the monthly service charge of current accounts OTHER than the regular one, so the regular current account has no such limit. The PDF names no balance to have the account. Chat answers do not show the number of the website. Words: [page](https://www.abl.com/islamic/islamic-vs-conventional-banking/), web search, page not opened; "ii) Current Accounts(other Rs.25,000/- than the regular Current account,(where required)" (PDF page 15).
- **Meezan Bank (islamic):** Accounts for women, children, teenagers and freelancers have their own pages on the website. The PDF names only the cards "Women First Card" and "Kids & Teens Card" and nothing for freelancers. Words: "Meezan Women First Account" ([page](https://www.meezanbank.com/women-account/)); "Meezan Kids Club Account" ([page](https://www.meezanbank.com/kids-club-account/)); "Meezan Teens Club Account" ([page](https://www.meezanbank.com/teens-club-account/)); "Meezan Freelancer Account" ([page](https://www.meezanbank.com/freelancer-accounts/)); "Women First Card" (PDF page 14); "Kids & Teens Card" (PDF page 14).
- **UBL Ameen (islamic):** Balance for the free services with a star of the Ameen Mukammal, Urooj and Freelancer accounts: the PDF says Rs. 50,000, the website Rs. 25,000 (year-to-date average). This is not a balance to open the account. It is listed because the numbers differ. Words: "Additional Benefits on maintaining Rs: 25,000/- or above YTD average balance" ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Mukammal-Current-Account)); "25,000/- or above YTD average balance in Current/Saving account of UBL Ameen Urooj Account Segment" ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Urooj-Account)); "maintaining Rs. 25,000/- or above YTD average balance" ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Freelancer-Account)); "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD" (PDF page 74); "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date)" (PDF page 75); "Note: Following free services shall be provided on maintaining Rs. 50,000/- or above YTD (year-to-date) average balance" (PDF page 76).
- **UBL (conventional):** Balance for the extra benefits of Urooj (cashback, school fee insurance): the PDF says Rs. 500,000. The Urooj page of the website says Rs. 500,000 too, but its questions page says Rs. 100,000. Also not a balance to open the account. Words: "average balance of Rs.500,000 and above" ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account)); "other benefits on maintaining an average balance of Rs.100k & above during the last month" ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account/FAQs)); "Balance below Rs. 500k of Rs. 500k and Above" (PDF page 12).
- **UBL (conventional):** The PDF has a Urooj Savings Account and the Urooj page of the website too. The questions page of the website says that Urooj pays no profit. Words: "This account is also available in Savings variant" ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account)); "No, profit on deposits will not be paid on UBL Urooj account." ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account/FAQs)); "UBL Urooj Savings Account" (PDF page 16).

### Website against itself

- **Allied Bank (conventional):** Conventional current account: one page gives an opening deposit of PKR 1,000, another says that it needs a minimum balance of Rs. 25,000. Both are from a web search, the pages were not opened. Words: [page](https://www.abl.com/minimum-balance-pakistani-banks/), web search, page not opened; [page](https://www.abl.com/islamic/islamic-vs-conventional-banking/), web search, page not opened.
- **Meezan Bank (islamic):** Type of Meezan Plus: "current remunerative account" on its own page (this is the type that the user chose), under "Special Savings Accounts" in the list. PDF page 12 has it in one line for "Saving A/C / Remunerative Current A/C", which fits both. Words: "current remunerative account" ([page](https://www.meezanbank.com/plus-account/)); "Special Savings Accounts" ([page](https://www.meezanbank.com/bank-accounts/)); "remunerative" (PDF page 12).
- **UBL (conventional):** Highest balance of the UBL Asaan Digital Account (also the Islamic one): PKR 3 million at the top of the page, PKR 1,000,000 in its questions, and PKR 1 million on the page "Open a Bank Account Online". The State Bank allows up to PKR 3,000,000. Words: "Maximum balance limit of PKR 3 Million" ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account)); "A maximum credit balance limit of PKR 1,000,000 is allowed for Asaan Digital Account." ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account)); "Maximum Balance limit of PKR 1 Million" ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online)); "Max Credit Balance: PKR 3,000,000 Debit:" (State Bank framework page 18).
- **UBL Ameen (islamic):** UBL Ameen Urooj: only for "resident" women in one place, for women who live abroad too in another. Words: "Exclusively for Resident Women Individuals only." ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Urooj-Account)); "Pakistani females (either Resident or NRP) are eligible to open this account" ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Urooj-Account)).
- **UBL (conventional):** UBL Freelancer: 18 years or more on the page "Open a Bank Account Online", but the Freelancer page says that a minor can open an account with a guardian (it stands in the part about the foreign currency account). Words: "Freelancers; 18+ years; Pakistani Resident Individuals" ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online)); "Minor can open an account along with the guardian" ([page](https://www.ubldigital.com/UBL-Freelancer-Account)).
- **Meezan Bank (islamic):** Meezan Asaan: only for Pakistani nationals, but the page also accepts an Alien Registration Card and a Pakistan Origin Card. Words: "resident individuals having Pakistani nationality only" ([page](https://www.meezanbank.com/asaan-current-account/)); "Pakistan Origin Card (POC) / Alien Registration Card (ARC)" ([page](https://www.meezanbank.com/asaan-current-account/)).

### Website and State Bank

- **UBL Ameen (islamic):** UBL Ameen Asaan: "All individuals" on the website. The State Bank allows Asaan accounts only for resident Pakistanis. Words: "Eligibility Criteria: All individuals" ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Asaan-Account)); "2 Asaan Account (Digital/ In- person) PKR only Resident Pakistanis" (State Bank framework page 18).

## Asaan accounts: rules of the State Bank

**As SBP rule, not as a claim of a bank.** From `BPRD-2026-CL9-Consolidated-Customer-Onboarding-Framework.pdf`. They apply to the Asaan accounts of all five banks.

- **Who it is for:** Resident Pakistanis. (SBP framework, PDF page 18)
- **Who it is for:** The customer declares the residency, the source of income and the owner of the money. (SBP framework, PDF page 18)
- **Who it is for:** One person can have only one Asaan account in a bank. (SBP framework, PDF page 21)
- **Limits:** Highest balance PKR 3,000,000. (SBP framework, PDF page 18)
- **Limits:** Debit PKR 1,000,000 per month. (SBP framework, PDF page 18)
- **Limits:** The balance may go above the limit through remittances from abroad and through profit or return on the deposit. Bank charges, taxes and court orders do not count for the debit limit. (SBP framework, PDF page 21)
- **Limits:** A time deposit that is made through the Asaan account counts for the highest balance. (SBP framework, PDF page 21)
- **Limits:** No payments to other countries. With a card that works abroad the bank may allow them, within its limits. No commercial remittances. (SBP framework, PDF page 18)
- **Limits:** The bank helps to change an Asaan account into a regular account, after more checks. (SBP framework, PDF page 21)
- **Deposit or balance to open it:** not found: the framework names no opening deposit and no minimum balance for Asaan accounts

## HBL (conventional)

### All entries of the PDF files (16)

Who it is for, and the deposit or balance to open it: not checked, the site refused access.

- HBL Conventional Current Account
- HBL Regular PLS Saving Account
- HBL Asaan Account
- HBL @Work Account (Current, Saving & FCY)
- HBL Nisa Plus Current Account
- HBL Nisa Saving Account
- "HBL Nisa" (the PDF does not say which of the Nisa accounts)
- HBL Nisa Asaan Account
- HBL: accounts of senior citizens (no product name)
- HBL Rutba
- HBL Rise debit card, "Youth Proposition" (the PDF names no account)
- HBL Money Club
- HBL: accounts of students (no product name)
- HBL: pension accounts of the Government (no product name)
- HBL Konnect Pension account
- HBL Freelancer Digital Account

## HBL (islamic)

No PDF of this data has the Islamic fees of the bank. Chat answers say "Islamic fees for this bank are not in my data".

### HBL Islamic Asaan Current Account

- **Who it is for:** Resident Pakistanis only. ([page](https://www.hbl.com/islamic/islamic-accounts/islamic-current/hbl-islamic-asaanaccount), web search, page not opened) **Not for chat answers.**
- **Deposit or balance to open it:** Opens with Rs. 100. ([page](https://www.hbl.com/islamic/islamic-accounts/islamic-current/hbl-islamic-asaanaccount), web search, page not opened) **Not for chat answers.**

## UBL (conventional)

### UBL Mukammal Current Account / Digital Mukammal Account

On the website: **UBL Mukammal Current Account**

- **Who it is for:** All individuals and all entities. ([page](https://www.ubldigital.com/Deposits/UBL-Mukammal-Current-Account))
- **Deposit or balance to open it:** not found: the page names no opening deposit

On the website: **UBL Digital Mukammal Account**

- **Who it is for:** Residents of Pakistan with a valid CNIC. Proof of occupation and of income is needed. ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online))

### UBL Savings Account

- **Who it is for:** not found: the page does not say it
- **Deposit or balance to open it:** not found: the page names no deposit or balance

### UBL Asaan Account / Asaan Digital Account / Smart Digital Account (current and savings)

On the website: **UBL Asaan Account**

- **Who it is for:** Resident individuals with Pakistani nationality only. One Asaan account per CNIC, single or joint. Not for people who already have a UBL account. ([page](https://www.ubldigital.com/Deposits/UBL-Asaan-Account))
- **Deposit or balance to open it:** Initial deposit of Rs. 100. ([page](https://www.ubldigital.com/Deposits/UBL-Asaan-Account))
- **Limits:** Highest balance PKR 3,000,000, debit PKR 1,000,000 per month. Remittances from abroad and profit may go above it. ([page](https://www.ubldigital.com/Deposits/UBL-Asaan-Account))

On the website: **UBL Asaan Digital Account**

- **Who it is for:** Resident Pakistanis of 18 years or more with a valid CNIC. Only for new customers of the bank. ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account))
- **Deposit or balance to open it:** No initial deposit and no minimum balance. ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account))
- **Limits:** Highest balance: the page says PKR 3 million in one place and PKR 1,000,000 in another, see "Conflicts". Debit per month: PKR 1,000,000. ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account))

On the website: **UBL Smart Account**

- **Who it is for:** Resident Pakistanis of 18 years or more with a valid CNIC and a mobile number that is registered to it. Not for people who already have a UBL account. One account per person. ([page](https://www.ubldigital.com/UBL-Smart-Account))
- **Deposit or balance to open it:** No initial deposit and no minimum balance. ([page](https://www.ubldigital.com/UBL-Smart-Account))
- **Limits:** Highest balance PKR 3,000,000, debit per month PKR 1,000,000. ([page](https://www.ubldigital.com/UBL-Smart-Account))

### UBL @ Work Current Account

- **Who it is for:** not found: the page "Employee Banking" speaks to employers and names neither the three @ Work accounts nor a salary
- **Deposit or balance to open it:** not found: the page names no deposit or balance

### UBL @ Work Current Plus Account

- **Who it is for:** not found: the page "Employee Banking" speaks to employers and names neither the three @ Work accounts nor a salary
- **Deposit or balance to open it:** not found: the page names no deposit or balance

### UBL @ Work Saving Account

- **Who it is for:** not found: the page "Employee Banking" speaks to employers and names neither the three @ Work accounts nor a salary
- **Deposit or balance to open it:** not found: the page names no deposit or balance

### UBL Urooj Current Account

- **Who it is for:** Women only, above 18 years. Joint accounts only with other women. ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account/FAQs))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online))

### UBL Urooj Savings Account

- **Who it is for:** Women. ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Deposits/UBL-Urooj-Account))

### Senior citizens (the PDF has no such account)

On the website: **UBL Zindagi Account (the PDF does not say for whom it is)**

- **Who it is for:** Individuals of 60 years or above. In a joint account the first holder must be 60 or above. ([page](https://www.ubldigital.com/Deposits/UBL-Zindagi-Account))
- **Deposit or balance to open it:** PKR 100. No minimum or maximum balance after that. ([page](https://www.ubldigital.com/Deposits/UBL-Zindagi-Account))

### UBL First Minor Account

- **Who it is for:** Children from one day to 18 years. The father, the mother or a guardian named by a court opens it. ([page](https://www.ubldigital.com/Deposits/UBL-First-Minor-Savings-Account))
- **Deposit or balance to open it:** PKR 100. ([page](https://www.ubldigital.com/Deposits/UBL-First-Minor-Savings-Account))

### Students (the PDF has no such account)

- **Who it is for:** not found: the list of deposit accounts names no account for students
- **Deposit or balance to open it:** not found

### UBL Pensioner Current Account

- **Who it is for:** not found: the list of deposit accounts names no pensioner account; only UBL Ameen has a page for it
- **Deposit or balance to open it:** not found

### UBL Pensioner Savings Account

- **Who it is for:** not found: the list of deposit accounts names no pensioner account; only UBL Ameen has a page for it
- **Deposit or balance to open it:** not found

### UBL Freelancer Account

On the website: **UBL Freelancer Account**

- **Who it is for:** Freelancers: individuals who live in Pakistan, provide online services to clients abroad, are not employed by one organization and are paid from abroad. ([page](https://www.ubldigital.com/UBL-Freelancer-Account))
- **Deposit or balance to open it:** not found: the page names a balance only for free services, not for the opening

On the website: **UBL Freelancer Digital Account**

- **Who it is for:** Only for freelancers who are new customers of the bank. ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Open-a-Bank-Account-Online))

### Names that belong to no group

- UBL Good Citizen Account: for people who pay tax (filers) only, not for an age. Words: "This account is for tax filer only" ([page](https://www.ubldigital.com/deposits/ubl-good-citizen-account)).

## UBL Ameen (islamic)

### UBL Ameen Mukammal Current Account (Regular & Digital)

- **Who it is for:** Individuals and companies. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Mukammal-Current-Account))
- **Deposit or balance to open it:** Rs. 100. No minimum balance after that. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Mukammal-Current-Account))

### UBL Ameen Saving Account

- **Who it is for:** not found: the page does not say it
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Saving-Account))

### UBL Ameen Asaan / Asaan Digital / Smart Account (current), UBL Ameen Asaan Account (savings)

On the website: **UBL Ameen Asaan Account (current and saving)**

- **Who it is for:** All individuals. Only one Asaan account per CNIC, single or joint. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Asaan-Account))
- **Deposit or balance to open it:** Initial deposit of PKR 100. No minimum balance after that. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Asaan-Account))
- **Limits:** Highest balance PKR 3,000,000, debit PKR 1,000,000 per month. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Asaan-Account))

On the website: **UBL Asaan Digital Account, Islamic**

- **Who it is for:** Resident Pakistanis of 18 years or more with a valid CNIC. Only for new customers of the bank. ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account))
- **Deposit or balance to open it:** No initial deposit and no minimum balance. ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account))
- **Limits:** Highest balance: the page says PKR 3 million in one place and PKR 1,000,000 in another, see "Conflicts". Debit per month: PKR 1,000,000. ([page](https://www.ubldigital.com/UBL-Asaan-Digital-Account))

On the website: **UBL Smart Account, Islamic**

- **Who it is for:** Resident Pakistanis of 18 years or more with a valid CNIC and a mobile number that is registered to it. Not for people who already have a UBL account. One account per person. ([page](https://www.ubldigital.com/UBL-Smart-Account))
- **Deposit or balance to open it:** No initial deposit and no minimum balance. ([page](https://www.ubldigital.com/UBL-Smart-Account))
- **Limits:** Highest balance PKR 3,000,000, debit per month PKR 1,000,000. ([page](https://www.ubldigital.com/UBL-Smart-Account))

### UBL Ameen @ Work, UBL Ameen Employee Banking Account (current and savings)

- **Who it is for:** Employees with a payroll account whose employer has an arrangement with UBL Ameen @ Work. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/UBL-Ameen-Network/UBL-Ameen-Employee-Banking))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/UBL-Ameen-Network/UBL-Ameen-Employee-Banking))

### UBL Ameen Urooj Account

- **Who it is for:** Women only. The page says "resident women" in one place and "either Resident or NRP" in another, see "Conflicts". In a joint account the first holder must be a woman, the second can be a man. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Urooj-Account))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Urooj-Account))

### Senior citizens (the PDF has no such account)

On the website: **UBL Ameen Zindagi Account (the PDF does not say for whom it is)**

- **Who it is for:** Individuals of 60 years or above. In a joint account the first holder must be 60 or above. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Zindagi-Account))
- **Deposit or balance to open it:** PKR 100. No minimum or maximum balance after that. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Zindagi-Account))

### UBL Ameen Minor Saving Account

- **Who it is for:** Children under 18 years. A parent or a guardian named by a court opens it. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Minor-Saving-Account))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/Ameen-Minor-Saving-Account))

### Students (the PDF has no such account)

- **Who it is for:** not found: the list of Ameen accounts names no account for students
- **Deposit or balance to open it:** not found

### UBL Ameen Pensioner Current Account and Saving Account

- **Who it is for:** Employees of the Government or half-government organizations, only to receive a pension. No joint account, one account per person. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Pensioners-Account))
- **Deposit or balance to open it:** No initial deposit and no minimum balance. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Pensioners-Account))

### UBL Ameen Freelancer Account

- **Who it is for:** Individuals who work as freelancers only. ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/UBL-Ameen-Freelancer-Account))
- **Deposit or balance to open it:** not found: the page names a balance only for free services, not for the opening

### Names that belong to no group

- UBL Ameen Good Citizen Account: for filers and non-filers, not for an age. Words: "This category includes Non-Filer customers with No Balance Requirement." ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/ameen-good-citizen-account)); "This category includes Active Tax Payer/ Filer customers with No Balance Requirement." ([page](https://www.ubldigital.com/Banking/UBL-Ameen/Retail-Banking-Products/ameen-good-citizen-account)).
- UBL Ameen Esaar Account: for all individuals, opens with PKR 100. Words: "All individuals (Single or Joint) with valid identity document" ([page](https://www.ubldigital.com/Banking/UBL-Ameen/UBL-Ameen-Esaar-Account)); "The account can be opened with minimum deposit of PKR 100/-." ([page](https://www.ubldigital.com/Banking/UBL-Ameen/UBL-Ameen-Esaar-Account)).

## MCB (conventional)

### MCB Asaan Account

- **Deposit or balance to open it:** Opening deposit PKR 100. No minimum balance. ([page](https://www.mcb.com.pk/personal/deposit-accounts/current-deposit/mcb-asaan-account), web search, page not opened) **Not for chat answers.**
- **Who it is for:** not checked, the site refused access

### Other entries of the PDF files (21)

Who it is for, and the deposit or balance to open it: not checked, the site refused access.

- MCB regular current account
- MCB regular savings account
- MCB Direct: MCB Asaan Digital Current Account and Savings Account (also the two Remittances accounts)
- MCB Salary Club Current Account
- MCB Salary Club Savings Account
- MCB Works Basic Current
- MCB Works Classic Current
- MCB Works Classic Plus Current
- MCB Works Premium Current
- MCB Nayab Savings Account
- MCB Nayab Current Account
- MCB Senior Citizens Account (Current and Savings)
- MCB Young Current Account
- MCB Young Savings Account
- MCB Teenager Account (Current and Savings)
- MCB Fun Club Account
- MCB: accounts of students (no product name)
- MCB Pensioners Account (Current and Savings)
- MCB Freelancer Pak Rupee Current Account
- MCB Freelancer Pak Rupee Savings Account
- MCB Freelancer Exporter Special Foreign Currency Account (USD, GBP, EUR)

## Allied Bank (conventional)

### Allied Current Account (categories 1001, 1008)

- **Deposit or balance to open it:** Opening deposit PKR 1,000. ([page](https://www.abl.com/minimum-balance-pakistani-banks/), web search, page not opened) **Not for chat answers.**
- **Deposit or balance to open it:** Minimum balance Rs. 25,000 for the conventional current account. It differs from the PDF and from another page of the site, see "Conflicts". ([page](https://www.abl.com/islamic/islamic-vs-conventional-banking/), web search, page not opened) **Not for chat answers.**
- **Who it is for:** not checked, the site refused access

### Allied Asaan Account (the PDF has no such account)

- **Who it is for:** Individuals who may have no formal papers about their income, people in Pakistan without a bank account or with little access to banks. ([page](https://www.abl.com/personal/accounts/), website, read by me)
- **Who it is for:** Residents with a CNIC or SNIC. ([page](https://www.abl.com/personal/accounts/current/allied-asaan-account/), web search, page not opened) **Not for chat answers.**
- **Deposit or balance to open it:** No minimum balance. ([page](https://www.abl.com/personal/accounts/), website, read by me)
- **Deposit or balance to open it:** No minimum balance. ([page](https://www.abl.com/personal/accounts/current/allied-asaan-account/), web search, page not opened) **Not for chat answers.**
- **Deposit or balance to open it:** Opening deposit PKR 100. ([page](https://www.abl.com/minimum-balance-pakistani-banks/), web search, page not opened) **Not for chat answers.**
- **Variants:** Current and saving, conventional. ([page](https://www.abl.com/personal/accounts/current/allied-asaan-account/), web search, page not opened) **Not for chat answers.**
- **Claim of the bank:** "zero service charges". This is only the claim of the bank. It does not mean that cards or cheque books are free. ([page](https://www.abl.com/personal/accounts/), website, read by me)

### Allied Basic Banking Account

- **Deposit or balance to open it:** Opening deposit PKR 1,000. ([page](https://www.abl.com/minimum-balance-pakistani-banks/), web search, page not opened) **Not for chat answers.**
- **Who it is for:** not checked, the site refused access

### Other entries of the PDF files (13)

Who it is for, and the deposit or balance to open it: not checked, the site refused access.

- Allied Regular Saving Account
- Allied Salary Management Account, current (categories 1015, 1024, 1027, 1028)
- Allied Salary Management Account, saving (categories 6029, 6030)
- Allied Khanum Current Account (Regular/Asaan)
- Allied Khanum Saving Account (Regular/Asaan)
- Allied Senior Citizen Current Account (Regular/Asaan)
- Allied Senior Citizen Saving Account (Regular/Asaan)
- Allied Youth / Youth Asaan Account
- Allied Rising Star category (Pocket Money Account)
- Allied: accounts of students (no product name)
- Allied: pension accounts of the Government (no product name)
- Allied Freelancer Account, current (category 1037)
- Allied Freelancer Account, saving (category 6040)

## Meezan Bank (islamic)

### Meezan Rupee Current Account

- **Who it is for:** Individuals, sole proprietors, partnerships and limited companies. Freelancers too, with proof of income. ([page](https://www.meezanbank.com/rupee-current-account/))
- **Deposit or balance to open it:** Rs. 100. No initial deposit for freelancers, people who receive Zakat, students, and employees of the Government for salary or pension (also widows and children with a family pension). ([page](https://www.meezanbank.com/rupee-current-account/))

### Meezan Asaan Current Account

On the website: **Meezan Asaan Current Account**

- **Who it is for:** Residents with Pakistani nationality only, for customers with limited proof of income. ([page](https://www.meezanbank.com/asaan-current-account/))
- **Deposit or balance to open it:** Rs. 100. ([page](https://www.meezanbank.com/asaan-current-account/))
- **Limits:** Highest balance Rs. 3,000,000, debit Rs. 1,000,000 per month. ([page](https://www.meezanbank.com/asaan-current-account/))

On the website: **Meezan Asaan Savings Account**

- **Who it is for:** Residents with Pakistani nationality only, for customers with limited proof of income. ([page](https://www.meezanbank.com/asaan-savings-account/))
- **Deposit or balance to open it:** Rs. 100. ([page](https://www.meezanbank.com/asaan-savings-account/))
- **Limits:** Highest balance Rs. 3,000,000, debit Rs. 1,000,000 per month. Remittances from abroad may go above the balance. ([page](https://www.meezanbank.com/asaan-savings-account/))

On the website: **Meezan Digital Asaan Account (current and savings)**

- **Who it is for:** Resident Pakistanis. Only for new customers of the bank. One account per customer. ([page](https://www.meezanbank.com/digital-asaan-account/))
- **Deposit or balance to open it:** No initial deposit. ([page](https://www.meezanbank.com/digital-asaan-account/))
- **Limits:** Highest balance Rs. 3,000,000, debit Rs. 1,000,000 per month. ([page](https://www.meezanbank.com/digital-asaan-account/))

### Meezan Plus Account

- **Who it is for:** Individuals, sole proprietors, partnerships and companies. ([page](https://www.meezanbank.com/plus-account/))
- **Deposit or balance to open it:** Rs. 1,000. ([page](https://www.meezanbank.com/plus-account/))

### Meezan savings account (the PDF gives no product name)

On the website: **Meezan Rupee Savings Account**

- **Who it is for:** Individuals, sole proprietors, partnerships and limited companies. Freelancers too, with proof of income. ([page](https://www.meezanbank.com/rupee-savings-account/))
- **Deposit or balance to open it:** Rs. 100. No initial deposit for people who receive Zakat, students, and employees of the Government for salary or pension (also widows and children with a family pension). ([page](https://www.meezanbank.com/rupee-savings-account/))

### Meezan salary account

On the website: **Meezan Payroll Partner**

- **Who it is for:** Employees whose employer pays the salaries through Meezan Payroll Partner. ([page](https://www.meezanbank.com/payroll-partner/))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.meezanbank.com/payroll-partner/))

### Women (the PDF has no such account)

On the website: **Meezan Women First Account**

- **Who it is for:** Resident Pakistani women only. ([page](https://www.meezanbank.com/women-account/))
- **Deposit or balance to open it:** 100 of the currency of the account (PKR, USD, GBP or EUR). No minimum balance after that. ([page](https://www.meezanbank.com/women-account/))

### Meezan Senior Citizen Account

- **Who it is for:** Pakistani nationals of 60 years or above, also widows and differently-abled persons of any age. Pakistanis who live abroad can open it too, with their own rules. One account per CNIC. ([page](https://www.meezanbank.com/senior-citizen-account/))
- **Deposit or balance to open it:** No minimum balance. The page does not name an opening deposit. ([page](https://www.meezanbank.com/senior-citizen-account/))

### Youth and minors (the PDF has no such account)

On the website: **Meezan Kids Club Account**

- **Who it is for:** Children under 12 years. ([page](https://www.meezanbank.com/kids-club-account/))
- **Deposit or balance to open it:** Rs. 500. ([page](https://www.meezanbank.com/kids-club-account/))

On the website: **Meezan Teens Club Account**

- **Who it is for:** Teenagers of 12 to 18 years. ([page](https://www.meezanbank.com/teens-club-account/))
- **Deposit or balance to open it:** Rs. 1,000. ([page](https://www.meezanbank.com/teens-club-account/))

### Meezan Asaan Student Account

- **Who it is for:** Students of 18 to 24 years. ([page](https://www.meezanbank.com/digital-asaan-student-account/))
- **Deposit or balance to open it:** No initial deposit. ([page](https://www.meezanbank.com/digital-asaan-student-account/))
- **Limits:** Highest balance PKR 3,000,000, debit PKR 1,000,000 per month. ([page](https://www.meezanbank.com/digital-asaan-student-account/))

### Pensioners (the PDF has no such account)

- **Who it is for:** not found: the list of accounts names no pensioner account

On the website: **Meezan Rupee Current Account**

- **Deposit or balance to open it:** No pensioner account. The Rupee Current Account needs no initial deposit if a Government employee opens it for a pension. ([page](https://www.meezanbank.com/rupee-current-account/))

### Freelancers (the PDF has no such account)

On the website: **Meezan Freelancer Account (current and savings, PKR and foreign currency)**

- **Who it is for:** Freelancers only. ([page](https://www.meezanbank.com/freelancer-accounts/))
- **Deposit or balance to open it:** not found: the page names no deposit or balance

On the website: **Meezan Digital Freelancer Account (current and savings)**

- **Who it is for:** Pakistanis who live in Pakistan and provide digital or online services. Only for new customers of the bank. One account per customer. ([page](https://www.meezanbank.com/digital-freelancer-account/))
- **Deposit or balance to open it:** No initial deposit. ([page](https://www.meezanbank.com/digital-freelancer-account/))

## Count

89 entries of the PDF files and 1 only from the website, 216 rows: 91 found (78 website, 3 website, read by me, 10 web search, page not opened), 22 not found, 103 not checked.
