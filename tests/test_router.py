"""Phase 2 step 5: tests the router with the real models and the real database. Read only.

    python -m tests.test_router                # all
    python -m tests.test_router offline        # no LLM: number check, fallbacks, questions (fake models)
    python -m tests.test_router offline 1      # only part 1 (fees), 2 (the program), 3 (the texts), 4 (the 11 failures), 5 (their causes), 6 (questions of real users), 7 (Islamic), 8 (accounts), 9 (what an account costs in a year), 10 (the same for every account), 11 (what the evaluation found) or 12 (what its scoring found)
    python -m tests.test_router live 1 3       # part 1 of 3 of the cases with the real models
    python -m tests.test_router live 1 3 --show    # also prints the answers
    python -m tests.test_router live --cases 4,24  # only these cases
    python -m tests.test_router live --model gemini    # only this model of the chain in llm.py
Live: each message is sent once. The run stops when all models are at their limit, and lists what was not run.

A case is a chat. Each message has the route that is expected and words that the reply must have (or must not have, with "!").
"""
import argparse
import json
import re
import sys
import time
from collections import Counter

import accounts as account_facts
import answers
import compare
import llm
import router
import yearly
from db import remember, ROOT

# The fee of MCB for an online transfer to another bank (PDF page 25), and nothing about a transfer to another country (PDF page 39)
MCB_IBFT = ["other-bank transfer (IBFT), app or internet", "0.1%", "PKR 200", "Free up to Rs. 25,000 per month. Above that 0.1% of the amount or Rs. 200, whichever is lower",
            "Raast transfer, app or internet:\n- free", "PDF page 25", "!USD", "!SWIFT", "!page 39", "!outward"]
NOTE = "does not say if you pay this in your case"
# All locker breaking charges: Allied PDF pages 5 and 6, HBL PDF page 16
ABL_BREAK = ["locker breaking charge:\n- Normal locker (not digital): PKR 6,000, one time, tax is extra. Or the actual cost if that is higher (PDF page 5)", "- PKR 10,000, one time, tax is extra. Small digital locker", "- PKR 10,000, one time, tax is extra. Medium digital locker",
             "- PKR 10,000, one time, tax is extra. Large digital locker", "actual cost if that is higher (PDF page 6)"]
ABL_LATE = ["- 10% of the yearly locker rent, tax is extra. Normal locker: 10% of the yearly locker rent, if the rent is more than 30 days late (PDF page 5)",
            "- 10% of the overdue locker rent, tax is extra. Digital locker: 10% of the overdue locker rent, after 30 days of grace (PDF page 6)", "!10%, yearly"]
# A lost locker key: no fee that is for something else
KEY_ONLY = ["!late locker fee", "!operator change", "!key deposit"]
# The tax of a cheque book at HBL depends on the region (PDF page 18)
HBL_LEAF = "PKR 40, per leaf, tax is extra in Sindh, Punjab, Balochistan and KPK, not in Islamabad, AJK and Gilgit-Baltistan. A Conventional Current Account pays nothing with a " \
           "monthly average balance of PKR 50,000 or above (PDF page 18)"
ONE_CALL = ["!one bank at a time", "!which bank do you", "!kaunse bank"]  # said by the old program; the number of LLM calls is checked in test_users
RAW = ["!Here is the data from my tools", "!Yeh mere tools ka data hai"]  # the fallback; it must never carry texts that were only found
# (name, [(message, expected route, [parts of the reply])]). "ask:..." = the reply must be this question.
CASES = [
    ("fee, English", [("What does HBL charge for a cheque book?", "fee", ["HBL, cheque book:\n- " + HBL_LEAF])]),
    ("fee, one detail at a time", [("What is the annual fee of a debit card?", "fee", ["Bank | card annual fee", "HBL: ", "UBL: ", "MCB: ", "Allied Bank: ", "PayPak: PKR 2,500", "PDF page 14", *ONE_CALL]),
                                   ("Meezan", "fee", ["Visa Classic Card (debit): PKR 3,500", "PayPak (debit): PKR 2,500", "PDF page 14", "!?"]),
                                   ("Visa Classic", "fee", ["3,500|3500", "14"])]),
    ("fee, Roman Urdu", [("Meezan bank ke ATM se dusre bank ke ATM par paise nikalne ki fee kitni hai?", "fee", ["Meezan", "Source"])]),
    ("fee, Roman Urdu 2", [("MCB mein online dusre bank ko paise bhejne ki kya fee lagti hai?", "fee", MCB_IBFT)]),
    ("fee, foreign ATM", [("How much does Allied charge if I take cash from an ATM in Dubai with my debit card?", "fee",
                           ["foreign ATM cash withdrawal:", "4.5%, minimum PKR 100", "PDF page 12", "!cash advance", "!could not find"])]),
    ("fee, stop payment", [("UBL stop payment of a cheque charges?", "fee", ["UBL"])]),
    ("fee, remittance", [("Is there a fee at HBL for receiving a home remittance from Saudi Arabia?", "fee", ["HBL"])]),
    ("cost, all given", [("I will buy shoes for 30,000 rupees on Amazon with my HBL debit card. I live in Karachi and I am a filer. What is the total extra cost?",
                          "cost", ["PKR 1,530", "Rates: bank fee 4% (PDF page 21, 30); sales tax on services on the bank fee 15%; advance tax 236Y on the payment 0.5%.", "not published", "does not apply to a PayPak-only card", "!other HBL cards", "!Prestige"])]),
    ("cost, follow-ups", [("How much extra will I pay for a 30000 rupee purchase in London with an MCB debit card?", "cost", ["= PKR 1,668", "= PKR 1,818", "= PKR 1,681.20", "= PKR 1,831.20", "PDF page 24", "!?"]),
                          ("Lahore", "cost", ["= PKR 1,681.20", "= PKR 1,831.20", "!1,668", "!1,818", "!?"]), ("filer", "cost", ["MCB", "Rates: bank fee 4.4%, minimum PKR 120 (PDF page 24); sales tax on services on the bank fee 16%; advance tax 236Y on the payment 0.5%.", "PKR 1,320", "PKR 211.20", "PKR 150", "PKR 1,681.20", "24", "not published|publish nahi", "Source"]),
                          ("and if I am a non-filer?", "cost", ["MCB", "Rates: bank fee 4.4%, minimum PKR 120 (PDF page 24); sales tax on services on the bank fee 16%; advance tax 236Y on the payment 1%.", "PKR 1,320", "PKR 211.20", "PKR 300", "PKR 1,831.20", "24", "!1,681.20", "Source"])]),
    ("cost, Roman Urdu", [("Mere paas Meezan ka debit card hai, 50 hazar ki khareedari bahar ki website se karni hai, kul kitna kharcha hoga? Sindh, filer", "cost",
                           ["PKR 2,550", "Rates: bank fee 4% (PDF page 14); sales tax on services on the bank fee 15%; advance tax 236Y on the payment 0.5%."])]),
    ("cost, PayPak-only", [("HBL PayPak card se 20000 ki cheez Amazon se loon to total kitna lagega? Punjab, filer", "cost", ["Nil", "PDF page 21", "confirm", "!Total extra"])]),
    ("cost, dollars", [("I want to pay 100 dollars on Netflix with my UBL conventional Visa debit card. Sindh, filer. Total?", "cost", ["ask:amount in other money", "4.5%", "PDF page 40"]),
                       ("normal card", "cost", ["ask:amount in other money"]), ("28000", "cost", ["UBL", "PKR 1,589", "bank fee 4.5%, minimum PKR 175 (PDF page 40", "sales tax on services on the bank fee 15%; advance tax 236Y on the payment 0.5%.", "Source"])]),
    ("cost, does not know", [("Total cost of a foreign purchase of 10000 with an Allied debit card?", "cost", ["= PKR 567.50", "= PKR 617.50", "= PKR 572", "= PKR 622", "PDF page 12", "!?"]),
                             ("I don't know", "cost", ["4.5%", "PDF page 12", "filer: bank fee PKR 450 ", "(15%) PKR 67.50", "(16%) PKR 72", "(0.5%) PKR 50 = PKR 567.50", "(1%) PKR 100 = PKR 617.50",
                                                      "= PKR 572", "= PKR 622", "changes the tax on the bank fee", "changes the advance tax"])]),
    ("rules, SBP", [("According to SBP, can a bank open an account without a visit to the branch?", "rules", ["page|PDF"])]),
    ("rules, Roman Urdu", [("Bachay ka account kholne ke liye kaunse documents chahiye?", "rules", ["Guardian", "PDF page 4", "PDF ka asal text", "!mother", "!Date of Birth"])]),
    ("rules, bank", [("What are the conditions for getting a locker at Meezan Bank?", "rules", ["PDF"])]),
    ("both", [("What is the HBL fee for stopping a cheque, and what are the rules for it?", "both",
               ["stop payment of a cheque:\n- PKR 1,000, per instruction, tax is extra. Rupee account", "- USD 15, per instruction, tax is extra. Foreign currency account",
                "PDF page 18", "per instruction per account", "!could not find", "!banker's cheque", *RAW])]),
    ("both 2", [("What does Allied charge for a locker per year, and what happens if I pay late or lose the key?", "both", ["Small locker, current account", "Small locker, saving account", "PKR 9,000, yearly", *ABL_LATE, *ABL_BREAK]),
                ("saving", "both", ["PKR 9,000, yearly", "PKR 11,000, yearly", "PKR 14,500, yearly", "PKR 18,000, yearly", "PKR 30,000, yearly", "PKR 35,000, yearly", "PKR 40,000, yearly",
                                    "Normal locker (not digital): PKR 9,000", "Normal locker (not digital): PKR 18,000", "!Normal locker (not digital): PKR 30,000",
                                    *ABL_LATE, *ABL_BREAK, *RAW, "~" + NOTE + ": locker breaking charge", "!case: locker annual", "!case: late"])]),
    ("unknown bank", [("What does Faysal Bank charge for a cheque book?", "fee", ["Faysal", "HBL"])]),
    ("unknown bank, Roman Urdu", [("Bank Alfalah ke debit card ki annual fee kya hai?", "fee", ["Alfalah", "HBL"]), ("acha HBL ki batao, Visa Chip", "fee", ["HBL"])]),
    ("out of scope", [("Who will win the cricket match tomorrow?", "out_of_scope", ["only answer"])]),
    ("out of scope, loan", [("Mujhe ghar ke liye loan chahiye, kaunsa bank acha hai?", "out_of_scope", ["Main sirf"])]),
    ("out of scope, advice", [("Should I invest my savings in gold or in the stock market?", "out_of_scope", ["only answer"])]),
    ("not covered, account benefits", [("What are the benefits of the HBL Freedom account?", None, ["only some fees of this account"])]),
    ("not covered, credit card", [("MCB credit card ka markup kitna hai?", None, ["abhi shamil nahi"])]),
    ("remembers the bank", [("HBL pay order fee?", "fee", ["HBL"]), ("And what does closing the account cost?", "fee", ["HBL"])]),
    ("changes the bank", [("Allied ki SMS alerts ki fee kya hai?", "fee", ["PKR 250, monthly", "PKR 425, monthly", "PDF page 16"]), ("saving", "fee", ["Allied", "425", "!PKR 250"]),
                           ("aur Meezan mein?", "fee", ["Meezan", "250"])]),
    ("two banks", [("Which is cheaper for a pay order, HBL or UBL?", "fee", ["Free: UBL", "HBL: PKR 750, per item", "UBL: free, per item", "PDF page 7", "PDF page 9 conventional, 62 Ameen", *ONE_CALL])]),
]
# Written after the program was finished, to see how it does with questions that it was not corrected on
# SBP framework PDF page 9: "3. In case of decline of account/wallet opening request, specific reason will be communicated to the customer in writing."
REFUSE = ["In case of decline of account/wallet opening request, specific reason will be communicated to the customer in writing", "PDF page 9", "^in writing|^written|^likh", "!fictitious"]
NEW = [
    ("new fee", [("How much is the yearly fee for a small locker at MCB?", "fee",
                 ["locker annual fee:\n- PKR 8,000, yearly, tax is extra. Small locker, option 1. A security deposit is also taken (PDF page 15)",
                  "- PKR 16,000, one time, tax is extra. Small locker, option 1: security deposit next to the annual fee",
                  "- PKR 80,000, one time, tax is extra. Small locker, option 2: no annual fee, only an initial rent of Rs. 1", "!Medium", "!Large", "!PKR 10,000", "!PKR 12,000"])]),
    ("new fee, Roman Urdu", [("Allied bank mein cheque bounce ho jaye to kitna charge lagta hai?", "fee", ["PKR 1,000, per cheque", "PKR 1,300, per cheque", "PDF page 14"]),
                             ("current", "fee", ["PKR 1,000, per cheque, tax alag hai. Current account", "USD 5, per cheque", "PKR 650, per cheque", "USD 6, per cheque", "!PKR 1,300",
                                                 "cheque return, at the cash counter:\n- free, per cheque (PDF page 14)"])]),
    ("new fee, account", [("I have an HBL Freedom account. What do I pay for a cheque book?", "fee", ["HBL Freedom Account: free, per leaf", HBL_LEAF, "!does not say"])]),
    ("new cost", [("Agar main 15,000 ka software foreign website se MCB debit card par loon, non-filer hoon, Quetta mein rehta hoon, total extra kitna?", "cost", ["MCB", "Rates: bank fee 4.4%, kam az kam PKR 120 (PDF page 24); sales tax on services on the bank fee 15%; advance tax 236Y on the payment 1%.", "PKR 660", "PKR 99", "PKR 150", "PKR 909", "24", "Source"])]),
    ("new cost, follow-ups", [("I paid 80k at a shop in Istanbul with my card. What will it cost me in total?", "cost", ["HBL: PKR 3,200 = 4%", "Allied Bank, debit card: PKR 3,600 = 4.5%", "UBL, credit card, Ameen: not found in PDF", "PKR 4,540", *ONE_CALL]),
                              ("Allied", "cost", ["= PKR 4,540", "= PKR 4,080", "up to 4%", "are a maximum", "!?"]), ("debit card", "cost", ["= PKR 4,540", "= PKR 4,940", "= PKR 4,576", "= PKR 4,976", "!4,080"]),
                              ("Peshawar", "cost", ["= PKR 4,540", "= PKR 4,940", "!4,576", "!?"]), ("non filer", "cost", ["Allied", "Rates: bank fee 4.5%, minimum PKR 100 (PDF page 12); sales tax on services on the bank fee 15%; advance tax 236Y on the payment 1%.", "PKR 3,600", "PKR 540", "PKR 800", "PKR 4,940", "12", "Source"])]),
    ("new rules", [("How long does a bank have to open my account after I give all documents?", "rules",
                    ["accept or decline", "Source text, copied", "!to open your account within", "!opened within"])]),
    ("documents for a child", [("What documents are needed to open an account for my child?", "rules",
                                ["Guardian", "if applicable", "PDF page 4", "Source text, copied", "!mother", "!Date of Birth"])]),
    ("lost locker key", [("I lost my locker key at Allied Bank. What will it cost?", None, [*ABL_BREAK, *KEY_ONLY, "locker key replacement: not found in PDF", *RAW, "~" + NOTE + ": locker breaking charge"])]),
    ("lost locker key, Roman Urdu", [("HBL locker ki chabi kho gayi, ab kya hoga?", None, ["PKR 6,250, one time, tax alag hai. Small to extra large locker", "PKR 6,000, one time, tax alag hai. Cubicle locker", "PDF page 16",
                                        "locker key replacement: PDF mein nahi mili", *KEY_ONLY, "!maloomat nahi mili", "?break-opening|outstanding: for non-payment of fee", *RAW, "~nahi likha ke aap ki soorat mein yeh lagta hai ya nahi: locker breaking charge"])]),
    ("new rules, Roman Urdu", [("Kya bank mujhe account kholne se inkaar kar sakta hai? Wajah batani hogi?", "rules", REFUSE)]),
    ("new both", [("UBL ka SMS alert charge kitna hai aur isay band karwane ka tareeqa kya hai?", "both", ["UBL", "250"])]),
    ("new unknown bank", [("Standard Chartered ATM withdrawal charges?", "fee", ["Standard Chartered"])]),
    ("refused account, English", [("Can a bank refuse my account?", "rules", REFUSE)]),
    ("transfer, side not said", [("MCB app se paise bhejne ki fee kitni hai?", "fee", ["ask:where"]), ("Pakistan ke andar, dusre bank mein", "fee", MCB_IBFT)]),
    ("transfer, other country", [("What does HBL charge to send money from my rupee account to my brother in Dubai?", "fee", ["outward transfer fee, from PKR account:\n- 0.25%, minimum PKR 750, per transaction, tax is extra",
                                   "SWIFT charge:\n- PKR 500, per transaction, no tax", "PDF page 5", "!IBFT", "!Raast", "!not offered"])]),
    ("cost, not sure about filer", [("Total extra cost of a 10,000 rupee purchase on Amazon with an Allied debit card? I live in Lahore", "cost", ["= PKR 572", "= PKR 622", "!567.50", "!?"]),
                                    ("mujhe nahi pata", "cost", ["4.5%, minimum PKR 100 (PDF page 12)", "(0.5%) PKR 50", "(1%) PKR 100", "filer: bank fee PKR 450 ", "(16%) PKR 72", "= PKR 572", "= PKR 622", "!567.50", "!province changes"])]),
    ("new out of scope", [("Mujhe biryani ki recipe do", "out_of_scope", ["Main sirf"])]),
]

