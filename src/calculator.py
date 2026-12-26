"""The yearly cost calculator: what one account costs in a year, for the use that the visitor gives. Plain code with the fee rows of the PDFs, no LLM.

    calculate("ubl-asaan", card="UBL PayPak Debit Card", atm_uses=3)      # one line per cost, each with its working, condition and page
    options()                                                             # the banks, accounts and cards to choose from

The rows of an account come from yearly.collect, so the chat and the calculator use the same fees. The conditions of a row are rules in KNOWN. A row with
a condition that is not in KNOWN is never counted: its cost is listed as unknown, never as 0. The total then says "at least". If a counted cost can be lower,
its line and the total are a range, "X to Y", and not "at least". Tax is a note on the line. It is not in the total."""
import math
import re
from decimal import Decimal

import compare
import yearly
from answers import BANK_NAMES, _in_language, _tax, say
from db import once
from tools.fee_lookup import _kind
from yearly import ANNUAL, CHARGE, CUSTOMIZED, ISSUE, ONE_CARD_FEE

BRANCH_SMS, DIGITAL_SMS = "SMS alerts, branch transactions", "SMS alerts, digital transactions"
ATM, IBFT, IBFT_ATM = "ATM withdrawal, other bank's ATM", "other-bank transfer (IBFT), app or internet", "other-bank transfer (IBFT), ATM"
RAAST, BOOK = "Raast transfer, app or internet", "cheque book"
BALANCE_FEE, BENEFITS = "card fee when the balance is not kept", "monthly fee for account benefits"
HANDLED = {ANNUAL, CHARGE, BRANCH_SMS, DIGITAL_SMS, BALANCE_FEE, BENEFITS}  # the regular fees that this program counts
LIMITS = {"cheque_books": 100, "leaves": 100, "atm_uses": 1000, "transfers": 1000, "transfer_amount": 10**9, "raast_transfers": 1000, "balance": 10**10}


def _account(id, bank, title, names=(), kind=None, line="conventional", age=None, cards=()):
    return {"id": id, "bank": bank, "line": line, "title": title, "names": names, "kind": kind, "age": age, "cards": cards}


def _both(id, bank, title, names, **more):
    """An account that the customer can have as current or as saving account, with different fees"""
    return [_account(f"{id}-{kind}", bank, f"{title}, {kind}", names, kind, **more) for kind in ("current", "saving")]


# Not here: Islamic accounts of HBL, MCB and Allied (their fees are not in the data), foreign currency, Roshan, business, priority and wallet accounts
NISA = ("HBL Nisa Plus Current Account / Nisa Saving Account", "HBL Nisa Account")
# Cards with their own fees in the Meezan list (PDF page 14), which does not say for which account they are
WOMEN, KIDS = "Visa Women First Card", "Visa Kids & Teens Card"
ACCOUNTS = [
    _account("ubl-current", "UBL", "UBL Current Account", kind="current"),
    _account("ubl-saving", "UBL", "UBL Savings Account", kind="saving"),
    _account("ubl-asaan", "UBL", "UBL Asaan Account", ("UBL Asaan Account / Asaan Digital Account / Smart Digital Account",)),
    _account("ubl-mukammal", "UBL", "UBL Mukammal Current Account", ("UBL Mukammal Current Account",), "current"),
    _account("ubl-digital-mukammal", "UBL", "UBL Digital Mukammal Account", ("UBL Digital Mukammal Account",), "current"),
    _account("ubl-urooj", "UBL", "UBL Urooj Current Account", ("UBL Urooj Current Account",), "current"),
    _account("ubl-pensioner", "UBL", "UBL Pensioner Current Account", ("UBL Pensioner Current Account",), "current"),
    _account("ameen-current", "UBL", "UBL Ameen Current Account", kind="current", line="islamic"),
    _account("ameen-saving", "UBL", "UBL Ameen Saving Account", ("UBL Ameen Saving Account",), "saving", "islamic"),
    _account("ameen-asaan", "UBL", "UBL Ameen Asaan Account", ("UBL Ameen Asaan Account",), line="islamic"),
    _account("ameen-mukammal", "UBL", "UBL Ameen Mukammal Account", ("UBL Ameen Mukammal Account",), "current", "islamic"),
    _account("ameen-urooj", "UBL", "UBL Ameen Urooj Account", ("UBL Ameen Urooj Account",), line="islamic"),
    _account("ameen-pensioner", "UBL", "UBL Ameen Pensioner Account", ("UBL Ameen Pensioner Account",), line="islamic"),
    _account("hbl-current", "HBL", "HBL Conventional Current Account", kind="current"),
    _account("hbl-saving", "HBL", "HBL Regular PLS Saving Account", kind="saving"),
    _account("hbl-asaan", "HBL", "HBL Asaan Account", ("HBL Asaan Account", "HBL Asaan Accounts (all variants)")),
    _account("hbl-nisa-current", "HBL", "HBL Nisa Plus Current Account", ("HBL Nisa Plus Current Account", *NISA), "current"),
    _account("hbl-nisa-saving", "HBL", "HBL Nisa Saving Account", NISA, "saving"),
    _account("hbl-rutba", "HBL", "HBL Rutba", ("HBL Rutba",)),
    _account("hbl-money-club", "HBL", "HBL Money Club", ("HBL Money Club",)),
    _account("hbl-freelancer", "HBL", "HBL Freelancer Digital Account", ("HBL Freelancer Digital Account",)),
    _account("mcb-current", "MCB", "MCB Current Account", kind="current"),
    _account("mcb-saving", "MCB", "MCB Savings Account", kind="saving"),
    *_both("mcb-asaan", "MCB", "MCB Asaan Account", ("MCB Asaan Account",)),
    _account("abl-current", "ABL", "Allied Current Account", kind="current"),
    _account("abl-saving", "ABL", "Allied Regular Saving Account", kind="saving"),
    *_both("abl-asaan", "ABL", "Allied Asaan Account", ("Allied Asaan Account",)),
    *_both("abl-express", "ABL", "Allied Express Account", ("Allied Express Account",)),
    *_both("abl-freelancer", "ABL", "Allied Freelancer Account", ("Allied Freelancer Account",)),
    *_both("abl-youth-18", "ABL", "Allied Youth / Youth Asaan Account, age 18 to 25", ("Allied Youth / Youth Asaan Account",), age=18),
    *_both("abl-youth-26", "ABL", "Allied Youth / Youth Asaan Account, age 26 to 35", ("Allied Youth / Youth Asaan Account",), age=26),
    _account("abl-senior-current", "ABL", "Allied Senior Citizen Current Account", ("Allied Senior Citizen Current Account",), "current"),
    _account("abl-senior-saving", "ABL", "Allied Senior Citizen Saving Account", ("Allied Senior Citizen Saving Account",), "saving"),
    _account("meezan-current", "MEEZAN", "Meezan Rupee Current Account", ("Meezan Rupee Current Account",), "current", "islamic", cards=(WOMEN, KIDS)),
    _account("meezan-saving", "MEEZAN", "Meezan savings account", kind="saving", line="islamic", cards=(WOMEN, KIDS)),
    _account("meezan-asaan-current", "MEEZAN", "Meezan Asaan Current Account", ("Meezan Asaan Current Account",), "current", "islamic", cards=(WOMEN,)),
    *_both("meezan-senior", "MEEZAN", "Meezan Senior Citizen Account", ("Meezan Senior Citizen Account",), line="islamic", cards=(WOMEN,)),
]
BY_ID = {a["id"]: a for a in ACCOUNTS}
# The fee list names a group of cards; these are the rupee cards in it (UBL PDF page 41: Classic and Premium category)
GROUPS = {"UBL Classic / Premium debit cards": ("UBL PayPak Debit Card", "UBL UnionPay Debit Card", "UBL Mastercard Premium Debit Card", "UBL VISA Premium Debit Card"),
          "UBL Ameen PayPak / VISA Premium / Mastercard Premium": ("UBL Ameen PayPak Debit Card", "UBL Ameen VISA Premium Debit Card", "UBL Ameen Mastercard Premium Debit Card")}

