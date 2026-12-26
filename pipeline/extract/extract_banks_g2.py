"""Bankora Phase 1, group 2: remittances, out and in, 5 bank PDFs -> structured_banks_g2.json

Run from the bankora folder:
    python -m pipeline.extract.extract_banks_g2 --blocks        # only cut the PDFs
    python -m pipeline.extract.extract_banks_g2 --bank MEEZAN   # one bank, other banks stay as they are
    python -m pipeline.extract.extract_banks_g2                 # all banks, only from saved answers, no API call
    python -m pipeline.extract.extract_banks_g2 --ask-llm       # blocks without a saved answer are sent to Groq
    python -m pipeline.extract.extract_banks_g2 --fresh         # ignore the saved answers of Groq, ask again

Same method as group 1. The code cuts the lines and sets bank, page, account and tax.
The numbers, the status and the condition of each line come from a saved answer in banks_g2_answers:
  <block>_<key>.json      answer of the Groq model
  <block>_by_hand.json    read by Claude on the page, without an API. It goes before the answer of Groq.
Column filled_by says who filled the row: the name of the model, or "code" for a not_found row.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from typing import Literal

import pymupdf
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pipeline.extract.extract_banks_g1 import (BANKS, MODEL, OUT, PAGES, PDFS, ROOT, Cutter, clean, exact_evidence, find_part,
                                               lines_of, load_json, missing_services, squash, wait_for_budget)

BLOCKS_FILE = PAGES / "banks_g2_blocks.md"
CACHE = PAGES / "banks_g2_answers"
JSON_FILE = OUT / "structured_banks_g2.json"
CSV_FILE = OUT / "structured_banks_g2.csv"
RAW_FILE = OUT / "structured_banks_g2_raw.json"

CLAUDE = "claude-opus-5-6"  # filled the *_by_hand.json answers
CATEGORY = "remittance"  # code read from the service_category table

PKR = "outward transfer fee, from PKR account"
FCY = "outward transfer fee, from FCY account"
STUDENT = "outward transfer fee, student"
SWIFT = "SWIFT charge"
OUR = "all charges paid by sender (OUR)"
OTHER_BANKS = "other bank charges"
DRAFT = "foreign demand draft issue"
CANCEL = "cancel or stop transfer or draft"
HOME = "inward home remittance"
INWARD = "inward other remittance"
INWARD_DRAFT = "inward foreign draft"  # only MCB has it, so other banks get no not_found row for it
PRC = "remittance proceeds certificate"
SERVICES = [PKR, FCY, STUDENT, SWIFT, OUR, OTHER_BANKS, DRAFT, CANCEL, HOME, INWARD, PRC]

# Special accounts. "premium" and "salary" are not in the account_type table yet, see load_banks_g2.py.
ROSHAN, FREELANCER, SOHNI, NRAN, BRANCHLESS = "roshan_digital", "freelancer", "sohni_dharti", "nran", "branchless"
PREMIUM, SALARY = "premium", "salary"

# Is tax extra? (note, PDF page, words that prove it). HBL is not here: it says YES or NO on every line.
TAX = {
    ("UBL", "conventional"): ("Government levies are extra.", 56,
                              "In addition to the charges above, all applicable Government levies will also be recovered"),
    ("UBL", "islamic"): ("Government levies are extra.", 90,
                         "In addition to the charges above, all applicable Government levies will also be recovered"),
    ("MCB", "conventional"): ("Sales tax / FED is extra unless the PDF says otherwise.", 40,
                              "will be recovered in addition to the charges, unless specified otherwise"),
    ("ABL", "conventional"): ("FED and other government levies are extra unless the PDF says otherwise.", 1,
                              "charged in addition to the Service Charges as listed below, if not mentioned otherwise"),
    ("MEEZAN", "islamic"): ("Taxes are extra.", 16,
                            "All charges are exclusive of applicable government levies"),
}

# Why a not_found row still deserves a look.
WHY = {
    ("HBL", STUDENT): "PDF page 19 has a student exchange permit fee (Rs. 500 per year), which is not a transfer fee",
    ("MEEZAN", STUDENT): "PDF page 12 has a student registration fee (Rs. 3,000 first year, Rs. 2,000 after), "
              "which is not a transfer fee",
    ("MCB", STUDENT): "PDF page 13 limits the charge of a Banker's Cheque for student fees (0.50% or Rs. 25), "
           "which is a domestic instrument and not a transfer fee",
    ("MCB", INWARD): "PDF page 39 only has a fee for a foreign draft received, see the service 'inward foreign draft'",
}


# ---------- What the LLM must return ----------

class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_name: Literal[
        "outward transfer fee, from PKR account", "outward transfer fee, from FCY account",
        "outward transfer fee, student", "SWIFT charge", "all charges paid by sender (OUR)",
        "other bank charges", "foreign demand draft issue", "cancel or stop transfer or draft",
        "inward home remittance", "inward other remittance", "inward foreign draft", "remittance proceeds certificate"]
    status: Literal["charged", "free", "at_actual", "not_offered"]
    percent: float | None = Field(description="0.25 means 0.25%")
    fixed_amount: float | None = Field(description="Flat fee with no percent")
    min_amount: float | None = Field(description="Minimum of a percent fee")
    max_amount: float | None = Field(description="Maximum of a percent fee")
    is_up_to: bool = Field(description="true only if 'up to' stands directly before the percent or the flat fee")
    currency: Literal["PKR", "USD", "SAR"] = Field(description="Currency of fixed, min and max amount")
    condition_note: str | None = Field(description="Condition or exception from the source, else null")
    evidence: str = Field(description="Exact words copied from one FEE line, in one unbroken piece")


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rows: list[Row]


RULES = """You turn lines of a Pakistani bank fee list into data rows about sending money abroad and \
receiving money from abroad. Use only the SOURCE. Never add outside knowledge. Never guess.

