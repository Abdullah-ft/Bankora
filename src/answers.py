"""What the customer reads: short views of the tool results, fixed texts in English and Roman Urdu, and the check of the numbers."""
import json
import re
from datetime import date
from decimal import Decimal
from functools import lru_cache

from db import ask
from tools.common import MCB_FREE, words

MAX_ACCOUNTS = 6  # special accounts that are named below a fee
MAX_CARDS = 12  # card names in the message that there is no fee for a card
MAX_TEXT = 8000  # characters of rule texts in one LLM call: about 2,200 tokens
BANK_NAMES = {"HBL": "HBL", "UBL": "UBL", "MCB": "MCB", "ABL": "Allied Bank", "MEEZAN": "Meezan Bank", "SBP": "State Bank of Pakistan (SBP)"}
BANKS = {"en": "HBL, UBL, MCB, Allied or Meezan", "ur": "HBL, UBL, MCB, Allied ya Meezan"}

TEXT = {
    "en": {
        "service": "Which fee do you mean? For example: cheque book, ATM withdrawal, bank transfer or card annual fee.",
        "debit or credit card": "Is it a debit card or a credit card?",
        "card": "Which card is it? For example: {options}.",
        "any card": "Which card will you use, a debit card or a credit card? Give its name if you know it.",
        "conventional or Islamic banking": "Is it a conventional or an Islamic (Ameen) account?",
        "account": "Which account is it? For example: {options}.",
        "current or saving account": "Is it a current or a saving account?",
        "amount in rupees": "How much is the purchase in rupees?",
        "amount in other money": "How much is that in rupees? The bank does not publish its exchange rate.",
        "region": "Where are you: Sindh, Punjab, KP, Balochistan or Islamabad?",
        "filer or non-filer": "Are you a tax filer or a non-filer?",
        "no card": "{bank} has no {name!r} in its list. ",
        "no own fees": "{bank}: this fee list has no own fees for the account {name!r}. These are the normal fees.",
        "unknown bank": "I have no data for {name}. I only have " + BANKS["en"].replace(" or ", " and ") + ".",
        "no islamic": "{bank}: Islamic fees for this bank are not in my data.",
        "not found": "{bank}, {service}: not found in PDF. I could not find this fee, and that does not mean it is free. Please ask the bank.",
        "no service": "I could not find this fee in my data. That does not mean it is free. Please ask the bank.",
        "account benefits": "Profit rates of accounts are not in my data.",
        "credit card basics": "Credit card basics (credit card annual fee, markup, late payment, limit) are not covered yet. For credit cards I only have the fees for use abroad.",
        "out of scope": "I can only answer about fees of " + BANKS["en"].replace(" or ", " and ") + ", their accounts, the cost of card purchases abroad, and banking rules.",
        "paypak": "{card} ({bank}) is a PayPak-only card. It may not work abroad, so I do not give a total. Please confirm with the bank.",
        "paypak fee": " The PDF lists its foreign purchase fee as {fee} (PDF page {page}).",
        "paypak warning": "This is a PayPak-only card. It may not work abroad. Please confirm with the bank.",
        "paypak total": "This total does not apply to a PayPak-only card ({cards}): it may not work abroad.",
        "no llm": "Here is the data from my tools, without a written answer:",
        "failed check": "Here is the data from my tools:",
        "valid": "Source: {source}. Fees valid {valid}.",
        "future": " This list is not in force yet today.",
        "where": "Is the transfer inside Pakistan, or to or from another country?",
        "own fee": "Other accounts with their own fee: {names}.",
        "cases": "{bank}, {card}: the extra cost of a purchase of {amount} depends on {unknown}.",
        "case": "- {case}: bank fee {fee} + {tax} on the bank fee ({tax_rate}) {on_fee} + {advance} ({advance_rate}) {advance_amount} = {total}",
        "region changes": "The province changes the tax on the bank fee.",
        "filer changes": "Being a tax filer changes the advance tax on the payment.",
        "gap": "The exchange rate gap is extra and not published.",
        "the region": "your province", "the filer": "whether you are a tax filer", "and": " and ", "or": " or ",
        "no rule": "I found no rule about this. The fees are above.",
        "other rule": "Note: this rule is not about exactly what you asked. I did not find a rule for exactly that.",
        "other fee": "Note: the list does not say if you pay this in your case: {names}. Please ask the bank.",
        "copied": "Source text, copied from the PDF:",
        "documents": "Documents, with their conditions. Source text, copied from the PDF:",
        "searched": "Text searched: {pages}.",
        "pages": "Pages: {pages}.",
        "other card": "any other card",
        "normal account": "a normal account",
        "rates": "Rates: {rates}.",
        "no rules": "I have no checked answer about the rules for this. Please ask the bank.",
        "left out": "A part about the rules is left out, because it did not pass my check. Please ask the bank.",
        "condition": "Condition in the PDF: {clauses}.",
        "word for word": "The PDF says, word for word:",
        "missing": "not found in PDF",
        "not free": "\"Not found in PDF\" does not mean free.",
        "tax extra": "Tax on the fees is extra, if nothing else is said.",
        "mcb free": "MCB: free means Rs. 1 plus tax, unless SBP has ordered it to be free (PDF page 5).",
        "free at": "Free: {banks}.",
        "lowest": "Lowest: {banks}, {fee}.",
        "lowest rupees": "Lowest of the fees in rupees: {banks}, {fee}.",
        "lowest total": "Lowest total in rupees: {banks}, {fee}. Not compared, because there is no total in rupees: {others}.",
        "lowest cost": "Lowest: {banks}, bank fee {fee}.",
        "own fees": "Some accounts have their own fee: {names}.",
        "and more": "{names} and {n} more",
        "total for": "Total for {amount}, before tax",
        "no total": "no total: {why}",
        "in dollars": "fee is in {currency}, the bank publishes no exchange rate",
        "bank fee": "Bank fee",
        "total case": "Extra cost: {case}",
        "comparison": "Comparison of the banks",
        "purchase abroad": "Purchase of {amount} abroad or on a foreign website, by {card}",
        "cards title": "{bank} has {n} {kind}s in its fee list",
        "card column": "Card", "bank column": "Bank", "annual": "Annual fee", "issuance": "Issuance fee", "page column": "PDF page",
        "all have": "{what}, all cards: {text}.",
        "all": "All of these: {text}",
        "free with": "Free with a condition, see the table: {banks}.",
        "special cards": "Only for special accounts: {names}.",
        "column missing": "{what}: not found in PDF. This does not mean it is free.",
        "case head": "{bank}, {card}: the extra cost of a purchase of {amount}:",
        "same fee": "card annual fee (the issuance fee is the same)",
        "only for": "{service}: only the list for {account} has it: {fee} (PDF page {page}).",
    },
    "ur": {
        "service": "Aap kaunsi fee pooch rahe hain? Maslan: cheque book, ATM withdrawal, bank transfer ya card ki annual fee.",
        "debit or credit card": "Yeh debit card hai ya credit card?",
        "card": "Kaunsa card hai? Maslan: {options}.",
        "any card": "Kaunsa card istemal karenge, debit ya credit? Card ka naam pata ho to woh bhi batayein.",
        "conventional or Islamic banking": "Account conventional hai ya Islamic (Ameen)?",
        "account": "Kaunsa account hai? Maslan: {options}.",
        "current or saving account": "Current account hai ya saving account?",
        "amount in rupees": "Khareedari kitne rupay ki hai?",
        "amount in other money": "Yeh rupay mein kitna banta hai? Bank apna exchange rate publish nahi karta.",
        "region": "Aap kahan hain: Sindh, Punjab, KP, Balochistan ya Islamabad?",
        "filer or non-filer": "Aap tax filer hain ya non-filer?",
        "no card": "{bank} ki list mein {name!r} nahi hai. ",
        "no own fees": "{bank}: is fee list mein account {name!r} ki apni fees nahi hain. Yeh normal fees hain.",
        "unknown bank": "Mere paas {name} ka data nahi hai. Sirf " + BANKS["ur"].replace(" ya ", " aur ") + " ka data hai.",
        "no islamic": "{bank}: is bank ki Islamic fees mere data mein nahi hain.",
        "not found": "{bank}, {service}: PDF mein nahi mili. Iska matlab yeh nahi ke yeh free hai. Bank se pooch lein.",
        "no service": "Mere data mein yeh fee nahi mili. Iska matlab yeh nahi ke yeh free hai. Bank se pooch lein.",
        "account benefits": "Accounts ke profit rates mere data mein nahi hain.",
        "credit card basics": "Credit card ki basic maloomat (annual fee, markup, late payment, limit) abhi shamil nahi hain. Credit card ke liye sirf bahar istemal ki fees hain.",
        "out of scope": "Main sirf " + BANKS["ur"].replace(" ya ", " aur ") + " ki fees, accounts, bahar card se khareedari ke kharch aur banking rules ke bare mein bata sakta hoon.",
        "paypak": "{card} ({bank}) sirf PayPak wala card hai. Ho sakta hai yeh bahar na chale, is liye main total nahi deta. Bank se confirm kar lein.",
        "paypak fee": " PDF mein iski foreign purchase fee {fee} likhi hai (PDF page {page}).",
        "paypak warning": "Yeh sirf PayPak wala card hai. Ho sakta hai yeh bahar na chale. Bank se confirm kar lein.",
        "paypak total": "Yeh total sirf PayPak wale card ({cards}) ke liye nahi hai: ho sakta hai woh bahar na chale.",
        "no llm": "Yeh mere tools ka data hai, likhe hue jawab ke baghair:",
        "failed check": "Yeh mere tools ka data hai:",
        "valid": "Source: {source}. Fees ki muddat: {valid}.",
        "future": " Yeh list aaj abhi lagu nahi hui.",
        "where": "Transfer Pakistan ke andar hai, ya bahar ke mulk se ya bahar ke mulk ko?",
        "own fee": "In accounts ki apni alag fee hai: {names}.",
        "cases": "{bank}, {card}: {amount} ki khareedari ka extra kharcha is par depend karta hai: {unknown}.",
        "case": "- {case}: bank fee {fee} + bank fee par {tax} ({tax_rate}) {on_fee} + {advance} ({advance_rate}) {advance_amount} = {total}",
        "region changes": "Province se bank fee par tax badalta hai.",
        "filer changes": "Tax filer hone se payment par advance tax badalta hai.",
        "gap": "Exchange rate ka farq alag hai aur publish nahi hota.",
        "the region": "aap ka province", "the filer": "aap tax filer hain ya nahi", "and": " aur ", "or": " ya ",
        "no rule": "Is ke bare mein mujhe koi rule nahi mila. Fees oopar likhi hain.",
        "other rule": "Note: yeh rule bilkul usi cheez ke bare mein nahi jo aap ne poochi. Us ka apna rule mujhe nahi mila.",
        "other fee": "Note: list mein yeh nahi likha ke aap ki soorat mein yeh lagta hai ya nahi: {names}. Bank se pooch lein.",
        "copied": "PDF ka asal text:",
        "documents": "Documents, apni sharton ke saath. PDF ka asal text:",
        "searched": "Yeh text dekha gaya: {pages}.",
        "pages": "Pages: {pages}.",
        "other card": "koi aur card",
        "normal account": "aam account",
        "rates": "Rates: {rates}.",
        "no rules": "Is ke rules ka jaancha hua jawab mere paas nahi hai. Bank se pooch lein.",
        "left out": "Rules ka ek hissa shamil nahi kiya, kyunke woh meri jaanch mein pass nahi hua. Bank se pooch lein.",
        "condition": "PDF mein shart: {clauses}.",
        "word for word": "PDF mein lafz ba lafz yeh likha hai:",
        "missing": "PDF mein nahi mili",
        "not free": "\"PDF mein nahi mili\" ka matlab free nahi hai.",
        "tax extra": "Fees par tax alag hai, agar kuch aur na likha ho.",
        "mcb free": "MCB: free ka matlab Rs. 1 aur tax hai, siwaye jab SBP ne free karne ka hukm diya ho (PDF page 5).",
        "free at": "Free: {banks}.",
        "lowest": "Sab se kam: {banks}, {fee}.",
        "lowest rupees": "Rupay wali fees mein sab se kam: {banks}, {fee}.",
        "lowest total": "Rupay mein sab se kam total: {banks}, {fee}. In ka muqabla nahi kiya, kyunke rupay mein total nahi hai: {others}.",
        "lowest cost": "Sab se kam: {banks}, bank fee {fee}.",
        "own fees": "Kuch accounts ki apni fee hai: {names}.",
        "and more": "{names} aur {n} mazeed",
        "total for": "{amount} ka total, tax se pehle",
        "no total": "total nahi: {why}",
        "in dollars": "fee {currency} mein hai, bank exchange rate publish nahi karta",
        "bank fee": "Bank fee",
        "total case": "Extra kharcha: {case}",
        "comparison": "Banks ka muqabla",
        "purchase abroad": "Bahar ya foreign website par {amount} ki khareedari, {card} se",
        "cards title": "{bank} ki fee list mein {n} {kind} hain",
        "card column": "Card", "bank column": "Bank", "annual": "Annual fee", "issuance": "Issuance fee", "page column": "PDF page",
        "all have": "{what}, sab cards: {text}.",
        "all": "In sab ke liye: {text}",
        "free with": "Shart ke saath free, table dekhein: {banks}.",
        "special cards": "Sirf khaas accounts ke liye: {names}.",
        "column missing": "{what}: PDF mein nahi mili. Iska matlab yeh nahi ke yeh free hai.",
        "case head": "{bank}, {card}: {amount} ki khareedari ka extra kharcha:",
        "same fee": "card annual fee (issuance fee bhi yahi hai)",
        "only for": "{service}: yeh sirf {account} ki list mein hai: {fee} (PDF page {page}).",
    },
}