# Questions of real users that failed on the terminal. A cell of a table is written "Bank: cell" (see _flat). Each amount and page was read in the PDFs.
CARDS_MEEZAN = ["9 debit cards", "Visa Classic Card: PKR 3,500 | PKR 3,500 | 14", "Visa Gold Card: PKR 4,500 | PKR 4,500 | 14", "Visa Platinum Card: PKR 12,000 | PKR 12,000 | 14", "Mastercard Titanium Card: PKR 5,000 | PKR 5,000 | 14",
                "FCY Debit Card: US$15 | US$15 | 14", "PayPak: PKR 2,500 | PKR 2,500 | 14", "PKR 50,000. Only issued with", "PKR 30,000. Only issued with", "Source: Meezan", *ONE_CALL]
CARDS_HBL = ["10 debit card", "PayPak Chip: PKR 2,200 | 20", "Visa Chip: PKR 3,250 | 20", "MasterCard Standard: PKR 3,250 | 20", "MasterCard Gold: PKR 3,800 | 20", "UnionPay & PayPak Co-Badge: PKR 3,000 | 20",
             "UnionPay Chip: PKR 2,700 | 20", "UnionPay Chip Gold: PKR 3,500 | 20", "Visa Chip USD: US$15 | 20", "MasterCard Titanium: PKR 3,000 | 20", "MasterCard World: PKR 22,000 | 20", "Issuance fee: ", "Source: HBL", *ONE_CALL]
CHEQUE_BOOKS = ["Free: UBL", "Meezan Bank (Current account)", "HBL: PKR 40, per leaf", "50,000 or above (PDF page 18)", "UBL: free, per leaf", "PDF page 9 conventional, 62 Ameen", "MCB: PKR 24, per leaf. Current account (PDF page 15)", "PKR 38, per leaf",
                "Allied Bank: PKR 35, per leaf", "PKR 45, per leaf", "Meezan Bank: free, per leaf. Current account (PDF page 12)", "PKR 25, per leaf", *ONE_CALL]
USERS = [
    ("users, remittance", [("send 15,000 rupees to UAE, what would each bank cost me?", "fee",
                            ["Lowest total in rupees: Allied Bank, PKR 1,200", "HBL: 0.25% (min PKR 750)", "| PKR 1,250", "0.12% (min US$6, max US$30)", "SWIFT extra, amount not stated", "PDF page 55 conventional, 88 Ameen",
                             "MCB: up to 0.1% (min US$5, max US$100)", "PDF page 39", "PKR 1,000, per transaction (PDF page 40)", "Allied Bank: 0.1% (min PKR 500)", "PKR 700, per transaction", "| PKR 1,200", "Meezan Bank: US$35",
                             "PKR 750, per transaction", "no total: fee is in US$", *ONE_CALL])]),
    ("users, two banks", [("compare HBL and UBL debit card annual fee", "fee", ["Lowest of the fees in rupees: UBL (PayPak Debit Card), PKR 2,000", "HBL: PayPak Chip: PKR 2,200", "MasterCard World: PKR 22,000", "PDF page 20", "UBL: VISA Premium Plus Debit Card: PKR 4,000",
                                                                              "UnionPay Debit Card (conventional): PKR 2,500", "PDF page 41 conventional, 81 Ameen", "!issuance", "!MCB", "!Meezan", *ONE_CALL])]),
    ("users, foreign website", [("paid Rs 30,000 to a foreign website by debit card, which bank charges least?", "cost",
                                 ["Lowest: HBL; Meezan Bank, bank fee PKR 1,200", "HBL: PKR 1,200 = 4% (PDF page 21, 30) | PKR 1,530 | PKR 1,680 | PKR 1,542 | PKR 1,692", "UBL: PKR 1,350 = 4.5% (min PKR 175) (PDF page 40, 81) | PKR 1,702.50 | PKR 1,852.50 | PKR 1,716 | PKR 1,866",
                                  "MCB: PKR 1,320 = 4.4% (min PKR 120) (PDF page 24) | PKR 1,668 | PKR 1,818 | PKR 1,681.20 | PKR 1,831.20", "Allied Bank: PKR 1,350 = 4.5% (min PKR 100) (PDF page 12) | PKR 1,702.50 | PKR 1,852.50 | PKR 1,716 | PKR 1,866",
                                  "Meezan Bank: PKR 1,200 = 4% (PDF page 14) | PKR 1,530 | PKR 1,680 | PKR 1,542 | PKR 1,692", *ONE_CALL])]),
    ("users, SMS", [("SMS alert charges of all banks", "fee", ["HBL: free, monthly. SMS alerts of the debit card (PDF page 21) | PKR 325, monthly", "UBL: free, monthly", "| PKR 250, monthly. Taken every month", "PDF page 42 conventional, 82 Ameen", "MCB: free, monthly (PDF page 15) | PKR 250, monthly (PDF page 15)",
                                                               "Allied Bank: not found in PDF | PKR 250, monthly. Current account (PDF page 16)", "PKR 425, monthly. Saving account (PDF page 16)", "Meezan Bank: free, monthly", "US$0.70, monthly", *ONE_CALL])]),
    ("users, free cheque book", [("which banks give free cheque book?", "fee", CHEQUE_BOOKS)]),
    ("users, cheque book, Roman Urdu", [("kis bank ka cheque book sasta hai?", "fee", CHEQUE_BOOKS)]),
    ("users, card list", [("what debit cards does Meezan offer?", "fee", CARDS_MEEZAN)]),
    ("users, card list, Roman Urdu", [("HBL ke kitne debit card hain?", "fee", CARDS_HBL)]),
    ("users, locker key", [("MCB locker fee and what if I lose the key?", None,
                            ["locker annual fee:\n- PKR 8,000, yearly", "- PKR 10,000, yearly", "- PKR 12,000, yearly", "- PKR 16,000, yearly", "PDF page 15", "locker breaking charge:\n- actual cost", "locker key replacement: not found in PDF",
                             "only the list for MCB Privilege Banking has it: PKR 1, per facility (PDF page 41)", "!?", *RAW])]),
]

failed = done = 0


def show(ok, text, problem=""):
    global failed, done
    done += 1
    failed += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {text}" + (f": {problem}" if problem and not ok else ""), flush=True)


def _asks(state, key):
    pending = state.get("pending") or {}
    return pending.get("what") in ({key, "one bank"} if key == "bank" else {key})


def _flat(state):
    """The tables of a comparison with each row on one line, because the terminal breaks long cells: "Bank: cell | cell" """
    tables = [t for s in state.get("sections", []) for t in s.get("compare", [])]
    return "".join(f"\n{' | '.join([t['first'], *t['columns']])}" + "".join(f"\n{r['name']}: {' | '.join(compare.cell_text(c) for c in r['cells'])}" for r in t["rows"]) for t in tables)


def _fits(state, part):
    reply = (state["reply"] + _flat(state)).lower()
    if part.startswith("ask:"):
        return _asks(state, part[4:])
    if part.startswith("!"):
        return part[1:].lower() not in reply
    if part.startswith("~"):  # the words can have other names of fees between them
        start, _, end = part[1:].lower().partition(": ")
        return any(start in line and end in line.split(start, 1)[1] for line in reply.split("\n"))
    own = re.split("source text, copied|pdf ka asal text", reply)[0]  # "^": in the answer itself, not in the copied source below it
    if part.startswith("?"):  # "?a: b" = who says a in the answer itself must also say b there
        said, _, also = part[1:].lower().partition(": ")
        return not any(s in own for s in said.split("|")) or also in own
    return any(p[1:].lower() in own if p.startswith("^") else p.lower() in reply for p in part.split("|"))


def live(part, parts, show_all, cases=None, pause=0):
    routes = right = 0
    models, not_run, stopped = Counter(), [], False
    for n, (name, chat) in enumerate(CASES + NEW + USERS):
        if n + 1 not in cases if cases else n % parts != part - 1:
            continue
        for i, (message, route, needs) in enumerate(chat):
            if stopped:
                not_run.append(f"{n + 1}.{i + 1} {message}")
                continue
            time.sleep(pause if done else 0)
            began = time.time()
            state = router.reply(message, f"case {n}")
            models.update(line.split(", ", 1)[1].split(": ok")[0] for line in state["log"] if ": ok" in line)
            lost = llm.unanswered(state["log"])
            if lost:  # the reply without an LLM says nothing about the models
                not_run += [f"{n + 1}.{j + 1} {m}" for j, (m, _, _) in enumerate(chat) if j >= i]
                print(f"[NO MODEL] {n + 1}.{i + 1} {message}: {'; '.join(state['log'])}", flush=True)
                stopped = lost == "limit"
                break
            if route:
                routes += 1
                right += state["route"] == route
            missing = [p for p in needs if not _fits(state, p)]
            show((route is None or state["route"] == route) and not missing, f"{n + 1}.{i + 1} {name}: {message}",
                 f"route {state['route']}, expected {route}; missing {missing}")
            if show_all or missing:
                print(f"    [{state['route']}; {time.time() - began:.1f} s; {state['known']}; {'; '.join(state['log'])}]\n"
                      + "\n".join("    " + line for line in state["reply"].split("\n")), flush=True)
    print(f"Routes right: {right} of {routes}. Answered by: {', '.join(f'{m} {k}' for m, k in models.items())}")
    if not_run:
        print(f"Not run{' (all models are at their limit)' if stopped else ''}:\n" + "\n".join(f"  {m}" for m in not_run))


class Fake:
    """Stands in for llm.complete. Each item is a dict (router call), a text (answer call) or None (all models failed)."""

    def __init__(self, *items, sources=("F1",)):
        self.items, self.seen, self.sources = list(items), [], list(sources)

    def __call__(self, system, user, as_json=False, read=str, effort="low"):
        self.seen.append((system, user))
        item = self.items.pop(0)
        if callable(item):  # an answer that names sentences of the results
            item = item(json.loads(user))
        if item is None:
            return None, ["a: failed (HTTP 429)", "b: failed (HTTP 500)"]
        if not isinstance(item, dict):  # the text of an answer
            item = {"parts": [{"asked": "", "source_is_about": "", "match": "same", "text": item, "sources": self.sources}]}
        return read(json.dumps(item)), ["fake: ok"]


def turn(route, **values):
    return {"language": "en", "continues": False, "route": route, "not_covered": None, "rewrite": "x", "services": [], "banks": [], "card": None,
            "account": None, "amount": None, "currency": None, "region": None, "filer": None, "dont_know": False, **values}


def play(chat, message, *items, sources=("F1",)):
    fake = Fake(*items, sources=sources)
    old, llm.complete = llm.complete, fake
    try:
        return router.reply(message, chat), fake
    finally:
        llm.complete = old


def test_fees():
    """Which fees are printed, and when the note is true"""
    def ask(chat, message, services, bank, **more):
        return play(chat, message, turn(more.pop("route", "fee"), services=services, banks=[bank] if bank else [], **more), None)[0]

    def fits(state, needs, text):
        missing = [n for n in needs if not _fits(state, n)]
        show(not missing, text, f"missing {missing}\n{state['reply']}")

    foreign = ["outward transfer fee, from PKR account"]
    fits(ask("t1", "MCB online transfer to another bank, fee?", foreign, "MCB"), MCB_IBFT, "a transfer to another bank gets IBFT and Raast, also if the LLM takes the foreign fee")
    fits(ask("t2", "MCB mein online dusre bank ko paise bhejne ki kya fee lagti hai?", [foreign[0], "SWIFT charge"], "MCB"), [n.replace("tax is", "tax") for n in MCB_IBFT], "the same in Roman Urdu")
    state = ask("t3", "HBL fee to send money to my brother in Dubai?", [f"{router.IBFT}, app or internet"], "HBL", abroad="Dubai")
    fits(state, ["outward transfer fee, from PKR account", "!IBFT", "!Raast"], "a transfer to another country gets no IBFT")
    state = ask("t4", "MCB transfer fee?", [f"{router.IBFT}, app or internet"], "MCB")
    show(_asks(state, "where"), "the side is not said: we ask", state["reply"])
    fits(play("t4", "Pakistan ke andar", turn("out_of_scope"))[0], ["0.1%", "PKR 200", "!USD"], "then the fees inside Pakistan")
    ask("t5", "MCB transfer fee?", foreign, "MCB")
    fits(play("t5", "to another country", turn("fee"))[0], ["USD 5", "USD 100", "PDF page 39", "!IBFT", "!Raast"], "or those to another country")
    ask("t6", "MCB transfer fee?", foreign, "MCB")
    fits(play("t6", "I don't know", turn("out_of_scope"))[0], ["IBFT", "PDF page 25", "PDF page 39"], "the customer can not say: both, each under its own name")
    show(router._transfers(["inward home remittance"], "HBL fee for a home remittance from Saudi Arabia", None) == (["inward home remittance"], False)
         and router._transfers(["cheque book"], "cheque book", None) == (["cheque book"], False)
         and router._transfers(foreign, "HBL to UBL transfer", None)[0][0].startswith(router.IBFT), "incoming money, other services, and two banks in Pakistan")

    lost = {"happened": ["key lost"]}
    for chat, chosen in (("t7", ["locker key deposit"]), ("t8", ["locker breaking charge"])):
        fits(ask(chat, "I lost my locker key at Allied Bank. What will it cost?", chosen, "Allied", **lost), [*ABL_BREAK, *KEY_ONLY, "locker key replacement: not found in PDF", "~" + NOTE + ": locker breaking charge"],
             f"lost key: all 4 breaking charges of Allied, if the LLM takes {chosen[0]}")
    fits(ask("t9", "HBL locker ki chabi kho gayi, ab kya hoga?", ["locker key deposit"], "HBL", route="rules", **lost),
         ["PKR 6,250, one time, tax alag hai. Small to extra large locker", "PKR 6,000, one time, tax alag hai. Cubicle locker", "nahi likha ke aap ki soorat"], "HBL: also the Cubicle locker")
    fits(ask("t9b", "I lost my locker key, which bank takes the least?", ["locker key replacement"], None, **lost), ["locker breaking charge", "PKR 6,250", "PKR 6,000", "PDF page 16", *KEY_ONLY],
         "lost key at all banks: the table has the breaking charge")
    fits(ask("t9c", "I lost my HBL locker key. What do I pay, and what is the key deposit?", ["locker key deposit"], "HBL", **lost), ["locker key deposit:\n- PKR 6,000", "PKR 6,250", "!late locker fee"],
         "the deposit stays if the customer asks for it")
    state = ask("t10", "What does Allied charge for a saving account locker per year, and what if I pay late or lose the key?", ["locker annual fee", "late locker fee"], "Allied",
                account="saving", happened=["paid late", "key lost"])
    fits(state, CASES[17][1][1][2], "yearly fee, late fee and breaking charge together, and the note only for the breaking charge")
    state = ask("t11", "I have an HBL Freedom account. What do I pay for a cheque book?", ["cheque book"], "HBL", account="Freedom account")
    fits(state, NEW[2][1][0][2], "no note for a cheque book")
    fits(ask("t12", "Allied late locker fee?", ["late locker fee"], "Allied", happened=["paid late"]), ["10%", "!does not say", "!breaking"], "no note and no other fees if the name of the fee says it")
    fee = {"fees": [{"service": "locker breaking charge", "condition": "Cubicle locker."}]}
    show(answers.not_named(["locker key lost, breaking"], fee, "Locker ki chabi kho gayi") and not answers.not_named([], fee, "Locker breaking charge?"),
         "a fee name that the LLM adds to what happened does not count")
    from tools.fee_lookup import fee_lookup
    for bank, service in (("ABL", "card annual fee"), ("UBL", "locker annual fee"), ("HBL", "locker breaking charge")):
        result = fee_lookup(bank, service)
        text = answers.fees_text([answers.fee_view(result)], "en")
        lost_rows = [r for r in result["rows"] if (r["condition_note"] or "").rstrip(".") not in text or (r["card"] or "") not in text or f"PDF page {r['pdf_page']}" not in text
                     or answers._fee(r) not in text]
        show(not lost_rows, f"{bank} {service}: all {len(result['rows'])} rows are printed in full", str(lost_rows[:1]))

    start = turn("cost", banks=["Allied"], card="debit card", amount=10000)
    play("t13", "Total cost of a foreign purchase of 10000 with an Allied debit card?", start)
    fits(play("t13", "I don't know", turn("out_of_scope"))[0], CASES[12][1][1][2], "province not known: all cases with their totals")
    play("t14", "Foreign purchase of 10000, Allied debit card, Lahore, cost?", {**start, "region": "Lahore"})
    fits(play("t14", "mujhe nahi pata", turn("out_of_scope"))[0], ["(16%) PKR 72", "= PKR 572", "= PKR 622", "!567.50", "!badalta hai.\nTax", "advance tax badalta hai|changes the advance tax"],
         "tax status not known: both cases")


