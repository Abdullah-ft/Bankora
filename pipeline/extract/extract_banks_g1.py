"""Bankora Phase 1, group 1: fees for paying abroad by card, 5 bank PDFs -> structured_banks_g1.json

Run from the bankora folder:
    python -m pipeline.extract.extract_banks_g1 --blocks        # only cut the PDFs, no LLM
    python -m pipeline.extract.extract_banks_g1 --bank MEEZAN   # one bank, other banks stay as they are
    python -m pipeline.extract.extract_banks_g1                 # all banks
    python -m pipeline.extract.extract_banks_g1 --fresh         # ignore saved answers, ask again
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
from typing import Literal

import pymupdf
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pipeline import ROOT

PDFS = ROOT / "data/raw_pdfs"
OUT = ROOT / "data/extracted"
PAGES = OUT / "pages"
BLOCKS_FILE = PAGES / "banks_g1_blocks.md"
CACHE = PAGES / "banks_g1_answers"
JSON_FILE = OUT / "structured_banks_g1.json"
CSV_FILE = OUT / "structured_banks_g1.csv"
RAW_FILE = OUT / "structured_banks_g1_raw.json"

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
TOKENS_PER_MINUTE = 7500  # Groq free limit is 8000
CATEGORY = "pay_abroad"

# offset: printed page = PDF page minus offset
# tax: (tax_included, note, PDF page, words that prove it). None = the PDF has no general rule.
BANKS = {
    "MEEZAN": {"file": "Meezan-2027.pdf", "offset": 2, "tax": (
        False, "Taxes are extra. Advance tax on international transactions: filer 5%, non-filer 10%.",
        16, ["All charges are exclusive of applicable government levies", "Filer: 5% & Non-Filer: 10%"])},
    "MCB": {"file": "MCB-Conventional-2027.pdf", "offset": 2, "tax": (
        False, "Sales tax / FED is extra unless the PDF says otherwise.",
        24, ["will will be be recovered recovered", "unless unless speci"])},  # this heading is stored twice
    "UBL": {"file": "UBL-2027.pdf", "offset": 7, "tax": (
        False, "FED / sales tax and other government levies are extra.",
        6, ["Exclusive of FED/Sales Tax"])},
    "ABL": {"file": "Allied-Conventional-2027.pdf", "offset": 0, "tax": (
        False, "FED and other government levies are extra unless the PDF says otherwise.",
        1, ["charged in addition to the Service Charges as listed below, if not mentioned otherwise"])},
    "HBL": {"file": "HBL-Conventional-2027.pdf", "offset": 0, "tax": (
        False, "FED/ST is extra (FED/ST Applicable: YES).",
        21, ["Exclusive of FED/ST"])},
}

PURCHASE = "foreign purchase (POS / online)"
ATM = "foreign ATM cash withdrawal"
BALANCE = "balance inquiry abroad"
DECLINED = "declined transaction abroad"
CASH_ADVANCE = "cash advance abroad"
CONVERSION = "currency conversion / cross-border fee"

# What every bank is asked about. A gap here becomes a not_found row.
ASKED = {"debit": [PURCHASE, ATM, BALANCE, DECLINED],
         "credit": [PURCHASE, CASH_ADVANCE, BALANCE, DECLINED]}

# Cards named in the facts that were read by hand. Any other card gets a review_note.
HAND_CHECKED_CARDS = {"All cards", "PayPak Chip", "FCY Debit Card", "HBL CreditCard"}


# ---------- What the LLM must return ----------

class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")

    card_name: str = Field(description="Card name as in the source, or 'All cards'")
    account_type: str | None = Field(description="Only if the source ties the fee to an account, else null")
    service_name: Literal["foreign purchase (POS / online)", "foreign ATM cash withdrawal",
                          "balance inquiry abroad", "declined transaction abroad",
                          "cash advance abroad", "currency conversion / cross-border fee"]
    status: Literal["charged", "free", "at_actual", "not_offered"]
    percent: float | None = Field(description="4.5 means 4.5%")
    fixed_amount: float | None = Field(description="Flat fee with no percent")
    min_amount: float | None = Field(description="Amount in 'percent or amount, whichever is higher'")
    max_amount: float | None = Field(description="Amount in 'percent or amount, whichever is lower'")
    is_up_to: bool = Field(description="true only if the source says up to")
    currency: Literal["PKR", "USD"]
    frequency: Literal["per_transaction", "per_inquiry"]
    condition_note: str | None = Field(description="Condition or exception from the source, else null")
    evidence: str = Field(description="Exact words copied from one FEE line, in one unbroken piece")


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rows: list[Row]


RULES = """You turn lines of a Pakistani bank fee list into data rows about cards used abroad.
Use only the SOURCE. Never add outside knowledge. Never guess.