# (a sentence of a condition, what it means for the calculation). None: it changes no amount; it stands on the line as it is
KNOWN = [
    (r"(?:With a year-to-date|Only with an?) average balance of Rs\. ([\d,]+) or above, otherwise the normal fee", "free from"),
    (r"A Conventional Current Account pays nothing with a monthly average balance of PKR ([\d,]+) or above", "regular current free from"),
    (r"(?:Age (\d+)-\d+ years, o|O)nly if the monthly average balance is below Rs\. ([\d,]+)", "only below"),
    (r"Waived with a quarterly average of Rs\. (\d+) million in current accounts or Rs\. (\d+) million in total deposits", "waived from"),
    (r"Needs a monthly average of Rs\. (\d+) million in the current or Rs\. (\d+) million in the saving account(?: \(.+\))?", "needs"),
    (r"Needs a monthly average of ()Rs\. (\d+) million in the saving account(?: \(.+\))?", "needs"),
    (r"Free for the first year", "first year"),
    (r"(?:Only the first|First) cheque book of 10 leaves", "first book"),
    (r"Only for the first subscription", "first subscription"),
    # the first card: "new card" is one card
    (r"The first card is always free|More cards need a year-to-date average balance of Rs\. [\d,]+ or above|One free primary card per account|First card only|One of the two cards", None),
    (r"The normal annual fee is charged from the second year|Annual, replacement and supplementary card fees are the normal ones|The next ones at the normal fee", None),
    # the monthly fee without the balance has its own row
    (r"Free only with a monthly average balance of Rs\. .+, else Rs\. [\d,]+ per month|A monthly fee of Rs\. [\d,]+ is added when the balance is not kept", None),
    (r"On an Islamic current account the monthly fee is not charged.*|Not charged on an Islamic current account|The card is blocked .+", None),
    (r"One fee for issuance, annual and renewal, taken in advance|Only on activated cards|Taken every quarter|Only issued with a first deposit or an average monthly balance of at least PKR [\d,]+ \(PDF page \d+\)", None),
    (r"Taken every month, no matter how many SMS are sent", None),
    (r"Not for salary and pension accounts .+|Also not for .+|The page does not name .+|The benefits are .+|The PDF takes the service charge only .+", None),
    (r"(?:Regular )?Current [Aa]ccount(?: in Rupees)?(?:, not for the Allied Business Account)?|Regular Saving Account in Rupees|Regular PLS Saving Account|Conventional Current Account|Regular current and saving accounts", None),
    (r"(?:PLS \(saving\)|Saving) accounts?(?:, all currencies| and remunerative current account)?|All other accounts, all currencies|PKR and foreign currency accounts|PKR account of a person or sole proprietor", None),
    (r"No service charge|No minimum balance charges|1Link(?: and M(?:net|NET))? ATMs|Or the fee that 1Link sets|SMS alerts of the debit card|SMS, push and in-app notifications|The PDF gives the same for .+", None),
    (r"With myABL|HBL Mobile App(?: and WhatsApp Banking)?|The limit is per account(?: or wallet)?|ATM, app and net banking share the free limit|The PDF does not name the channel|The PDF contradicts itself: .+", None),
    (r"Free up to Rs\. [\d,]+ per month|Above that 0\.1% of the amount or Rs\. 200, whichever is lower", None),
    (r"The waiver of this account needs a year-to-date average balance of Rs\. [\d,]+ or above \(PDF page \d+\)|Free for normal accounts too \(PDF page \d+\)", None),
    (r"Dispatch charges are added", "dispatch"),
]