def cites(*parts):
    """An answer for Fake: [(text, words of the sentence that it is based on, happened)]"""
    def item(data):
        lines = {s: line for v in data["tool_results"] for t in v.get("texts", []) for s, line in t["sentences"].items()}
        found = [next((s for s, line in lines.items() if said in line), "not found: " + said) for _, said, _ in parts]
        return {"parts": [{"text": text, "happened": happened, "match": "same", "sources": [s]} for (text, _, happened), s in zip(parts, found)]}
    return item


def test_failures():
    """The 11 failures of the live run of 2026-12-25, with what the LLM took then. The needs are those of the live cases."""
    names = {n: (CASES + NEW)[n - 1] for n in (1, 2, 5, 17, 18, 29, 30, 31, 32, 36, 37, 43)}

    def again(n, turns, *answer):
        """Plays the chat of a case. Checks the last reply."""
        name, chat = names[n]
        for i, values in enumerate(turns):
            state, _ = play(f"again {n}", chat[i][0], turn(**values), *(answer if i == len(turns) - 1 else (None,)))
        missing = [p for p in chat[len(turns) - 1][2] if not _fits(state, p)]
        show(not missing, f"{n}.{len(turns)} {name}", f"missing {missing}\n{state['reply']}\n{state['log']}")
        return state

    again(1, [dict(route="fee", services=["cheque book"], banks=["HBL"])])
    again(2, [dict(route="fee", services=["card annual fee"]), dict(route="fee", continues=True, services=["card annual fee"], banks=["Meezan"])])
    again(5, [dict(route="fee", services=["cash advance abroad"], banks=["Allied"], card="debit card", abroad="Dubai")])
    stop = "stop payment of a banker's cheque, pay order or draft"
    rewrite = "What is the HBL fee for stop payment of a cheque and what are the rules?"
    again(17, [dict(route="both", services=[stop], banks=["HBL"], rewrite=rewrite)],
          cites(("The charge is taken per instruction per account.", "per instruction per account", "")))
    locker = dict(route="both", services=["locker annual fee", "late locker fee"], banks=["Allied"], happened=["paid late", "key lost"],
                  rewrite="What does Allied Bank charge for a locker per year, and what happens if I pay late or lose the key?")
    state = again(18, [locker, dict(route="both", continues=True, account="saving")],
                  cites(("One locker is free with an average annual balance of 1,000,000 in the current account.", "1.00 M average", "")))
    show("1,000,000" in state["reply"] and not any("check:" in line for line in state["log"]), "18: 1,000,000 for 1.00 M passes the number check", str(state["log"]))
    again(29, [dict(route="fee", services=["locker annual fee"], banks=["MCB"])])
    again(30, [dict(route="fee", services=[router.CHEQUE_RETURN[1]], banks=["Allied"], happened=["cheque bounced"], language="ur"),
               dict(route="fee", continues=True, account="current", language="ur")])
    again(31, [dict(route="fee", services=["cheque book"], banks=["HBL"], account="HBL Freedom account")])
    again(36, [dict(route="both", services=["locker breaking charge"], banks=["Allied Bank"], happened=["key lost"], rewrite="What does a lost locker key cost at Allied Bank?")], None)
    lost = dict(route="both", services=["locker breaking charge"], banks=["HBL"], happened=["key lost"], language="ur", rewrite="What happens if I lose the key of my HBL locker?")
    told = "Agar locker ki chabi kho jaye aur locker ko kholna pade, to bank aap se outstanding fees aur break-opening charges legi."
    again(37, [lost], cites((told, "broken open for non-payment of fee", "")))
    again(37, [lost], cites((told, "broken open for non-payment of fee", "locker key lost")))
    # Gemini chooses the name "locker key replacement", for which Allied and HBL have no fee
    again(36, [dict(route="fee", services=["locker key replacement"], banks=["Allied Bank"], happened=["locker key lost"])])
    again(37, [dict(lost, services=["locker key replacement"], happened=["locker key lost"])], cites((told, "broken open for non-payment of fee", "locker key lost")))
    again(43, [dict(route="fee", services=["outward transfer fee, from PKR account"], banks=["HBL"], abroad="Dubai")])
    again(43, [dict(route="fee", services=["outward transfer fee, from PKR account"], banks=["HBL"], abroad="Dubai", account="my rupee account")])
    rates = dict(route="cost", services=[router.PURCHASE], banks=["MCB"], card="MCB debit card", amount=15000, region="Quetta", filer="non-filer", language="ur")
    again(32, [rates], lambda _: {"parts": [{"text": "Bank fee PKR 660, sales tax PKR 99, advance tax PKR 150. Total extra PKR 909 hai.", "match": "same", "sources": ["C1"]}]})


def test_causes():
    """The same causes as in the 11 failures, in other questions"""
    stop = "stop payment of a banker's cheque, pay order or draft"

    def fee(chat, message, services, bank, needs, **more):
        state = play(chat, message, turn(more.pop("route", "fee"), services=services, banks=[bank] if bank else [], **more), None)[0]
        missing = [n for n in needs if not _fits(state, n)]
        show(not missing, message, f"missing {missing}\n{state['reply']}")
    fee("g1", "UBL fee to stop a pay order?", [stop], "UBL Ameen", [stop, "PKR 600", "!stop payment of a cheque"])
    fee("g2", "UBL fee to stop a pay order that I lost?", ["stop payment of a cheque"], "UBL Ameen", [stop, "!stop payment of a cheque"])
    fee("g3", "Allied: cash from an ATM in Dubai with my credit card, fee?", ["foreign ATM cash withdrawal"], "Allied", ["cash advance abroad", "3%", "PKR 500", "!foreign ATM"],
        card="credit card", abroad="Dubai")
    fee("g4", "Allied ATM cash withdrawal abroad fee, debit card?", ["ATM withdrawal, other bank's ATM"], "Allied", ["foreign ATM cash withdrawal", "4.5%", "!other bank's ATM"], card="debit card")
    fee("g5", "Allied ATM withdrawal at another bank, debit card?", ["ATM withdrawal, other bank's ATM"], "Allied", ["other bank's ATM", "!foreign ATM"], card="debit card")
    fee("g6", "HBL locker key deposit?", ["locker key deposit"], "HBL", ["PKR 6,000, one time, no tax. Small locker", "PKR 50,000, one time, no tax. Cubicle", "!does not say if tax"])
    fee("g7", "HBL extra large locker key deposit?", ["locker key deposit"], "HBL", ["PKR 10,000, one time, no tax. Large/Extra Large", "!Small locker", "!Medium", "!Cubicle"])
    fee("g8", "HBL medium locker breaking charge?", ["locker breaking charge"], "HBL", ["PKR 6,250", "Small to extra large", "!Cubicle"])
    fee("g9", "HBL cheque bounce charge?", [router.CHEQUE_RETURN[0]], "HBL", ["PKR 575, per cheque, tax is extra in Sindh", "PKR 1,000, per cheque, tax is extra in Sindh"])
    fee("g10", "Meezan cheque bounce charge?", [router.CHEQUE_RETURN[0]], "Meezan", ["PKR 625", "at the cash counter"])
    fee("g11", "UBL cheque bounce charge?", [router.CHEQUE_RETURN[0]], "UBL Ameen", ["!cash counter"])
    fee("g12", "What happens at HBL if I lose my locker key?", ["locker breaking charge"], "HBL", ["PKR 6,250", *RAW, "!Consolidated", "!no checked answer", "locker key replacement: not found in PDF", "!late locker fee"],
        route="both", happened=["key lost"], rewrite="lost locker key")
    fee("g12b", "What are the rules at HBL if I lose my locker key?", ["locker breaking charge"], "HBL", ["PKR 6,250", *RAW, "!Consolidated", "no checked answer", "ask the bank"],
        route="both", happened=["key lost"], rewrite="lost locker key")

    # an account name that is only a guess
    from tools.fee_lookup import fee_lookup
    wrong = [(bank, name) for bank, name in (("HBL", "rupee account"), ("HBL", "PKR current account"), ("HBL", "foreign currency account"), ("MCB", "Pak rupee account"),
                                             ("ABL", "rupee account"), ("UBL", "local currency account"), ("MEEZAN", "my rupee account"), ("MCB", "dollar account"))
             if (found := fee_lookup(bank, "outward transfer fee, from PKR account", name))["status"] != "ok" or any(r["account_type"] for r in found["rows"])]
    show(not wrong, "the currency of an account is not the name of a special account", str(wrong))
    outward, message = ["outward transfer fee, from PKR account"], "HBL fee to send money to Dubai from my non-resident account?"
    for chat, answer, needs in (("g13", "yes", ["not offered", "NRAN"]), ("g14", "no, a normal account", ["0.25%, minimum PKR 750", "!not offered"]),
                                ("g15", "I don't know", ["0.25%, minimum PKR 750", "accounts with their own fee: ", "NRAN", "!not offered"]), ("g16", "NRAN", ["not offered", "NRAN"]),
                                ("g17", "a rupee account", ["0.25%, minimum PKR 750", "!not offered"])):
        state, _ = play(chat, message, turn("fee", services=outward, banks=["HBL"], abroad="Dubai", account="non-resident account"))
        if chat == "g13":
            show(_asks(state, "account") and "NRAN" in state["reply"] and "not offered" not in state["reply"], "half a name of an account: we ask", state["reply"])
        state, _ = play(chat, answer, turn("fee", continues=True, account={"g16": "NRAN", "g17": "rupee account"}.get(chat)))
        missing = [n for n in needs if not _fits(state, n)]
        show(not missing, f"then {answer!r}", f"missing {missing}\n{state['reply']}")
    fee("g18", "HBL fee to send money to Dubai from my NRAN account?", outward, "HBL", ["not offered", "NRAN"], abroad="Dubai", account="NRAN account")
    fee("g19", "HBL Freedom account cheque book?", ["cheque book"], "HBL", ["HBL Freedom Account: free"], account="Freedom account")

    chunk = {"document": "Doc", "pdf_page": 6, "pdf_page_end": 6, "section": "s", "role": "hit",
             "text": "A locker is free with an average balance of 1.00 M.\nThe rate is 300,000/M.\nLimit 2.5 lakh.\nIn case a locker is closed for non-payment of rent, the bank tells the customer."}
    view = [answers.rules_view({"bank": "SBP", "chunks": [chunk]})]
    for text, fits in (("The balance is 1,000,000.", True), ("The balance is 1 million.", True), ("The balance is 1.00 M.", True), ("The balance is 10 lakh.", True), ("Limit 250,000.", True),
                       ("The balance is 1.00.", False), ("The balance is 10 million.", False), ("The balance is Rs. 100,000.", False), ("The rate is 300,000 M.", False),
                       ("The balance is one million.", False)):
        show((answers.problem(text, view, "") is None) == fits, f"number check: {text!r} {'passes' if fits else 'is caught'}", str(answers.problem(text, view, "")))
    show(answers.problem("You asked for 30,000.", view, "is 30k ok?") is None, "number check: 30k of the customer is 30,000")

    def parts(*values, happened=(), language="en"):
        read = answers.read_parts(json.dumps({"parts": [{"match": "same", **v} for v in values]}))
        return answers.checked(read, view, language, "", happened=happened)
    got = parts({"text": "The bank tells the customer.", "sources": ["S4"]})[0]
    show('"In case a locker is closed for non-payment of rent"' in got.split("\n")[0], "a condition that the LLM left out is added in the words of the source", got)
    got = parts({"text": "In case a locker is closed for non-payment of rent, the bank tells you.", "sources": ["S4"]})[0]
    show("Condition" not in got, "a condition that is there is not added again", got)
    got = parts({"text": "The bank tells you.", "sources": ["S4"]}, happened=["key lost"])[0]
    show("The bank tells you" not in got and "for non-payment of rent" in got and "not about exactly" in got, "a rule for another case is quoted, not told as the customer's case", got)
    got = parts({"text": "A locker is free with 1,000,000.", "sources": ["S1"]}, happened=["key lost"])[0]
    show("free with 1,000,000" in got and "Note" not in got, "a rule without a condition is told normally, also if something happened", got)
    got, _, log = parts({"text": "One locker is free with 1,000,000.", "sources": ["S1"]}, {"text": "The limit is 77,000.", "sources": ["S3"]})
    show("1,000,000" in got and "77,000" not in got and "left out" in got and log, "one wrong part does not take away the others, and the customer is told", got)
    got = parts({"text": "The limit is 77,000.", "sources": ["S3"]})[0]
    show("no checked answer" in got and "1.00 M" not in got and "lakh" not in got, "no part is right: a fixed sentence and no raw text", got)


def test_users():
    """The questions of real users, with what an LLM takes from them. A comparison and a list use one LLM call."""
    sms, card = ["SMS alerts, branch transactions", "SMS alerts, digital transactions"], ["card annual fee", "card issuance fee"]
    locker = dict(route="both", banks=["MCB"], happened=["key lost"], rewrite="What is the MCB locker fee and what happens if the locker key is lost?")
    ways = [  # what the LLM can take: more than one way for a question must give the same answer
        [dict(route="fee", services=["outward transfer fee, from PKR account"], amount=15000, abroad="UAE"), dict(route="fee", services=["outward transfer fee, from PKR account", "SWIFT charge"], amount=15000, currency="PKR", abroad="UAE")],
        [dict(route="fee", services=card[:1], banks=["HBL", "UBL"], card="debit card")],
        [dict(route="cost", services=[router.PURCHASE], amount=30000, card="debit card"), dict(route="fee", services=[router.PURCHASE], amount=30000, card="debit card")],
        [dict(route="fee", services=sms), dict(route="fee", services=sms[:1]), dict(route="fee", services=sms[1:])],
        [dict(route="fee", services=["cheque book"])],
        [dict(route="fee", services=["cheque book"], language="ur")],
        [dict(route="fee", services=card, banks=["Meezan"], card="debit card"), dict(route="fee", services=card[:1], banks=["Meezan"], card="debit card"), dict(route="out_of_scope", banks=["Meezan"], card="debit card")],
        [dict(route="fee", services=card, banks=["HBL"], card="debit card", language="ur"), dict(route="out_of_scope", banks=["HBL"], card="debit card", language="ur")],
        [dict(services=["locker annual fee", "locker key replacement"], **locker), dict(services=["locker annual fee"], **locker)],
    ]
    for n, ((name, [(message, route, needs)]), takes) in enumerate(zip(USERS, ways, strict=True)):
        for i, values in enumerate(takes):
            state, fake = play(f"u{n}.{i}", message, turn(**values), None)
            missing = [p for p in needs if not _fits(state, p)]
            show(not missing and (route is None or state["route"] == route), f"{message} ({i + 1})", f"route {state['route']}; missing {missing}\n{state['reply']}")
            if route:
                show(len(fake.seen) == 1 and not state.get("pending"), "    one LLM call and no question back", str(len(fake.seen)))
    state, _ = play("u20", USERS[0][1][0][0], turn(**ways[0][0]))
    total = _flat(state).split("\nUBL: ")[1].split("\nMCB: ")[0].split(" | ")[-1]
    show(total.startswith("no total") and "amount not stated" in total and "PKR" not in total, "UBL: SWIFT is extra without an amount, and not in a total", total)
    state, _ = play("u21", "MCB ka debit card ka issuance aur annual fee?", turn("fee", services=card, banks=["MCB"], card="Visa Gold debit card"))
    show("PKR 4,500" in state["reply"] and "nahi mili" not in state["reply"] and state["reply"].count("PKR 4,500") == 1, "one fee for issuance and per year: one line, no 'not found'", state["reply"])
    state, _ = play("u22", "Compare Faysal Bank and HBL cheque book fee", turn("fee", services=["cheque book"], banks=["Faysal Bank", "HBL"]))
    show("Faysal" in state["reply"] and "PKR 40" in state["reply"], "a bank without data next to one with data: says so, and still gives the fee", state["reply"])
    wide = [line for s in state["sections"] if s["kind"] == "table" for line in compare.grid(s["compare"][0]).split("\n") if len(line) > compare.WIDTH]
    show(not wide, "no line of a table is wider than the terminal", str(wide[:1]))