Rules:
1. Each FEE line shows the allowed service_name values in [ ]. Make exactly one row for each \
service in the [ ]. Two services in the [ ] means two rows with the same fee.
2. NOTE lines never get a row. Use them only for condition_note.
3. "0.25% Minimum Rs. 750": percent=0.25, min_amount=750, fixed_amount=null. "Max US$30" is max_amount. \
A flat fee such as "Rs. 500/-" or "US$ 35/-" is fixed_amount. The value of the transfer \
("up to value of US$ 1000") is never a fee: write it in condition_note.
4. A second charge that is added on top ("plus Rs.750/- SWIFT charges") is not part of the numbers: \
write it in condition_note.
5. status: Nil, Free, No Charges or waived = free, with all amounts null. A number = charged. \
"At actual" with no number = at_actual. "Not Allowed" = not_offered.
6. A FEE line with REFERS TO takes its numbers from the REFERS TO text.
7. is_up_to is true only for "Upto 0.1%" or "Upto Rs. 350", when the words stand directly before the fee. \
It is false when "upto" stands before the amount that is sent ("upto US$ 10,000", "upto value of US $ 1000").
8. currency is the currency of the fixed, minimum and maximum amounts. PKR if there is no amount.
9. evidence: copy the whole FEE line word for word, without the [ ] part and without REFERS TO, no "...".
10. condition_note: one to four short sentences in simple English, only what the SOURCE and the HINT say. \
The HINT lists what condition_note must say: write every point of it in every row it is meant for, leave none out, \
and do not use a point for another line. Do not repeat the fee itself. \
Do not write about tax. Do not use item numbers of the PDF such as "(a)(i)". null if there is nothing to add."""


# ---------- Cut the PDFs into small blocks ----------

def fee(page, text, *services, ref=None, fed=None, review=None):
    """ref = (page, text) of another line that holds the numbers. review = why a person should look."""
    return {"page": page, "text": text, "services": list(services), "ref": ref, "fed": fed, "review": review}


def note(page, text):
    return fee(page, text)


def split(part, marker):
    """One PDF line with two fees -> two parts, both with the label in front."""
    label, charge = part["text"].split(": ", 1)
    first, found, second = charge.partition(marker)
    if not found:
        raise SystemExit(f"PDF layout changed: '{marker}' is not in '{part['text']}'")
    return [{**part, "text": f"{label}: {first.strip()}"}, {**part, "text": f"{label}: {marker}{second}"}]


def make_blocks(bank, doc):
    cut, blocks = Cutter(doc), []

    def block(name, parts, hint, line="conventional", account=None, product=None):
        blocks.append({"name": f"{bank.lower()}_{name}", "bank": bank, "product_line": line, "hint": hint,
                       "account_type": account, "bank_product_name": product, "parts": parts})

    def table(page, x0, middle, x1, fed=None):
        """Row cutter for one table: 'section: label: charges'. fed = right edge of a FED/ST column."""
        def row(start, end, *services, section=None, after=None, ref=None, review=None):
            label = cut.text(page, start, end, x0, middle, after=after)
            charge = cut.text(page, start, end, middle, x1, after=after)
            tax = cut.text(page, start, end, x1, fed, after=after) if fed else None
            return fee(page, ": ".join(filter(None, [section, label, charge])), *services,
                       ref=ref, fed=tax, review=review)
        return row

    if bank == "HBL":
        p5, p6 = table(5, 95, 205, 495, 560), table(6, 95, 205, 495, 560)
        settle = note(5, cut.text(5, r"^Note:- This commission", r"^- Commission", 205, 495, after=r"^a-ii"))
        block("outward", [
            p5(r"^a-ii Issuance of FFT", r"^Plus Swift", PKR, FCY),
            p5(r"^1 a-i Issuance of FDD", r"^Plus Swift", DRAFT),
            settle,
            note(5, cut.text(5, r"^Plus Swift charges", r"^Note:-", 205, 495, after=r"^a-ii")),
        ], "FFT is the transfer, FDD is the draft. The PDF gives one fee for FCY and PKR accounts. "
           "In every condition_note write that SWIFT charges of Rs. 500 are added, and the exception of the first NOTE.")
        block("swift", [
            p5(r"^Plus Swift charges", r"^Note:-", SWIFT, section="Issuance of FFT", after=r"^a-ii",
               review="PDF conflict: page 5 says Rs. 500 for remittances, page 26 lists MT-103 messages at Rs. 1,000"),
            note(26, cut.text(26, r"^\(ii\) Miscellaneous", r"^6 Fax", 205, 495)),
        ], "In condition_note write: this is the charge for transfers and drafts on PDF page 5, and PDF page 26 "
           "lists MT-103 messages at Rs. 1,000, so the PDF does not agree with itself.")
        block("outward_14_days", [
            p6(r"^d Remittances, Outward TT", r"^Part D", FCY, DRAFT,
               review="not in the hand-read list; the PDF does not say if this is on top of the page 5 commission"),
        ], "Status is charged. In condition_note write: only for the amount sent within 14 days of depositing foreign "
           "currency notes in the FC account, free if the deposit stays 14 days, and the PDF does not say "
           "if this is on top of the normal commission.")
        block("other_banks", [p6(r"^1 Correspondents", r"^2 Foreign bills", OTHER_BANKS)],
              "condition_note says that charges of correspondent banks are recovered, if any.")
        block("cancel", [
            p5(r"^i Cancellation Charges", r"^Plus Swift", CANCEL, section="FFT/FDD"),
            note(5, cut.text(5, r"^Plus Swift charges", r"^e Issuance of dup", 205, 495, after=r"^i Cancellation")),
        ], "In condition_note write: per instrument, for transfer (FFT) and draft (FDD), cancellation and stop payment, "
           "that drawee bank charges are added if any, and that Rs. 500 SWIFT charges are added.")
        block("home", [p6(r"^1 a Home Remittance", r"^b FCY", HOME)], "condition_note is null.")
        block("inward", [
            p6(r"^b FCY Commercial", r"^c Service", INWARD, review="not in the hand-read list"),
            p6(r"^c Service charges on payment", r"^d Remittances", INWARD, review="not in the hand-read list"),
            p6(r"^6 Issuance of Proceeds", r"^7 Standing", PRC),
        ], "Line b: condition_note says it is for FCY commercial and home remittances. Line c: condition_note says "
           "it is for beneficiaries who have their account with another bank. Certificate: say when the fee applies "
           "and that an ePRC issued digitally by the customer is free.")
        block("at_work", [
            p5(r"^- Commission Charges are to be waived", r"^b Special", PKR, FCY),
            p5(r"^- Free issuance of FDD", r"^a-ii", DRAFT,
               review="the PDF does not say if the Rs. 500 SWIFT charge still applies to this free draft"),
            note(27, cut.text(27, r"^Note 5", r"^Note 6", 60, 560)),
        ], "Status is free. In every condition_note write that it is only for salary-active HBL @Work accounts. "
           "For the transfer also write that SWIFT charges still apply. For the draft also write that the PDF does not say "
           "if SWIFT charges still apply.",
              account=SALARY, product="HBL @Work Account")
        p29 = table(29, 95, 205, 495, 560)
        block("prestige", [
            p29(r"^al Outward Telegraphic", r"^am Safe", PKR, FCY, review="not in the hand-read list"),
            p29(r"^ag Issuance of FCY Demand", r"^ah", DRAFT, review="not in the hand-read list"),
            p29(r"^ah Cancellation of FCY", r"^ai", CANCEL, review="not in the hand-read list"),
            p29(r"^ak Inward Telegraphic", r"^al", INWARD, review="not in the hand-read list"),
            p29(r"^ac Issuance of Proceed", r"^ad", PRC, review="not in the hand-read list"),
            note(29, cut.text(29, r"^\*\*\* Excluding Intermediary", None, 70, 560)),
        ], "In every condition_note write: only for HBL Prestige clients. In the rows of the two Telegraphic Transfers "
           "lines (outward from PKR, outward from FCY, inward) also write: intermediary bank charges are not included "
           "in the free service.", account=PREMIUM, product="HBL Prestige")
        p32 = table(32, 95, 205, 495, 560)
        block("roshan", [
            p32(r"^10 Outward Remittance", r"^Note:", PKR, FCY, review="not in the hand-read list"),
            p32(r"^9 Remittance received", r"^10 Outward", HOME, review="not in the hand-read list"),
        ], "In every condition_note write: only for the HBL Roshan Digital Account. For the received remittance also "
           "write which way of sending it is for.", account=ROSHAN, product="HBL Roshan Digital Account (RDA)")
        block("nran", [p32(r"^9 Outward Remittance", None, PKR, review="not in the hand-read list")],
              "condition_note says that this account cannot send money abroad.",
              account=NRAN, product="HBL Non-Resident Rupee Account-Non Repatriable (NRAN)")
        block("sohni_dharti", [
            table(33, 95, 205, 495, 560)(r"^9 Outward Remittance", r"^Part X", PKR, review="not in the hand-read list")],
              "condition_note says that this account cannot send money abroad.",
              account=SOHNI, product="HBL Sohni Dharti Remittance Account (SDRA)")
        block("konnect", [
            table(25, 95, 420, 495)(r"^14 Receive International", r"^15 Postpaid", HOME,
                                    review="not in the hand-read list; the PDF says 'international remittance'")],
              "condition_note says that it is for the HBL Konnect wallet account.",
              account=BRANCHLESS, product="HBL Konnect Wallet Account")

    if bank == "UBL":
        p55, p56, p57 = (table(p, 45, 296, 460) for p in (55, 56, 57))
        current = p55(r"^i\) Issuance of FDD / FTT", r"^Saving FCY", FCY, DRAFT)
        saving = p55(r"^Saving FCY Accounts", r"^In addition, SWIFT", FCY, DRAFT, section="Issuance of FDD / FTT")
        added = note(55, cut.text(55, r"^In addition, SWIFT", r"^ii\) Remittance", 296, 460))
        block("outward_fcy", [current, saving, added],
              "FTT is the transfer, FDD is the draft. In every condition_note write if it is for an FCY current or an "
              "FCY saving account, that the commission is per US$ 1,000 or part of it, and what is added on top.")
        block("outward_15_days", [
            p55(r"^ii\) Remittance against surrender", r"^iii\) Foreign", FCY, DRAFT, review="not in the hand-read list"),
        ], "The numbers are the service charge. In condition_note write: this is on top of the normal commission, and only "
           "when foreign currency notes are surrendered or cash was deposited in the FCY account within the last 15 days.")
        for name, rate, kind in (("current", current, "current"), ("saving", saving, "saving")):
            block(f"outward_pkr_{name}_rate", [
                p56(r"^ii\) Commission against issuance of FDDs", r"^@ 15 paisas", PKR, DRAFT, ref=(55, rate["text"]),
                    review="the PDF points to the FCY account commission, which has two rates, and does not say which one"),
            ], f"In condition_note write: from a PKR account. The PDF only points to the FCY account commission, but there are two rates "
               f"(FCY current and FCY saving account) and it does not say which one applies; this row is the {kind} "
               "account rate. SWIFT charges are added. All of these points must be in the note.")
        block("student", [
            p55(r"^i\) Students", None, STUDENT),
            note(56, cut.text(56, r"^Whenever SWIFT", r"^In addition to above", 60, 560)),
        ], "In condition_note write three points: for students, for education purpose; foreign bank charges are added; SWIFT "
           "charges are taken whenever a SWIFT message is sent.")
        # PDF page 59 has Rs. 1,000 for "Short Text/LC amendment & other messages". It does not name transfers, so it is not used here.
        block("swift", [
            p55(r"^In addition, SWIFT", r"^ii\) Remittance", SWIFT,
                review="the outward remittance pages give no SWIFT amount; page 59 has Rs. 1,000 for 'other messages', but does not name transfers"),
            note(56, cut.text(56, r"^Whenever SWIFT", r"^In addition to above", 60, 560)),
        ], "Status is at_actual. In condition_note write that SWIFT charges are extra and that the PDF does not state the amount for transfers.")
        block("other_banks", [p57(r"^1\) Correspondent", r"^2\) Foreign", OTHER_BANKS)],
              "condition_note says that these are the charges of correspondent (foreign) banks.")
        # Stop payment of cheque / TT / PO / DD (PDF pages 11 and 73) is left for group 7.
        block("cancel", [p56(r"^c\) i\) FDD / FTT cancellation", r"^ii\) Under", CANCEL)],
              "In condition_note write: cancellation of a transfer (FTT) or draft (FDD), per item; SWIFT charges are added; for a "
              "draft, foreign bank charges are added too.")
        block("home", [p56(r"^a\) Home Remittance", r"^b\) Others", HOME)], "condition_note is null.")
        block("inward", [
            *split(p56(r"^b\) Others", r"^c\) Commission", INWARD), "In other cases"),
            p56(r"^c\) Commission charges on payment", r"^d\) Direct", INWARD, review="not in the hand-read list"),
            p57(r"^4\) Issuance of proceeds", r"^5\) Credit", PRC),
        ], "Others: the first line is for money credited to a UBL account, the second line is for all other cases; say so in "
           "condition_note. Commission line: condition_note says it is the commission on a foreign SWIFT transfer received in "
           "foreign currency with charge code SHA or BEN. Certificate: condition_note says that the fee is for a certificate "
           "issued beyond one year. The evidence of each row is the whole FEE line with its label, never only 'Free'.")
        block("freelancer", [
            table(13, 70, 280, 520)(r"^E-PRC", r"^Insurance", PRC, review="not in the hand-read list")],
              "Status is free. condition_note says: e-PRC for the UBL Freelancer Account, free at any monthly average balance "
              "(below and above Rs. 500k). With a year-to-date average balance of Rs. 50,000 or above (PDF page 13), otherwise the "
              "normal fee. It is not fully clear if this balance rule covers this service: the star of the rule stands only at the "
              "debit card (PDF page 13).", account=FREELANCER, product="UBL Freelancer Account")

        # Ameen, kept apart
        p88, p89, p90 = (table(p, 45, 296, 465) for p in (88, 89, 90))
        rate = p88(r"^i\) Issuance of FTT", r"^ii\) Remittance", FCY)
        block("ameen_outward_fcy", [rate],
              "In condition_note write that the commission is per US$ 1,000 or part of it, and what is added on top.", "islamic")
        block("ameen_outward_15_days", [
            p88(r"^ii\) Remittance against surrender", None, FCY, review="not in the hand-read list")],
              "The numbers are the service charge. In condition_note write: this is on top of the normal commission, and only when "
              "foreign currency notes are surrendered or cash was deposited in the FCY account within the last 15 days.", "islamic")
        block("ameen_outward_pkr", [
            p89(r"^ii\) Commission against issuance of FTT", r"^iii\) Commission", PKR, ref=(88, rate["text"])),
        ], "In condition_note write: the PDF points to the FCY account commission, which has only one rate (PDF page 88). "
           "SWIFT charges are added.", "islamic")
        block("ameen_student", [
            p89(r"^i\) Students", r"^ii\) Commission", STUDENT),
            note(90, cut.text(90, r"^Whenever SWIFT", r"^In addition to above", 60, 560)),
        ], "In condition_note write three points: for students, for education purpose; foreign bank charges are added; SWIFT "
           "charges are taken whenever a SWIFT message is sent.", "islamic")
        # The same Rs. 1,000 for "other messages" is on PDF page 92
        block("ameen_swift", [
            p88(r"^In addition, SWIFT", r"^ii\) Remittance", SWIFT,
                review="the outward remittance pages give no SWIFT amount; page 92 has Rs. 1,000 for 'other messages', but does not name transfers"),
            note(90, cut.text(90, r"^Whenever SWIFT", r"^In addition to above", 60, 560)),
        ], "Status is at_actual. In condition_note write that SWIFT charges are extra and that the PDF does not state the amount for transfers.",
              "islamic")
        block("ameen_other_banks", [p90(r"^1\) Correspondent", r"^2\) Foreign", OTHER_BANKS)],
              "condition_note says that these are the charges of correspondent (foreign) banks.", "islamic")
        block("ameen_cancel", [p89(r"^c\) i\) FTT cancellation", r"^ii\) Under", CANCEL)],
              "In condition_note write: cancellation of a transfer (FTT), per item, and what is added on top.", "islamic")
        block("ameen_home", [p89(r"^a\) Home Remittance", r"^b\) Others", HOME)], "condition_note is null.", "islamic")
        block("ameen_inward", [
            *split(p89(r"^b\) Others", None, INWARD), "In other cases"),
            p90(r"^c\) Commission charges on payment", r"^d\) Direct", INWARD, review="not in the hand-read list"),
            p90(r"^4\) Issuance of proceeds", r"^5\) Credit", PRC),
        ], "Others: the first line is for money credited to a UBL account, the second line is for all other cases; say so in "
           "condition_note. Commission line: condition_note says it is the commission on a foreign SWIFT transfer received in "
           "foreign currency. Certificate: condition_note says when the fee applies.", "islamic")
        block("ameen_freelancer", [
            table(76, 50, 430, 500)(r"^E-PRC", r"^Tax Facil", PRC, review="not in the hand-read list"),
            note(76, cut.text(76, r"^Note: Following free", r"^Cheque Book", 50, 560)),
        ], "In condition_note write that it is the e-PRC for the UBL Ameen Freelancer Account, and the balance that is needed.",
              "islamic", FREELANCER, "UBL Ameen Freelancer Account")

    if bank == "MCB":
        p39, p40, p13 = table(39, 40, 165, 330), table(40, 38, 160, 330), table(13, 40, 165, 330)
        extra = note(39, cut.text(39, r"^b\) Service charges", r"^Inward Remittances", 40, 330))
        block("outward", [p39(r"^\(a\) Money transfer", r"^In addition to above, if", PKR, FCY,
                              review="the PDF does not name a PKR account; 'under general permission or specific approval "
                                     "of SBP' is read as a transfer from a PKR account"), extra],
              "The line covers transfers from a PKR account (under general permission or specific approval of SBP) and from FCY "
              "accounts. In condition_note write which case the row is for, and that SWIFT charges are added.")
        block("our", [
            p39(r"^In addition to above, if charge", r"^\(b\) Inquiries", OUR, section="Money transfer")],
              "In condition_note write that it is added to the transfer fee when the charge code is OUR.")
        cash = cut.text(39, r"^\(e\) Remittance from", r"^i\) Upto US", 40, 165)
        slab = table(39, 40, 165, 186)
        block("outward_10_days", [
            slab(r"^i\) Upto US\$ 10,000", r"^ii\) US", FCY, section=cash,
                 review="not in the hand-read list; the PDF prints '0..25%', read as 0.25%"),
            slab(r"^ii\) US\$ 10,001", r"^Note:-", FCY, section=cash, review="not in the hand-read list"),
            note(39, "These charges will be applicable only in case of remittance is effected within 10 days of cash deposits"),
        ], "'0..25%' is a printing error for 0.25%: percent is 0.25, but copy the evidence as it is printed. US$ 10,000 and "
           "US$ 10,001 are the amount slab, not a fee, so is_up_to is false in both rows. In condition_note write the amount "
           "slab and that it applies only when the money is sent within 10 days of a cash deposit in the FCY account.")
        block("other_banks", [
            fee(39, cut.text(39, r"^a\) In Addition to above", r"^b\) Service", 40, 330), OTHER_BANKS)],
              "condition_note says that charges of correspondent banks are added, if any.")
        block("swift", [p40(r"^12 Swift Charges", r"^In addition to above corr", SWIFT)],
              "condition_note is null.")
        block("cancel", [
            p40(r"^\(a\) Banker.s Cheque cancellation", r"^ii\) Under", CANCEL,
                review="not in the hand-read list; MCB calls the foreign draft a Banker's Cheque"),
            p40(r"^ii\) Under general permission", r"^\(b\) Cancellation", CANCEL,
                section="Banker’s Cheque cancellation charges",
                review="not in the hand-read list; MCB calls the foreign draft a Banker's Cheque"),
        ], "First line: condition_note says: cancellation of a foreign Banker's Cheque (draft) from a foreign currency account; "
           "SWIFT / postage charges are added, but not for the Pakistan Remittance Initiative (PRI). Second line: condition_note "
           "says: cancellation of a foreign Banker's Cheque (draft) issued under general permission or specific approval of SBP.")
        block("home", [p13(r"^c\) Home Remittances", r"^d\) Online", HOME, review="not in the hand-read list")],
              "In condition_note write: free for home remittances routed under the SBP Home Remittance Rebate Scheme.")
        block("inward", [
            fee(39, cut.text(39, r"^\(a\) Inward Foreign Draft", r"^Minimum Charges", 40, 165, after=r"^Inward Remittances") + ": "
                + cut.text(39, r"^\(a\) Inward Foreign Draft", r"^Minimum Charges", 165, 330, after=r"^Inward Remittances") + " "
                + cut.text(39, r"^Minimum Charges", r"^\(b\) Inward cheques", 40, 330), INWARD_DRAFT,
                review="the PDF prints the minimum as 'Upto Rs. 400/-'"),
        ], "Upto Rs. 400 is the minimum charge: percent is 0.15, min_amount is 400, max_amount is null, is_up_to is false. In "
           "condition_note write two points: only for a foreign draft received, not a home remittance; the minimum is up to "
           "Rs. 400.")
        block("certificate", [
            p13(r"^b\) Issuance of Proceed", r"^Duplicate Certificate", PRC, review="not in the hand-read list"),
            p13(r"^Duplicate Certificate", r"^c\) Home", PRC, review="not in the hand-read list"),
        ], "In condition_note write if it is a new certificate after 1 year or a duplicate certificate of any age, PRC and e-PRC.")
        block("freelancer", [
            table(20, 40, 125, 330)(r"^Outward Remittance", r"^Cheque Book", FCY),
            note(20, cut.text(20, r"^a\) In Addition to above", r"^b\) \*MCB Bank", 44, 330)),
            note(20, cut.text(20, r"^b\) \*MCB Bank", r"^S \*\*Sohni", 44, 330)),
        ], "In condition_note write three points: only for the MCB Freelancer Exporter Special Foreign Currency Account; SWIFT "
           "charges are added as per the normal tariff; correspondent bank charges are recovered at actual.", account=FREELANCER,
              product="MCB Freelancer Exporter Special Foreign Currency Account")
        block("roshan", [
            table(21, 45, 175, 330)(r"^vii\) Outward Foreign", r"^viii\)", PKR, FCY),
            note(21, cut.text(21, r"^c\) \*MCB Bank", r"^W MCB", 50, 330)),
        ], "In condition_note write that it is only for the MCB Roshan Digital Account, and that correspondent bank charges are "
           "recovered at actual.", account=ROSHAN, product="MCB Roshan Digital Account")

    if bank == "ABL":
        p19, p20, p21 = (table(p, 78, 261, 560) for p in (19, 20, 21))
        label = "Remittance abroad through F.C. Account (FTT)"
        dispatch = note(19, cut.text(19, r"^Plus applicable Dispatch", r"^\(c\) Remittance", 261, 560, after=r"^\(b\) Remittance"))
        block("outward_fcy", [
            p19(r"^\(b\) Remittance abroad through", r"^b\) 0\.25%", FCY),
            p19(r"^b\) 0\.25% per item", r"^c\) if charges", FCY, section=label),
            p19(r"^Plus Additional Charges", r"^Plus applicable", FCY, section=label),
            dispatch,
        ], "US$ 1000 is the amount slab, not a fee, and is_up_to is false. First line: condition_note says for transfers up to "
           "US$ 1,000, and SWIFT / communication charges are added. Second line: condition_note says for transfers over US$ 1,000, "
           "and SWIFT / communication charges are added. Third line: condition_note says on top of the normal fee, only when the "
           "money is sent within 15 days of a cash deposit.")
        block("outward_pkr", [
            p19(r"^\(ii\) Other Remittances abroad", r"^a\) if charges", PKR),
            note(19, cut.text(19, r"^\(Correspondent charges", r"^\(d\) Commission", 261, 560, after=r"^\(ii\) Other")),
            note(20, f"{cut.text(20, r'^\(e\) Remittance abroad under', r'^a\) if charges', 98, 261)}: "
                     f"{cut.text(20, r'^\(e\) Remittance abroad under', r'^a\) if charges', 261, 560)}"),
        ], "In condition_note write three things: SWIFT / communication charges are added; the correspondent bank takes its charges "
           "from the beneficiary; a remittance under specific approval of SBP costs Rs. 1,500 flat instead (PDF page 20).")
        block("student", [
            fee(19, cut.text(19, r"^\(I\) To Universities", r"^\(Correspondent charges", 98, 261) + ": "
                + cut.text(19, r"^\(I\) To Universities", r"a\) if charges code", 261, 560), STUDENT),
            note(19, cut.text(19, r"^\(Correspondent charges", r"^\(ii\) Other", 261, 560, after=r"^\(I\) To Univ")),
        ], "In condition_note write that it is for payments to universities and educational institutions on behalf of students, that "
           "SWIFT / communication charges are added, and who pays the correspondent charges.")
        block("our", [
            p19(r"^a\) if charges code", r"^\(Correspondent charges", OUR, after=r"^\(ii\) Other Remittances")],
              "In condition_note write that it is added to the transfer fee when the charge code is OUR, for any foreign currency.")
        block("swift", [table(17, 78, 261, 560)(r"^\(c\) All other SWIFT", r"^Note:", SWIFT,
              review="the PDF does not name transfers; they fall under 'all other SWIFT messages'")],
              "In condition_note write that it is the charge for all SWIFT messages other than LC and guarantee messages, per message.")
        block("other_banks", [
            fee(21, cut.text(21, r"^b\) Charges of Correspondent", r"^c\) Any clause", 78, 560), OTHER_BANKS,
                review="page 21 says 'at actual', page 20 says 'as per approval by CIBG (FI Business)'"),
            note(19, cut.text(19, r"^\(Correspondent charges", r"^Plus applicable", 261, 560, after=r"^\(ii\) Other")),
        ], "In condition_note write that on transfers from a PKR account the correspondent bank takes its charges when it pays "
           "the beneficiary.")
        block("cancel", [
            p20(r"^\(f\) FTT Cancellation", r"^2 Inward", CANCEL),
            table(14, 78, 261, 560)(r"^US\$ 10/- per instruction", r"^3 Standing", CANCEL, section="Stop Payment Instructions",
                                    review="not in the hand-read list; page 14 is the general section, it names FC drafts"),
        ], "In condition_note write: first line, cancellation of a transfer (FTT), communication charges are added. Second line, "
           "stop payment instruction for FC accounts and FC cheques / drafts, per instruction.")
        block("inward", [p20(r"^\(a\) Other than Home", r"^\(b\) \(I\) Local", INWARD)],
              "Status is free. In condition_note write: free only if the money is credited to an Allied Bank account; correspondent "
              "bank charges are deducted at actual; in other cases DD/PO charges and communication charges are taken.")
        duplicate = cut.text(21, r"^10 Issuance of duplicate", r"^11 Circulation", 78, 261)
        block("certificate", [
            p21(r"^9 Issuance of Proceeds", r"^10 Issuance", PRC, review="not in the hand-read list"),
            fee(21, f"{duplicate}: {cut.text(21, r'^10 Issuance of duplicate', r'^Certificate Rs', 261, 560)}", PRC,
                review="not in the hand-read list"),
            fee(21, f"{duplicate}: {cut.text(21, r'^Certificate Rs.600', r'^11 Circulation', 261, 560)}", PRC,
                review="not in the hand-read list"),
        ], "In condition_note write if it is a new or a duplicate certificate, and if it is within or beyond one year.")
        block("roshan", [
            table(14, 98, 261, 560)(r"^\(ix\) Outward Remittances", r"^\(x\)", PKR, FCY, review="not in the hand-read list")],
              "In condition_note write that it is only for the Roshan Digital Account / Simplified-Low Income RDA.",
              account=ROSHAN, product="Roshan Digital Account / Simplified-Low Income RDA")

    if bank == "MEEZAN":
        p11, p12, p19 = table(11, 105, 300, 560), table(12, 110, 300, 560), table(19, 105, 320, 560)
        block("outward", [
            p11(r"^\(b\) Foreign Telegraphic", r"^\(c\) Foreign", PKR, FCY,
                review="the PDF gives one fee and does not say from which account"),
            p11(r"^\(a\) Foreign Demand Draft", r"^\(b\) Foreign", DRAFT),
        ], "In condition_note write: for the transfer, that Rs. 750 SWIFT charges are added and that the PDF gives one fee and does "
           "not say from which account (PKR or FCY); for the draft, that the Rs. 750 SWIFT charges are already included.", "islamic")
        block("swift", [table(16, 110, 325, 560)(r"^SWIFT charges Foreign", None, SWIFT)],
              "condition_note says it is for foreign SWIFT messages.", "islamic")
        block("other_banks", [
            p11(r"^\(ii\) Correspondent", r"^\(iii\) Cancel", OTHER_BANKS,
                review="the PDF says this only for money received, it does not say who pays for money sent")],
              "In condition_note write: for remittances received; the PDF does not say it for transfers sent.",
              "islamic")
        block("cancel", [
            p11(r"^\(iii\) Cancellation", r"^\(iv\) Stop", CANCEL), p11(r"^\(iv\) Stop Payment", r"^G - Foreign", CANCEL),
        ], "In condition_note write if it is the cancellation or the stop payment of a foreign demand draft, and that Rs. 750 SWIFT "
           "charges are added.", "islamic")
        label = cut.text(12, r"^\(x\) Issuance of Proceeds", r"^\(xi\)", 110, 300)
        block("certificate", [
            fee(12, f"{label}: {cut.text(12, start, end, 300, 560)}", PRC, review="not in the hand-read list")
            for start, end in ((r"^\(x\) Issuance of Proceeds", r"^Certificate \(PRC\)"),
                               (r"^Certificate \(PRC\)", r"^\(Free for Home"), (r"^\(Free for Home", r"^\(xi\)"))
        ], "In condition_note write if it is for a certificate within one year, over one year, or a duplicate. In the two charged "
           "rows also write that it is free for home remittance customers.", "islamic")
        head = clean(cut.text(18, r"^b\. Free Branch", r"^1\. Issuance", 80, 560))
        block("premium", [
            fee(18, f"{head}: {cut.text(18, r'^1. Issuance of Foreign', r'^2. Cancel', 105, 560)}", PKR, FCY, DRAFT,
                review="not in the hand-read list; the PDF does not say if the Rs. 750 SWIFT charge is also free"),
            fee(18, f"{head}: {cut.text(18, r'^2. Cancellation of Pay', r'^3. Issuance', 105, 560)}", CANCEL,
                review="not in the hand-read list; the PDF does not say if the Rs. 750 SWIFT charge is also free"),
        ], "Status is free. In every condition_note write that it is only for Meezan Premium Banking customers, and that the PDF "
           "does not say if the SWIFT charge is also free. For the cancellation also write that it is for foreign demand drafts.",
              "islamic", PREMIUM, "Meezan Premium Banking")
        block("roshan", [
            p19(r"^Outward Foreign Remittances", r"^\(iii\) VISA", PKR, FCY),
            p19(r"^\(a\) Received via SWIFT", r"^\(b\) Received", INWARD, section="Inward Foreign Remittances"),
            p19(r"^\(b\) Received via International", r"^Outward Foreign", HOME, section="Inward Foreign Remittances",
                review="not in the hand-read list; 'Free Send Model' is filed as home remittance"),
            note(20, cut.text(20, r"^1 Correspondent banking", r"^2 First year", 70, 560)),
        ], "'Free1' means Free with footnote 1. In the three free rows condition_note says: only for the Meezan Roshan Digital "
           "Account; correspondent banking charges will apply if the money is sent through SWIFT. In the SAR 20 row condition_note "
           "says: only for the Meezan Roshan Digital Account; for money sent through money transfer operators or exchange "
           "companies under the Free Send Model into the PKR account; the equivalent is taken in PKR.",
              "islamic", ROSHAN, "Meezan Roshan Digital Account")
    return blocks


# ---------- Ask the LLM ----------

def source_of(b):
    return "\n".join(f"FEE [{'; '.join(p['services'])}] {p['text']}"
                     + (f" (REFERS TO: {p['ref'][1]})" if p["ref"] else "")
                     if p["services"] else f"NOTE {p['text']}" for p in b["parts"])


def ask(llm, b, fresh=False):
    """Returns (rows, raw text of the answer, tokens used, who filled it). llm=None means no API call."""
    by_hand = CACHE / f"{b['name']}_by_hand.json"
    if by_hand.exists():  # also with --fresh: delete the file to get rid of it
        raw = by_hand.read_text(encoding="utf-8")
        data = json.loads(raw)
        if data["source"] != source_of(b):
            raise SystemExit(f"{by_hand.name} was made for another PDF text. Read the page again.")
        return Answer(rows=data["rows"]).rows, raw, 0, data["filled_by"]

    prompt = (f"BANK: {b['bank']}\nACCOUNT: {b['bank_product_name'] or 'all normal accounts'}\n"
              f"HINT: {b['hint']}\n\nSOURCE:\n{source_of(b)}")
    key = hashlib.sha256((MODEL + RULES + json.dumps(Answer.model_json_schema()) + prompt)
                         .encode()).hexdigest()[:12]
    saved = CACHE / f"{b['name']}_{key}.json"
    if saved.exists() and not fresh:
        raw = saved.read_text(encoding="utf-8")
        return Answer.model_validate_json(raw).rows, raw, 0, MODEL
    if llm is None:
        raise SystemExit(f"No saved answer for {b['name']}. Use --ask-llm to send it to Groq.")

    error = None
    for _ in range(4):
        try:
            result = llm.invoke([("system", RULES), ("human", prompt)])
        except Exception as err:
            code = getattr(err, "status_code", None)
            if code not in (400, 429) or "per day" in str(err):  # bad key, daily limit ...
                raise
            error = err
            time.sleep(60 if code == 429 else 20)
            continue
        if result["parsed"] and result["parsed"].rows:
            raw = result["raw"].content
            try:
                Answer.model_validate_json(raw)
            except (ValidationError, TypeError):
                raw = result["parsed"].model_dump_json()
            saved.write_text(raw, encoding="utf-8")
            used = (result["raw"].usage_metadata or {}).get("total_tokens", 4000)
            return result["parsed"].rows, raw, used, MODEL
        error = result["parsing_error"] or "empty answer"
        time.sleep(20)
    raise RuntimeError(f"{b['name']}: no valid answer after 4 tries: {error}")


# ---------- Check each row against the PDF ----------

AMOUNTS = ("fixed_amount", "min_amount", "max_amount")
MONEY = r"(us\s?\$|usd|\$|rs\.?|pkr|sar)\s*"
SIGN = {"r": "PKR", "p": "PKR", "s": "SAR"}


def problems(r, b):
    """Find the source line of a row (a dict) and list what looks wrong."""
    part, bad = find_part(r["evidence"], b), []
    if not part:
        return None, ["evidence not found in PDF"]
    if r["service_name"] not in part["services"]:
        bad.append("service does not fit the line")
    text = clean(r["evidence"] + (" " + part["ref"][1] if part["ref"] else "")).lower().replace("..", ".")
    percents = {float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)}
    money = {(SIGN.get(sign[0], "USD"), float(n.replace(",", "")))
             for sign, n in re.findall(MONEY + r"(\d[\d,]*(?:\.\d+)?)", text)}
    numbers = [f for f in ("percent", *AMOUNTS) if r[f] is not None]
    if r["percent"] is not None and r["percent"] not in percents:
        bad.append("percent not in evidence")
    for field in AMOUNTS:
        if r[field] is not None and (r["currency"], r[field]) not in money:
            bad.append(f"{field} not in evidence with this currency")
    if r["status"] == "charged":
        if r["percent"] is None and r["fixed_amount"] is None:
            bad.append("charged without a number")
        if r["percent"] is not None and r["fixed_amount"] is not None:
            bad.append("percent and fixed_amount together")
        for field, word in (("min_amount", r"\bmin(imum)?\b"), ("max_amount", r"\bmax(imum)?\b")):
            if (r[field] is not None) != bool(re.search(word, text)):
                bad.append(f"{field} does not fit the text")
        main = r["percent"] if r["percent"] is not None else r["fixed_amount"]
        shown = re.escape(f"{main:,.15g}") if main is not None else "none"
        if r["is_up_to"] != bool(re.search(rf"\bup\s?to\s*(?:{MONEY})?{shown}(?![\d,.]*\d)", text)):
            bad.append("is_up_to does not fit the text")
    else:
        if numbers or r["is_up_to"]:
            bad.append(f"{r['status']} with a number")
        words = {"free": r"\b(nil|free\d?|waived|no charges?)\b", "at_actual": r"\bat actual\b|\bcharges also apply\b",
                 "not_offered": r"\bnot allowed\b"}
        if not re.search(words[r["status"]], text):
            bad.append(f"{r['status']} does not fit the text")
    return part, bad


COLUMNS = ["id", "bank_code", "category_code", "product_line", "account_type", "bank_product_name", "card_type",
           "card_name", "service_name", "status", "percent", "fixed_amount", "min_amount", "max_amount", "is_up_to",
           "currency", "frequency", "tax_included", "tax_note", "condition_note", "pdf_page",
           "printed_page", "original_text", "evidence", "block", "problem", "review_note", "fix_note",
           "is_checked", "filled_by"]


def make_row(bank, **values):
    row = dict.fromkeys(COLUMNS)
    row.update(bank_code=bank, category_code=CATEGORY, is_up_to=False, currency="PKR", is_checked=False)
    row.update(values)
    return row


def original_text(part):
    return part["text"] + (f" [PDF page {part['ref'][0]}: {part['ref'][1]}]" if part["ref"] else "")


def tax_of(bank, line, part, status):
    """Only if tax is extra, never a tax rate. A free service has no tax to talk about."""
    if status in ("free", "not_offered", "not_found"):
        return {"tax_included": None, "tax_note": None}
    if bank == "HBL":  # the PDF has a FED/ST column with YES or NO
        words = set((part["fed"] or "").split())
        if words == {"YES"}:
            return {"tax_included": False, "tax_note": f"FED/ST is extra. (PDF page {part['page']})"}
        if words == {"NO"}:
            return {"tax_included": None, "tax_note": f"FED/ST does not apply to this charge. (PDF page {part['page']})"}
        raise SystemExit(f"HBL: no YES or NO in the FED/ST column for: {part['text']}")
    text, page, _ = TAX[bank, line]
    return {"tax_included": False, "tax_note": f"{text} (PDF page {page})"}


def prove_tax(bank, doc):
    for (code, _), (_, page, proof) in TAX.items():
        if code == bank and squash(proof) not in squash(
                " ".join(t for _, t in lines_of(doc[page - 1].get_text("words")))):
            raise SystemExit(f"{bank}: tax rule not found on PDF page {page}: {proof}")


def not_found_rows(bank, rows):
    """The PDF is silent = not_found. This is made by code, the LLM cannot see what is absent."""
    lines = {"UBL": ["conventional", "islamic"], "MEEZAN": ["islamic"]}.get(bank, ["conventional"])
    for line in lines:
        for service in SERVICES:
            if not any(r["product_line"] == line and r["service_name"] == service and not r["account_type"]
                       for r in rows):
                what = "The PDF has no separate student rate." if service == STUDENT else "The PDF does not give this fee."
                why = WHY.get((bank, service))
                yield make_row(bank, product_line=line, service_name=service, status="not_found", filled_by="code",
                               condition_note=f"{what} This does not mean it is free.",
                               review_note="; ".join(filter(None, ["not in the PDF", why])))


def save(rows, raw):
    order = list(BANKS)
    rows.sort(key=lambda r: order.index(r["bank_code"]))  # keeps the order inside a bank
    for i, r in enumerate(rows, 1):
        r["id"] = i
    JSON_FILE.write_text(json.dumps({
        "source_files": {b: BANKS[b]["file"] for b in order}, "rows": rows},
        indent=2, ensure_ascii=False), encoding="utf-8")
    RAW_FILE.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        with CSV_FILE.open("w", newline="", encoding="utf-8-sig") as f:  # opens well in Excel
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except PermissionError:
        print("CSV not saved: close it in Excel and run again.")


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--bank", choices=list(BANKS), help="only this bank")
    args.add_argument("--blocks", action="store_true")
    args.add_argument("--ask-llm", action="store_true", help="send blocks without a saved answer to Groq")
    args.add_argument("--fresh", action="store_true", help="ask Groq again, also for blocks with an answer of Groq")
    args.add_argument("--overwrite", action="store_true", help="replace rows fixed or confirmed by hand")
    args = args.parse_args()
    banks = [args.bank] if args.bank else list(BANKS)

    CACHE.mkdir(parents=True, exist_ok=True)
    blocks = {}
    for bank, info in BANKS.items():  # always cut all, so the blocks file is complete
        path = PDFS / info["file"]
        if not path.exists():
            sys.exit(f"PDF not found: {path}")
        with pymupdf.open(path) as doc:
            blocks[bank] = make_blocks(bank, doc)
            prove_tax(bank, doc)
            for page in sorted({p["page"] for b in blocks[bank] for p in b["parts"]}):
                image = PAGES / f"g2_{bank}_p{page}.png"
                if not image.exists():
                    doc[page - 1].get_pixmap(dpi=150).save(image)
    BLOCKS_FILE.write_text("\n\n".join(
        f"## {b['name']} ({b['product_line']}, {b['account_type'] or 'all accounts'}, "
        f"PDF pages {sorted({p['page'] for p in b['parts']})})\n\n{source_of(b)}"
        for bank in BANKS for b in blocks[bank]), encoding="utf-8")
    print(f"{sum(map(len, blocks.values()))} blocks cut. See {BLOCKS_FILE.relative_to(ROOT)}")
    if args.blocks:
        return

    old = load_json(JSON_FILE, {"rows": []})["rows"]
    if not args.overwrite and any((r.get("fix_note") or r.get("is_checked")) and r["bank_code"] in banks
                                  for r in old):
        sys.exit("structured_banks_g2.json has rows fixed or confirmed by hand. "
                 "Use --overwrite only if you want to lose them.")

    llm = None  # without --ask-llm or --fresh nothing is sent to an API
    if args.ask_llm or args.fresh:
        load_dotenv(ROOT / ".env")
        if not os.getenv("GROQ_API_KEY"):
            sys.exit("GROQ_API_KEY is missing in .env")
        from langchain_groq import ChatGroq
        llm = ChatGroq(model=MODEL, temperature=0, max_tokens=4500, max_retries=5,
                       reasoning_effort="low").with_structured_output(
            Answer, method="json_schema", strict=True, include_raw=True)

    raw_all, spent = load_json(RAW_FILE, {}), []
    for bank in banks:
        final, raw_bank = [], {}
        for i, b in enumerate(blocks[bank], 1):
            wait_for_budget(spent)
            try:
                rows, raw, used, filled_by = ask(llm, b, args.fresh)
            except Exception as err:
                sys.exit(f"\nStopped at {b['name']}: {type(err).__name__}: {str(err)[:400]}\n"
                         "Finished blocks are saved. Run the same command again to go on.")
            raw_bank[b["name"]] = json.loads(raw)
            rows = [r.model_dump() for r in rows]
            for r in rows:  # the LLM sometimes copies our own tags, which are not PDF text
                r["evidence"] = re.sub(r"^(FEE )?(\[[^\]]*\] )?| \(REFERS TO:.*$", "", r["evidence"])
                if r["condition_note"]:  # odd hyphens and spaces of the LLM, and a capital at the start
                    text = clean(re.sub("[\u2010\u2011]", "-", r["condition_note"]))
                    r["condition_note"] = text[:1].upper() + text[1:]
                if all(r[f] is None for f in AMOUNTS):
                    r["currency"] = "PKR"  # no amount, so the default of the table
            for text in missing_services(rows, b):
                print(f"   LOOK: not exactly one row for {text}")
            for data in rows:
                part, bad = problems(data, b)
                page = part["page"] if part else None
                if part:
                    data["evidence"] = exact_evidence(data["evidence"], part)
                final.append(make_row(
                    bank, product_line=b["product_line"], account_type=b["account_type"],
                    bank_product_name=b["bank_product_name"], **data,
                    **(tax_of(bank, b["product_line"], part, data["status"]) if part else {}),
                    frequency="per_certificate" if data["service_name"] == PRC else "per_transaction",
                    pdf_page=page, block=b["name"], problem="; ".join(bad) or None,
                    printed_page=str(page - BANKS[bank]["offset"]) if page else None,
                    original_text=original_text(part) if part else None,
                    review_note=part["review"] if part else None, filled_by=filled_by))
            print(f"[{i:2}/{len(blocks[bank])}] {b['name']:<28} {len(rows):>3} rows", flush=True)
            if used:
                spent.append((time.monotonic(), used))
        final += not_found_rows(bank, final)
        old = [r for r in old if r["bank_code"] != bank] + final
        raw_all[bank] = raw_bank
        save(old, raw_all)
        print(f"{bank}: {len(final)} rows, {sum(bool(r['problem']) for r in final)} with a problem.")
    print(f"Saved {JSON_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