TEXT = {
    "en": {
        "card": "Debit card annual fee, {card}", "new card": "Debit card issuance fee, {card}", "card balance": "Monthly card fee without the balance, {card}", "sms": "SMS alerts for branch transactions",
        "digital sms": "SMS alerts for digital transactions", "service charge": "Account service charge", "benefits": "Monthly fee for account benefits", "cheque book": "Cheque books",
        "dispatch": "Dispatch of the cheque books", "atm": "Cash from ATMs of other banks", "transfers": "Transfers to other banks (IBFT)", "raast": "Raast transfers",
        "free": "free", "months": "{fee} x 12 months", "quarters": "{fee} x 4 quarters", "atm how": "{fee} x {n} a month x 12", "book how": "{fee} x {leaves} leaves x {n} cheque book(s)",
        "one": "{fee}, once a year", "send how": "{amount} a month, {limit} of it free: {percent}% of {above}, at most {most} x {n} transfer(s) = {month} a month x 12, estimate",
        "send free": "{amount} a month is not above the free {limit}", "not below": "not taken, because your average balance is not below {limit}", "enough": "free with your average balance of {limit} or more",
        "enough card": "not taken with your average balance of {limit} or more", "first year": "free in the first year", "once": "{fee}, one time", "maybe": "0 or {fee} in the first year", "then": "From the second year it is {fee} a year (PDF page {page}).",
        "more": "It is free from an average balance of {limit} (PDF page {page}).",
        "book once": "The first cheque book of 10 leaves is free, once (PDF page {page}). This is not taken off here.", "mandatory": "The fee stays although you want no SMS: the PDF calls it a mandatory monthly deduction, irrespective of the number of SMS (PDF page {page}).",
        "when": "The PDF does not say if the annual fee is already taken in the first year, together with the issuance.",
        "mcb": "MCB: free means Rs. 1 plus tax, unless SBP has ordered it to be free (PDF page 5).",
        "mcb raast": "Person-to-person Raast transfers are free: SBP DI&SD Circular No. 1 of 2022 says that banks must not charge for them. This is the exception on PDF page 5.",
        "two rules": "The PDF gives two rules. The higher amount uses the one on {pages}. {page} also says free from {other}, so it can be 0.",
        "whole": "The real charge can be higher if the bank charges the whole transfer that crosses {limit}, and not only the part above it.", "split": "It depends on how the amount is split: if nearly all of it is one transfer, it is {low} a month.",
        "which account": "The PDF does not say which account this card needs (PDF page {page}).",
        "not in pdf": "The PDF does not give this fee. This does not mean that it is free.", "condition": "The PDF has a condition that this calculator can not check: {text}",
        "subscription": "The PDF says that the first subscription is free, but not for how long. After that it is {fee} a month, so up to {year} a year.",
        "unclear": "The PDF takes {fee} a month from other accounts with an average balance below {limit}, and does not name this account. It can be 0 or {year} a year. Ask the bank.",
        "dispatch why": "The PDF adds dispatch charges to each cheque book order and gives no fixed amount here.",
        "saving only": "The PDF asks for {limit} in a saving account, else {fee} a month. It does not say what applies to a current account.",
        "total": "PKR {total} a year, before extra tax", "at least": "At least PKR {total} a year, before extra tax", "range": "PKR {total} to {most} a year, before extra tax", "estimate": " (the transfers are an estimate)",
        "may add": "Not counted costs may add up to {sum}", "and more": ", plus costs without an amount in the PDF", "no amount": "Not counted: costs without an amount in the PDF",
        "same": "The total takes your average balance and these fees as the same for all 12 months. The fee list ends on {end}.",
    },
    "ur": {
        "card": "Debit card annual fee, {card}", "new card": "Debit card issuance fee, {card}", "card balance": "Balance na hone par card ki monthly fee, {card}", "sms": "SMS alerts, branch transactions",
        "digital sms": "SMS alerts, digital transactions", "service charge": "Account service charge", "benefits": "Account benefits ki monthly fee", "cheque book": "Cheque books",
        "dispatch": "Cheque books ki dispatch", "atm": "Doosre bank ke ATM se cash", "transfers": "Doosre bank ko transfers (IBFT)", "raast": "Raast transfers",
        "free": "free", "months": "{fee} x 12 mahine", "quarters": "{fee} x 4 quarters", "atm how": "{fee} x mahine mein {n} x 12", "book how": "{fee} x {leaves} leaves x {n} cheque book(s)",
        "one": "{fee}, saal mein aik dafa", "send how": "Mahine mein {amount}, us mein se {limit} free: {above} ka {percent}%, zyada se zyada {most} x {n} transfer(s) = {month} mahana x 12, andaza",
        "send free": "Mahine mein {amount}, free limit {limit} se zyada nahi", "not below": "nahi lagta, kyun ke aap ka average balance {limit} se kam nahi", "enough": "{limit} ya zyada average balance par free",
        "enough card": "{limit} ya zyada average balance par nahi lagta", "first year": "pehle saal free", "once": "{fee}, aik dafa", "maybe": "pehle saal 0 ya {fee}", "then": "Doosre saal se {fee} saalana (PDF page {page}).",
        "more": "{limit} average balance se yeh free hai (PDF page {page}).",
        "book once": "10 leaves ki pehli cheque book aik dafa free hai (PDF page {page}). Yahan kam nahi ki gayi.", "mandatory": "SMS na lene par bhi yeh fee lagti hai: PDF ise mandatory monthly deduction kehti hai, SMS jitne bhi hon (PDF page {page}).",
        "when": "PDF mein nahi likha ke issuance ke saath annual fee bhi pehle saal lagti hai ya nahi.",
        "mcb": "MCB: free ka matlab Rs. 1 plus tax hai, siwaye jahan SBP ne free ka hukm diya ho (PDF page 5).",
        "mcb raast": "Aik shakhs se doosre shakhs ko Raast transfer free hai: SBP DI&SD Circular No. 1 of 2022 ke mutabiq banks is par charge nahi le sakte. PDF page 5 par yehi exception hai.",
        "two rules": "PDF mein do rules hain. Zyada wali raqam {pages} wale rule se hai. {page} par {other} tak free bhi likha hai, is liye 0 bhi ho sakta hai.",
        "whole": "Asal charge zyada ho sakta hai agar bank {limit} se oopar jane wali poori transfer par charge kare, sirf oopar ke hisse par nahi.", "split": "Yeh is par hai ke amount kaise banti hai: agar taqreeban sab aik hi transfer ho to {low} mahana.",
        "which account": "PDF mein nahi likha ke is card ke liye kaunsa account chahiye (PDF page {page}).",
        "not in pdf": "PDF mein yeh fee nahi hai. Iska matlab yeh nahi ke yeh free hai.", "condition": "PDF mein aik shart hai jo yeh calculator check nahi kar sakta: {text}",
        "subscription": "PDF ke mutabiq pehli subscription free hai, magar kab tak, yeh nahi likha. Us ke baad {fee} mahana, yani saal mein {year} tak.",
        "unclear": "PDF doosre accounts se {limit} se kam average balance par {fee} mahana leti hai, aur is account ka naam nahi leti. Saal mein 0 ya {year} ho sakta hai. Bank se poochein.",
        "dispatch why": "PDF har cheque book ke order par dispatch charges lagati hai, magar yahan koi fixed amount nahi deti.",
        "saving only": "PDF saving account mein {limit} maangti hai, warna {fee} mahana. Current account ke liye kuch nahi likha.",
        "total": "PKR {total} saalana, extra tax se pehle", "at least": "Kam se kam PKR {total} saalana, extra tax se pehle", "range": "PKR {total} se {most} saalana, extra tax se pehle", "estimate": " (transfers ka andaza hai)",
        "may add": "Jo kharche nahi gine gaye, woh {sum} tak ho sakte hain", "and more": ", aur woh kharche jin ki amount PDF mein nahi", "no amount": "Nahi gine gaye: woh kharche jin ki amount PDF mein nahi",
        "same": "Total mein average balance aur yeh fees poore 12 mahine aik jaisi maani gayi hain. Fee list {end} tak hai.",
    },
}