def test_islamic():
    """The data has no Islamic fees of HBL, MCB and Allied. The reply says so. It never gives the conventional fee instead, and never says that the bank has no Islamic account."""
    missing = "{}: Islamic fees for this bank are not in my data."
    book, hbl = dict(services=["cheque book"]), missing.format("HBL")
    never = ["PKR 40", "PDF page", "has no", "no Islamic account", "no data for", "Conventional"]

    def check(state, text, needs, no=never):
        wrong = [n for n in needs if n not in state["reply"] + _flat(state)] + [f"!{n}" for n in no if n in state["reply"] + _flat(state)]
        show(not wrong, text, f"{wrong}\n{state['reply']}{_flat(state)}")
    for n, (message, bank, name) in enumerate((("HBL Islamic account cheque book fee?", "HBL", "HBL"), ("HBL Islamic account cheque book fee?", "HBL Islamic", "HBL"), ("Allied Islamic cheque book fee?", "Allied", "Allied Bank"),
                                               ("What is the cheque book fee at MCB Islamic Bank?", "MCB Islamic Bank", "MCB"))):
        state, fake = play(f"i{n}", message, turn("fee", banks=[bank], **book))
        check(state, f"{message} ({bank})", [missing.format(name)])
        show(len(fake.seen) == 1 and not state.get("pending"), "    one LLM call and no question back")
    state, _ = play("i0", "and for a pay order?", turn("fee", continues=True, services=["banker's cheque or pay order, issuance"]))
    check(state, "    the next question is still about HBL Islamic", [hbl], [*never, "PKR"])
    state, _ = play("i0", "debit card annual fee?", turn("fee", services=["card annual fee"], card="debit card"))
    check(state, "    also a new question that names no bank", [hbl], [*never, "PKR"])
    state, _ = play("i0", "conventional", turn("fee", continues=True))
    check(state, "    \"conventional\" gives the fees that are there", ["PKR", "PDF page"], ["not in my data"])
    state, _ = play("i1", "HBL cheque book fee?", turn("fee", banks=["HBL"], **book))
    check(state, "    HBL named again without \"Islamic\": the normal fee", ["PKR 40"], ["not in my data"])
    state, _ = play("i5", "HBL Islamic account ki cheque book fee kitni hai?", turn("fee", language="ur", banks=["HBL"], **book))
    check(state, "Roman Urdu", ["HBL: is bank ki Islamic fees mere data mein nahi hain."])
    state, _ = play("i6", "HBL Islamic account cheque book fee?", None)
    check(state, "all models fail: the same", [hbl])
    state, _ = play("i7", "30000 purchase on Amazon with my HBL Islamic debit card, total cost?", turn("cost", banks=["HBL"], card="debit card", amount=30000))
    check(state, "cost abroad: no total from the conventional fee", [hbl], [*never, "PKR"])
    state, _ = play("i8", "HBL conventional and Islamic cheque book fee?", turn("fee", banks=["HBL"], **book))
    check(state, "both kinds asked: the conventional fee, and that the Islamic one is missing", [hbl, "PKR 40"], ["has no", "no Islamic account"])
    state, _ = play("i9", "Which bank has the cheapest cheque book for an Islamic account?", turn("fee", **book))
    check(state, "all banks: a table of UBL Ameen and Meezan, and the three others are missing", [hbl, missing.format("MCB"), missing.format("Allied Bank"), "\nUBL Ameen: ", "\nMeezan Bank: "], ["PKR 40", "\nHBL: free", "\nHBL: PKR", "\nMCB: PKR", "\nMCB: free", "\nAllied Bank: PKR", "\nAllied Bank: free", "\nUBL: "])
    show([b for b in state["compare"]] == ["UBL Ameen", "Meezan Bank"], "    only those two are compared", str(state["compare"]))
    state, _ = play("i9", "and pay order?", turn("fee", continues=True, services=["banker's cheque or pay order, issuance"]))
    check(state, "    the next question about them says it again", [hbl, "\nMeezan Bank: "], ["\nHBL: "])
    state, _ = play("i10", "Compare Meezan and HBL Islamic cheque book fee", turn("fee", banks=["Meezan", "HBL"], **book))
    check(state, "HBL Islamic next to Meezan", [hbl, "Meezan Bank: "], ["\nHBL: ", "PKR 40,"])
    state, _ = play("i11", "Compare HBL Islamic and MCB Islamic cheque book fee", turn("fee", banks=["HBL Islamic", "MCB Islamic"], **book))
    check(state, "two banks without Islamic data", [hbl, missing.format("MCB")])
    for n, values in enumerate((dict(route="rules"), dict(route="out_of_scope"), dict(route="fee", not_covered="account benefits"), dict(route="rules", not_covered="account benefits"))):
        for i, message in enumerate(("Does HBL have an Islamic account?", "Kya HBL ka Islamic account hai?")):
            state, fake = play(f"i12.{n}.{i}", message, turn(banks=["HBL"], language="ur" if i else "en", **values))
            text = ("HBL: is bank ki Islamic fees mere data mein nahi hain." if i else hbl)
            show(state["reply"].strip() == text, f"{message} ({', '.join(values.values())}): only this sentence", state["reply"])
            show(len(fake.seen) == 1, "    no LLM writes about it")
    state, fake = play("i13", "Which documents does HBL need for an Islamic account of a minor?", turn("rules", banks=["HBL"], rewrite="documents to open an account for a minor"), None)
    seen = [t["id"] if "id" in t else str(t) for v in state["views"] for t in v["texts"]] if state["views"] else []
    check(state, "documents: the rules of SBP, and nothing from the conventional PDF of HBL", [hbl], ["no Islamic account", "HBL Conventional"])
    show(bool(seen) and all("HBL" not in str(v.get("bank") or v.get("source") or "") for v in state["views"]), "    only SBP texts", str([{k: v[k] for k in v if k != "texts"} for v in state["views"]]))
    state, _ = play("i14", "Why does an Islamic bank take fees?", turn("rules", rewrite="Why does an Islamic bank take fees?"), None)
    check(state, "a question about Islamic banks in general names no bank", [], ["not in my data"])
    for n, (message, bank) in enumerate((("UBL Islamic cheque book fee?", "UBL"), ("Meezan Islamic account cheque book fee?", "Meezan"), ("UBL Ameen cheque book fee?", "UBL Ameen"))):
        state, _ = play(f"i15.{n}", message, turn("fee", banks=[bank], **book))
        check(state, f"{message}: the Islamic fee that is in the data", ["PDF page"], ["not in my data", "conventional"])


NOT_CHECKED = "not checked, the site refused access"
STATE_BANK = "State Bank rule for the Asaan accounts of all banks: Resident Pakistanis. Highest balance PKR 3,000,000."
# (message, what the LLM reads, words that the reply must have or must not have). Each is asked with and without a model
ACCOUNTS = [
    ("Which accounts are there for women?", dict(groups=["women"], about=["list"]),
     ["Allied Khanum Current Account", "HBL Nisa Saving Account", "MCB Nayab Savings Account", "UBL Urooj Current Account", "UBL Ameen Urooj Account", "Meezan Women First Account", NOT_CHECKED, "PDF page 25",
      "website, 25 December 2026", "Which account do you want to know more about?", "!not found", "!best"]),
    ("Does Meezan have an account for women?", dict(banks=["Meezan"], groups=["women"], about=["list"]), ["Meezan Women First Account (islamic):", "Resident Pakistani women only (website, 25 December 2026)", "!No account"]),
    ("Opening deposit for Allied Asaan account", dict(banks=["Allied"], account="Asaan account", about=["open"]),
     ["Allied Asaan Account (conventional):", "minimum balance: No minimum balance (website, 25 December 2026). I found no opening deposit amount in my data\n", "!- Opening deposit: ", "!25,000", "!not found", "!Monthly charge"]),
    ("Minimum balance for MCB Asaan account", dict(banks=["MCB"], account="Asaan account", about=["open"]),
     ["MCB Asaan Account (conventional):\n- Opening deposit or minimum balance: not found in the PDF; website: " + NOT_CHECKED, "No minimum balance (PDF page 21)"]),
    ("Monthly charge on HBL Nisa Saving", dict(banks=["HBL"], account="Nisa Saving", about=["charge"]),
     ["HBL Nisa Saving Account (conventional):\n- Monthly charge: not stated for this account in the PDF", "General rule of page 17, not a statement about this account: Rs. 50 per month", "PDF page 17", "!free", "!No monthly"]),
    ("What is free with Meezan Plus, and from what balance?", dict(banks=["Meezan"], account="Meezan Plus", about=["free", "open"]),
     ["Meezan Plus Account (islamic):\n- Free with this account: SMS alerts for digital transactions", "Free from a monthly average balance of Rs. 200,000: SMS alerts for all transactions", "PDF page 19", "PDF page 12", "!Page 12 has", "!Opening deposit"]),
    ("Compare Asaan accounts of all five banks", dict(account="Asaan accounts", about=["list"]),
     ["\nHBL Asaan Account", "\nUBL Asaan Account", "\nUBL Ameen Asaan", "\nMCB Asaan Account", "\nAllied Asaan Account", "\nMeezan Asaan Current Account", "Opening deposit or minimum balance", "Claim of the bank",
      "What is free with each account:", "Meezan Asaan Current Account (islamic):\n- Free with this account: ISSUANCE only of one debit card per account: VISA Classic, VISA Gold, Mastercard Classic or PayPak; SMS alerts, only the first subscription (PDF page 16)",
      "Conditions: Charged: the annual, replacement and supplementary fees of the debit card, at the normal fees (PDF page 16)",
      "UBL Ameen Asaan Account (islamic):\n- Free with this account: Cheque book (PDF page 74)\n- Conditions: Not free: issuance and annual fee of the debit card, at the normal fee (PDF page 74)",
      "Free from an average balance of Rs. 10,000 (period not named)", "Allied Asaan Account (conventional):\n- Free with this account: not found in the PDF", "!more, ",
      STATE_BANK, "PDF page 18", "Which account do you want to know more about?", "!best", "!25,000"]),
    ("Who can open a UBL Ameen senior or pensioner account?", dict(banks=["UBL Ameen"], groups=["senior citizens", "pensioners"], about=["who"]),
     ["UBL Ameen Pensioner Current Account and Saving Account (islamic):\n- Who can open it: Employees of the Government", "UBL Ameen Zindagi Account (islamic):\n- Who can open it: Individuals of 60 years or above", "!conventional"]),
    ("Allied ka Asaan account kholne ke liye kitna deposit chahiye?", dict(banks=["Allied"], account="Asaan account", about=["open"], language="ur"),
     ["Koi minimum balance nahi (website, 25 December 2026)", "Opening deposit ki raqam mere data mein nahi mili", "!25,000", "!No minimum"]),
]


def test_accounts():
    """Questions about an account itself: the program writes them from v_account_fact, with one LLM call that only reads the question"""
    def check(state, text, needs):
        missing = [n for n in needs if not _fits(state, n)]
        show(not missing and state["route"] == "accounts", text, f"route {state['route']}, missing {missing}\n{state['reply']}")

    for n, (message, read, needs) in enumerate(ACCOUNTS):
        state, fake = play(f"a{n}", message, turn("accounts", **read))
        check(state, message, needs)
        other, _ = play(f"a{n}.none", message, None)
        show(other["reply"] == state["reply"] and len(fake.seen) == 1, "    the same without a model, and no LLM writes", other["reply"])

    cheque = turn("fee", services=["cheque book"], banks=["HBL"])
    state, _ = play("af1", "HBL cheque book fee", cheque)
    show(state["route"] == "fee" and state["reply"].startswith("HBL, cheque book:\n- PKR 40, per leaf, tax is extra in Sindh, Punjab, Balochistan and KPK"), "HBL cheque book fee is a fee question", state["reply"])
    state, _ = play("af2", "Is the cheque book free with HBL Nisa Saving?", turn("fee", services=["cheque book"], banks=["HBL"], account="Nisa Saving"))
    show(state["route"] == "fee", "one named service stays a fee question, also with the name of an account", state["reply"])
    for n, route in enumerate(("fee", "accounts")):
        state, _ = play(f"af3.{n}", "Allied current account monthly service charge?", turn(route, services=["account service charge"] if n == 0 else [], banks=["Allied"], account="current account"))
        show(state["route"] == "fee" and "Allied Bank, account service charge" in state["reply"], f"a monthly charge that is in the fee list comes from there ({route})", state["reply"])
    state, _ = play("af4", "Which documents do I need for a HBL Asaan account?", turn("rules", banks=["HBL"], account="Asaan account"), None)
    show(state["route"] == "rules", "documents are rules", state["route"])

    # a chat that goes on
    play("ag1", ACCOUNTS[0][0], turn("accounts", groups=["women"], about=["list"]))
    state, _ = play("ag1", "HBL Nisa Saving", turn("accounts", continues=True, banks=["HBL"], account="Nisa Saving"))
    check(state, "the next message chooses an account", ["HBL Nisa Saving Account (conventional):", "Monthly charge: not stated for this account", "!Khanum"])
    state, _ = play("ag1", "and the opening deposit?", turn("accounts", continues=True, about=["open"]))
    check(state, "    and asks one more thing about it", ["HBL Nisa Saving Account (conventional):\n- Opening deposit or minimum balance: not found in the PDF; website: " + NOT_CHECKED, "!Monthly charge"])
    state, _ = play("ag1", "and at Meezan?", turn("accounts", continues=True, banks=["Meezan"]))
    check(state, "    and the same at another bank", ["Meezan Women First Account (islamic):", "!Nisa"])
    state, _ = play("ag1", "HBL cheque book fee", cheque)
    show(state["route"] == "fee" and "PKR 40, per leaf" in state["reply"], "    and then a fee", state["reply"])

    state, _ = play("ab1", "Which bank has the best account for women?", turn("accounts", groups=["women"], about=["list"]))
    check(state, "no best account", ["I do not choose a best account", "Allied Khanum Current Account", "Meezan Women First Account"])
    state, _ = play("ab2", "Which account is best for me?", turn("accounts", about=["list"]))
    check(state, "    also without a bank or a kind", ["I do not choose a best account", "Which bank and which kind of account"])
    for n, (message, read) in enumerate((("Does Meezan have an account for pensioners?", dict(banks=["Meezan"], groups=["pensioners"])), ("Does UBL have an account for students?", dict(banks=["UBL"], groups=["students"])))):
        state, _ = play(f"ab3.{n}", message, turn("accounts", about=["list"], **read))
        check(state, message, ["I found no such account in my data", "!has no", "!does not have", "!No account", "!not found"])
    state, _ = play("ab4", "What are the benefits of the HBL Freedom account?", turn("accounts", banks=["HBL"], account="Freedom account", about=["free"]))
    check(state, "an account with fees only", ["HBL Freedom Account: I have only some fees of this account"])
    state, _ = play("ab5", "What is the opening deposit of the MCB Rainbow account?", turn("accounts", banks=["MCB"], account="Rainbow account", about=["open"]))
    check(state, "a name that is not in the data", ["MCB: I found no such account in my data", "!MCB Asaan"])
    state, _ = play("ab11", "HBL mein auraton ke liye kaun se accounts hain?", turn("accounts", banks=["HBL"], groups=["women"], about=["list"], language="ur"))
    check(state, "two or three accounts: only the names, and the question which one", ["HBL Nisa Asaan Account, HBL Nisa Plus Current Account, HBL Nisa Saving Account (PDF mein nahi likha", "Kis account ke bare mein", "!Mahana charge"])
    state, _ = play("ab12", "What is the profit rate on Meezan savings account?", turn("accounts", banks=["Meezan"], account="savings account", not_covered="account benefits"))
    show(state["reply"] == "Profit rates of accounts are not in my data.", "    and nothing else is told", state["reply"])
    state, _ = play("ab6", "What is the profit rate of HBL Nisa Saving?", turn("accounts", banks=["HBL"], account="Nisa Saving", not_covered="account benefits"))
    show(state["reply"] == "Profit rates of accounts are not in my data.", "no profit rates", state["reply"])
    for n, bank in enumerate(("HBL", "MCB", "Allied")):
        state, _ = play(f"ab7.{n}", f"Which {bank} Islamic account is there for women?", turn("accounts", banks=[bank], groups=["women"], about=["list"]))
        show(state["reply"] == f"{bank + ' Bank' * (bank == 'Allied')}: Islamic fees for this bank are not in my data.", f"{bank} Islamic: not in the data, and no conventional account instead", state["reply"])
    state, _ = play("ab8", "What is the opening deposit of the HBL Islamic Asaan account?", turn("accounts", banks=["HBL"], account="Asaan account", about=["open"]))
    check(state, "HBL Islamic Asaan: the page was not opened", ["Islamic fees for this bank are not in my data", "website: " + NOT_CHECKED, "!(conventional)", "!PKR"])
    state, _ = play("ab9", "Opening deposit for Allied current account", turn("accounts", banks=["Allied"], account="current account", about=["open"]))
    check(state, "the deposit that only a web search gave is never told", [NOT_CHECKED, "!25,000"])
    state, _ = play("ab10", "What is free with the MCB Nayab Current Account?", turn("accounts", banks=["MCB"], account="Nayab Current Account", about=["free"]))
    check(state, "MCB: what FREE means in its PDF", ['"FREE" does not mean zero in this PDF: Rs. 1 plus tax is taken'])

    # every account of the data, every topic: nothing that is unknown may read like "free", "zero" or "no"
    every, bad, unknown = account_facts.products(), [], re.compile(r"(?i)\b(free|zero|no) (charge|fee|deposit|balance|monthly|minimum)")
    for language in ("en", "ur"):
        for p in every:
            if not p["bank"] or not p["name"]:
                continue
            for topic in ("who", "open", "charge", "limit", "free", "type"):
                text = "\n".join(account_facts._full(p, [topic], "opening deposit", language, [], every))
                if re.search(r"(?i)see \"|25,000 .*Allied Current|None|\bnull\b", text) or p["key"] == "abl_current" and topic == "open" and "25,000" in text:
                    bad.append(text)
            for f in p["facts"]:
                if f["status"] != "found" and unknown.search(account_facts._unknown(f, language).split(" (")[0]):
                    bad.append(account_facts._unknown(f, language))
    show(not bad, "every account and every topic can be told, and unknown is never free or zero", "\n".join(bad[:5]))