Rules:
1. Each FEE line shows the allowed service_name values in [ ]. Make exactly one row for each \
service in the [ ]. Two services in the [ ] means two rows with the same fee.
2. NOTE lines never get a row. Use them only for condition_note.
3. "4% or Rs.300, whichever is higher": percent=4, min_amount=300, fixed_amount=null. \
"whichever is lower" uses max_amount. A flat fee such as "Rs. 225/-" is fixed_amount.
4. status: Nil, Free or waived = free, with all amounts null. A number = charged. \
A cost passed on with no number given = at_actual.
5. "Upto" or "Up to" means is_up_to=true.
6. currency is USD only if the fee amount is in USD or US$. Otherwise PKR.
7. card_name: the card named in the line. If the line names no card, follow the HINT.
8. evidence: copy the whole FEE line word for word without the [ ] part, no "...".
9. condition_note: one or two short sentences in plain English, only what the SOURCE says. \
Write down: the reason of a declined transaction (low balance, disabled channel), extra costs that are \
added on top, and which rate is used. Do not repeat the fee itself. null if there is nothing to add. \
Use a NOTE only for the rows that the HINT names."""


# ---------- Cut the PDFs into small blocks ----------

def clean(text):
    text = unicodedata.normalize("NFKC", text or "").replace("\u00ad", "")  # NFKC splits joined "fi"
    return re.sub(r"\s+", " ", text).strip()


def lines_of(words):
    """Words on the same height = one line. Returns [(y, text)]."""
    lines = []
    for w in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
        y = (w[1] + w[3]) / 2
        if lines and y - lines[-1][0] < 3:
            lines[-1][1].append(w)
        else:
            lines.append((y, [w]))
    return [(y, clean(" ".join(w[4] for w in sorted(ws, key=lambda w: w[0])))) for y, ws in lines]


class Cutter:
    """Cuts one table row by position: from the line `start` to the line `end`, by column."""

    def __init__(self, doc):
        self.doc, self.saved = doc, {}

    def words(self, page):
        if page not in self.saved:
            words = self.doc[page - 1].get_text("words")
            self.saved[page] = (words, lines_of(words))
        return self.saved[page]

    def lines(self, page, start, end, x0, x1, after=None):
        words, lines = self.words(page)

        def find(pattern, top):
            for y, text in lines:
                if y > top and re.search(pattern, text):
                    return y
            raise SystemExit(f"PDF layout changed: cannot find '{pattern}' on PDF page {page}")

        top = find(start, find(after, -1) if after else -1)
        bottom = find(end, top) if end else self.doc[page - 1].rect.height - 40  # 40 = footer
        return [t for _, t in lines_of([
            w for w in words if x0 <= w[0] < x1 and top - 3 <= (w[1] + w[3]) / 2 < bottom - 3])]

    def text(self, *args, **kw):
        return " ".join(self.lines(*args, **kw))


def fee(page, text, *services):
    return {"page": page, "text": text, "services": list(services)}


def note(page, text):
    return fee(page, text)


def make_blocks(bank, doc):
    cut, blocks = Cutter(doc), []

    def block(name, card_type, parts, hint, line="conventional"):
        blocks.append({"name": f"{bank.lower()}_{name}", "bank": bank, "card_type": card_type,
                       "product_line": line, "hint": hint, "parts": parts})

    def table(page, x0, split, x1):
        """Row cutter for one table: 'section: label: charges'."""
        def row(start, end, *services, section=None, after=None):
            label = cut.text(page, start, end, x0, split, after=after)
            charge = cut.text(page, start, end, split, x1, after=after)
            return fee(page, ": ".join(filter(None, [section, label, charge])), *services)
        return row

    all_cards = "card_name is 'All cards' unless the line names a card."

    if bank == "MEEZAN":
        row = table(14, 115, 330, 600)
        block("debit", "debit", [
            row(r"Cash Withdrawal - International ATM", r"Cash Withdrawal – FCY", ATM),
            row(r"Cash Withdrawal – FCY", r"Balance Inquiry – FCY", ATM),
            row(r"Balance Inquiry – FCY", r"Balance Inquiry - International ATM", BALANCE),
            row(r"Balance Inquiry - International ATM", r"by International Card", BALANCE),
            row(r"Purchase International 4%", r"Purchase International – FCY", PURCHASE),
            row(r"Purchase International – FCY", r"Rejected Local", PURCHASE),
            row(r"Rejected Local", r"^Page", DECLINED),
            note(16, cut.text(16, r"Conversion rate on international", r"In addition to this", 80, 600)),
        ], all_cards + " Lines about the FCY Debit Card have card_name 'FCY Debit Card'. "
           "Put the conversion rate NOTE in condition_note of purchase and ATM rows.", "islamic")

    if bank == "MCB":
        row = table(24, 42, 166, 330)
        block("debit", "debit", [
            row(r"\(i\) Transaction made on ATMs", r"\(ii\) Balance Enquiry", ATM, section="International Transaction"),
            row(r"\(ii\) Balance Enquiry", r"^7 Foreign", BALANCE, section="International Transaction"),
            row(r"^7 Foreign Transactions", r"^8 Decline", PURCHASE),
            row(r"^8 Decline", r"^\*To", DECLINED),
            note(25, cut.text(25, r"^All MCB Debit/Credit", r"^D MCB LIVE", 42, 330)),
        ], all_cards + " Put the open market rate NOTE in condition_note of the purchase and ATM rows only. "
           "For the declined row write both reasons from the FEE line in condition_note.")
        row = table(26, 42, 166, 330)
        block("credit", "credit", [
            row(r"^17 Foreign Transaction", r"^18 Utility", PURCHASE),
            row(r"^6 Cash Advance Facility without", r"^7 Cash Advance", CASH_ADVANCE),
            note(26, cut.text(26, r"^to the customer accordingly", r"^January", 42, 330)),
        ], all_cards + " For cash advance use the Processing Fee, not the monthly markup. "
           "Put the open market rate NOTE in condition_note of the purchase row.")

    if bank == "UBL":
        row = table(40, 57, 322, 455)
        block("debit", "debit", [
            row(r"i\) ATM Withdrawal, POS", r"^c\) Balance", PURCHASE, ATM, section="International Usage Charges"),
            row(r"^ii\) From Outside Pakistan", r"Activation / Session", BALANCE, section="Balance Inquiry"),
            row(r"^ii\) International ATM / POS", r"^iii\) E-commerce", DECLINED,
                section="Charges for Declined Transactions"),
        ], all_cards)
        # The PDF has two decline fees with different reasons, so they get separate blocks.
        block("debit_disabled", "debit", [
            row(r"^iii\) E-commerce or International", r"^e\) Funds", DECLINED,
                section="Charges for Declined Transactions"),
        ], all_cards + " Say in condition_note that this is for a disabled channel.")
        block("debit_fcy_business", "debit", [
            fee(41, cut.text(41, r"^\*\*All international", r"^\*\*\*Fee waivers", 50, 560), PURCHASE),
        ], "One row only: the waiver for FCY Business Category cards. card_name is 'FCY Business Category'.")
        block("credit", "credit", [
            table(47, 52, 245, 455)(r"^17\) International", r"^18\)", PURCHASE),
            note(49, cut.text(49, r"^\*\*\* Foreign Transaction", r"^Cross border", 50, 560)),
            fee(49, cut.text(49, r"^Cross border", r"^\*\*\*\*All", 50, 560), CONVERSION),
            table(46, 54, 260, 455)(r"^12\) Cash Advance", r"^13\)", CASH_ADVANCE),
            note(49, cut.text(49, r"^\*\*\*\*All", r"^G\. GENERAL", 50, 560)),
        ], all_cards + " The first NOTE is for the purchase row, the last NOTE is for the cash advance row. "
           "The cross border fee has no number, so condition_note says it is charged as per VISA rules.")
        row = table(82, 58, 330, 480)
        block("ameen_debit", "debit", [
            table(81, 60, 300, 465)(r"i\) ATM Withdrawal, POS", None, PURCHASE, ATM,
                                    section="International Usage Charges"),
            row(r"^ii\) International Transaction", r"^d\) Internet", BALANCE, section="Balance Inquiry"),
            row(r"^ii\)International ATM", r"^ii\)E-commerce", DECLINED, section="Charges for Declined Transaction"),
        ], all_cards, "islamic")
        block("ameen_debit_disabled", "debit", [
            row(r"^ii\)E-commerce", r"^f\) Funds", DECLINED, section="Charges for Declined Transaction"),
        ], all_cards + " Say in condition_note that this is for a disabled channel.", "islamic")

    if bank == "ABL":
        row = table(12, 97, 258, 560)
        block("debit", "debit", [
            row(r"\(b\) Currency Conversion Fee", r"^\(c\) Declined", PURCHASE,
                section="e-Commerce / Point of Sale (POS)"),
            row(r"^\(c\) Declined", r"^\(d\) ATM/Debit", DECLINED),
            row(r"\(d\) Currency Conversion Fee", r"^\(e\) Charges on Balance", ATM,
                section="ATM Transaction Charges"),
            row(r"^\(g\) Charges on Balance", r"^\(h\) Inter", BALANCE),
            note(13, cut.text(13, r"^b\) Any transaction", r"^c\) On Net", 77, 560)),
        ], all_cards + " The declined fee line ends its label with 'on Visa Card': its card_name must be 'Visa Card', "
           "not 'All cards', and its condition_note says low balance, cross border and local. "
           "Use the NOTE for purchase and ATM rows.")
        block("debit_fcy", "debit", [
            table(11, 114, 258, 560)(r"For Foreign Transaction other", r"^5 Visa Debit", CONVERSION,
                                     section="Visa Debit Card Foreign Currency: Currency Conversion Fee"),
            note(13, cut.text(13, r"^f\) For VISA Foreign", r"^g\) Free first", 77, 560)),
        ], "card_name is 'Visa Debit Card Foreign Currency'. The fee is for a transaction "
           "in another currency than the account currency.")
        row = table(9, 97, 258, 560)
        block("credit", "credit", [
            row(r"^\(m\) Foreign Currency", r"^\(n\) Priority", PURCHASE),
            row(r"^\(s\) Dynamic", r"^G ALLIED", CONVERSION),
            row(r"^\(e\) Cash Advance", r"^\(f\) Balance", CASH_ADVANCE),
        ], all_cards + " 'Upto 4%' is status charged with percent 4. Say in condition_note when a fee is only for "
           "dynamic currency conversion. For cash advance, percent is 3, min_amount is 500 and "
           "fixed_amount is null; condition_note says two things: charges of the "
           "acquiring bank are added, and withholding tax is added when the day total is over Rs.50,000.")

    if bank == "HBL":
        for name, start, end, service in (
                ("debit_purchase", r"^f POS Transaction fee", r"^g ATMs", PURCHASE),
                ("debit_atm", r"^g ATMs International", r"^h ATMs", ATM),
                ("debit_balance", r"^h ATMs International", r"^\* Note", BALANCE)):
            label = cut.text(21, start, end, 95, 205)
            cards = []
            for text in cut.lines(21, start, end, 205, 495):
                if re.match(r"(PayPak|Visa|MasterCard|UnionPay) ", text):
                    cards.append(text)
                else:  # the line runs on from the line above
                    cards[-1] += " " + text
            block(name, "debit", [fee(21, f"{label}: {c}", service) for c in cards],
                  "card_name is the full name before the dash, for example 'MasterCard Business World'.")
        row = table(30, 95, 205, 495)
        for name, head, end, card in (
                ("prestige_pkr", r"^A HBL Prestige clients", r"^i Annual", "HBL Prestige World Elite Debit Card"),
                ("prestige_usd", r"^B HBL Prestige clients", r"^i Annual", "HBL Visa Debit Card (USD)")):
            last = r"^B HBL Prestige" if name == "prestige_pkr" else r"^3 Mortgages"
            block(name, "debit", [
                note(30, cut.text(30, head, end, 115, 560)),
                row(r"POS Transaction fee per transaction 4%", r"^v ATMs", PURCHASE, after=head),
                row(r"^v ATMs International", r"^vi ATMs", ATM, after=head),
                row(r"^vi ATMs International", last, BALANCE, after=head),
            ], f"card_name is '{card}'. Say in condition_note that it is for HBL Prestige clients.")
        columns = []
        for card, x0, x1 in (("HBL CreditCard", 205, 364), ("HBL FuelSaver", 364, 495)):
            for start, end, service in ((r"^q Foreign Transaction", r"^r Card", PURCHASE),
                                        (r"^n Cash Advance Issuance", r"^o Banker", CASH_ADVANCE)):
                columns.append(fee(15, f"{cut.text(15, start, end, 95, 205)}: {card}: "
                                       f"{cut.text(15, start, end, x0, x1)}", service))
        block("credit", "credit", columns, "card_name is 'HBL CreditCard' or 'HBL FuelSaver'.")
    return blocks


# ---------- Ask the LLM ----------

def source_of(b):
    return "\n".join(f"FEE [{'; '.join(p['services'])}] {p['text']}" if p["services"]
                     else f"NOTE {p['text']}" for p in b["parts"])


def ask(llm, b, fresh):
    """Returns (rows, raw text of the LLM, tokens used)."""
    prompt = f"BANK: {b['bank']}\nCARD TYPE: {b['card_type']}\nHINT: {b['hint']}\n\nSOURCE:\n{source_of(b)}"
    key = hashlib.sha256((MODEL + RULES + json.dumps(Answer.model_json_schema()) + prompt)
                         .encode()).hexdigest()[:12]
    saved = CACHE / f"{b['name']}_{key}.json"
    if saved.exists() and not fresh:
        raw = saved.read_text(encoding="utf-8")
        return Answer.model_validate_json(raw).rows, raw, 0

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
            return result["parsed"].rows, raw, used
        error = result["parsing_error"] or "empty answer"
        time.sleep(20)
    raise RuntimeError(f"{b['name']}: no valid answer after 4 tries: {error}")


def wait_for_budget(spent, next_call=3000):
    """Waits only when the calls of the last minute leave no room for the next one."""
    while True:
        now = time.monotonic()
        recent = [(t, n) for t, n in spent if now - t < 60]
        if not recent or sum(n for _, n in recent) + next_call <= TOKENS_PER_MINUTE:
            return
        time.sleep(60 - (now - recent[0][0]) + 0.5)


# ---------- Check each row against the PDF ----------

def squash(text):
    return re.sub(r"[^a-z0-9%]", "", clean(text).lower())


def find_part(evidence, b):
    proof = squash(evidence)
    if len(proof) < 8:
        return None
    return next((p for p in b["parts"] if p["services"] and proof in squash(p["text"])), None)


def exact_evidence(evidence, part):
    """The same words cut from the source line, so the punctuation is also word for word."""
    kept = [i for i, c in enumerate(part["text"]) if squash(c)]
    start = squash(part["text"]).find(squash(evidence))
    first, last = kept[start], kept[start + len(squash(evidence)) - 1]
    left = part["text"].rfind(" ", 0, first) + 1  # whole words, so "99/-" stays whole
    right = part["text"].find(" ", last)
    return part["text"][left:right if right > 0 else None]


def problems(r, b):
    """Find the source line of a row (a dict) and list what looks wrong."""
    part, bad = find_part(r["evidence"], b), []
    if not part:
        return None, ["evidence not found in PDF"]
    if r["service_name"] not in part["services"]:
        bad.append("service does not fit the line")
    text = clean(r["evidence"]).lower()
    percents = {float(n) for n in re.findall(r"(\d+(?:\.\d+)?)\s*%", text)}
    amounts = {float(n.replace(",", "")) for n in re.findall(
        r"(?:rs\.?|pkr|usd|us\$)\s*(\d[\d,]*(?:\.\d+)?)", text)}
    if r["percent"] is not None and r["percent"] not in percents:
        bad.append("percent not in evidence")
    for field in ("fixed_amount", "min_amount", "max_amount"):
        if r[field] is not None and r[field] not in amounts:
            bad.append(f"{field} not in evidence")
    if (r["min_amount"] is not None) != ("higher" in text and r["status"] == "charged"):
        bad.append("min_amount does not fit 'whichever is higher'")
    if (r["max_amount"] is not None) != ("lower" in text and r["status"] == "charged"):
        bad.append("max_amount does not fit 'whichever is lower'")
    if r["percent"] is not None and r["fixed_amount"] is not None:
        bad.append("percent and fixed_amount together")
    if r["is_up_to"] != bool(re.search(r"\bup\s?to\b", text)):
        bad.append("is_up_to does not fit the text")
    if r["status"] == "charged" and r["percent"] is None and r["fixed_amount"] is None:
        bad.append("charged without a number")
    if r["status"] == "charged" and (r["currency"] == "USD") != bool(re.search(r"usd [\d]|us\$", text)):
        bad.append("currency does not fit the text")
    if r["status"] in ("at_actual", "not_offered") and any(
            r[f] is not None for f in ("percent", "fixed_amount", "min_amount", "max_amount")):
        bad.append(f"{r['status']} with a number")
    if r["status"] == "free" and (not re.search(r"\b(nil|free|waived)\b", text) or any(
            r[f] is not None for f in ("percent", "fixed_amount", "min_amount", "max_amount"))):
        bad.append("free does not fit the text")
    if b["name"].startswith("hbl_debit") and f": {r['card_name'].lower()} -" not in text:
        bad.append("card is not the card of this line")
    return part, bad


def missing_services(rows, b):
    """Every service of every FEE line needs one row."""
    got = [(id(find_part(r["evidence"], b)), r["service_name"]) for r in rows]
    return [f"{s}: {p['text'][:60]}" for p in b["parts"] for s in p["services"]
            if got.count((id(p), s)) != 1]


def review_note(r):
    """Why a person should look at this row. None = nothing special."""
    why = []
    if r["status"] == "not_found":
        why.append("not in the PDF")
    elif r["card_name"] not in HAND_CHECKED_CARDS:
        why.append("card not in the hand-read list")
    if r["service_name"] == CASH_ADVANCE and r["status"] != "not_found":
        why.append("the PDF gives a general cash advance fee, it does not say abroad")
    if r["service_name"] == CONVERSION:
        why.append("fee not in the hand-read list")
    if r["status"] == "at_actual":
        why.append("the PDF gives no amount")
    return "; ".join(why) or None


COLUMNS = ["id", "bank_code", "category_code", "product_line", "card_type", "card_name", "account_type",
           "service_name", "status", "percent", "fixed_amount", "min_amount", "max_amount", "is_up_to",
           "currency", "frequency", "tax_included", "tax_note", "condition_note", "pdf_page",
           "printed_page", "original_text", "evidence", "block", "problem", "review_note", "fix_note",
           "is_checked"]


def make_row(bank, **values):
    row = dict.fromkeys(COLUMNS)
    row.update(bank_code=bank, category_code=CATEGORY, is_up_to=False, currency="PKR", is_checked=False)
    row.update(values)
    return row


def not_found_rows(bank, rows):
    """The PDF is silent = not_found. This is made by code, the LLM cannot see what is absent."""
    lines = ["conventional", "islamic"] if bank == "UBL" else sorted({r["product_line"] for r in rows})
    for line in lines:
        for card_type, services in ASKED.items():
            for service in services:
                if not any(r["product_line"] == line and r["card_type"] == card_type
                           and r["service_name"] == service for r in rows):
                    yield make_row(bank, product_line=line, card_type=card_type, card_name="All cards",
                                   service_name=service, status="not_found",
                                   condition_note="The PDF does not give this fee. This does not mean it is free.")


def tax_of(bank, doc):
    rule = BANKS[bank]["tax"]
    if not rule:
        return {"tax_included": None, "tax_note": None}
    included, text, page, proof = rule
    have = squash(" ".join(t for _, t in lines_of(doc[page - 1].get_text("words"))))
    for words in proof:
        if squash(words) not in have:
            raise SystemExit(f"{bank}: tax rule not found on PDF page {page}: {words}")
    return {"tax_included": included, "tax_note": f"{text} (PDF page {page})"}


def save(rows, raw):
    order = list(BANKS)
    rows.sort(key=lambda r: order.index(r["bank_code"]))  # keeps the order inside a bank
    for i, r in enumerate(rows, 1):
        r["id"] = i
    JSON_FILE.write_text(json.dumps({
        "source_files": {b: BANKS[b]["file"] for b in order}, "model": MODEL, "rows": rows},
        indent=2, ensure_ascii=False), encoding="utf-8")
    RAW_FILE.write_text(json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        with CSV_FILE.open("w", newline="", encoding="utf-8-sig") as f:  # opens well in Excel
            writer = csv.DictWriter(f, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    except PermissionError:
        print("CSV not saved: close it in Excel and run again.")


def load_json(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--bank", choices=list(BANKS), help="only this bank")
    args.add_argument("--blocks", action="store_true")
    args.add_argument("--fresh", action="store_true")
    args.add_argument("--overwrite", action="store_true", help="replace rows fixed or confirmed by hand")
    args = args.parse_args()
    banks = [args.bank] if args.bank else list(BANKS)

    CACHE.mkdir(parents=True, exist_ok=True)
    blocks, tax = {}, {}
    for bank, info in BANKS.items():  # always cut all, so the blocks file is complete
        path = PDFS / info["file"]
        if not path.exists():
            sys.exit(f"PDF not found: {path}")
        with pymupdf.open(path) as doc:
            blocks[bank] = make_blocks(bank, doc)
            tax[bank] = tax_of(bank, doc)
            for page in sorted({p["page"] for b in blocks[bank] for p in b["parts"]}):
                image = PAGES / f"g1_{bank}_p{page}.png"
                if not image.exists():
                    doc[page - 1].get_pixmap(dpi=150).save(image)
    BLOCKS_FILE.write_text("\n\n".join(
        f"## {b['name']} ({b['product_line']}, PDF pages {sorted({p['page'] for p in b['parts']})})\n\n{source_of(b)}"
        for bank in BANKS for b in blocks[bank]), encoding="utf-8")
    print(f"{sum(map(len, blocks.values()))} blocks cut. See {BLOCKS_FILE.relative_to(ROOT)}")
    if args.blocks:
        return

    old = load_json(JSON_FILE, {"rows": []})["rows"]
    if not args.overwrite and any((r.get("fix_note") or r.get("is_checked")) and r["bank_code"] in banks
                                  for r in old):
        sys.exit("structured_banks_g1.json has rows fixed or confirmed by hand. "
                 "Use --overwrite only if you want to lose them.")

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
                rows, raw, used = ask(llm, b, args.fresh)
            except Exception as err:
                sys.exit(f"\nStopped at {b['name']}: {type(err).__name__}: {str(err)[:400]}\n"
                         "Finished blocks are saved. Run the same command again to go on.")
            raw_bank[b["name"]] = json.loads(raw)
            rows = [r.model_dump() for r in rows]
            for r in rows:  # the LLM sometimes copies our own "FEE [...]" tag, which is not PDF text
                r["evidence"] = re.sub(r"^(FEE )?(\[[^\]]*\] )?", "", r["evidence"])
            for text in missing_services(rows, b):
                print(f"   LOOK: not exactly one row for {text}")
            for data in rows:
                part, bad = problems(data, b)
                page = part["page"] if part else None
                if part:
                    data["evidence"] = exact_evidence(data["evidence"], part)
                row = make_row(bank, product_line=b["product_line"], card_type=b["card_type"], **data,
                               **tax[bank], pdf_page=page, block=b["name"], problem="; ".join(bad) or None,
                               printed_page=str(page - BANKS[bank]["offset"]) if page else None,
                               original_text=part["text"] if part else None)
                row["review_note"] = review_note(row)
                final.append(row)
            print(f"[{i:2}/{len(blocks[bank])}] {b['name']:<28} {len(rows):>3} rows", flush=True)
            if used:
                spent.append((time.monotonic(), used))
        for row in not_found_rows(bank, final):
            row["review_note"] = review_note(row)
            final.append(row)
        old = [r for r in old if r["bank_code"] != bank] + final
        raw_all[bank] = raw_bank
        save(old, raw_all)
        print(f"{bank}: {len(final)} rows, {sum(bool(r['problem']) for r in final)} with a problem.")
    print(f"Saved {JSON_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