class Wrong(ValueError):
    """The input can not be used. args[0] says what: account, card, new card, atm, leaves, transfers or number"""


def _money(amount):
    amount = Decimal(amount)
    return f"PKR {amount:,.0f}" if amount == amount.to_integral() else f"PKR {amount:,.2f}"


def _number(text):
    return Decimal(text.replace(",", ""))


def _plain(amount):
    """A number for JSON"""
    if amount is None:
        return None
    amount = round(Decimal(amount), 2)
    return int(amount) if amount == amount.to_integral() else float(amount)


def _collect(account):
    fits = [{"core": None, "title": name, "fees": name, "facts": None} for name in account["names"]]
    def work():
        c = yearly.collect(account["bank"], account["line"], fits, account["kind"])
        for card in account["cards"]:  # their rows stand under the name of the card
            under = [{"core": None, "title": card, "fees": f"Meezan {card}", "facts": None}]
            c = {**c, "general": [*c["general"], *(r for r in yearly.collect(account["bank"], account["line"], under, None)["own"] if r["card"] == card)]}
        return c

    return once(("calculator", account["id"]), work)


def _effects(row):
    """([(what, match)], [sentences that are not in KNOWN])"""
    effects, strange = [], []
    note = yearly._own_condition(row)
    for sentence in re.split(r"(?<!\bRs)\. ", note) if note else []:
        for pattern, what in KNOWN:
            if m := re.fullmatch(pattern, sentence.rstrip(".")):
                if what:
                    effects.append((what, m))
                break
        else:
            strange.append(sentence)
    return effects, strange