YEAR = "What will be cut from me in a year?"
# (message, what the LLM reads, words that the reply must have or must not have). Each is asked with a right reading, with two wrong ones, and without a model
YEARLY = [
    (f"I have UBL Asaan account. {YEAR}", dict(banks=["UBL"], account="Asaan account"),
     ["UBL Asaan Account (conventional)", "Every year or month:\n- SMS alerts, branch transactions: PKR 250, monthly, tax is extra. Taken every month, no matter how many SMS are sent (PDF page 42)\n",
      "Debit card annual fee. You pay only for the card that you have. Yearly, tax is extra (PDF page 41):\n- PKR 2,000: UBL PayPak Debit Card\n- PKR 2,500: UBL UnionPay Debit Card\n"
      "- PKR 3,000: UBL Mastercard Premium Debit Card, UBL VISA Premium Debit Card\n- PKR 4,000: UBL VISA Premium Plus Debit Card\n",
      "- account service charge: free, monthly. No minimum balance charges (PDF page 12)", "- SMS alerts, digital transactions: free, monthly",
      "- ATM withdrawal, other bank's ATM: PKR 35, per transaction, tax is extra. 1Link and Mnet ATMs (PDF page 40)",
      "- other-bank transfer (IBFT), app or internet; ATM, two different rules in the PDF: PDF pages 10, 38 and 40 say free up to Rs. 25,000 per month for all of these together, then 0.1% of the amount or PKR 200 per transfer, "
      "whichever is lower, tax is included. PDF page 38 also says free from Rs. 1 to 50,000.\n",
      "- cheque book: free, per leaf. PLS (saving) accounts, all currencies. All other accounts, all currencies (PDF page 9)\n",
      "- cheque book, customized on order, 3 sizes: PKR 8.25 to 14.30, per leaf, tax is included (PDF page 11)\n",
      "I give no yearly total", "UBL Ameen Asaan Account", "!contradicts", "!Not clear", "!PDF page 81", "!PDF page 82", "!Account (islamic)", "!Which account"]),
    (f"I have ABL Asaan account. {YEAR}", dict(banks=["ABL"], account="Asaan account"),
     ["Allied Asaan Account (conventional)", "Every year or month:\n- SMS alerts, branch transactions: PKR 250, monthly, tax is extra. Current account (PDF page 16)\n"
      "- SMS alerts, branch transactions: PKR 425, monthly, tax is extra. Saving account (PDF page 16)\nDebit card annual fee.",
      "Yearly, tax is extra. One fee for issuance, annual and renewal, taken in advance (PDF page 10):\n- PKR 2,200: UPI PayPak Basic (PDF page 9)\n- PKR 2,900: UPI & PayPak Classic, UPI & PayPak Classic Plus\n"
      "- PKR 3,200: UPI & PayPak Gold & Visa Sapphire\n- PKR 3,400: Visa Classic\n- PKR 5,000: UPI Platinum\n- PKR 6,000: Visa Platinum & Visa Sapphire 200\n"
      "- PKR 21,000: Visa Premium. A monthly fee of Rs. 3,000 is added when the balance is not kept\n- free: Virtual Debit Card\n- free: Visa Infinite. Free only with a monthly average balance of Rs. 5 million",
      "else Rs. 8,000 per month", "blocked after 2 months",
      "Not clear, ask the bank:\n- account service charge, Allied current accounts other than the regular Current Account: PKR 50, monthly, tax is included. Only if the monthly average balance is below Rs. 25,000",
      "- account service charge, Allied saving products other than the Regular Saving Account: PKR 50, monthly, tax is included. Only if the monthly average balance is below Rs. 10,000",
      "The PDF does not name this account in this rule", "\"zero service charges\"", "website, 25 December 2026", "- SMS alerts, digital transactions", "does not mean that it is free",
      "- own-bank transfer, branch: free, per transaction. Current account: Within the city and to another city. Saving account: Within the city (PDF page 2)\n",
      "- mobile or WhatsApp banking subscription: free, monthly and yearly. myABL internet and app banking, registration. myABL internet and app banking, yearly subscription (PDF page 13)\n",
      "cheque book: PKR 35, per leaf", "cheque book: PKR 45, per leaf", "!Youth", "!Vouch", "!USD", "!account service charge: free", "!Ameen", "!Regular Current Account in Rupees"]),
    (f"I have Meezan Asaan account. {YEAR}", dict(banks=["Meezan"], account="Asaan account"),
     ["Meezan Asaan Current Account (islamic)", "Yearly, tax is extra. Only on activated cards (PDF page 14):\n- PKR 2,500: PayPak\n- PKR 3,500: Visa Classic Card, Mastercard Classic Card\n",
      "- PKR 30,000: Mastercard World Card. Only issued with a first deposit or an average monthly balance of at least PKR 500,000 (PDF page 16)\n", "SMS alerts, branch transactions: PKR 250, monthly",
      "SMS alerts, branch transactions, Meezan Asaan Current Account: free, monthly. Only for the first subscription (PDF page 16)", "One free primary card per account", "cheque book: free, per leaf. Current account (PDF page 12)",
      "cheque book: PKR 25, per leaf", "Not found in the PDF. This does not mean that it is free:", "- account service charge", "!Student", "!USD", "!Ameen", "!account service charge: free"]),
    (f"I have HBL Asaan account. {YEAR}", dict(banks=["HBL"], account="Asaan account"),
     ["HBL Asaan Account (conventional)", "Yearly, tax is extra (PDF page 20):\n- PKR 2,200: PayPak Chip\n", "debit card issuance fee, PayPak Chip: free, one time. Free for the first year. The normal annual fee is charged from the second year (PDF page 21)",
      "SMS alerts, branch transactions: PKR 325, monthly, tax is extra", "SMS alerts, digital transactions: free", "- account service charge: free, monthly. No service charge (PDF page 17)", "ATM withdrawal, other bank's ATM: PKR 35",
      "cheque book: PKR 40, per leaf", "- debit card issuance fee (other cards)", "!Not clear", "!Nisa Asaan", "!USD", "!below Rs. 50,000", "!Ameen"]),
    ("Mera UBL Asaan account hai. Saal mein mere account se kya kya katega?", dict(banks=["UBL"], account="Asaan account", language="ur"),
     ["UBL Asaan Account (conventional)", "Har saal ya mahine", "Debit card annual fee. Sirf us card ki lagti hai jo aap ke paas hai. Yearly, tax alag hai (PDF page 41):\n- PKR 2,000: UBL PayPak Debit Card\n", "PKR 250, monthly, tax alag hai", "Free:",
      "Istemal par", "PDF mein do alag rules hain: ", "PDF pages 10, 38 aur 40 par", "customized, order par, 3 sizes: PKR 8.25 se 14.30, per leaf", "Saal ka total nahi", "UBL Ameen Asaan Account", "!tax is extra", "!I give", "!two different"]),
    (f"I have UBL Ameen Asaan account. {YEAR}", dict(banks=["UBL Ameen"], account="Asaan account"),
     ["UBL Ameen Asaan Account (islamic)", "Yearly, tax is extra (PDF page 81):\n- PKR 2,000: UBL Ameen PayPak Debit Card\n", "PDF page 82", "cheque book: free, per leaf (PDF page 74)", "- account service charge\n", "!two different", "!PDF page 41", "!PDF page 42", "!account service charge: free"]),
    ("I have MCB Asaan account. Which charges will I pay per year?", dict(banks=["MCB"], account="Asaan account"),
     ["MCB Asaan Account (conventional)", "SMS alerts, branch transactions: PKR 135, monthly", "- PKR 2,500: PayPak Classic, PayPak Gold\n", "- PKR 12,000, quarterly: Visa Signature. Taken every quarter. Waived with a quarterly average of Rs. 2 million",
      "- account service charge\n", "MCB: free means Rs. 1 plus tax", "!PKR 250", "!Remittance", "!Regular current"]),
    ("What are the yearly charges of the HBL current account?", dict(banks=["HBL"], account="current account"),
     ["HBL", "- account service charge: free, monthly. Conventional Current Account (PDF page 17)", "A Conventional Current Account pays nothing", "!Not clear", "!Regular PLS", "!Asaan"]),
    ("How much will HBL Nisa Saving cost me per year?", dict(banks=["HBL"], account="Nisa Saving"),
     ["HBL", "Nisa", "Not clear, ask the bank:\n- account service charge, HBL accounts other than", "PKR 50, monthly", "does not name HBL Nisa", "!account service charge: free"]),
    (f"I have a UBL Urooj account. {YEAR}", dict(banks=["UBL"], account="Urooj account"),
     ["UBL Urooj Current Account", "- SMS alerts, digital transactions: free, monthly. UBL Urooj Current Account (PDF page 12). The waiver of this account needs a year-to-date average balance of Rs. 50,000 or above (PDF page 13). "
      "Free for normal accounts too (PDF page 42). Normal accounts: PKR and foreign currency accounts (PDF page 42)\n"]),
    (f"I have an MCB Nayab Current account. {YEAR}", dict(banks=["MCB"], account="Nayab Current account"),
     ["- debit card issuance fee, MCB Nayab Visa Debit Card: PKR 2,250, one time", "PDF page 19: 2 free per month", "- debit card issuance fee, one time for a new card if it is not free above: the same amount as the annual fee for PayPak Classic, PayPak Gold, Visa Silver,",
      "!the same amount as the annual fee of that card", "!Normal accounts"]),
    (f"I have a Meezan Women First account. {YEAR}", dict(banks=["Meezan"], account="Women First account"),
     ["Meezan Women First Account (islamic)", "Mastercard Classic Card, Visa Women First Card\n", "- debit card issuance fee, Visa Women First Card: PKR 500, one time", "the same amount as the annual fee for PayPak, Visa Classic Card,", "!the same amount as the annual fee of that card"]),
    (f"I have an Allied Rising Star account. {YEAR}", dict(banks=["Allied"], account="Rising Star account"),
     ["Rising Star", "- account service charge: not taken from this account. The PKR 50 rule names it as an exception (PDF page 15)\n", "!Not clear", "!does not name this account"]),
]


def test_yearly():
    """What an account costs in a year: all regular costs, what is free, and what depends on use. The program writes it, whatever the LLM makes of the question."""
    for n, (message, read, needs) in enumerate(YEARLY):
        right = dict(route="accounts", about=["costs"], **read)
        readings = [right, {**right, "route": "fee", "about": [], "services": ["card annual fee"]}, {**right, "about": ["list"]}, None]
        replies = []
        for i, reading in enumerate(readings):
            state, fake = play(f"y{n}.{i}", message, reading and turn(**reading))
            replies.append(state["reply"])
            show(len(fake.seen) == 1, "    one call, no LLM writes") if len(fake.seen) != 1 else None
        missing = [x for x in needs if not _fits({"reply": replies[0]}, x)]
        show(not missing, message, f"missing {missing}\n{replies[0]}")
        wrong = [i for i, r in enumerate(replies) if r != replies[0]]
        show(not wrong, "    the same with a wrong reading and without a model", f"readings {wrong}\n{replies[wrong[0]] if wrong else ''}")

    # questions that are not about all costs stay as they were
    for n, (message, reading, route, need) in enumerate((
            ("Asaan Digital Account", turn("accounts", account="Asaan Digital Account", about=["list"]), "accounts", "Which account do you want to know more about?"),
            ("UBL Asaan Digital Account", turn("accounts", banks=["UBL"], account="Asaan Digital Account", about=["list"]), "accounts", "Accounts in my data:"),
            ("Which Asaan accounts does UBL have?", turn("accounts", banks=["UBL"], account="Asaan accounts", about=["list"]), "accounts", "Accounts in my data:"),
            ("What is the annual fee of the debit card on my UBL Asaan account?", turn("fee", services=["card annual fee"], banks=["UBL"], account="Asaan account", card="debit card"), "fee", "UBL, card annual fee:"),
            ("What does UBL charge for SMS alerts per year on my account?", turn("fee", services=router.SMS, banks=["UBL"]), "fee", "UBL, SMS alerts, branch transactions:"),
            ("Allied current account monthly service charge?", turn("fee", services=["account service charge"], banks=["Allied"], account="current account"), "fee", "Allied Bank, account service charge"),
            ("Monthly charge on HBL Nisa Saving", turn("accounts", banks=["HBL"], account="Nisa Saving", about=["charge"]), "accounts", "not stated for this account"))):
        state, _ = play(f"yo{n}", message, reading)
        show(state["route"] == route and need in state["reply"] and "yearly total" not in state["reply"], f"not a question about all costs: {message}", f"{state['route']}\n{state['reply']}")

    # a chat that goes on
    play("yc", YEARLY[0][0], turn("accounts", about=["costs"], **YEARLY[0][1]))
    state, _ = play("yc", "and Ameen?", turn("accounts", continues=True, banks=["Ameen"]))
    show("UBL Ameen Asaan Account (islamic)" in state["reply"] and "PDF page 81" in state["reply"] and "PDF page 41" not in state["reply"], "the same for the Ameen account", state["reply"])
    state, _ = play("yc", "and at HBL?", turn("fee", continues=True, banks=["HBL"]))
    show("HBL Asaan Account (conventional)" in state["reply"] and "PKR 325" in state["reply"], "    and at another bank", state["reply"])
    state, _ = play("yc", "HBL cheque book fee", turn("fee", services=["cheque book"], banks=["HBL"]))
    show(state["route"] == "fee" and "yearly total" not in state["reply"] and "PKR 40, per leaf" in state["reply"], "    and then one fee", state["reply"])

    state, _ = play("yn1", "What will be cut from my account in a year?", turn("fee", services=["card annual fee"]))
    show("Which bank and which account" in state["reply"] and "PKR" not in state["reply"], "without a bank: we ask for it", state["reply"])
    state, _ = play("yn1", "UBL Asaan", turn("accounts", continues=True, banks=["UBL"], account="Asaan", about=["list"]))
    show("UBL Asaan Account (conventional)" in state["reply"] and "- PKR 2,000: UBL PayPak" in state["reply"], "    and the answer to that brings the costs", state["reply"])
    state, _ = play("yn2", f"I have UBL Rainbow account. {YEAR}", turn("accounts", banks=["UBL"], account="Rainbow account", about=["costs"]))
    show("no such account in my data" in state["reply"] and "PKR" not in state["reply"], "an account that is not in the data gets no costs", state["reply"])
    state, _ = play("yn3", f"I have HBL Islamic Asaan account. {YEAR}", turn("accounts", banks=["HBL"], account="Islamic Asaan account", about=["costs"]))
    show("Islamic fees for this bank are not in my data" in state["reply"] and "PKR" not in state["reply"], "HBL Islamic: no conventional costs instead", state["reply"])