def say(language, key, **values):
    return TEXT[language][key].format(**values)


# ---------- short views of the tool results ----------

def _day(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _money(value, currency="PKR"):
    return f"{currency} {value:,}" if isinstance(value, int) else f"{currency} {value:,.2f}"


NOT_STATED = "SWIFT extra, amount not stated"  # begins the condition of a SWIFT fee that the PDF names without an amount (UBL)


def _condition(row):
    """The condition without the words that already are the fee"""
    return (row["condition_note"] or "").removeprefix(f"{NOT_STATED}. ") or None


def _fee(row):
    """The fee in words, from the fields of the database"""
    if row["status"] == "at_actual" and (row["condition_note"] or "").startswith(NOT_STATED):
        return NOT_STATED
    if row["status"] != "charged":
        return {"free": "free", "at_actual": "actual cost, the PDF gives no amount", "not_offered": "not offered by the bank",
                "not_found": "not given in the PDF. This does not mean it is free"}[row["status"]]
    parts = []
    if row["percent"] is not None:
        parts.append(f"{row['percent']}%")
    if row["fixed_amount"] is not None:
        parts.append(_money(row["fixed_amount"], row["currency"]))
    text = ", and ".join(parts)
    for field, word in (("min_amount", "minimum"), ("max_amount", "maximum")):
        if row[field] is not None:
            text += f"{', ' if text else ''}{word} {_money(row[field], row['currency'])}"
    return ("up to " if row["is_up_to"] else "") + (text or "charged, the PDF gives no amount")


def _tax(row):
    if row["status"] != "charged":
        return None
    note = row["tax_note"] or ""
    if "does not apply" in note:
        return "no tax"
    regions = re.match(r"\S+ is extra in (.+?), not in (.+?)\.(?: \(PDF|$)", note)  # the tax depends on the region
    if regions:
        return f"tax is extra in {regions[1]}, not in {regions[2]}"
    if row["tax_included"] is None:
        return "the PDF does not say if tax is included"
    return "tax is included" if row["tax_included"] else "tax is extra"


def _share_of_rent(row):
    """"10% of the yearly locker rent": a yearly percent alone does not say of what. None for all other fees."""
    if row["percent"] is None or row["period"] != "yearly":
        return None
    found = re.search(rf"{re.escape(str(row['percent']))}% of the [^,.:;]*\brent\b", row["condition_note"] or "")
    return found and found.group()


def _normal_locker(row, siblings):
    """A row that does not say its kind, next to rows for digital lockers of the same bank and service"""
    def says(r, what):
        return re.search(what, r["condition_note"] or "", re.I)
    return "locker" in row["service"] and not row["account_type"] and not says(row, "digital|normal") and any(
        says(s, "digital") and not s["account_type"] and s["service"] == row["service"] for s in siblings)


SIZES = {"small": r"small|\bchh?ot[aei]\b", "medium": r"medium|\bdarmiyan[aei]\b", "large": r"(?<!extra )(?<!extra-)large|\bba[rd]h?[ai]\b",
         "extra large": r"extra[ -]large", "cubicle": r"cubicle"}


def _sizes(text):
    if re.search(r"(?i)small to extra large", text):
        return set(SIZES) - {"cubicle"}
    return {size for size, word in SIZES.items() if re.search(f"(?i){word}", text)}


def of_size(result, question):
    """Only the lockers of the size that the customer names, and rows without a size. All rows if the bank has no locker of this size."""
    rows, asked = result.get("rows") or [], _sizes(question)
    if not asked or not rows or "locker" not in rows[0]["service"]:
        return result
    fits = [r for r in rows if _sizes(r["condition_note"] or "") & asked]
    left = [r for r in rows if r in fits or not _sizes(r["condition_note"] or "")] if fits else rows
    return {**result, "rows": left, "siblings": rows}


def _valid(rows):
    """{source, valid, future} for the last line of the answer"""
    if not rows:
        return {}
    first, last = rows[0]["valid_from"], rows[0]["valid_to"]
    return {"source": rows[0]["source"], "valid": f"{_day(first)} to {_day(last)}" if last else f"from {_day(first)}",
            "future": date.today().isoformat() < first}


def fee_view(result, also=()):
    """also = rows of other_rows that may be shown (never a special account that the customer did not name)"""
    rows, groups = [*result.get("rows", []), *also], {}
    siblings = result.get("siblings") or rows
    for r in rows:
        share = _share_of_rent(r)
        key = (r["service"], share or _fee(r), None if share else r["period"], _tax(r), _condition(r),
               r["account"] or r["account_type"] or ("normal fee, if there is no own fee or its condition is not met" if r in also else None), r["product_line"] if r["bank"] == "UBL" else None,
               r["pdf_page"], "normal locker (not digital)" if _normal_locker(r, siblings) else None)
        groups.setdefault(key, []).append(r)
    fees = []
    for (service, fee, period, tax, condition, account, line, page, kind), same in groups.items():
        cards = [f"{r['card']}" + (f" ({r['card_type']})" if r["card_type"] and r["card_type"] not in r["card"].lower() else "") for r in same if r["card"]]
        notes = "MCB: free means Rs. 1 plus tax, unless SBP has ordered it to be free (PDF page 5)" if MCB_FREE in same[0]["notes"] else None
        fees.append({k: v for k, v in {
            "service": service, "fee": fee, "charged": period.replace("_", " ") if period and period != "none" else None, "tax": tax,
            "cards": sorted(set(cards)), "kind": kind, "account": account and account.replace("_", " "), "banking": line, "condition": condition, "note": notes,
            "pdf_page": page}.items() if v})
    names = sorted({(r["account"] or r["account_type"]).replace("_", " ") for r in result.get("other_rows", []) if r["account_type"] and r not in also})
    return {k: v for k, v in {
        "tool": "fee_lookup", "bank": BANK_NAMES[result["bank"]], "message": result.get("message"), "fees": fees,
        "other_accounts_with_their_own_fee": names, "list": _valid(rows)}.items() if v}


def cost_view(result):
    if not result.get("parts"):  # no_total without a row, or no rate for the day
        return {"tool": "cost_calculator", "bank": BANK_NAMES.get(result.get("bank")), "message": result["message"],
                **({"cards_with_a_fee": result["cards_with_a_fee_row"][:MAX_CARDS]} if result.get("cards_with_a_fee_row") else {})}
    parts = []
    for p in result["parts"]:
        parts.append({k: v for k, v in {
            "part": p["part"], "rate": p["rate"], "amount": _money(p["amount"]) if p["amount"] is not None else None,
            "pdf_pages": p.get("pdf_pages"),
            "source": "stored tax rates, not in the PDF of the bank" if "tax" in p["part"] or "excise" in p["part"] else None}.items() if v})
    cards = [" ".join(filter(None, [name, "" if kind in name.lower() else f"({kind})", f"({line})" if result["bank"] == "UBL" else ""]))
             for kind, name, line in (c.split(" | ") for c in result["card"])]
    total = result["total"]
    return {k: v for k, v in {
        "tool": "cost_calculator", "bank": BANK_NAMES[result["bank"]], "card": cards if len(cards) < 5 else [*cards[:3], "and others with the same fee"], "purchase": _money(result["amount_pkr"]),
        "region": result["region"], "tax_status": result["filer"].replace("_", "-"), "parts": parts,
        "total_extra_cost_on_top_of_the_price": _money(total) if total is not None else "not known, one part has no amount",
        "total_is_a_maximum": result["total_is_maximum"],
        "notes": [n.replace("(MCB PDF page 5)", "(PDF page 5)") for n in result["notes"] if not n.startswith(("This total does not apply to a PayPak", "The bank's list of fees", "Condition of "))],
        "list": _valid(result["fee_rows"]), "paypak": result["paypak_only_cards"]}.items() if v}


def paypak_text(result, language):
    """The whole answer for a PayPak-only card abroad: no total, and the fee of the PDF if there is one"""
    text = say(language, "paypak", card=", ".join(result["card"]), bank=BANK_NAMES[result["bank"]])
    for r in result["paypak_fee"]:
        if r["pdf_page"]:
            text += say(language, "paypak fee", fee='"Nil"' if r["status"] == "free" else _fee(r), page=r["pdf_page"])
    return "\n".join(filter(None, [text, last_line([{"list": _valid(result["paypak_fee"])}], language)]))


def one_line(view, language):
    """A fee that differs by the size of the locker, on one line: "Small PKR 16,000; Medium PKR 20,000". For the other option next to the one that was asked."""
    found = [re.match(r"(?s)([\w ]+?) locker, (.+)", f.get("condition", "")) for f in view["fees"]]
    if len(found) < 2 or not all(found) or len({(m[2], f.get("charged"), f.get("tax"), f.get("pdf_page")) for m, f in zip(found, view["fees"])}) > 1:
        return view
    rest = found[0][2]
    return {**view, "fees": [{**view["fees"][0], "fee": "; ".join(f"{m[1]} {f['fee']}" for m, f in zip(found, view["fees"])), "condition": rest[:1].upper() + rest[1:]}]}


BULLET = r"\s*(?:[•\-–*]|\(?(?:[ivx]+|[a-z])[.)])\s"


def _cut(line):
    return [s for s in re.split(r"(?<=[a-z)]\.)\s+(?=[A-Z])", line.strip()) if s]


def sentences(text):
    """The lines of a chunk, and long lines cut at the end of a sentence. Not one character is changed."""
    return [s for line in text.split("\n") for s in _cut(line)]


def rules_view(result, first=1):
    """The chunks, with a number for each sentence: the LLM names the numbers that it used, the program copies the sentences.
    first = the first number, so that two views do not use the same one"""
    texts = []
    for c in result["chunks"]:
        lines = sentences(c["text"])
        texts.append({"document": c["document"], "pdf_page": c["pdf_page"], **({"to_page": c["pdf_page_end"]} if c["pdf_page_end"] not in (None, c["pdf_page"]) else {}),
                      "section": c["section"], "role": c["role"], "sentences": {f"S{n}": s for n, s in enumerate(lines, first)},
                      "line_of": [n for n, line in enumerate(c["text"].split("\n")) for _ in _cut(line)]})
        first += len(lines)
    return {"tool": "regs_search", "bank": BANK_NAMES[result["bank"]], "texts": texts}


def count_sentences(views):
    return sum(len(t["sentences"]) for v in views for t in v.get("texts", []))


def _page(text):
    return f"{text['pdf_page']}-{text['to_page']}" if text.get("to_page") else str(text["pdf_page"])


PAPERS = "<documents>"  # stands for the list of documents until all parts are read
MARK = r"\s*[\[(【]\s*(?:[SC]\d+|NONE)(?:\s*(?:,|;|-|–|and|&)?\s*[SC]?\d+)*\s*[\])】]"
STANDING = r"(?i)\b(annual|yearly|monthly|deposit|subscription|membership)\b"  # services that are paid anyway, not because something happened
WORD_FILLERS = set("fee charge cost price amount the a an of for if when is my your to at in on with and or bank pay paid payment customer how much what "
                   "happen happens case after yearly per hbl ubl mcb allied meezan".split())


def with_ids(views):
    """The views with an id for each cost (C1 ...). Rule sentences have theirs already (S1 ...)."""
    costs = [v for v in views if v["tool"] == "cost_calculator"]
    return [{"id": f"C{costs.index(v) + 1}", **v} if v in costs else v for v in views]


def _sources_of(views):
    """{id: PDF page or ""}"""
    found = {s: _page(t) for v in views for t in v.get("texts", []) for s in t["sentences"]}
    return found | {v["id"]: "" for v in views if v["tool"] == "cost_calculator"}


def read_parts(text):
    """The answer LLM returns {"parts": [...]}. ValueError if it can not be used."""
    d = json.loads(text[text.find("{"):text.rfind("}") + 1])
    parts = [p for p in d["parts"] if isinstance(p, dict) and isinstance(p.get("text"), str) and p["text"].strip()] if isinstance(d.get("parts"), list) else []
    if not parts:
        raise ValueError("no parts")
    # who asks for documents does not get a list of the names, dates and addresses that a form asks for
    parts = [p for p in parts if not (p.get("asked_kind") == "document" and p.get("source_kind") == "information")] or parts
    return [{"text": p["text"].strip(), "asked": str(p.get("asked") or ""), "happened": str(p.get("happened") or ""),
             "document": p.get("asked_kind") == "document", "fee": p.get("asked_kind") == "fee",
             "match": p.get("match") if p.get("match") in ("same", "other", "none") else "other",
             "sources": [s.strip(" []") for s in p.get("sources") or [] if isinstance(s, str)]} for p in parts]


# ---------- the fees: the program writes them, all of them and in full ----------

URDU_WORDS = {"the PDF does not say if tax is included": "PDF mein nahi likha ke tax shamil hai ya nahi",  # before "tax is included"
              "minimum": "kam az kam", "maximum": "zyada se zyada", "no tax": "tax nahi", "normal locker (not digital)": "aam locker (digital nahi)", "tax is included": "tax shamil hai", "tax is extra": "tax alag hai",
              "normal fee, if there is no own fee or its condition is not met": "aam fee, agar apni fee nahi ya us ki shart poori nahi",
              "not given in the PDF. This does not mean it is free": "PDF mein nahi di gayi. Iska matlab yeh nahi ke yeh free hai"}


def _in_language(text, language):
    if text and language == "ur":
        text = re.sub(r"tax is extra in (.+), not in (.+)$", lambda m: f"tax {m[1]} mein alag hai, {m[2]} mein nahi".replace(" and ", " aur "), text)
        for english, urdu in URDU_WORDS.items():
            text = re.sub(re.escape(english), urdu, text, flags=re.I)
    return text


def fee_row(f, language):
    """One fee in full, as the cells of a table. The condition stays in the words of the list."""
    who = "; ".join(filter(None, [", ".join(f.get("cards", [])), f.get("kind", "").capitalize(), f.get("account"), f.get("banking")]))
    return {"who": _in_language(who, language) or None, "fee": _in_language(f["fee"], language), "charged": _in_language(f.get("charged"), language),
            "tax": _in_language(f.get("tax"), language), "condition": f.get("condition"), "pdf_page": f.get("pdf_page"), "note": f.get("note")}


def with_page(text, note, page):
    """The words, then the note and the page. If the note ends with a page of its own, the page of the fee stands before the note: "(PDF page 14). Only
    with ... (PDF page 16)". The same page is only said once."""
    note, own = (note or "").rstrip("."), f"(PDF page {page})" if page else ""
    if own and note.endswith(own):
        own = ""
    if own and text and re.search(r"\(PDF page [\d, ]+\)$", note):
        return f"{text} {own}. {note}"
    return " ".join(filter(None, [". ".join(filter(None, [text, note])), own]))


def _fee_line(f, language):
    """The same as one line of text"""
    row = fee_row(f, language)
    text = (f"{row['who']}: " if row["who"] else "") + ", ".join(filter(None, [row["fee"], row["charged"], row["tax"]]))
    text = with_page(text, row["condition"], row["pdf_page"])
    return f"- {text}" + (f". {row['note']}" if row["note"] else "")


def names_event(event, view, question):
    """True if the name or a condition of these fees says that they are for what happened ("paid late", "key lost"). The subject alone (locker ...)
    says nothing: see subjects."""
    service = view["fees"][0]["service"]
    named = {w[:4] for w in words(" ".join([service, *(f.get("condition", "") for f in view["fees"])]))}
    # the LLM can put the name of the fee into what happened: such a word only counts if the customer said it
    borrowed = {w[:4] for w in words(service)} - {w[:4] for w in words(question)}
    stems = {w[:4] for w in set(words(event)) - WORD_FILLERS - set(subjects())} - borrowed
    return not stems or bool(stems & named)


def not_named(happened, view, question):
    """True if something happened, and the list does not say that these fees are for it. Then the customer must know that. Never for a fee that is
    paid anyway (yearly fee, deposit)."""
    return bool(happened) and not re.search(STANDING, view["fees"][0]["service"]) and not any(names_event(e, view, question) for e in happened)


def fees_text(views, language):
    """All fees of these views. A view with not_named gets the note."""
    out, notes = [], []
    for v in views:
        if v.get("message"):
            out.append(v["message"])
        if v.get("fees"):
            out += [f"{v['bank']}, {v['fees'][0]['service']}:", *(_fee_line(f, language) for f in v["fees"])]
        if v.get("other_accounts_with_their_own_fee"):
            names = v["other_accounts_with_their_own_fee"]
            shown = ", ".join(names[:MAX_ACCOUNTS])
            out.append(say(language, "own fee", names=say(language, "and more", names=shown, n=len(names) - MAX_ACCOUNTS) if len(names) > MAX_ACCOUNTS else shown))
        if v.get("not_named"):
            notes.append(v["fees"][0]["service"])
    return "\n".join(out + ([say(language, "other fee", names="; ".join(notes))] if notes else []))


def fee_tables(views, language):
    """The same fees as fees_text, as tables: one for each service"""
    return [{"bank": v["bank"], "service": v["fees"][0]["service"] if v.get("fees") else None, "message": v.get("message"),
             "rows": [fee_row(f, language) for f in v.get("fees", [])], "other_accounts": v.get("other_accounts_with_their_own_fee", []),
             "not_named": bool(v.get("not_named"))} for v in views]


def cost_table(view, language):
    """The parts of one cost, as a table. None if there is no total."""
    if not view.get("parts"):
        return None
    return {"bank": view["bank"], "card": view["card"], "purchase": view["purchase"], "region": view["region"], "tax_status": view["tax_status"],
            "rows": [{"part": p["part"], "rate": _in_language(str(p["rate"]), language), "amount": p.get("amount"), "pdf_pages": p.get("pdf_pages") or []} for p in view["parts"]],
            "total": view["total_extra_cost_on_top_of_the_price"], "is_maximum": bool(view.get("total_is_a_maximum"))}


def cases_table(cases, label=None):
    """The same cases as cases_text, as a table. The names of the taxes can differ from case to case. label = the card, if the customer did not say which"""
    rows = []
    for places, result in cases:
        fee, on_fee, advance = result["parts"][:3]
        rows.append({"places": list(places), "tax_status": result["filer"].replace("_", "-"), "bank_fee": _money(fee["amount"]), "tax": on_fee["part"].removesuffix(" on the bank fee"),
                     "tax_rate": on_fee["rate"], "tax_amount": _money(on_fee["amount"]), "advance": advance["part"].removesuffix(" on the payment"), "advance_rate": advance["rate"],
                     "advance_amount": _money(advance["amount"]), "total": _money(result["total"])})
    fee, first = cases[0][1]["parts"][0], cost_view(cases[0][1])
    return {"bank": first["bank"], "card": [label] if label else first["card"], "purchase": first["purchase"], "fee_rate": fee["rate"], "pdf_pages": fee["pdf_pages"], "rows": rows}


def cases_text(cases, unknown, language, label=None):
    """(the cost for each case, lines that can be the same for all cards, the source line). cases = [(provinces, result)], one for each province and tax status that we do not know.
    label = the card, if the customer did not say which"""
    first = cost_view(cases[0][1])
    out = [say(language, "cases" if unknown else "case head", bank=first["bank"], card=label or ", ".join(first["card"]), amount=first["purchase"],
               unknown=say(language, "and").join(say(language, "the region" if u == "region" else "the filer") for u in unknown))]
    for places, result in cases:
        fee, on_fee, advance = result["parts"][:3]
        out.append(say(language, "case", case=", ".join([say(language, "or").join(filter(None, [", ".join(places[:-1]), places[-1]])), result["filer"].replace("_", "-")]), fee=_money(fee["amount"]),
                       tax=on_fee["part"].removesuffix(" on the bank fee"), tax_rate=on_fee["rate"], on_fee=_money(on_fee["amount"]),
                       advance=advance["part"].removesuffix(" on the payment"), advance_rate=advance["rate"], advance_amount=_money(advance["amount"]),
                       total=_money(result["total"])))
    fee = cases[0][1]["parts"][0]
    out.append(f"Bank fee: {fee['rate']} (PDF page {', '.join(map(str, fee['pdf_pages']))}).")
    last = [say(language, "region changes")] * ("region" in unknown) + [say(language, "filer changes")] * ("filer or non-filer" in unknown)
    return "\n".join(out), [*last, say(language, "gap"), *(f"- {n}" for n in first.get("notes", []))], last_line([first], language)


# ---------- the rules and the cost: the LLM writes, the program checks ----------

def _tells_it(happened, text):
    """A rule has a word of what happened to the customer. The subject (locker ...) alone is not enough."""
    stems = {w[:4] for w in set(words(happened)) - WORD_FILLERS - set(subjects())}
    return not stems or bool(stems & {w[:4] for w in words(text)})


CONDITION = r"(?i)\b(?:in case|if|unless|provided that|only (?:if|for|in|when|on)|for non-\w+)\b(?:[^,.;:()]|[.,](?=\S)|(?<=Rs)\.)*"
CONDITION_FILLERS = set("in case if unless provided that only for when on of the a an is are be been has have it its any and or to by with not non applicable".split())
URDU_CONDITION = r"(?i)\b(agar|sirf|jab|if|only|unless|baghair|soorat|surat|bashart\w*|shart)\b"


def left_out(text, sentences, language):
    """The conditions of these sentences that the text does not tell. A text in Roman Urdu has other words, so there a word like "agar" is enough."""
    told, out = {w[:4] for w in words(text)}, []
    for clause in [c.strip() for s in sentences for c in re.findall(CONDITION, s)]:
        stems = {w[:4] for w in set(words(clause)) - CONDITION_FILLERS}
        if stems and len(stems & told) * 2 < len(stems) and not (language == "ur" and re.search(URDU_CONDITION, text)):
            out.append(clause)
    return list(dict.fromkeys(out))


ALLOWS_ONE = r"(?i)\bonly\b|\bshall not\b|\bnot allowed\b"
SAYS_NO = r"(?i)\b(?:not|cannot|can't|no|nahi|nahin|nhi)\b"


def _settles(text, ids, views):
    """The LLM says no, because the table of SBP allows only one thing for this account ("PKR only"): that is about the question, although the rule does
    not name what the customer asked for. The program only gives the LLM the rows of the account types that the customer names."""
    rows = [line for v in views for t in v.get("texts", []) if re.match(r"(?i)Annex - D > (?!.*note)", t["section"]) and t["role"] == "hit" for s, line in t["sentences"].items() if s in ids]
    return bool(re.search(SAYS_NO, text)) and any(re.search(ALLOWS_ONE, line) for line in rows)


def written(parts, views, language, fees_printed=False, happened=()):
    """(the answer, the ids used, what is wrong or None). The program writes the PDF pages, and says so when a rule is not about exactly what was asked.
    A rule that only holds in another case ("in case ...") than what happened to the customer is copied, because the LLM can tell it as the customer's own case. A condition that the
    LLM left out is added. happened = what the router LLM found, for a part that does not say it"""
    known = _sources_of(views)
    rules = {s: line for v in views for t in v.get("texts", []) for s, line in t["sentences"].items()}
    lines, used, notes, papers = [], [], [], []
    for part in parts:
        if fees_printed and part["fee"] and part["match"] == "none":
            continue  # "I did not find the fee", below the fees that the program has printed
        text = tidy(re.sub(MARK, "", part["text"]), views)
        if fees_printed and part["match"] == "none":  # "I found no information" below these fees contradicts them: only a rule is missing
            text = say(language, "no rule")
        unknown = [s for s in part["sources"] if s not in known]
        if unknown:
            return text, [], f"source {unknown[0]} does not exist"
        ids = part["sources"] if part["match"] != "none" else []
        if not ids and part["match"] != "none" and re.search(r"\d", text):
            return text, [], "no source is named"
        near = part["match"] == "other" and bool(ids) and not _settles(text, ids, views)
        if part["document"] and any(s in rules for s in ids):  # the LLM only chooses the documents: its own words could lose a condition
            text = PAPERS
            papers += [s for s in ids if s in rules]
        else:
            cited = [rules[s] for s in ids if s in rules]
            events = [part["happened"]] if part["happened"] else []
            if not events and re.search(CONDITION, " ".join(cited)) and set(words(" ".join(cited))) & set(subjects()):
                events = happened  # a rule about the same subject (locker ...) that only holds in one case
            if cited and events and re.search(CONDITION, " ".join(cited)) and not any(_tells_it(e, " ".join(cited)) for e in events):
                text = "\n".join([say(language, "word for word"), *sources(ids, views, language).split("\n")[1:]])
                if text not in lines:
                    lines.append(text)
                    notes.append(True)
                continue
            used += ids
            clauses = left_out(text, cited, language)
            pages = list(dict.fromkeys(known[s] for s in ids if known[s]))
            if pages:
                text = re.sub(r"\s*\((?:PDF )?pages? [^)]*\)", "", text).rstrip()
                text = f"{text.rstrip('.')} (PDF page {', '.join(pages)})."
            if clauses:
                text += " " + say(language, "condition", clauses="; ".join(f'"{c}"' for c in clauses))
        if text in lines and text != PAPERS:  # the same "I did not find it" for two questions
            continue
        notes.append(near)
        lines.append(text)
    listed = [n for n, line in enumerate(lines) if line == PAPERS]
    if listed:  # all documents in one list, with a note only if none of them is exactly what was asked
        lines[listed[0]] = documents(papers, views, language)
        notes[listed[0]] = all(notes[n] for n in listed)
        lines, notes = ([v for n, v in enumerate(values) if n not in listed[1:]] for values in (lines, notes))
    out = []
    for n, line in enumerate(lines):  # one note after a row of parts that need it
        out += [line] + ([say(language, "other rule")] if notes[n] and not (notes + [False])[n + 1] else [])
    return "\n".join(out), list(dict.fromkeys(used)), None


def checked(parts, views, language, question, fees_printed=False, happened=()):
    """(the answer, the ids used, log lines). If something is wrong, only that is taken out: the cost then comes from the tools, and each rule
    stands or falls alone. A text that was only found is never shown, because nobody has checked that it answers the question."""
    def look(some, seen):
        text, used, wrong = written(some, seen, language, fees_printed, happened)
        return text, used, wrong or (problem(text, seen, question) if text else None)
    log = []
    if parts:
        text, used, wrong = look(parts, views)
        if not wrong:
            return text, used, []
        log = [f"check: {wrong}"]
    costs, rules = ([v for v in views if (v["tool"] == "regs_search") == is_rule] for is_rule in (False, True))
    of_cost = [p for p in parts or [] if any(s.startswith("C") for s in p["sources"])]
    out, used = [], []
    if costs:
        text, used, wrong = look(of_cost, costs) if of_cost else ("", [], "no part")
        out.append(plainly(costs, language, "failed check" if parts else "no llm") if wrong else text)
    if rules:
        others = [p for p in parts or [] if p not in of_cost]
        good = [p for p in others if not look([p], rules)[2]]
        if any(p["match"] != "none" for p in good):
            text, more, _ = look(good, rules)
            out += [text] + [say(language, "left out")] * (len(good) < len(others))
            used = [*used, *more]
        else:
            out.append(say(language, "no rules"))
    return "\n".join(out), used, log


def _above(lines, n):
    """The line that begins the list of line n, or None"""
    above = n - 1
    while above >= 0 and re.match(BULLET, lines[above]) and not lines[above].endswith(":"):
        above -= 1
    return above if above >= 0 and re.match(BULLET, lines[n]) and (lines[above].endswith(":") or len(lines[above]) < 40) else None


def _list_below(lines, n):
    end = n + 1
    while end < len(lines) and re.match(BULLET, lines[end]) and not lines[end].endswith(":"):
        end += 1
    return range(n + 1, end)


def documents(used, views, language):
    """The documents as a list, copied from the chunks, so that no condition is lost. With each chosen line come: the rest of its line, the line
    above its list, all choices of "any of the following", and the footnotes that it points to (\u00b2 is the line that begins with "2 ")."""
    out, page = [say(language, "documents")], None
    small = str.maketrans("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079", "0123456789")
    for t in [t for v in views for t in v.get("texts", [])]:
        lines, line_of = list(t["sentences"].values()), t["line_of"]
        todo, wanted = [n for n, mark in enumerate(t["sentences"]) if mark in used], set()
        while todo:
            n = todo.pop()
            if n in wanted:
                continue
            wanted.add(n)
            todo += [i for i, line in enumerate(line_of) if line == line_of[n]]
            above = _above(lines, n)
            if above is not None:
                todo.append(above)
            if re.search(r"(?i)\b(any|one)\b.*\bof the following\b.*:$", lines[n]):
                todo += _list_below(lines, n)
            for mark in re.findall("[\u2070\u00b9\u00b2\u00b3\u2074-\u2079]+", lines[n]):
                todo += [i for i, line in enumerate(lines) if line.startswith(mark.translate(small) + " ")]
        if wanted:
            head = f"{t['document']}, PDF page {_page(t)}:"
            out += [head] if head != page else []
            page, before = head, None
            for n in sorted(wanted):
                if before is not None and line_of[n] == line_of[before]:
                    out[-1] += " " + lines[n]
                else:
                    above = _above(lines, n)
                    out.append(("  " if above in wanted else "") + "- " + re.sub(r"^\s*[\u2022\-\u2013*]\s+", "", lines[n]))
                before = n
    return "\n".join(out)


def source_list(used, views):
    """[{document, pdf_page, text}]: the sentences that the answer is based on, copied from the chunks. A line of a list comes with the line above the list."""
    out = []
    for t in [t for v in views for t in v.get("texts", [])]:
        lines, wanted = list(t["sentences"].items()), set()
        for n, (mark, line) in enumerate(lines):
            if mark not in used:
                continue
            wanted.add(n)
            above = _above([s for _, s in lines], n)
            if above is not None:
                wanted.add(above)
        if wanted:
            parts, last = "", None
            for n in sorted(wanted):
                parts += ("" if last is None else " " if n == last + 1 else " [...] ") + lines[n][1]
                last = n
            out.append({"document": t["document"], "pdf_page": _page(t), "text": parts})
    return out


def sources(used, views, language):
    out = [f"- {s['document']}, PDF page {s['pdf_page']}: \"{s['text']}\"" for s in source_list(used, views)]
    return "\n".join([say(language, "copied"), *out]) if out else ""


@lru_cache(maxsize=1)
def subjects():
    """{word: services}: words with which 3 or more service names begin, if not more than 6 services have the word, or if nearly all of them begin
    with it (locker, Raast ...). Not "card" or "cheque": these are too wide."""
    names = {r["service_name"]: words(r["service_name"]) for r in ask("select distinct service_name from public.v_fee")}
    firsts = {n[0] for n in names.values()}
    return {w: [name for name, has in names.items() if w in has] for w in firsts
            if (begin := sum(n[0] == w for n in names.values())) >= 3 and ((has := sum(w in n for n in names.values())) <= 6 or has - begin <= 1)}


def for_llm(view):
    """Without the parts that the program writes or needs itself"""
    view = {k: v for k, v in view.items() if k not in ("list", "paypak")}
    return view | {"texts": [{k: v for k, v in t.items() if k != "line_of"} for t in view["texts"]]} if view.get("texts") else view


def fit(views):
    """The views with at most MAX_TEXT characters of rule texts. The neighbors go first, then the last hits. Each view keeps its best hit."""
    room, keep = MAX_TEXT, set()
    ranked = [(t["role"] != "hit", n, t) for v in views for n, t in enumerate(v.get("texts", []))]
    for _, n, t in sorted(ranked, key=lambda r: r[:2]):
        size = sum(len(s) + 12 for s in t["sentences"].values()) + len(t["section"]) + 150
        if size <= room or n == 0:
            keep.add(id(t))
            room -= size
    return [{**v, "texts": [t for t in v["texts"] if id(t) in keep]} if v.get("texts") else v for v in views]


def rates_line(views, language):
    """The rate of each part of the cost. The program writes them, because the LLM can leave them out."""
    lines = []
    for v in [v for v in views if v["tool"] == "cost_calculator" and v.get("parts")]:
        rates = "; ".join(f"{p['part']} {p['rate']}" + (f" (PDF page {', '.join(map(str, p['pdf_pages']))})" if p.get("pdf_pages") else "")
                          for p in v["parts"] if re.search(r"\d", str(p.get("rate"))))
        if language == "ur":
            rates = rates.replace("minimum", URDU_WORDS["minimum"])
        lines += [say(language, "rates", rates=rates)] if rates else []
    return "\n".join(lines)


def last_line(views, language):
    """What the program always writes itself: the PayPak line of a total, the source and the period of the fees"""
    lines = []
    for v in views:
        if v.get("paypak"):
            lines.append(say(language, "paypak total", cards=", ".join(v["paypak"])))
        if v.get("list"):
            line = say(language, "valid", **{k: v["list"][k] for k in ("source", "valid")}) + (say(language, "future") if v["list"]["future"] else "")
            if line not in lines:
                lines.append(line)
    return "\n".join(lines)


def plainly(views, language, why):
    """The cost as text, without an LLM"""
    out = [say(language, why)]
    for v in views:
        out.append(f"{v['bank'] or ''}{': ' + ', '.join(v['card']) if v.get('card') else ''}")
        if v.get("message"):
            out.append(v["message"])
        for p in v.get("parts", []):
            pages = f" (PDF page {', '.join(map(str, p['pdf_pages']))})" if p.get("pdf_pages") else ""
            out.append(f"- {p['part']}, {p['rate']}" + (f": {p['amount']}" if p.get("amount") else "") + pages)
        if v.get("total_extra_cost_on_top_of_the_price"):
            most = " (maximum)" if v.get("total_is_a_maximum") else ""
            out.append(f"Purchase {v['purchase']}, {v['region']}, {v['tax_status']}. Total extra cost: {v['total_extra_cost_on_top_of_the_price']}{most}")
        out += [f"- {n}" for n in v.get("notes", [])] + [f"- {c}" for c in v.get("cards_with_a_fee", [])]
    return "\n".join(filter(None, out))


def tidy(answer, views):
    """Plain spaces and dashes, no stars for bold text. "The PDF does not mention it" becomes "I did not find it", because the LLM only
    sees a part of the PDF. A tax rate does not come from the PDF of the bank, so a page next to it is taken out"""
    answer = re.sub("[\u202f\u00a0\u2009]", " ", answer).replace("\u2011", "-").replace("**", "")
    answer = re.sub(r"(?i)\bthe (?:provided |given |bank's )?(?:fee )?(?:PDFs?|lists?|results?|sources?|documents?|texts?) (?:does|do) not (?:specify|mention|contain|list|provide|include)\b",
                    "I did not find", answer)
    answer = re.sub(r"(?i)\bPDF (?:mein|me) (?:maujood|mojood|mention(?:ed)?|diya gaya) nahi(?: hai)?", "mujhe nahi mila", answer)
    if not any(v.get("parts") for v in views):
        return answer
    return "\n".join(re.sub(r"\s*\((?:PDF )?pages? [\d, and]+\)", "", line) if re.search(r"(?i)236Y|sales tax|excise|\bFED\b", line)
                     and not re.search(r"(?i)bank fee[^.\n]*page[^.\n]*tax", line) else line for line in answer.split("\n"))


# ---------- the check: every number of the answer must come from the tools ----------

NUMBER = r"\d[\d,]*(?:\.\d+)?"
SMALL = {w: n for n, w in enumerate("one two three four five six seven eight nine ten eleven twelve".split(), 1)}
BIG = {"hundred", "thousand", "lakh", "lac", "million", "crore", "hazar", "hazaar", "sau"}
FREE = r"(?i)\b(free|muft|nil|no (?:fee|charge|cost)|zero)\b"
NOT = r"(?i)\b(not|no data|nahi|nahin|n't|without|agar|if|only|sirf|unless)\b|n't"


TIMES = {"k": 1000, "thousand": 1000, "hazar": 1000, "hazaar": 1000, "hundred": 100, "sau": 100, "lakh": 10 ** 5, "lac": 10 ** 5, "m": 10 ** 6, "million": 10 ** 6, "crore": 10 ** 7}
SCALED = rf"({NUMBER})\s*(?:\b|(?<=\d))(M|[kK]|(?i:thousand|hazaa?r|hundred|sau|lakh|lac|million|crore)(?=s?\b))(?:s\b|\b)"


def in_digits(text):
    """1.00 M, 1 million and 10 lakh become 1000000. "300,000/M" is not such a number: there it means a month."""
    def full(m):
        value = Decimal(m[1].replace(",", "")) * TIMES[m[2].lower()]
        return f"{value.quantize(Decimal(1)) if value == value.to_integral() else value.normalize():f} "
    return re.sub(SCALED, full, text)


def numbers(text):
    return {Decimal(n.replace(",", "")) for n in re.findall(NUMBER, text)}


def _collect(value, pages, others, key=""):
    if isinstance(value, dict):
        for k, v in value.items():
            _collect(v, pages, others, k)
    elif isinstance(value, list):
        for v in value:
            _collect(v, pages, others, key)
    elif isinstance(value, str):
        value = in_digits(value)
        pages |= {Decimal(n) for n in re.findall(r"(?i)pages? (\d+)", value)}
        others |= numbers(re.sub(r"(?i)pages? \d+", "", value)) | {Decimal(SMALL[w]) for w in words(value) if w in SMALL}
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        (pages if "page" in key else others).add(Decimal(str(value)))


def problem(answer, views, question):
    """None, or why the answer must not be shown"""
    pages, amounts = set(), set()
    fees = [for_llm(view) for view in views]
    _collect(fees, pages, amounts)
    dates = numbers(" ".join(f"{v['list']['source']} {v['list']['valid']}" for v in views if v.get("list")))
    text = re.sub(r"(?m)^\s*(?:[-*]\s*)?\d+[.)]\s", "", answer)  # numbers of a list
    text = re.sub(r"(?<=\d)[\u202f\u00a0\u2009](?=\d{3}(?!\d))", "", text)  # 10 000
    text = in_digits(text.replace("\u202f", " ").replace("\u00a0", " ").replace("\u2011", "-"))
    question = f"{question} {in_digits(question)}"

    said_pages = r"(?i)\b(?:pages?|safh[ae]|p\.)\s*(?:no\.?\s*|number\s*)?\**(\d+(?:\s*(?:,|and|aur|&|-|–|to)\s*\d+(?![\d,.]*\d*\s*(?:%|rup)))*)"
    for found in re.findall(said_pages, text):
        wrong = {Decimal(n) for n in re.findall(r"\d+", found)} - pages
        if wrong:
            return f"page {min(wrong)} is not in the tool results"
    text = re.sub(said_pages, " ", text)
    money = {Decimal(n.replace(",", "")) for m in re.findall(
        rf"(?i)(?:rs\.?|pkr|usd|us\$|\$|eur|gbp|rupees?)\s*\**\s*({NUMBER})|({NUMBER})\s*\**\s*(?:%|percent|fee?sad|rupees|rupay|rupaye|rupaiy|pkr|usd|/-)", text)
        for n in m if n}
    if money - amounts:
        return f"amount {min(money - amounts)} is not in the tool results"
    rest = numbers(text) - amounts - dates - numbers(question) - pages
    if rest:
        return f"number {min(rest)} is not in the tool results"
    known = set(words(str(fees))) | set(words(question))
    if BIG & set(words(text)) - known:
        return "an amount is written in words"
    for view in views:
        total = view.get("total_extra_cost_on_top_of_the_price", "")
        if numbers(total) - numbers(text):
            return "the total is missing"
    if not re.search(FREE + r"|pays nothing|waive|exempt", re.sub(r"does not mean it is free", "", str(fees))):
        for sentence in re.split(r"(?<=[.!?])\s|\n", text):
            if re.search(FREE, sentence) and not re.search(NOT, sentence):
                return "it says free, the tools do not"
    return None


def pages_line(answer, views, language):
    """The pages that the LLM left out"""
    if re.search(r"(?i)\b(page|pages|safha|safhe|p\.)\s*\**\d", answer):
        return ""
    seen = {}
    for v in views:
        for t in v.get("texts", []):
            if t["role"] == "hit":
                seen.setdefault(t["document"], set()).add(t["pdf_page"])
        for p in v.get("parts", []):
            for page in p.get("pdf_pages", []):
                seen.setdefault(v["list"]["source"], set()).add(page)
    text = "; ".join(f"{doc}, PDF page {', '.join(str(p) for p in sorted(filter(None, pages)))}" for doc, pages in seen.items() if any(pages))
    return say(language, "searched" if all(v["tool"] == "regs_search" for v in views) else "pages", pages=text) if text else ""