class _Year:
    """One calculation: collects the lines and the unknown costs"""

    def __init__(self, account, inputs, language):
        self.account, self.t, self.language = account, TEXT[language], language
        self.__dict__.update(inputs)
        self.c = _collect(account)
        self.lines, self.unknown, self.rows, self.strange = [], [], [], []
        self.estimate = False

    # ----- the parts of the answer -----

    def say(self, key, **values):
        return self.t[key].format(**values)

    def name(self, id):
        return self.say(id, card=self.card)

    def line(self, id, amount, how, row, notes=(), rows=(), most=None):
        """rows = other rows that this line needs. most = the highest amount, if the line is a range from amount"""
        self.rows += [row, *rows]
        notes = [n for n in notes if n]
        pages = {r["pdf_page"] for r in (row, *rows)} | {int(p) for text in (yearly._own_condition(row), *notes) for found in re.findall(r"PDF pages? (\d+(?:, \d+)*(?: (?:and|aur) \d+)?)", text) for p in re.findall(r"\d+", found)}
        self.lines.append({"id": id, "name": self.name(id), "how": how, "amount": Decimal(amount), "most": Decimal(most) if most is not None and most > amount else None, "tax": _in_language(_tax(row), self.language) if amount or most else None,
                           "condition": re.sub(r"\. The PDF contradicts itself: .+", "", yearly._own_condition(row)) or None, "pages": sorted(pages), "notes": notes})

    def not_known(self, id, why, *rows, most=None):
        """most = the highest amount that it can be in a year, if the PDF gives it"""
        self.rows += rows
        self.unknown.append({"id": id, "name": self.name(id), "why": why, "most": most, "pages": sorted({r["pdf_page"] for r in rows if r["pdf_page"]})})

    # ----- the rows -----

    def own(self, service, card=None):
        return [r for r in self.c["own"] if r["service"] == service and r["status"] != "not_found" and (card is None or r["card"] == card or card in GROUPS.get(r["card"], ()))]

    def normal(self, service, card=None):
        """The row for every account, of the kind of this one if the list has one for each kind"""
        rows = [r for r in self.c["general"] if r["service"] == service and r["status"] != "not_found" and r["card"] == card and not (r["condition_note"] or "").startswith(CUSTOMIZED)]
        rows = [r for r in rows if self.account["kind"] and _kind(r) == self.account["kind"]] or [r for r in rows if _kind(r) is None] if not card else rows
        return rows[0] if rows else None

    def effects(self, row, id):
        """The effects of a row, or None if it has a condition that is not known: then the cost is unknown"""
        effects, strange = _effects(row)
        if strange:
            self.strange += strange
            self.not_known(id, self.say("condition", text=". ".join(strange)), row)
            return None
        return {what: m for what, m in effects}

    def million(self, m):
        """The balance that this kind of account needs, from "Rs. 5 million in the current or Rs. 10 million in the saving account" """
        text = m[2] if self.account["kind"] == "saving" else m[1]
        return Decimal(text) * 1_000_000 if text else None

    # ----- the costs -----

    def service_charge(self):
        id, rows = "service charge", self.own(CHARGE)
        row = rows[0] if rows else self.normal(CHARGE)
        if row:
            if (effects := self.effects(row, id)) is not None:
                self.free_line(id, row, 12)
            return
        rule = [r for r in self.c["rule"] if _kind(r) in (None, self.account["kind"])]
        if not rule:
            self.not_known(id, self.say("not in pdf"))
            return
        row = rule[0]
        effects = self.effects(row, id)
        if effects is None:
            return
        limit = _number(effects["only below"][2])
        if self.balance >= limit:
            self.line(id, 0, self.say("not below", limit=_money(limit)), row)
        else:
            self.not_known(id, self.say("unclear", fee=_money(row["fixed_amount"]), limit=_money(limit), year=_money(Decimal(row["fixed_amount"]) * 12)), row, most=Decimal(row["fixed_amount"]) * 12)

    def free_line(self, id, row, times, how=None, notes=()):
        """A free service. At MCB, free is Rs. 1 plus tax each time."""
        if self.account["bank"] == "MCB" and times:
            self.line(id, times, how or self.say("months", fee=_money(1)), row, [*notes, self.t["mcb"]])
            self.lines[-1]["tax"] = _in_language("tax is extra", self.language)
        else:
            self.line(id, 0, how or self.t["free"], row, [*notes, self.t["mcb"] if self.account["bank"] == "MCB" else None])

    def sms_alerts(self):
        id, normal, notes, rows = "sms", self.normal(BRANCH_SMS), [], self.own(BRANCH_SMS)
        mandatory = normal and "no matter how many SMS" in (normal["condition_note"] or "")
        if self.sms or mandatory:
            self.branch_sms(id, normal, notes, rows, mandatory)
        if self.sms:
            row = self.normal(DIGITAL_SMS)
            own = self.own(DIGITAL_SMS)
            if own and not row:
                row = own[0]
            if not row:
                self.not_known("digital sms", self.say("not in pdf"))
            elif self.effects(row, "digital sms") is not None:
                self.free_line("digital sms", row, 12)

    def branch_sms(self, id, normal, notes, rows, mandatory):
        for row in rows:
            effects = self.effects(row, id)
            if effects is None:
                return
            if row["status"] == "charged":
                normal = row
            elif "first subscription" in effects:
                self.not_known(id, self.say("subscription", fee=_money(normal["fixed_amount"]), year=_money(Decimal(normal["fixed_amount"]) * 12)), row, normal, most=Decimal(normal["fixed_amount"]) * 12)
                return
            elif self.enough(effects, row, notes):
                self.line(id, 0, self.free_words(effects), row)
                return
        if not normal:
            self.not_known(id, self.say("not in pdf"))
            return
        effects = self.effects(normal, id)
        if effects is None:
            return
        if self.regular_current_free(effects):
            self.line(id, 0, self.say("enough", limit=_money(_number(effects["regular current free from"][1]))), normal)
            return
        if mandatory and not self.sms:
            notes = [self.say("mandatory", page=normal["pdf_page"]), *notes]
        self.line(id, Decimal(normal["fixed_amount"]) * 12, self.say("months", fee=_money(normal["fixed_amount"])), normal, notes)

    def enough(self, effects, row, notes):
        """True if a free row is free for this customer. If not, the note says from which balance it is."""
        if "free from" not in effects:
            return True
        limit = _number(effects["free from"][1])
        if self.balance >= limit:
            return True
        notes.append(self.say("more", limit=_money(limit), page=row["pdf_page"]))
        return False

    def free_words(self, effects):
        return self.say("enough", limit=_money(_number(effects["free from"][1]))) if "free from" in effects else self.t["free"]

    def regular_current_free(self, effects):
        found = effects.get("regular current free from")
        return bool(found) and self.account["id"] == "hbl-current" and self.balance >= _number(found[1])

    def account_benefits(self):
        for row in self.own(BENEFITS):
            effects = self.effects(row, "benefits")
            if effects is None:
                return
            age, limit = effects["only below"][1], _number(effects["only below"][2])
            if age and int(age) != self.account["age"]:
                continue
            if self.balance < limit:
                self.line("benefits", Decimal(row["fixed_amount"]) * 12, self.say("months", fee=_money(row["fixed_amount"])), row)
            else:
                self.line("benefits", 0, self.say("not below", limit=_money(limit)), row)

    def the_card(self):
        """The annual fee, and the issuance fee of a new card. If a list has both and does not say that both are taken in the first year, the issuance fee is
        sure and the annual fee is a range from 0."""
        normal, notes, free = self.normal(ANNUAL, self.card), [], None
        if self.card in self.account["cards"]:
            notes.append(self.say("which account", page=normal["pdf_page"]))
        for row in self.own(ANNUAL, self.card):
            effects = self.effects(row, "card")
            if effects is None:
                return
            if "first year" in effects:
                free = (row, self.t["first year"], True) if self.new_card else None
            elif self.enough(effects, row, notes):
                free = (row, self.free_words(effects), False)
        if normal and self.effects(normal, "card") is None:
            return
        one_fee, issued = normal and ONE_CARD_FEE in (normal["condition_note"] or ""), False
        if self.new_card and not (free and free[2]) and not one_fee:
            issue = self.own(ISSUE, self.card)
            effects = self.effects(issue[0], "new card") if issue else {}
            if effects is None:
                return
            if "first year" in effects:  # "Free for the first year. The normal annual fee is charged from the second year"
                free = (issue[0], self.t["first year"], True)
            elif issue and self.enough(effects, issue[0], []):
                self.line("new card", 0, self.free_words(effects), issue[0])
                issued = True
            else:
                issued = self.issue_fee(self.normal(ISSUE, self.card))
        if free:
            row, how, first = free
            if first and normal:
                notes.append(self.say("then", fee=_money(self.of_year(normal)), page=normal["pdf_page"]))
            self.line("card", 0, how, row, notes, [normal] if first and normal else ())
        elif normal:
            self.annual(normal, notes, issued)
        else:
            self.not_known("card", self.say("not in pdf"))
        self.card_balance()

    def issue_fee(self, row):
        """The issuance fee of the list. True if there is one."""
        if not row:
            self.not_known("new card", self.say("not in pdf"))
        elif self.effects(row, "new card") is not None:
            self.line("new card", row["fixed_amount"] or 0, self.say("once", fee=_money(row["fixed_amount"])) if row["fixed_amount"] else self.t["free"], row)
            return True
        return False

    def of_year(self, row):
        return Decimal(row["fixed_amount"] or 0) * {"quarterly": 4, "monthly": 12}.get(row["period"], 1)

    def annual(self, row, notes, issued):
        """The line of the normal annual fee. issued: this year also has the issuance of the card, with its own column in the list"""
        effects, amount = dict(_effects(row)[0]), self.of_year(row)
        if "waived from" in effects and self.balance >= self.million(effects["waived from"]):
            self.line("card", 0, self.say("enough", limit=_money(self.million(effects["waived from"]))), row, notes)
        elif row["status"] == "free":
            self.line("card", 0, self.t["free"], row, notes)
        elif issued:
            self.line("card", 0, self.say("maybe", fee=_money(amount)), row, [*notes, self.t["when"]], most=amount)
        else:
            self.line("card", amount, self.say("quarters" if row["period"] == "quarterly" else "one", fee=_money(row["fixed_amount"])), row, notes)

    def card_balance(self):
        """Allied Visa Premium and Infinite: a monthly fee if the balance is not kept"""
        row = self.normal(BALANCE_FEE, self.card)
        if not row:
            return
        effects = self.effects(row, "card balance")
        if effects is None:
            return
        limit, fee = self.million(effects["needs"]), Decimal(row["fixed_amount"])
        if limit is None:
            self.not_known("card balance", self.say("saving only", limit=_money(Decimal(effects["needs"][2]) * 1_000_000), fee=_money(fee)), row, most=fee * 12)
        elif self.balance >= limit:
            self.line("card balance", 0, self.say("enough card", limit=_money(limit)), row)
        else:
            self.line("card balance", fee * 12, self.say("months", fee=_money(fee)), row)

    def books(self):
        id, normal, notes = "cheque book", self.normal(BOOK), []
        for row in self.own(BOOK):
            effects = self.effects(row, id)
            if effects is None:
                return
            if "first book" in effects:
                notes.append(self.say("book once", page=row["pdf_page"]))
            elif self.enough(effects, row, notes):
                self.free_line(id, row, 0, self.free_words(effects))
                return
        if not normal:
            self.not_known(id, self.say("not in pdf"))
            return
        effects = self.effects(normal, id)
        if effects is None:
            return
        if normal["status"] == "free":
            self.free_line(id, normal, 0, notes=notes)
        elif self.regular_current_free(effects):
            self.line(id, 0, self.say("enough", limit=_money(_number(effects["regular current free from"][1]))), normal)
        else:
            fee = Decimal(normal["fixed_amount"])
            self.line(id, fee * self.cheque_books * self.leaves, self.say("book how", fee=_money(fee), n=self.cheque_books, leaves=self.leaves), normal, notes)
            if "dispatch" in effects:
                self.not_known("dispatch", self.say("dispatch why"), normal)

    def cash(self):
        row = self.normal(ATM)
        if not row:
            self.not_known("atm", self.say("not in pdf"))
        elif self.effects(row, "atm") is not None:
            fee = Decimal(row["fixed_amount"])
            self.line("atm", fee * self.atm_uses * 12, self.say("atm how", fee=_money(fee), n=self.atm_uses), row)

    def send(self):
        """An estimate: the first Rs. 25,000 of a month is free, then 0.1% of the part above it, at most Rs. 200 for each transfer"""
        row = self.normal(IBFT)
        limit = row and re.search(r"Free up to Rs\. ([\d,]+) per month", row["condition_note"] or "")
        if not limit or row["percent"] is None or row["max_amount"] is None:
            self.not_known("transfers", self.say("not in pdf"), *([row] if row else []))
            return
        if self.effects(row, "transfers") is None:
            return
        limit, amount, notes, rows = _number(limit[1]), self.transfer_amount, [], []
        if amount <= limit:
            self.line("transfers", 0, self.say("send free", amount=_money(amount), limit=_money(limit)), row)
            return
        share, most = (amount - limit) * Decimal(str(row["percent"])) / 100, Decimal(row["max_amount"])
        month = min(share, most * self.transfers)
        low = min(share, most)  # nearly all in one transfer, which pays the maximum only once
        if low < month:
            notes.append(self.say("split", low=_money(low)))
        two = yearly.two_rules([r for r in self.c["general"] if r["service"] in (IBFT, IBFT_ATM)])
        if two and (self.transfers > 1 or amount <= _number(two["other"].split(" to ")[1])):
            notes.append(self.say("two rules", pages=yearly.pages_text(two["pages"], self.language), page=two["page"], other=two["other"]))
            rows, low = [r for r in two["rows"] if r is not row], Decimal(0)
        notes.append(self.say("whole", limit=_money(limit)))
        self.estimate = True
        self.line("transfers", low * 12, self.say("send how", amount=_money(amount), limit=_money(limit), percent=row["percent"], above=_money(amount - limit), most=_money(most),
                                                  n=self.transfers, month=_money(month)), row, notes, rows, most=month * 12)

    def raast(self):
        rows = self.own(RAAST)
        row = rows[0] if rows else self.normal(RAAST)
        if not row or row["status"] != "free":
            self.not_known("raast", self.say("not in pdf"), *([row] if row else []))
        elif self.effects(row, "raast") is not None:
            # Not free_line: at MCB, free is Rs. 1, except for what SBP has ordered to be free
            self.line("raast", 0, self.t["free"], row, [self.t["mcb raast"] if self.account["bank"] == "MCB" else None])

    def may_add(self):
        """What the unknown costs can add: {"amount": the sum of those with an amount in the PDF, "text"}, or None"""
        if not self.unknown:
            return None
        amounts = [x["most"] for x in self.unknown if x["most"] is not None]
        if not amounts:
            return {"amount": 0, "text": self.t["no amount"]}
        return {"amount": _plain(sum(amounts)), "text": self.say("may add", sum=_money(sum(amounts))) + (self.t["and more"] if len(amounts) < len(self.unknown) else "")}

    def result(self):
        if self.card:
            self.the_card()
        self.sms_alerts()
        self.service_charge()
        self.account_benefits()
        for wanted, cost in ((self.cheque_books, self.books), (self.atm_uses, self.cash), (self.transfers, self.send), (self.raast_transfers, self.raast)):
            if wanted:
                cost()
        for x in self.lines:
            x["amount"], x["most"] = round(x["amount"], 2), None if x["most"] is None else round(x["most"], 2)
        total = sum((x["amount"] for x in self.lines), Decimal(0))
        most = sum((x["amount"] if x["most"] is None else x["most"] for x in self.lines), Decimal(0))
        kind = "range" if most > total else "at least" if self.unknown else "total"
        label = self.say(kind, total=_money(total).removeprefix("PKR "), most=_money(most).removeprefix("PKR ")) + (self.t["estimate"] if self.estimate else "")
        text, lists = compare.valid([[r] for r in self.rows if r["source"]], self.language)
        end = max((r["valid_to"] for r in self.rows if r["valid_to"]), default=None)
        return {"account": {"id": self.account["id"], "name": self.account["title"], "bank": self.account["bank"], "islamic": self.account["line"] == "islamic"},
                "lines": [{**x, "amount": _plain(x["amount"]), "most": _plain(x["most"])} for x in self.lines], "unknown": [{**x, "most": _plain(x["most"])} for x in self.unknown],
                "total": _plain(total), "total_most": _plain(most) if kind == "range" else None, "at_least": kind == "at least", "may_add": self.may_add(), "estimate": self.estimate,
                "label": label, "notes": [n for n in (self.say("same", end=_day(end)) if end else None, *text.split("\n")) if n], "lists": lists, "not_understood": self.strange}