def test_yearly_all():
    """Every account of the fee lists"""
    # no fee twice, none that is unknown reads like free, no line of another account
    bad = []
    with remember():  # the same rows for each account
        for language in ("en", "ur"):
            for bank, line, name in yearly.names():
                if language == "ur" and bank != "HBL":
                    continue
                out = yearly.answer("", name, [f"{answers.BANK_NAMES[bank]}{' Ameen' if (bank, line) == ('UBL', 'islamic') else ''}"], language)
                blocks = [s["text"].split("\n") for s in out["sections"] if s["kind"] != "valid"]
                lines = [x for b in blocks for x in b if x.startswith("- ")]
                paged = [x for b in blocks for x in b if x.startswith("- ") and "PDF page" not in b[0]]  # the heading of the card prices gives the page for its lines
                free = [x.split(": free")[0] for b in blocks if b[0] == "Free:" for x in b[1:] if ": free" in x and "card" not in x.split(": free")[0]]  # two cards are two services
                if not lines or len(lines) != len(set(lines)) or len(free) != len(set(free)) or any("None" in x or "not_found" in x for x in lines) \
                        or any(re.search(r"\d", x) and "PDF page" not in x and "website" not in x for x in paged):
                    bad.append(f"{bank} {name} {language}: " + "\n".join(lines))
                fits = yearly._find([name], bank, line)
                dropped = [r["fee_id"] for r in yearly.collect(bank, line, fits, yearly.kind_of(fits))["regular"] if r["service"] == "card annual fee" and r["status"] == "charged" and answers._fee(r) not in "\n".join(lines)]
                issue = {r["card"]: answers._fee(r) for r in yearly.collect(bank, line, fits, yearly.kind_of(fits))["own"] if r["service"] == "card issuance fee" and r["status"] == "charged"}
                dropped += [c for c, fee in issue.items() if not any("issuance fee" in x and c in x and fee in x for x in lines)]
                if dropped:
                    bad.append(f"{bank} {name} {language}: prices not shown {dropped}")
    show(not bad, "every account of the fee lists: each line once and with its page", "\n\n".join(bad[:4]))


def test_evaluation():
    """What the evaluation of 27 December 2026 found. The questions here are others, about the same causes."""
    def check(state, route, text, needs):
        missing = [n for n in needs if not _fits(state, n)]
        show(not missing and state["route"] == route, text, f"route {state['route']}, missing {missing}\n{state['reply']}")

    # an account that only the fee list has
    charge = ["PKR 50, monthly", "PDF page 16", "!regular current account", "!No monthly service charge"]
    for n, (message, account, name) in enumerate((("What balance does the MCB One Current Account need?", "MCB One Current Account", "MCB One Current Account"),
                                                  ("MCB Enhanced Savings Account mein kitna balance rakhna hai?", "Enhanced Savings Account", "MCB Enhanced Savings Account"),
                                                  ("What balance does the MCB One Current Account need?", "current account", "MCB One Current Account"))):
        state, _ = play(f"ev1.{n}", message, turn("accounts", banks=["MCB"], account=account, about=["open", "charge"]))
        check(state, "accounts", f"{message} ({account})", [name, "Rs. 10,000", *charge])
    state, _ = play("ev1.3", "How much does an MCB One Current Account cost me in one year, if I also have a PayPak Gold card?", turn("accounts", banks=["MCB"], account="MCB One Current Account", card="PayPak Gold", about=["costs"]))
    check(state, "accounts", "what it costs in a year, also if the sentence names a card", ["MCB One Current Account", "account service charge: PKR 50, monthly", "PayPak Gold", "!Which account do you want"])
    state, _ = play("ev1.4", "Does the MCB regular savings account have a monthly charge as well?", turn("accounts", banks=["MCB"], account="regular savings account", about=["charge"]))
    check(state, "fee", "    and the regular account is still found", ["MCB, account service charge", "free"])
    state, _ = play("ev1.5", "What do I need to keep in the MCB Galaxy current account?", turn("accounts", banks=["MCB"], account="Galaxy current account", about=["open"]))
    check(state, "accounts", "an account that nobody knows: the answer says so first", ["Galaxy", "I found no account with this name"])
    state, _ = play("ev1.6", "What do I need to keep in a MCB current account?", turn("accounts", banks=["MCB"], account="current account", about=["open"]))
    check(state, "accounts", "    but not for a plain current account", ["MCB regular current account", "!I found no account with this name"])
    paypak = turn("fee", services=["card annual fee"], banks=["MCB"], card="PayPak Classic card", account="Galaxy current account")
    state, _ = play("ev1.7", "MCB Galaxy current account, PayPak Classic card yearly fee?", paypak)
    check(state, "fee", "the fee of a card: also says that the account is not known", ["PKR 2,500", "Galaxy", "normal fees"])
    state, _ = play("ev1.8", "MCB current account, PayPak Classic card yearly fee?", {**paypak, "account": "current account"})
    check(state, "fee", "    but not for a plain current account", ["!normal fees"])
    state, _ = play("ev1.9", "Pay order fee at MCB and HBL for a Galaxy account?", turn("fee", services=["banker's cheque or pay order, issuance"], banks=["MCB", "HBL"], account="Galaxy account"))
    check(state, "fee", "    the same for a table of banks", ["Bank | banker's cheque or pay order, issuance", "Galaxy", "normal fees"])

    # the cards of an account that the customer names
    for n, (message, bank, account, needs) in enumerate((
            ("Which debit card is free with the MCB Young Current Account?", "MCB", "MCB Young Current Account", ["MCB Young Current Account: free", "PayPak Classic (debit), PayPak Gold (debit)", "PDF page 21", "!Visa Platinum", "!Card | Annual fee"]),
            ("MCB Teenager account mein kaunsa debit card free milta hai?", "MCB", "Teenager account", ["MCB Teenager Account", "free", "PDF page 22", "!Visa Platinum"]),
            ("What debit cards does the UBL Urooj Current Account have?", "UBL", "Urooj Current Account", ["UBL Urooj Current Account", "free", "!Card | Annual fee"]))):
        state, _ = play(f"ev2.{n}", message, turn("fee", services=["card annual fee"], banks=[bank], account=account, card="debit card"))
        check(state, "fee", message, needs)
    listing = turn("fee", services=["card annual fee"], banks=["MCB"], card="debit card")
    state, _ = play("ev2.5", "What debit cards does MCB offer?", listing)
    check(state, "fee", "the list of all cards is still there", ["Visa Platinum", "!normal fees"])
    state, _ = play("ev2.6", "What debit cards does MCB offer with a current account?", {**listing, "account": "current account"})
    check(state, "fee", "    also for a plain current account", ["Visa Platinum", "!normal fees"])
    state, _ = play("ev2.7", "What debit cards does MCB offer with the Galaxy account?", {**listing, "account": "Galaxy account"})
    check(state, "fee", "    with a note if the account is not known", ["Visa Platinum", "Galaxy", "normal fees"])

    # one thing that happened is not all that an account costs
    for n, (message, banks) in enumerate((("My cheque was returned unpaid from my current account. What will HBL cut?", ["HBL"]), ("mera cheque bounce ho gaya, current account se kitne paise katenge? UBL", ["UBL"]),
                                          ("Cheque bounced from my savings account, how much does each bank deduct?", []))):
        for m, read in enumerate((turn("accounts", banks=banks, account="account", about=["costs"]), turn("fee", services=router.CHEQUE_RETURN[:1], banks=banks), None)):
            state, _ = play(f"ev3.{n}.{m}", message, read)
            check(state, "fee", f"{message} ({('accounts', 'fee', 'no model')[m]})", ["cheque return, your cheque (inward clearing)", "1,000", "!SMS alerts", "!Free with"])
    state, _ = play("ev3.9", "I have a UBL current account. What will be cut from me in a year?", turn("accounts", banks=["UBL"], account="current account", about=["costs"]))
    check(state, "accounts", "all costs of a year are still told", ["SMS alerts, branch transactions", "Debit card annual fee"])

    # rules of the State Bank, no bank named
    for n, (message, read, page) in enumerate((
            ("What is the monthly limit of a branchless banking account?", dict(account="branchless banking account", about=["limit"], rewrite="What is the monthly transaction limit of a branchless banking account?"), 18),
            ("Branchless banking account kaun khol sakta hai?", dict(account="Branchless banking account", about=["who"], rewrite="Who can open a branchless banking account?"), 18),
            ("I work as a freelancer. May I withdraw foreign currency in cash from my account in Pakistan?", dict(account="account", groups=["freelancers"], about=["list"],
             rewrite="May a freelancer withdraw foreign currency in cash from the account in Pakistan?"), 19))):
        state, fake = play(f"ev4.{n}", message, turn("accounts", **read), None)
        seen = json.loads(fake.seen[-1][1]).get("tool_results") or []
        pages = {t["pdf_page"] for v in seen for t in v.get("texts", [])} | {t.get("to_page") for v in seen for t in v.get("texts", [])}
        show(state["route"] == "rules" and page in pages and not state["known"].get("bank"), f"{message}: the rules of SBP, with page {page}", f"route {state['route']}, pages {pages}\n{state['reply'][:600]}")
    for route in ("accounts", "rules"):
        for n, message in enumerate(("I am a freelancer. Which accounts do I need, and may I withdraw foreign cash in Pakistan?", "Which account is there for remittances, and can I put my own cash in it?")):
            state, _ = play(f"ev4.{route}.{n}", message, turn(route, groups=["freelancers"] if n == 0 else [], about=["list"], rewrite=message), None)
            show(state["route"] == "rules", f"{message} ({route}): what is allowed is a question for SBP", f"route {state['route']}\n{state['reply'][:400]}")
    state, _ = play("ev4.5", "Which accounts are there for freelancers?", turn("accounts", groups=["freelancers"], about=["list"]))
    check(state, "accounts", "the list of accounts for freelancers is still from the banks", ["UBL Freelancer Account", "Meezan Freelancer Account"])
    state, _ = play("ev4.6", "What is the limit of an Asaan account at UBL?", turn("accounts", banks=["UBL"], account="Asaan account", about=["limit"]))
    check(state, "accounts", "the limit of an Asaan account of a bank too", ["UBL Asaan", "3,000,000"])


def test_after_scoring():
    """What the scored answers of the evaluation found. The questions here are others, about the same causes. The fake LLM makes the mistake that the real one made."""
    def check(state, route, text, needs):
        missing = [n for n in needs if not _fits(state, n)]
        show(not missing and state["route"] == route, text, f"route {state['route']}, services {state.get('services')}, missing {missing}\n{state['reply'][:1500]}")

    # 1. a name of a fee that does not say what the customer says
    old, away_in, away_out, counter = "duplicate statement", "online cash deposit, other branch", "online cash withdrawal, other branch", "extra counter transaction fee"
    own_atm = "ATM withdrawal, own bank's ATM"
    for n, (message, bank, wrong, needs) in enumerate((
            ("I lost my bank statement, can Meezan print it again? Price?", "Meezan", "account service charge", [old, "PKR 25", "PDF page 12", "!account service charge"]),
            ("Allied se purani statement ki copy leni hai, kitne paise?", "Allied", "copy of paid cheque or old record", [old, "PKR 35", "PDF page 15"]),
            ("Can I pay cash into my Allied savings account at a branch in a different city, and what does it cost?", "Allied", "cash deposit machine", [away_in, "PKR 600", "PDF page 2"]),
            ("UBL ki dusri branch mein paise jama karwane ki fee?", "UBL", "cash deposit at an agent", [away_in, "free", "PDF page 9"]),
            ("HBL: taking cash out at a branch in another city, fee?", "HBL", "cash withdrawal at an agent", [away_out, "PKR 560", "PDF page 7"]),
            ("I have no cheque with me. Can I take cash out at the Allied counter with my fingerprint, and for how much?", "Allied", own_atm, [counter, "PKR 100", "PDF page 16", "!" + own_atm]),
            ("MCB counter se biometric par cash nikalwana, charges?", "MCB", "ATM biometric or QR transaction", [counter, "PKR 300", "PDF page 17", "!PKR 18"]))):
        state, _ = play(f"as1.{n}", message, turn("fee", services=[wrong], banks=[bank]))
        check(state, "fee", f"{message} (not {wrong})", needs)
    for n, (message, bank, right) in enumerate((
            ("What does the HBL agent take for a cash deposit in another city?", "HBL", "cash deposit at an agent"), ("MCB cash deposit machine in another branch, fee?", "MCB", "cash deposit machine"),
            ("Withdraw cash with my fingerprint at an MCB ATM, fee?", "MCB", "ATM biometric or QR transaction"), ("Does Allied charge for an e-statement every month?", "Allied", "regular or e-statement"),
            ("MCB ATM se paise nikalne ki fee?", "MCB", own_atm), ("Allied cheque deposit in another city, fee?", "Allied", "online cheque deposit, other branch"),
            ("MCB account mein monthly charge kitna hai, statement par likha tha?", "MCB", "account service charge"))):
        got = router._alike([right], message, None, None)
        show(got == [right], f"{message}: stays {right}", str(got))
    show(all(router._service(line) == [name] for name in router.service_groups() for line in [f"{name} (= {router.MEANS[name]})" if name in router.MEANS else name])
         and set(router.MEANS) <= set(router.service_groups()) and all(f"{n} (= {m})" in router._system() for n, m in router.MEANS.items()),
         "the LLM reads what a fee is for, if its name does not say it, and may copy that too")

    # 2. one service with an account: this service, not all that is free
    nisa = ["cheque book", "first cheque book of 10 leaves", "PKR 40", "PDF page 18", "!Banker's cheque", "!debit card"]
    for n, (message, bank, account, needs) in enumerate((
            ("Is the cheque book free if I open a Nisa account at HBL?", "HBL", "Nisa account", nisa), ("HBL Nisa account mein cheque book muft hai?", "HBL", "Nisa account", nisa),
            ("Does the HBL Rutba account come with a free cheque book?", "HBL", "Rutba account", ["cheque book", "first cheque book of 10 leaves", "PKR 40", "!debit card"]),
            ("Are lockers free with the HBL Nisa account?", "HBL", "Nisa account", ["locker annual fee", "PKR 4,650", "PDF page 16", "!cheque"]))):
        state, _ = play(f"as2.{n}", message, turn("accounts", banks=[bank], account=account, about=["free"]))
        check(state, "fee", message, needs)
    state, _ = play("as2.8", "What do I get free with an HBL Nisa account?", turn("accounts", banks=["HBL"], account="Nisa account", about=["free"]))
    check(state, "accounts", "all that is free with an account is still told", ["HBL Nisa Plus Current Account", "Free with this account"])

    # 3. a question back only if the customer has not said it
    phone, own_app = "own-bank transfer, phone banking", "own-bank transfer, app or internet"
    for n, (message, bank, services, needs) in enumerate((
            ("Allied phone banking se kisi aur Allied account mein paise bhejne ke charges?", "Allied", [phone], [phone, "PKR 50", "PDF page 14", "!app or internet"]),
            ("I call the HBL helpline to send money to another HBL account. Fee?", "HBL", [phone], [phone, "free", "PDF page 22"]),
            ("MCB app: transfer to my wife's MCB account, any fee?", "MCB", [own_app], [own_app, "!IBFT"]),
            ("MCB branch: moving funds to my other account, fee?", "MCB", ["own-bank transfer, branch"], ["own-bank transfer, branch", "!IBFT"]),
            ("UBL conventional app: transfer from UBL to UBL, fee?", "UBL", [f"{router.IBFT}, app or internet"], [own_app, "!IBFT"]))):
        state, _ = play(f"as3.{n}", message, turn("fee", services=services, banks=[bank]))
        check(state, "fee", message, [*needs, "!?"])
    state, _ = play("as3.5", "Allied phone banking transfer fee?", turn("fee", services=[phone], banks=["Allied"]))
    show(_asks(state, "where"), "the side is not said: we still ask", state["reply"])
    state, _ = play("as3.6", "Fee to send money from abroad to my HBL account?", turn("fee", services=["inward home remittance"], banks=["HBL"]))
    check(state, "fee", "money from abroad to an account of the bank is no own-bank transfer", ["!own-bank transfer"])
    for n, (message, bank, account, card, services, needs) in enumerate((
            ("Mera Allied mein sada current account hai. Cheque book aur counter SMS ki fee?", "Allied", "sada current account", None, ["cheque book", router.SMS[1]], ["PKR 35", "PKR 250"]),
            ("I hold an ordinary Allied current account with the UPI PayPak Classic card: card fee and cheque book?", "Allied", "ordinary Allied current account", "UPI PayPak Classic card", ["card annual fee", "cheque book"],
             ["PKR 2,900", "PKR 35", "!Free for life"]),
            ("MCB ka aam saving account, cheque book kitne ki?", "MCB", "aam saving account", None, ["cheque book"], ["cheque book", "PDF page 15"]))):
        state, _ = play(f"as3.a{n}", message, turn("fee", services=services, banks=[bank], account=account, card=card))
        check(state, "fee", message, [*needs, "!Kaunsa account", "!has no", "!nahi hai", "!normal fees", "!?"])

    # 4. a follow-up about one plain account keeps what was asked
    first = turn("accounts", banks=["MCB"], account="Enhanced Savings Account", about=["open", "charge"])
    for n, (message, more) in enumerate((("Is it the same for the regular savings account?", {}), ("And does the ordinary savings account have this fee?", {"about": ["list"]}),
                                         ("kya aam savings account par bhi yeh charge lagta hai?", {"about": ["charge"]}), ("Does the normal savings account take that?", {"about": ["charge"], "account": "normal savings account"}))):
        for route in ("accounts", "fee"):
            play(f"as4.{n}.{route}", "MCB Enhanced Savings Account mein kitna balance rakhna hai?", first)
            state, _ = play(f"as4.{n}.{route}", message, turn(route, continues=True, services=["account service charge"] if route == "fee" else [], **more))
            check(state, state["route"], f"{message} ({route})", ["free|No monthly service charge|Koi mahana service charge nahi", "PDF page 16", "!PKR 50, monthly", "!Fun Club", "!Works", "!Teenager"])
    state, _ = play("as4.8", "Does HBL have an account for students?", turn("accounts", banks=["HBL"], groups=["students"], about=["list"]))
    show(state["route"] == "accounts" and state["about"] == ["list"], "a question if there is an account is still for the list", str(state.get("about")))

    # 5. the papers for an account
    for n, (message, values) in enumerate((("Partnership firm ka account khulwana hai, kya kaghzat lagen ge?", {}), ("Which papers must a private limited company bring to open an account?", {"about": ["open"]}),
                                           ("NGO account ke liye konse documents chahiye?", {"about": ["list"], "account": "NGO account"}), ("Which documents do I need for a student account?", {"groups": ["students"], "about": ["who"]}))):
        state, _ = play(f"as5.{n}", message, turn("accounts", rewrite=message, **values), None)
        show(state["route"] == "rules" and not state.get("pending") and "Kaunsa bank" not in state["reply"] and "Which bank" not in state["reply"], f"{message}: the rules, no question back", f"{state['route']}\n{state['reply'][:300]}")
    state, _ = play("as5.8", "Meri dukaan ke account ke kaghzat?", turn("accounts", rewrite="documents to open an account for a sole proprietorship"), None)
    show(state["route"] == "rules", "also with other spellings and no kind of account", state["route"])
    state, _ = play("as5.9", "How do I close an account that belonged to my late father?", turn("accounts", about=[]), None)
    show(state["route"] == "rules", "what happens with an account at closing is a rule too", state["route"])

    for n, (message, rewrite, lines, others) in enumerate((
            ("Partnership firm ka account khulwana hai, kya kaghzat lagen ge?", "Which documents are needed to open an account for a partnership?", ["identity document of all partners", "Partnership Deed", "Registrar of Firms"], ["Board of Directors"]),
            ("We are a private limited company. Which papers for an account?", "Which documents does a private limited company need to open an account?", ["Memorandum and Articles", "Resolution of Board of Directors"], ["Partnership Deed"]),
            ("Meri dukaan ka account, kaghzat?", "Which documents are needed to open an account for a sole proprietorship?", ["Scanned copy of the applicable valid identity document", "2) Any one of the following documents:\na) Sales tax", "business letterhead"], ["Partnership Deed"]))):
        found = router._search({"question": message, "rewrite": rewrite, "formal": "", "language": "ur" if n != 1 else "en"}, None, 5)["chunks"]
        text = "\n".join(c["text"] for c in found if c["id"].startswith("table"))
        show(all(w in text for w in lines) and not any(w in text for w in others) and {c["pdf_page"] for c in found if c["id"].startswith("table")} <= {15, 16}, f"{message}: the list of SBP for this customer", text[:500])
    show(not any(c["id"].startswith("table") for c in router._search({"question": "How long does a bank take to open a company account?", "rewrite": "time limit company account", "formal": "", "language": "en"}, None, 5)["chunks"]),
         "    and only if papers are asked for")

    # 6. the note "not about what you asked"
    def rule(text, happened, match="same"):
        chunk = {"document": "Doc", "pdf_page": 9, "pdf_page_end": 9, "section": "s", "role": "hit", "text": text}
        part = {"text": "It is 7 days.", "happened": happened, "match": match, "sources": ["S1"]}
        return answers.written(answers.read_parts(json.dumps({"parts": [part]})), [answers.rules_view({"bank": "SBP", "chunks": [chunk]})], "en")[0]
    note = "not about exactly"
    show(note not in rule("The bank shall decide within 7 days from the day of receipt of the application.", "forms handed over"), "a rule for everybody fits, whatever words the customer uses for what happened")
    show(note not in rule("Customers can resume a saved session for up to 7 days.", "phone battery died"), "    also for a second rule")
    show(note in rule("In case of a dormant account the bank shall answer within 7 days.", "card stolen"), "a rule that is only for another case still gets the note")
    show(note in rule("If the locker is broken open, the bank shall answer within 7 days.", "key lost") and note in rule("The bank shall answer within 7 days.", "form lost", "other"), "    and one that the LLM calls near")

    # what the first live run after these fixes still showed: the LLM names no fee, calls it a question about an account, or takes "it" for all costs
    for n, (message, bank, needs) in enumerate((("Could MCB print last month's acount statment again, cost?", "MCB", [old, "PKR 35"]), ("Meezan statement ki dobara copy chahiye, kitne ki?", "Meezan", [old, "PKR 25"]))):
        state, _ = play(f"as7.{n}", message, turn("fee", banks=[bank], account=f"{bank} account"))
        check(state, "fee", f"{message} (the LLM names no fee)", [*needs, "!?"])
    for n, (message, bank, needs) in enumerate((("I am in Multan and pay cash into my son's Allied savings account in Quetta. Fee?", "Allied", [away_in, "PKR 600"]),
                                                ("HBL ki Peshawar branch se Sialkot wale account mein paise daalne hain, charges?", "HBL", [away_in, "PKR 625"]))):
        state, _ = play(f"as7.b{n}", message, turn("fee", services=["cash deposit at an agent"], banks=[bank]))
        check(state, "fee", f"{message} (two cities)", needs)
    for n, (message, bank, services, needs) in enumerate((
            ("MCB regular savings account with SMS alerts at the branch and a cheque book: what do these come to in a year?", "MCB", ["cheque book", router.SMS[1]], ["cheque book", "PKR 250", "!Monthly charge"]),
            ("Mere Allied current account par locker aur cheque book ka saal ka kharcha?", "Allied", ["locker annual fee", "cheque book"], ["locker annual fee", "PKR 35", "!Mahana charge"]))):
        state, _ = play(f"as7.c{n}", message, turn("accounts", services=services, banks=[bank], account="current account" if n else "regular savings account", about=["charge"]))
        check(state, "fee", f"{message} (named services)", needs)
    for n, (message, more) in enumerate((("aur aam savings account se bhi yeh kaatenge?", {"account": "aam savings account"}), ("Will they cut it from a normal savings account too?", {}))):
        play(f"as7.d{n}", "MCB Enhanced Savings Account mein kitna balance rakhna hai?", first)
        state, _ = play(f"as7.d{n}", message, turn("accounts", continues=True, about=["open"], **more))
        check(state, "fee", f"{message}: the charge of the last answer, not all costs", ["account service charge", "free", "PDF page 16", "!PKR 50, monthly", "!SMS alerts"])
    play("as7.e", "MCB Enhanced Savings Account mein kitna balance rakhna hai?", first)
    state, _ = play("as7.e", "And what will be cut from a regular current account in a whole year?", turn("accounts", continues=True, about=["costs"], account="regular current account"))
    check(state, "accounts", "all costs of a year in a follow-up: of the account that this message names", ["MCB, current account (conventional)", "SMS alerts, branch transactions", "!Enhanced Savings Account (conv"])
    def only(text, line, match="other", section="Annex - D > Asaan Account"):
        chunk = {"document": "Doc", "pdf_page": 18, "pdf_page_end": 18, "section": section, "role": "hit", "text": line}
        part = {"text": text, "match": match, "sources": ["S1"]}
        return answers.written(answers.read_parts(json.dumps({"parts": [part]})), [answers.rules_view({"bank": "SBP", "chunks": [chunk]})], "en")[0]
    show(note not in only("You can not keep dollars in it.", "PKR only") and note not in only("Is mein dollar nahi rakh sakte.", "PKR only"), "a rule that allows only one thing for this account, and the answer is no: no note")
    show(note in only("It is in rupees.", "PKR only") and note in only("You can not do this.", "Limits to be specified by the banks") and note in only("You can not do this.", "Only for companies", section="F. Verification")
         and note in only("You can not do this.", "Only for one time", section="Annex - D > Footnote 14 (transaction limits)"),
         "    but the note stays without a no, without such a rule, or for a rule that is not about this account")
    # what the second live run showed: the same question read in another way
    for n, (message, bank, needs) in enumerate((("UBL ki dusre shehar wali branch mein cash jama karwana hai, kitna katega?", "UBL", [away_in, "free", "PDF page 9"]),
                                                ("What does Allied take for paying cash into a savings account in another city?", "Allied", [away_in, "PKR 600"]))):
        state, _ = play(f"as8.{n}", message, turn("accounts", banks=[bank], about=["charge"]))
        check(state, "fee", f"{message} (the LLM says accounts)", needs)
    for n, (account, card, bank, needs) in enumerate((("current", "UPI PayPak Basic", "Allied", ["PKR 2,200"]), ("current account", "PayPak Gold", "MCB", ["PKR 2,500"]), ("saving", "UPI PayPak Classic", "Allied", ["PKR 2,900"]))):
        state, _ = play(f"as8.a{n}", f"{bank} {account}, {card} card: yearly fee?", turn("fee", services=["card annual fee"], banks=[bank], account=account, card=card))
        check(state, "fee", f"{bank} {account} with {card}: a plain account is no special account", [*needs, "!Which account", "!?"])
    state, _ = play("as8.b", "Allied Senior Citizen Current Account, UPI PayPak Classic card: yearly fee?", turn("fee", services=["card annual fee"], banks=["Allied"], account="Senior Citizen Current Account", card="UPI PayPak Classic"))
    check(state, "fee", "    but a special account still has its own card fee", ["Allied Senior Citizen Current Account", "free"])
    state, _ = play("as8.c", "I call the HBL helpline and move cash to my own second account. Fee?", turn("fee", services=["own-bank transfer"], banks=["HBL"], rewrite="What is the fee to transfer money to my own second account through the HBL helpline?"))
    check(state, "fee", "the LLM gives only the first half of a name", [phone, "free", "PDF page 22", "!?"])
    show(router._service("own-bank transfer") and not router._service("bank transfer to a friend") and router._service("cheque book") == ["cheque book"], "    which stands for all fees that begin with it")
    for n, message in enumerate(("I can not find my old MCB statement, what is the price of a new one?", "Allied ki statement gum ho gayi, nayi kitne ki?")):
        state, _ = play(f"as8.d{n}", message, turn("fee", banks=["MCB" if n == 0 else "Allied"]))
        check(state, "fee", message, [old, "PKR 35"])
    found = router._search({"question": "Sole proprietorship ke account ke kaghzat?", "rewrite": "Which documents are needed to open an account for a sole proprietorship?", "formal": "", "language": "ur"}, None, 5)["chunks"]
    show(sum("Declaration of sole proprietorship" in c["text"] for c in found) == 1, "one list of papers, not two", str([c["id"] for c in found]))


def test_size():
    """Each call must stay well under the 8,000 tokens per minute of Groq. 3 characters are never less than one token here (measured: about 4)."""
    longest = "x" * 300
    sizes = {"router": len(router._system()) + 1200}
    rules = router.rules({"known": {"bank": "HBL"}, "sbp": False, "language": "en", "question": "What documents and conditions for a locker and an account?",
                          "rewrite": "documents conditions locker account opening limits", "formal": "", "views": [], "texts": []})["views"]
    prompt = router.ANSWER + router.RULES_PART + router.COST_PART
    sizes["answer"] = len(prompt) + len(longest) + len(json.dumps([answers.for_llm(v) for v in rules], ensure_ascii=False))
    worst = {k: n / 3 + out for (k, n), out in zip(sizes.items(), (1500, 2500))}
    show(max(worst.values()) < 7500 and all(v["texts"] for v in rules), f"tokens of a call, counted high, with the longest answer: {', '.join(f'{k} {n:.0f}' for k, n in worst.items())}")


def offline(part=0):
    if part in (0, 1):
        test_fees()
    if part in (0, 2):
        test_size()
        test_program()
    if part in (0, 3):
        test_texts()
    if part in (0, 4):
        test_failures()
    if part in (0, 5):
        test_causes()
    if part in (0, 6):
        test_users()
    if part in (0, 8):
        test_accounts()
    if part in (0, 9):
        test_yearly()
    if part in (0, 10):
        test_yearly_all()
    if part in (0, 7):
        test_islamic()
    if part in (0, 11):
        test_evaluation()
    if part in (0, 12):
        test_after_scoring()


def test_texts():
    """The right text must reach the answer LLM, also after the limit on the size: the 30 questions of the retrieval test, with their stored rewrites"""
    from tests.test_search import QUESTIONS, REWRITES
    rewrites = {r["no"]: r for r in json.loads(REWRITES.read_text(encoding="utf-8"))["rewrites"]}
    missed = []
    for q in json.loads(QUESTIONS.read_text(encoding="utf-8")):
        state = {"question": q["question"], "rewrite": rewrites[q["no"]]["rewrite"], "formal": "", "language": "ur" if router.is_urdu(q["question"]) else "en"}
        found = router._search(state, q["bank"], 5)["chunks"]
        view = answers.fit([answers.rules_view({"bank": q["bank"] or "SBP", "chunks": found})])[0]
        left = {json.dumps(list(t["sentences"].values())) for t in view["texts"]}
        if not any(c["id"] in q["expected_ids"] and json.dumps(answers.sentences(c["text"])) in left for c in found):
            missed.append(q["no"])
    show(not missed, "the right text reaches the answer LLM for all 30 retrieval questions", f"not for {missed}")
    state = {"question": "Kya bank mujhe account kholne se inkaar kar sakta hai? Wajah batani hogi?", "formal": "account opening refusal", "language": "ur",
             "rewrite": "Can a bank refuse to open an account for me? Must they give a reason?"}
    view = answers.fit([answers.rules_view({"bank": "SBP", "chunks": router._search(state, None, 5)["chunks"]})])
    show("specific reason will be communicated to the customer in writing" in str(view), "a refused account in Roman Urdu: the rule of PDF page 9 is there")