def _day(date):
    import datetime
    d = datetime.date.fromisoformat(str(date)[:10])
    return f"{d.day} {d:%B %Y}"


# ---------- for the website ----------

def _cards(account):
    """The rupee debit cards that this account can have, the cheapest first"""
    c = _collect(account)
    fees = {r["card"]: (r["status"] != "charged", r["fixed_amount"] or 0) for r in c["general"] if r["service"] == ANNUAL and r["card"]}
    own = dict.fromkeys(r["card"] for r in c["own"] if r["service"] in (ANNUAL, ISSUE) and r["card"] and r["card"] not in GROUPS and r["card"] not in fees)
    return [*own, *sorted(fees, key=fees.get)]


def _partly(account):
    """True if the PDF does not give the service charge of this account, or does not say if it applies"""
    c = _collect(account)
    return not any(r["service"] == CHARGE and r["status"] != "not_found" for r in [*c["own"], *c["general"]])


def options():
    """The choices: {"banks": [{"bank", "name", "accounts": [{"id", "name", "islamic", "cards", "partly"}]}], "limits": the largest number of each input}"""
    banks = {}
    for a in ACCOUNTS:
        name = BANK_NAMES[a["bank"]]
        banks.setdefault(a["bank"], {"bank": a["bank"], "name": name, "accounts": []})["accounts"].append(
            {"id": a["id"], "name": a["title"], "islamic": a["line"] == "islamic", "cards": _cards(a), "partly": _partly(a)})
    return {"banks": list(banks.values()), "limits": dict(LIMITS)}