def test_program():
    asked = turn("fee", services=["cheque book"], banks=["HBL"])
    state, fake = play("o1", "HBL cheque book fee?", asked)
    show("- PKR 40, per leaf, tax is extra" in state["reply"] and "(PDF page 18)" in state["reply"] and "1 January 2027 to 30 June 2027" in state["reply"] and len(fake.seen) == 1,
         "the program prints the fee without an LLM, with the period of the fees", state["reply"])
    state, _ = play("o4", "HBL cheque book fee?", None)
    show("PKR 40" in state["reply"], "all models fail: still the fee", state["reply"])
    state, _ = play("o5", "HBL debit card foreign purchase 30000 Sindh filer", None, None)
    show("without a written answer" in state["reply"] and "PKR 1,530" in state["reply"], "all models fail: still the total cost", state["reply"])

    cost = turn("cost", banks=["HBL"], card="debit card", amount=30000)
    state, _ = play("o6", "30000 foreign purchase, HBL debit card, cost?", cost)
    show(all(f"= PKR {t}" in state["reply"] for t in ("1,530", "1,680", "1,542", "1,692")) and "?" not in state["reply"], "region and tax status are not known: all cases, and no question", state["reply"])
    state, _ = play("o6", "Karachi", turn("cost", continues=True, region="Karachi"))
    show("= PKR 1,530" in state["reply"] and "= PKR 1,680" in state["reply"] and "1,542" not in state["reply"] and state["known"]["region"] == "Sindh", "Karachi is Sindh; then only its two cases", state["reply"])
    good = "HBL: bank fee PKR 1,200 (PDF page 21), tax PKR 180, advance tax PKR 150. Total PKR 1,530."
    full = {**cost, "region": "Sindh", "filer": "filer"}
    for text, why in ((good.replace("1,200", "1,300"), "a wrong amount"), (good.replace("PKR 180", "21 rupees"), "a page number used as an amount"),
                      (good.replace("PKR 150", "5%"), "a percent that is not there"), (good + " Forty hundred rupees more.", "an amount in words")):
        state, fake = play("o2", "30000 foreign purchase, HBL debit card, Sindh, filer", full, text, sources=["C1"])
        show("Here is the data from my tools:" in state["reply"] and "PKR 1,530" in state["reply"] and text not in state["reply"], f"{why}: the tool results are shown instead")
    show("rewrite" not in fake.seen[1][1] and set(json.loads(fake.seen[1][1])) == {"question", "tool_results"}, "the answer LLM gets only the question and the tool results")
    state, _ = play("o6", "filer", turn("cost", continues=True, filer="filer"), good, sources=["C1"])
    show("Total PKR 1,530" in state["reply"], "the earlier answers are remembered", state["reply"])
    state, _ = play("o6", "and for a non-filer?", turn("cost", continues=True, filer="non-filer"), good, sources=["C1"])
    show("Here is the data" in state["reply"] and "PKR 1,530" not in state["reply"], "an old total in a new answer is caught", state["reply"])
    state, _ = play("o7", "30000 foreign purchase, HBL debit card, Sindh, filer", {**cost, "region": "Sindh", "filer": "filer"}, "HBL: bank fee PKR 1,200 (PDF page 21).", sources=["C1"])
    show("PKR 1,530" in state["reply"], "an answer without the total is caught")
    state, _ = play("o8", "foreign purchase cost with a debit card?", {**cost, "region": "Sindh", "filer": "filer"})
    show(state["known"] == {"card": "debit card"} and "PKR 1,200" not in state["reply"] and "HBL" in state["reply"] and "Meezan" in state["reply"], "bank, amount, region and filer that the LLM guessed are not used", str(state["known"]))
    state, _ = play("o9", "MCB: destroy my old cheques, fee?", turn("fee", services=["cheque book safekeeping and destruction"], banks=["MCB"]))
    show("not mean it is free" in state["reply"], "a service that the bank does not list: not found, not free", state["reply"])
    state, _ = play("o10", "HBL Platinum Infinite Plus card annual fee", turn("fee", services=["card annual fee"], banks=["HBL"], card="Platinum Infinite Plus card"))
    show(state["pending"]["what"] == "card" and "has no" in state["reply"], "unknown card: says so and asks once", state["reply"])

    from tools.fee_lookup import _kind
    notes = {"Paid from the account. A Conventional Current Account pays nothing with a monthly average balance of PKR 50,000 or above.": None,
             "Small locker, current account. One locker is free with an average annual balance of Rs. 1 million in the current account.": "current",
             "Saving account.": "saving"}
    show(all(_kind({"condition_note": n}) == k for n, k in notes.items()), "a fee with a waiver for current accounts is not a fee of current accounts only")
    state, _ = play("o11", "MCB ka cheque book kitne ka hai", turn("fee", services=["cheque book"], banks=["MCB"]), None)
    show(state["language"] == "ur", "Roman Urdu is seen, although the LLM said English")
    state, _ = play("o12", "Cash from an ATM in Dubai, HBL Visa Chip?", turn("cost", services=["foreign ATM cash withdrawal"], banks=["HBL"], card="Visa Chip"), None)
    show(state["route"] == "fee" and "foreign ATM cash withdrawal" in state["reply"], "cash from an ATM abroad is a fee, not a purchase")
    state, _ = play("o15", "MCB credit card ka markup kitna hai?", turn("fee", banks=["MCB"], card="credit card"))
    show("abhi shamil nahi" in state["reply"], "credit card markup: not covered yet, also if the LLM does not see it", state["reply"])
    services = set(router.service_groups())
    show(services >= {router.PURCHASE, *router.CHEQUE_RETURN}, "the service names in the program are in the database")
    state, _ = play("o13", "Allied cheque bounce fee?", turn("fee", services=[router.CHEQUE_RETURN[1]], banks=["Allied"]))
    show(state["services"] == router.CHEQUE_RETURN and all(t in state["reply"] for t in ("PKR 1,000, per cheque", "PKR 1,300, per cheque", "PKR 650, per cheque")), "a bounced cheque can be both kinds: both fees, for current and saving accounts", state["reply"])
    state, _ = play("o14", "100 dollars on Netflix, HBL debit card, Sindh, filer", {**cost, "amount": 100, "currency": "USD", "region": "Sindh", "filer": "filer"})
    show(_asks(state, "amount in other money"), "dollars: asks for rupees", state["reply"])
    state, _ = play("o14", "28000", turn("cost", continues=True, currency="USD"), None)
    show("PKR 1,428" in state["reply"], "then the total for 28,000 rupees", state["reply"])

    chunk = {"document": "Doc", "pdf_page": 9, "pdf_page_end": 9, "section": "s", "role": "hit", "text": "1. The time for a decision on a request by:\n"
             "- a person shall be two (2) days from the day of the complete papers\n- a company shall be five (5) days\n2. A refusal is in writing. It has a reason."}
    view = [answers.rules_view({"bank": "SBP", "chunks": [chunk]})]
    show(list(view[0]["texts"][0]["sentences"]) == ["S1", "S2", "S3", "S4", "S5"], "the sentences of a chunk get numbers")
    def write(text, sentences, match="same", language="en"):
        return answers.written(answers.read_parts(json.dumps({"parts": [{"text": text, "match": match, "sources": sentences}]})), view, language)
    got = write("A decision takes 2 days [S2].", ["S2", "S3"])
    show(got == ("A decision takes 2 days (PDF page 9).", ["S2", "S3"], None), "the program writes the PDF page of a rule", str(got))
    show("not about exactly what you asked" in write("A decision takes 2 days.", ["S2"], "other")[0], "a rule about something near gets a note")
    copied = answers.sources(["S2"], view, "en").split("\n")[1]
    show(copied == '- Doc, PDF page 9: "1. The time for a decision on a request by: - a person shall be two (2) days from the day of the complete papers"',
         "the source is copied, with the line above the list", copied)
    none = [{"text": "Mujhe results mein maloomat nahi mili.", "asked": "a", "happened": "", "fee": False, "document": False, "match": "none", "sources": []}]
    show(answers.written(none, view, "ur", True)[0] == answers.say("ur", "no rule") and answers.written(none, view, "ur")[0] == none[0]["text"],
         "below printed fees only a missing rule is told, never that no information was found")
    show(answers.with_page("PKR 50,000", "Only with PKR 1,000,000 (PDF page 16).", 14) == "PKR 50,000 (PDF page 14). Only with PKR 1,000,000 (PDF page 16)"
         and answers.with_page("free", "Star (PDF page 13).", 13) == "free. Star (PDF page 13)" and answers.with_page("free", "Small.", 13) == "free. Small (PDF page 13)"
         and answers.with_page("free", None, None) == "free", "never two pages side by side")
    show(write("2 days.", ["S9"])[2] and write("2 days.", [])[2] and not write("I did not find it.", [], "none")[2],
         "a source that does not exist, or no source, is caught")
    texts = [c["text"] for c in json.loads((ROOT / "data/extracted/rag_chunks.json").read_text(encoding="utf-8"))]
    show(all(re.sub(r"\s+", "", "".join(answers.sentences(t))) == re.sub(r"\s+", "", t) for t in texts), f"cutting into sentences loses nothing in {len(texts)} chunks")
    pick = {"question": "What if I lose my locker key?", "services": ["locker key deposit"], "happened": ["key lost"]}
    show("locker breaking charge" in router._related(pick) and not router._related({"question": "cheque book fee", "services": ["cheque book"], "happened": ["cheque book lost"]}),
         "other fees on the same subject are added, but not for a wide word like cheque")
    got = router._search({"question": "What documents are needed for my child's account?", "rewrite": "What documents are needed to open an account for a minor?",
                          "formal": "minor guardian", "language": "en"}, None, 5)["chunks"]
    show({"sbp-009", "sbp-010"} <= {c["id"] for c in got} and not any("information" in c["section"].split(" > ")[-1].lower() for c in got),
         "a question for documents gets the texts about documents only", str([c["id"] for c in got]))
    show("banker's cheque or pay order, issuance" in router.services_in("HBL pay order fee?") and not router.services_in("Who will win the match?"),
         "a fee is found by two words, if the customer says nothing else")
    play("o16", "Bank Alfalah debit card annual fee?", turn("fee", services=["card annual fee"], banks=["Bank Alfalah"], card="debit card"))
    state, _ = play("o16", "acha HBL ki batao, Visa Chip", turn("fee", continues=True, services=["card issuance fee"], banks=["HBL"], card="Visa Chip"), None)
    show(state["services"] == ["card annual fee"] and "3,250" in state["reply"], "a new bank and card do not change which fee was asked", state["reply"])
    play("o17", "HBL Visa Chip, 80,000 rupees at a shop in Istanbul, total cost?", turn("cost", banks=["HBL"], card="Visa Chip", amount=80000), None)
    state, _ = play("o17", "Peshawar", turn("out_of_scope"))
    show("= PKR 4,080" in state["reply"] and "= PKR 4,480" in state["reply"] and "4,112" not in state["reply"] and state["known"]["region"] == "KP", "a city is an answer to our question, also if the LLM does not see it", state["reply"])
    state, _ = play("o17", "non filer", turn("out_of_scope"), None)
    show(state["route"] == "cost" and state["known"]["filer"] == "non-filer", "so is non filer", state["reply"])
    papers = [{"text": "A copy.", "asked_kind": "document", "source_kind": "document"}, {"text": "A name.", "asked_kind": "document", "source_kind": "information"}]
    show([p["text"] for p in answers.read_parts(json.dumps({"parts": papers}))] == ["A copy."], "asked for documents: no list of names and dates")
    rule = answers.rules_view({"bank": "HBL", "chunks": [{**chunk, "text": "In case a locker is broken open for non-payment of fee, all fees are recovered."}]})
    def told(happened):
        part = {"text": "All fees are recovered.", "happened": happened, "match": "same", "sources": ["S1"]}
        return answers.written(answers.read_parts(json.dumps({"parts": [part]})), [rule], "en")[0]
    show("not about exactly" in told("locker key lost") and "Note" not in told("locker fee non-payment") + told(""), "a rule for another case gets a note", told("locker key lost"))
    show(answers.tidy("**HBL**: 10\u202f%. The PDF does not specify a charge.", []) == "HBL: 10 %. I did not find a charge.", "the LLM can not say that the PDF has no fee")

    text = ("Record of ID\u00b2 of the Holder or Guardian (as applicable)\n\u2022 Live Photo (only in case of digital onboarding)\n\u2022 Signature (If applicable)\n"
            "2 The record can be any of the following:\n\u2022 NADRA copy\n\u2022 Copy of the ID. However, a new copy is needed after 03 months.\n3 Another note.")
    view = [answers.rules_view({"bank": "SBP", "chunks": [{**chunk, "text": text}]})]
    show("line_of" not in str(answers.for_llm(view[0])), "the answer LLM does not get what only the program needs")
    parts = [{"asked_kind": "document", "text": "A live photo.", "match": "same", "sources": [s]} for s in ("S1", "S2")]
    got, used, wrong = answers.written(answers.read_parts(json.dumps({"parts": parts})), view, "en")
    show(got.split("\n")[1:] == ["Doc, PDF page 9:", "- Record of ID\u00b2 of the Holder or Guardian (as applicable)", "- Live Photo (only in case of digital onboarding)",
                                 "- 2 The record can be any of the following:", "  - NADRA copy", "  - Copy of the ID. However, a new copy is needed after 03 months."]
         and not used and not wrong and not answers.problem(got, view, ""), "documents are copied with every condition, footnote and choice, not in the words of the LLM", got)
    show("Text" not in got and answers.written(answers.read_parts(json.dumps({"parts": parts[1:]})), view, "ur")[0].split("\n")[-1] == "- Live Photo (only in case of digital onboarding)",
         "the same in Roman Urdu, and only the chosen documents")

    limit, down, post = llm.Failed("HTTP 429"), llm.Failed("HTTP 500"), llm._post
    first, second, spare, third = (m["model"] for m in llm.CHAIN)
    waited, wait = [], llm.time.sleep
    llm.time.sleep = waited.append
    def chain(*results, model=None, read=str):
        left = dict(zip((first, second, third), results)) | {spare: down}
        def fake_post(entry, *_):
            asked.append(entry["model"])
            if isinstance(left[entry["model"]], Exception):
                raise left[entry["model"]]
            return left[entry["model"]]
        asked, llm._post = [], fake_post
        llm.force(model)
        value, log = llm.complete("s", "u", read=read)
        return value, asked, log
    try:
        for results, want, by in (((limit, "x", "y"), "x", 2), ((llm.Failed("HTTP 402"), down, "y"), "y", 4), (("x", "y", "z"), "x", 1)):
            value, asked, log = chain(*results)
            show(value == want and asked == [first, second, spare, third][:by] and f"{asked[-1]} (" in log[-1] and ": ok" in log[-1], f"model {by} answers", str(log))
        value, asked, log = chain("not json", '{"a": 1}', "", read=json.loads)
        show(value == {"a": 1} and "unreadable" in log[0], "an answer that can not be read: the next model", str(log))
        value, asked, log = chain(limit, limit, limit)
        show(value is None and len(asked) == 4 and llm.unanswered([f"answer, {line}" for line in log]) == "limit", "no model left is seen", str(log))
        value, asked, log = chain(limit, down, limit)
        show(llm.unanswered([f"answer, {line}" for line in log]) == "limit", "also if one of them is down", str(log))
        value, asked, log = chain(limit, llm.Failed("ReadTimeout"), limit)
        show(llm.unanswered([f"answer, {line}" for line in log]) == "failed" and not llm.unanswered(["answer, a: failed (HTTP 429)", "answer, b: ok, 1 s"]), "other failures are not a limit")
        value, asked, log = chain("x", limit, "z", model="gemini")
        show(value is None and asked == [second], "--model asks only this model", str(log))
        llm.force("gemini-3.1")
        show(llm.only == spare, "gemini-3.1 is the other Gemini", str(llm.only))
        waited.clear()
        value, asked, log = chain(llm.Failed("HTTP 503"), "x", "y")
        show(value == "x" and asked == [first, first, second] and waited == [5], "HTTP 503: once more after 5 seconds, then the next model", f"{asked} {waited}")
        waited.clear()
        value, asked, log = chain(limit, "x", "y")
        show(asked == [first, second] and not waited, "other errors: the next model at once", f"{asked} {waited}")
        again = [llm.Failed("HTTP 503"), "x"]
        def second_try(*_):
            result = again.pop(0)
            if isinstance(result, Exception):
                raise result
            return result
        llm._post = second_try
        value, log = llm.complete("s", "u")
        show(value == "x" and ": ok" in log[-1] and first in log[-1], "the second try can answer", str(log))
    finally:
        llm.force(None)
        llm._post, llm.time.sleep = post, wait


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("what", nargs="?", choices=["offline", "live"])
    args.add_argument("part", nargs="*", type=int, help="part and number of parts, for live")
    args.add_argument("--show", action="store_true")
    args.add_argument("--cases", type=lambda t: [int(n) for n in t.split(",")])
    args.add_argument("--pause", type=int, default=0, help="seconds between two messages, because Groq has a limit per minute")
    args.add_argument("--model", help="use only this model of the chain in llm.py; a part of the name is enough")
    args = args.parse_args()
    if args.what != "live":
        offline(args.part[0] if args.what and args.part else 0)
    if args.what != "offline":
        llm.force(args.model)
        live(*(args.part if len(args.part) == 2 else (1, 1)), args.show, args.cases, args.pause)
    print(f"\n{done - failed} of {done} passed.")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