def left_out():
    """The regular fees of the offered accounts that this program does not count. For the tests: it must be empty."""
    return sorted({(a["id"], r["service"]) for a in ACCOUNTS for r in _collect(a)["own"] if r["status"] == "charged" and r["period"] in yearly.EVERY and r["service"] not in HANDLED and "locker" not in r["service"]})


def _checked(name, value, whole=True):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)) or not math.isfinite(value) or not 0 <= value <= LIMITS[name] or whole and value != int(value):
        raise Wrong("number")
    return int(value) if whole else Decimal(str(value))


def calculate(account, card=None, sms=True, cheque_books=0, leaves=0, atm_uses=0, transfers=0, transfer_amount=0, raast_transfers=0, balance=0, new_card=False, language="en"):
    """What the account costs in a year. cheque_books: in a year. atm_uses, transfers, transfer_amount (rupees) and raast_transfers: in a month.
    balance: the average balance in rupees. new_card: the card is issued this year. card: a name from options(), or None for no card."""
    if account not in BY_ID:
        raise Wrong("account")
    chosen = BY_ID[account]
    numbers = {"cheque_books": cheque_books, "leaves": leaves, "atm_uses": atm_uses, "transfers": transfers, "raast_transfers": raast_transfers}
    inputs = {k: _checked(k, v) for k, v in numbers.items()} | {k: _checked(k, v, False) for k, v in (("transfer_amount", transfer_amount), ("balance", balance))}
    if card is not None and card not in _cards(chosen):
        raise Wrong("card")
    if new_card and not card:
        raise Wrong("new card")
    if atm_uses and not card:
        raise Wrong("atm")
    if cheque_books and not leaves:
        raise Wrong("leaves")
    if bool(transfers) != bool(transfer_amount):
        raise Wrong("transfers")
    return _Year(chosen, {**inputs, "card": card, "sms": bool(sms), "new_card": bool(new_card)}, language).result()
