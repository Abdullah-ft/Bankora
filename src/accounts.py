"""Answers about accounts: which there are, who can open them, deposit, monthly charge, what is free, limits. The program writes them from the view
v_account_fact, without an LLM: the router LLM only reads the question.

Three things that are not known are never mixed: "not found" (the PDF or the page does not say it), "not checked" (the site refused access) and "not
stated for this account". None of them means free, zero or no. No account is called the best one, and the program never says that a bank does not have an account."""
import difflib
import re

import compare
from answers import BANK_NAMES, _day, _valid, say
from db import ask
from tools.common import FEES, find_bank, show, words

TYPE_NOTE = "Page 12 has this account only in"  # a condition of the data that is about the type of the account
MAX_FULL, MAX_TABLE, MAX_ITEMS = 3, 14, 4  # accounts that are told in full; accounts in one table; free services in a cell or an overview
TOPICS = ("list", "who", "open", "charge", "free", "limit", "type", "costs")
CHARGES = {"account service charge", "monthly fee for account benefits"}
NAMED = "name"

GROUPS = {"women": r"\bwom[ae]n|\bfemales?\b|\blad(y|ies)\b|khawateen|\baurat|khatoon", "senior citizens": r"\bseniors?\b|elderly|\bold(er)? (people|persons?|age)|buzurg",
          "youth and minors": r"\byouth|\byoung|\bminors?\b|\bchild|\bkids?\b|\bteen|\bbach(ch)?(a|e|on|ay|i)\b|nojawan", "students": r"\bstudents?\b|\btalib",
          "pensioners": r"\bpension", "freelancers": r"freelanc"}
TYPES = {"asaan": r"\ba+sa+n\b", "salary": r"\bsalar|\bpayroll|\btan?khwah?", "basic banking": r"\bbasic banking", "current": r"\bcurrent\b", "saving": r"\bsavings?\b|\bbachat\b|\bpls\b"}
SAYS_ACCOUNT = r"(?i)\baccounts?\b|\bacc?t?\b|\bkhat[aeo]n?\b"
ASKS = {
    "who": r"\bwho (can|may|is allowed|is it for)\b|eligib|\bkis (ke liye|k liye)\b|\bka?un (log )?(khol|khul)|\bkon (log )?(khol|khul)|\bage limit\b",
    "open": r"\b(opening|initial|first) (deposit|balance|amount)|\bmin(imum|\.)? ?(balance|deposit|amount)|\bkam (se|az) kam (balance|deposit)|\bdeposit\b.*\bopen|\bopen\w*\b.*\bdeposit|\bkhol\w*\b.*\b(paise|rupay|deposit|balance)\b",
    "charge": r"\b(monthly|mahana|maintenance|service)( service| maintenance)? (charges?|fees?)|\bper month\b",
    "free": r"\bfree\b|\bmuft\b|\bbenefits?\b|\bperks?\b|\bfaid[ae]y?\b", "limit": r"\blimits?\b|\bmaximum balance|\bhighest balance",
    "type": r"\bwhich type\b|\bwhat type\b|\bwhat kind\b|\bcurrent or saving\b|\bcurrent ya saving\b|\btype of\b|\bkis (type|qisam)\b",
    "list": r"\bcompar\w*\b[^?.]*\baccounts?\b|\bmuqabl\w*|\b(which|what|list|show|kaun ?s[aei]|kon ?s[aei]|kitn[aei]|how many)\b[^?.]*\b(accounts?|khat[ae])\b|\b(does|do|has|have|offers?|is there|are there|any|koi)\b[^?.]*\b(accounts?|khat[ae])\b",
}
# "What is free with ...": not one service whose name the customer says
ALL_THAT_IS_FREE = r"(?i)\bwhat\b[^?.]{0,25}\bfree\b|\bkya\b[^?.]{0,40}\b(free|muft)\b|\bfree services\b|\bbenefits?\b|\bperks?\b|\bfaid[ae]y?\b"
NAMES_OF_ALL = r"(?i)^\W*(which|what|list|show|kaun ?s[aei]|kon ?s[aei])\W+(\w+\W+){0,3}accounts\b"  # "Which accounts does Allied have?"
OTHER_SUBJECT = r"(?i)\bdocuments?\b|\bkaghaz|\bdormant|\bclos(e|ing)\b|\brefus|\binkaa?r|\bblock|\bfreez|\bcomplain|\bshikayat|\bhow long\b|\bkitne din\b|\bbiometric|\bwithout (a )?visit"
PROFIT = r"(?i)\bprofit|\bmunaf|\binterest\b|\breturn rate"
# "What will be cut from me in a year?": all regular costs of an account (yearly.py), and not one fee whose name the customer says
TAKES = r"(?i)\b(cut|deduct\w*|debited|kaa?t\w{0,6}|kitoti)\b|\btaken? (away )?(from|out of) m[ey]\b"
BACK = r"(?i)\b(it|that|this|same|yeh|ye|yehi|wo|woh|wohi)\b"  # points to the last answer
YEAR = r"(?i)\b(year(ly|s)?|annual(ly)?|saa?l|saalana|salana|per annum|12 months)\b"
COSTS = r"(?i)\b(charges?|fees?|costs?|expenses?|deductions?|kharch\w*|pay)\b"
HAPPENED = r"(?i)\bbounc|\breturned\b|\bdishono|\blost\b|\bstolen\b|\blate\b|\bgum\b|\bchori\b"  # the customer asks what this one thing costs
EVERY_COST = r"(?i)\b(all|total|regular|hidden|kaun ?kaun ?s[aei]|kya kya)\b (of )?((the|my|yearly|annual|monthly|bank|regular) ){0,2}(charges|fees|costs|deductions|kharch\w*)\b"
ONE_SERVICE = r"(?i)\bche(que|ck)|\bcards?\b|\bsms\b|\balerts?\b|\blockers?\b|\batm\b|\btransfer|\bibft\b|\braast\b|\brtgs\b|\bpay ?order|\bdrafts?\b|\bstatement|\bcertificate|\bremit|" \
              r"\bsend|\bbhej|\bwithdraw|\bnikal|\bservice charge|\bmonthly (charge|fee)|\bmaintenance|\btax|\bzakat|\bwithholding|\bloan|\bmark-?up|\bpurchase|\bkhareed|\babroad|\bbahar\b|\bbiometric"
COMPARE = r"(?i)\bcompar|\bvs\b|versus|\bmuqabl"
BEST = r"(?i)\bbest\b|\bbehtar(een)?\b|\bach[chai]+\b|\brecommend|\bsuggest|\bshould i (open|choose|take)\b"

# Words in the names of accounts that do not tell one account from another
GENERIC = set(words("account accounts the and of for all normal regular no product name special current savings saving asaan basic banking salary bank digital pak rupee foreign currency exporter "
                    "freelancer senior citizen citizens pensioner pensioners pension student students youth young minor teenager teens kids women category direct remittances two also card debit "
                    "proposition management conventional islamic government hbl ubl mcb allied abl meezan ameen employee flexible pls fcy at"))
PLAIN = set(words("my mine mera meri mere apna apni aam sada simple ordinary standard basic personal individual joint single new naya nayi any koi ek aur wala wale ka ke ki"))  # said of an account, but no name
WEAK = set(words("plus money club first star classic premium smart partner fun rise pocket rising work"))  # everyday words: only a name if the whole name is said

TEXT = {
    "en": {
        "conventional": "conventional", "islamic": "islamic",
        "who": "Who can open it", "open": "Opening deposit or minimum balance", "charge": "Monthly charge", "limit": "Limits", "type": "Type",
        "account": "Account", "accounts": "Accounts",
        "free": "Free with this account", "free from": "Free from {balance}", "lower_fee": "Lower fee", "perk": "Other benefits", "condition": "Conditions", "claim": "Claim of the bank",
        "general": "Free with all normal accounts of the bank", "with": "from {balance}", "balance": "{basis} balance of Rs. {amount}", "no period": "period not named", "each free": "What is free with each account:",
        "pdf": "PDF page {page}", "website": "website, {day}", "sbp": "State Bank rule, PDF page {page}",
        "pdf not found": "not found in the PDF", "website not found": "not found on the website", "not stated": "not stated for this account in the PDF",
        "not opened": "not checked, the site refused access", "website not opened": "website: not checked, the site refused access",
        "no deposit": "I found no opening deposit amount in my data",
        "none": "{bank}: I found no such account in my data.", "only fees": "{name}: I have only some fees of this account. Ask for one fee, for example the cheque book.",
        "other name": "{name}: I found no account with this name in my data. This is about other accounts of the bank:",
        "for": "Accounts for {group} in my data:", "of": "Accounts in my data:", "women": "women", "senior citizens": "senior citizens", "youth and minors": "youth and minors", "students": "students",
        "pensioners": "pensioners", "freelancers": "freelancers", "normal": "for everyone", "all kinds": "current, saving, Asaan, salary, and accounts for women, senior citizens, youth, students, pensioners and freelancers",
        "by name": "only the name says for whom it is", "not said": "the PDF does not say for whom it is", "which": "Which account do you want to know more about?",
        "which kind": "Which bank and which kind of account do you mean? I have: {kinds}.", "best": "I do not choose a best account. This is what my data says.",
        "best kind": "I do not choose a best account, but I can compare what my data says.", "sbp all": "State Bank rule for the Asaan accounts of all banks: {text}",
        "sources": "Source: {source}. Valid {valid}.", "sites": "Website, read on {day}: {pages}", "more": "and {n} more", "average": "average", "missing free": "nothing free found in the PDF only for this account",
    },
    "ur": {
        "conventional": "conventional", "islamic": "islamic",
        "who": "Kaun khol sakta hai", "open": "Opening deposit ya minimum balance", "charge": "Mahana charge", "limit": "Limits", "type": "Type",
        "account": "Account", "accounts": "Accounts",
        "free": "Is account ke saath free", "free from": "{balance} se free", "lower_fee": "Kam fee", "perk": "Aur faide", "condition": "Sharten", "claim": "Bank ka daawa",
        "general": "Bank ke sab aam accounts ke saath free", "with": "{balance} se", "balance": "Rs. {amount} ke {basis} balance", "no period": "muddat nahi likhi", "each free": "Har account ke saath kya free hai:",
        "pdf": "PDF page {page}", "website": "website, {day}", "sbp": "State Bank ka rule, PDF page {page}",
        "pdf not found": "PDF mein nahi mila", "website not found": "website par nahi mila", "not stated": "PDF mein is account ke liye nahi likha",
        "not opened": "check nahi hua, site ne access nahi diya", "website not opened": "website: check nahi hua, site ne access nahi diya",
        "no deposit": "Opening deposit ki raqam mere data mein nahi mili",
        "none": "{bank}: mere data mein aisa account nahi mila.", "only fees": "{name}: mere paas is account ki sirf kuch fees hain. Koi aik fee poochein, maslan cheque book.",
        "other name": "{name}: is naam ka account mere data mein nahi mila. Yeh bank ke doosre accounts ke baray mein hai:",
        "for": "Mere data mein {group} ke accounts:", "of": "Mere data mein yeh accounts hain:", "women": "khawateen", "senior citizens": "senior citizens", "youth and minors": "bachon aur naujawanon", "students": "students",
        "pensioners": "pensioners", "freelancers": "freelancers", "normal": "sab ke liye", "all kinds": "current, saving, Asaan, salary, aur khawateen, senior citizens, naujawanon, students, pensioners aur freelancers ke accounts",
        "by name": "sirf naam se pata chalta hai ke kis ke liye hai", "not said": "PDF mein nahi likha ke kis ke liye hai", "which": "Kis account ke bare mein mazeed jaanna hai?",
        "which kind": "Kaunsa bank aur kis qisam ka account? Mere paas yeh hain: {kinds}.", "best": "Main kisi account ko sab se behtar nahi kehta. Mere data mein yeh likha hai.",
        "best kind": "Main kisi account ko sab se behtar nahi kehta, lekin data ka muqabla kar sakta hoon.", "sbp all": "Sab banks ke Asaan accounts ke liye State Bank ka rule: {text}",
        "sources": "Source: {source}. Muddat: {valid}.", "sites": "Website, {day} ko dekhi gayi: {pages}", "more": "aur {n} mazeed", "average": "average", "missing free": "PDF mein sirf is account ke liye kuch free nahi mila",
    },
}
# Short facts that many accounts share. All others stay in English, like the conditions of the fees
IN_URDU = {"No minimum balance.": "Koi minimum balance nahi.", "No initial deposit.": "Koi initial deposit nahi.", "No initial deposit and no minimum balance.": "Na initial deposit, na minimum balance.",
           "No minimum balance. The page does not name an opening deposit.": "Koi minimum balance nahi. Page par opening deposit nahi likha.", "No monthly service charge.": "Koi mahana service charge nahi.",
           "No monthly service charge, whatever the balance.": "Koi mahana service charge nahi, balance kuch bhi ho."}


def tell(language, key, **values):
    return TEXT[language][key].format(**values)


# ---------- the data ----------

def products():
    """[{key, bank, line, group, group_from, type, type_note, name, facts}]. An entry of the data whose accounts only the website names is one product for each
    of them. name = None: no such account was found."""
    rows = ask("select account_key, bank, product_line, account_name, account_type, type_note, account_group, group_from, only_on_website, kind, status, text, min_balance, balance_basis, web_name, "
               "source, document, effective_from, effective_to, pdf_page, page_url, date_checked from public.v_account_fact order by account_key, fact_id nulls last")
    entries, out = {}, []
    for r in rows:
        entries.setdefault(r["account_key"], []).append(r)
    for key, facts in entries.items():
        r = facts[0]
        entry = {"key": key, "bank": r["bank"], "line": r["product_line"], "group": r["account_group"], "group_from": r["group_from"], "type": r["account_type"], "type_note": r["type_note"],
                 "only_on_website": r["only_on_website"], "name": r["account_name"], "facts": facts}
        own = list(dict.fromkeys(f["web_name"] for f in facts if f["web_name"] and f["kind"] == "who_for" and f["status"] == "found"))
        if entry["name"] or not own:
            out.append(entry)
        else:
            out += [{**entry, "name": name, "facts": [f for f in facts if f["web_name"] in (None, name)]} for name in own]
    return out


def _bank(p):
    return BANK_NAMES[p["bank"]] + (" Ameen" if (p["bank"], p["line"]) == ("UBL", "islamic") else "")


def _plain(name):
    return re.sub(r"\s*\([^)]*\)", "", name or "").strip()


def _title(p, language):
    return f"{_plain(p['name']).strip(chr(34))} ({tell(language, p['line'])})"


def _name_words(p):
    """The words of the name and of the names on the website"""
    return [set(words(_plain(n))) for n in dict.fromkeys([p["name"], *(f["web_name"] for f in p["facts"])]) if n]


# ---------- what is asked ----------

def asks_all_costs(message):
    """True for what an account costs in a year. Only the sentence that asks counts: "I have a debit card. What will be cut from me?" is not about the card."""
    if re.search(OTHER_SUBJECT, message) or re.search(PROFIT, message):
        return False
    about_account = bool(re.search(SAYS_ACCOUNT, message) or types_in(message))
    for sentence in re.split(r"[.?!\n]+", message):
        if re.search(ONE_SERVICE, sentence):
            continue
        takes, yearly = re.search(TAKES, sentence), re.search(YEAR, sentence)
        if takes and not yearly and re.search(HAPPENED, message):
            continue
        if takes and (about_account or yearly and re.search(r"(?i)\b(me|my|mujh\w*|mer[aei])\b", sentence)) or about_account and (yearly and re.search(COSTS, sentence) or re.search(EVERY_COST, sentence)):
            return True
    return False


def topics_in(message):
    if asks_all_costs(message):
        return ["costs"]
    found = [t for t in ASKS if re.search(f"(?i){ASKS[t]}", message)]
    found.sort(key=TOPICS.index)
    return [t for t in found if t != "list"] or found


def groups_in(message):
    return [g for g, pattern in GROUPS.items() if re.search(f"(?i){pattern}", message)]


def types_in(message):
    found = [t for t, pattern in TYPES.items() if re.search(f"(?i){pattern}", message)]
    return [t for t in found if t not in ("current", "saving")] or found


def by_name(message, every):
    """The products whose own name the message says ("Nisa Saving", "Khanum"). For each such word all that fit equally well."""
    said = set(words(message))
    if not re.search(r"(?i)@ ?work|\bworks\b|\bat work\b", message):
        said.discard("work")
    own = {w for p in every for name in _name_words(p) for w in name - GENERIC}
    said |= {near for w in said - GENERIC if len(w) >= 5 for near in difflib.get_close_matches(w, own, 1, 0.85)}
    fits = {}  # {(bank, word of the name): {number of the product: how many words fit}}
    for n, p in enumerate(every):
        for name in _name_words(p):
            key = name - GENERIC
            for w in key & said if key <= said else key & said - WEAK:
                scores = fits.setdefault((p["bank"], w), {})
                scores[n] = max(scores.get(n, 0), len(name & said))
    best = {n for scores in fits.values() for n, score in scores.items() if score == max(scores.values())}
    return [p for n, p in enumerate(every) if n in best]


def is_about_accounts(message, route, services, not_covered, with_bank, named):
    """True if the question is for this file, and not for the fees or the rules. named() = the products that the message names; it asks the database, so
    it is only called if the answer depends on it. with_bank = the message names a bank: "who can open an Asaan account?" without one is about the rules."""
    topics, selects = topics_in(message), bool(groups_in(message) or types_in(message))
    if topics == ["costs"]:
        return True
    if re.search(OTHER_SUBJECT, message) and route != "accounts" or re.search(r"(?i)\b(credit|debit) cards?\b", message) and route != "accounts":
        return False
    if route == "accounts" or not_covered == "account benefits":
        return not re.search(PROFIT, message) or bool(set(topics) - {"list"})
    has_account = bool(re.search(SAYS_ACCOUNT, message))
    if "charge" not in topics and set(services) <= CHARGES:  # only the word "account" fits these names
        services = []
    if "charge" in topics and set(services) <= CHARGES:  # the fee list has no charge for these accounts. Every other charge is told as before
        found = named()
        return bool(found) and all(any(f["status"] == "not_stated" for f in p["facts"]) for p in found)
    if re.search(ALL_THAT_IS_FREE, message) and (route in ("rules", "out_of_scope") or route == "fee") and not re.search(r"(?i)\bbanks?\b[^?.]*\bfree\b", message):
        if named():
            return True
    if route in ("fee", "cost", "both") and services:
        return False
    if "open" in topics and (has_account or selects or named()):
        return True
    if re.search(BEST, message) and has_account:
        return True
    if "free" in topics and not services and named():
        return True
    if topics == ["list"] and re.search(NAMES_OF_ALL, message):
        return True
    return has_account and selects and bool({"list", "who", "type", "limit"} & set(topics)) and (route != "rules" or "list" in topics or with_bank)


# ---------- the facts as text ----------

def _source(facts, language):
    """The sources of facts that are told together"""
    pages, out = {}, []
    for f in facts:
        if f["source"] in ("pdf", "sbp_rule"):
            pages.setdefault("pdf" if f["source"] == "pdf" else "sbp", set()).add(f["pdf_page"])
        else:
            out.append(tell(language, "website", day=_day(str(f["date_checked"]))))
    return "; ".join(dict.fromkeys([*(tell(language, kind, page=", ".join(map(str, sorted(p)))) for kind, p in pages.items()), *out]))


def _said(f, language):
    """The words of a fact. "see Conflicts" is a place in the review file, which the customer does not have."""
    text = re.sub(r",? see \"(Conflicts|Unclear)\"", "", f["text"])
    return IN_URDU.get(text, text) if language == "ur" else text


def _unknown(f, language):
    """What is not known, and why. Never "free", "zero" or "no"."""
    if f["status"] == "not_stated":
        return tell(language, "not stated")
    if f["status"] == "not_opened":
        return tell(language, "website not opened")
    detail = f["text"].partition(": ")[2]
    return tell(language, "pdf not found" if f["source"] == "pdf" else "website not found") + (f" ({detail})" if detail and language == "en" else "")


def _balance(amount, basis, language):
    """ "a monthly average balance of Rs. 200,000", "an average balance of Rs. 10,000 (period not named)" """
    basis, _, unnamed = basis.partition(", ")
    article = ("an " if basis[0] in "aeiou" else "a ") if language == "en" else ""
    return tell(language, "balance", basis=article + basis, amount=f"{amount:,.0f}") + (f" ({tell(language, 'no period')})" if unnamed else "")


def _with_balance(f, language):
    if not f["min_balance"] or f["kind"] not in ("perk", "lower_fee"):
        return ""
    return ", " + tell(language, "with", balance=_balance(f["min_balance"], f["balance_basis"], language))


KINDS = {"who": ("who_for",), "open": ("hold", "open"), "charge": ("charge",), "limit": ("limit",)}


def _parts(p, topic, language, used):
    """[(name on the website or None, text with its source)] for one topic of one account"""
    facts = [f for f in p["facts"] if f["kind"] in KINDS[topic]]
    found, unknown = [f for f in facts if f["status"] == "found"], [f for f in facts if f["status"] != "found"]
    if found:  # the opening deposit on a page that nobody opened stays open, also if the PDF names a balance
        unknown = [f for f in unknown if topic == "open" and f["status"] == "not_opened"]
    names, out = {f["web_name"] for f in found if f["web_name"]}, []
    for f in found:
        out.append((f["web_name"] if len(names) > 1 else None, f"{_said(f, language).rstrip('.')}{_with_balance(f, language)} ({_source([f], language)})"))
    if topic == "open" and found and not unknown and not any(re.search(r"(?i)deposit|\d", f["text"]) for f in found):  # "No minimum balance" is not "no deposit"
        out[-1] = (out[-1][0], f"{out[-1][1]}. {tell(language, 'no deposit')}")
    if unknown:
        text = "; ".join(dict.fromkeys(_unknown(f, language) for f in unknown))
        if found and len(names) < 2:  # the page of the bank can name an amount that the PDF does not have
            out[-1] = (out[-1][0], f"{out[-1][1]}; {text}")
        else:
            out.append((None, text))
    claims = [f for f in p["facts"] if f["kind"] == "claim"] if topic == "charge" else []
    out += [(tell(language, "claim"), f"{_said(f, language).rstrip('.')} ({_source([f], language)})") for f in claims]
    used += found + unknown + claims
    return out


def _free(p, language, used, short=False):
    """[(heading, text)]: free for everyone, then free from a balance, then what costs less and the conditions"""
    out, blocks = [], {}
    for f in p["facts"]:
        if f["status"] == "found" and not f["text"].startswith(TYPE_NOTE) and f["kind"] in ("free", "lower_fee", "perk") + (() if short else ("condition", "claim", "free_balance")):
            balance = (f["min_balance"], f["balance_basis"]) if f["kind"] == "free" and f["min_balance"] else None
            blocks.setdefault(("condition" if f["kind"] == "free_balance" else f["kind"], balance), []).append(f)
    for (kind, balance), facts in sorted(blocks.items(), key=lambda b: (("free", "lower_fee", "perk", "claim", "condition").index(b[0][0]), b[0][1][0] if b[0][1] else 0)):
        heading = tell(language, "free from", balance=_balance(*balance, language)) if balance else tell(language, kind)
        by_page, texts = {}, list(dict.fromkeys(_said(f, language).rstrip(".") + _with_balance(f, language) for f in facts))
        shown = texts[:MAX_ITEMS] if short else texts
        for f in facts:
            text = _said(f, language).rstrip(".") + _with_balance(f, language)
            if text in shown and text not in by_page.setdefault(_source([f], language), []):
                by_page[_source([f], language)].append(text)
        used += facts
        rest = len(texts) - len(shown)
        out.append((heading, "; ".join(f"{('. ' if kind == 'condition' else '; ').join(t)} ({source})" for source, t in by_page.items() if t) + (f", {tell(language, 'more', n=rest)}" if rest else "")))
    if not any(kind == "free" for kind, _ in blocks):
        facts = [f for f in p["facts"] if f["kind"] == "free"]
        used += facts
        out.insert(0, (tell(language, "free"), "; ".join(dict.fromkeys(_unknown(f, language) for f in facts)) or tell(language, "missing free")))
    return out


def _free_lines(p, language, used, every, short=False, claims=True):
    """What is free with one account, with what "free" means at this bank, and for a normal account what all normal accounts have"""
    lines = [f"- {heading}: {text}" for heading, text in _free(p if claims else {**p, "facts": [f for f in p["facts"] if f["kind"] != "claim"]}, language, used, short)]
    normal = next((g for g in every if g["key"] == f"{p['bank'].lower()}_{p['line']}_all"), None) if any(f["kind"] == "free" and f["status"] == "found" for f in p["facts"]) else None
    shows_normal = not short and not p["group"] and p["type"] in ("current", "saving")
    notes = [f for f in normal["facts"] if f["kind"] == "condition" and (shows_normal or f["text"].startswith('"FREE"'))] if normal else []
    if notes:
        lines.append(f"- {tell(language, 'condition')}: {' '.join(_said(f, language) for f in notes)} ({_source(notes, language)})")
        used += notes
    if normal and shows_normal:
        free = _free({**normal, "facts": [f for f in normal["facts"] if f["kind"] == "free"]}, language, used, short=True)
        lines += [f"- {tell(language, 'general') if n == 0 else heading}: {text}" for n, (heading, text) in enumerate(free)]
    return lines


def _full(p, topics, message, language, used, every):
    """All lines about one account"""
    overview, lines = not set(topics) - {"list"}, []
    for topic in ("who", "open", "charge", "limit") if overview else [t for t in topics if t in KINDS]:
        parts = _parts(p, topic, language, used)
        lines += [f"- {tell(language, topic)}{f', {name}' if name else ''}: {text}" for name, text in parts]
        if topic == "charge" or topic == "open" and re.search(r"(?i)minimum balance", message):
            notes = [f for f in p["facts"] if f["kind"] == "condition" and f["text"].startswith("General rule")] if topic == "charge" else [f for f in p["facts"] if f["kind"] == "charge" and f["min_balance"]]
            lines += [f"- {_said(f, language).rstrip('.')} ({_source([f], language)})" for f in notes]
            used += notes
    if "type" in topics:
        lines.append(f"- {tell(language, 'type')}: {p['type'] if p['type'] != 'not stated' else tell(language, 'not stated')}" + (f". {p['type_note']}" if p["type_note"] else ""))
        notes = [f for f in p["facts"] if f["text"].startswith(TYPE_NOTE)]
        lines += [f"- {_said(f, language).rstrip('.')} ({_source([f], language)})" for f in notes]
        used += notes or p["facts"][:1]
    if "free" in topics or overview:
        lines += _free_lines(p, language, used, every, short=overview)
    return [f"{_title(p, language)}:", *lines]


def _state_bank(topics, language, used, every):
    """What the State Bank says about all Asaan accounts, always named as its rule"""
    facts = [f for p in every if p["key"] == "sbp_asaan" for f in p["facts"]]
    facts = [f for f in facts if f["kind"] == "limit"] if topics == ["limit"] else [f for f in facts if f["pdf_page"] == 18 and re.match(r"Resident|Highest|Debit", f["text"])]
    used += facts
    return tell(language, "sbp all", text=" ".join(_said(f, language) for f in facts) + f" ({_source(facts, language)})") if facts else None


def _for_whom(p, language):
    """How the data knows that the account is for this group"""
    who = [f for f in p["facts"] if f["kind"] == "who_for"]
    found = [f for f in who if f["status"] == "found"]
    if found:
        return found, _source(found, language)
    why = [tell(language, "by name" if p["group_from"] == "name" else "not said")] if p["group"] else []
    return who, "; ".join([*why, *(tell(language, "website not opened") for f in who if f["status"] == "not_opened")])


def _list(chosen, language, used):
    """The names of the accounts, bank by bank, with what the data knows about whom they are for"""
    lines, banks = [], {}
    for p in chosen:
        facts, why = _for_whom(p, language)
        used += facts
        banks.setdefault(_bank(p), {}).setdefault(why, []).append(re.sub(r"^\w+: (?=accounts of)", "", _plain(p["name"]).strip('"')))
    for bank, marks in banks.items():
        lines += [f"- {bank}: {', '.join(dict.fromkeys(names))}" + (f" ({why})" if why else "") for why, names in marks.items()]
    return lines


def _table(chosen, topics, language, used):
    columns = [t for t in topics if t in (*KINDS, "type")]
    rows = []
    for p in chosen:
        cells = []
        for topic in columns:
            if topic == "type":
                parts = [(None, p["type"])]
            else:
                parts = _parts(p, topic, language, used)
            cells.append([{"fees": [{"who": who, "fee": text}], "more": None, "note": None, "page": None} for who, text in parts])
        rows.append({"name": _title(p, language), "cells": cells})
    return {"over": "", "title": "", "first": tell(language, "account"), "columns": [tell(language, t) for t in columns], "rows": rows}


def _last(used, language):
    """The documents and pages behind the answer"""
    documents, sites = {}, {}
    for f in used:
        if f["document"]:
            documents[f["document"]] = [{"source": f["document"], "valid_from": str(f["effective_from"]), "valid_to": f["effective_to"] and str(f["effective_to"])}]
        elif f["page_url"]:
            sites.setdefault(str(f["date_checked"]), {})[f["page_url"]] = None
    lists, periods = [_valid(rows) for rows in documents.values()], {}
    for v in lists:
        periods.setdefault((v["valid"], v["future"]), []).append(v["source"])
    text = [tell(language, "sources", source="; ".join(names), valid=valid) + (say(language, "future") if future else "") for (valid, future), names in periods.items()]
    return {"kind": "valid", "text": "\n".join(text + [tell(language, "sites", day=_day(day), pages=" ".join(pages)) for day, pages in sites.items()]), "lists": lists}


# ---------- the answer ----------

def _own_name(name):
    """The words that make the name of an account, without "my normal current account" """
    return {w for w in words(name) if len(w) > 1} - GENERIC - PLAIN


def _only_fees(name, message, banks):
    """(name in the fee list, its rows), if the bank has fees for this account, but there are no facts about it. (None, []) if not. The message can say
    the whole name, also if the LLM only gave "current account"."""
    said, message = _own_name(name), " ".join(words(message))
    codes = [code for code, _ in map(find_bank, banks) if code]
    rows = [show(r) for r in ask(f"{FEES} where v.bank = any(%s) and v.bank_product_name is not null order by v.fee_id", (codes,))]
    whole = {r["account"]: " ".join(w for w in words(_plain(r["account"])) if w != r["bank"].lower()) for r in rows}
    fits = [n for n, own in whole.items() if set(own.split()) - GENERIC and f" {own} " in f" {message} "] or [n for n in whole if said and said <= set(words(n))]
    best = min(fits, key=len) if fits else None
    return best, [r for r in rows if r["account"] == best]


def _fee_lines(rows, topics, language):
    """The fees of an account that only the fee list has. Asked for a balance or a monthly charge: only that charge, because its condition names the balance.
    More than MAX_TABLE lines: none, the customer asks for one fee"""
    import yearly  # it uses this file
    charge = [r for r in rows if r["service"] in CHARGES]
    lines = yearly._lines(charge if charge and set(topics) & {"open", "charge"} else rows, language)
    return lines if len(lines) <= MAX_TABLE else []


def answer(question, message, banks, language, topics, groups, types, account, line, earlier, no_islamic):
    """{"sections", "picked", "names"}. banks = in the customer's words. account = the name that the customer gave. earlier = the accounts of the
    last answer, for "and the monthly charge?". no_islamic = banks whose Islamic data is missing."""
    every, used, notes, earlier = products(), [], [], [tuple(p) for p in earlier]  # the memory of the chat gives lists back
    comparing = topics == ["list"] and bool(re.search(COMPARE, message))
    wanted = [find_bank(b) for b in banks]
    notes += [say(language, "unknown bank", name=b) for b, (code, _) in zip(banks, wanted) if not code]
    here = [p for p in every if p["bank"] and p["type"] != "all normal accounts" and not p["only_on_website"]
            and any(p["bank"] == code and kind in (None, p["line"]) for code, kind in wanted) and (len(line) != 1 or p["line"] in line)]
    if no_islamic and "asaan" in types:  # the only facts about their Islamic accounts: the page was not opened
        here += [p for p in every if p["only_on_website"] and BANK_NAMES[p["bank"]] in no_islamic]
    order = [code for code, _ in wanted]
    here.sort(key=lambda p: (order.index(p["bank"]) if p["bank"] in order else len(order), p["line"]))
    named = by_name(message, here) or (by_name(account, here) if account else [])
    if earlier and not (named or groups or types or account) and not any((p["key"], p["name"]) in earlier for p in here):  # "and at Meezan?": the same kind there
        before = [p for p in every if (p["key"], p["name"]) in earlier]
        groups = [g for g in GROUPS if any(p["group"] == g for p in before)]
        types = [] if groups else [t for t in TYPES if any(p["type"] == t for p in before)]
    how = NAMED if named else "group" if groups else "type" if types else None
    if named:
        chosen = named
    elif earlier and not how and (chosen := [p for p in here if (p["key"], p["name"]) in earlier]):
        how = "earlier"
    elif groups:
        chosen = [p for p in here if p["group"] in groups]
        fits = [p for p in chosen if p["name"] and any(t in p["type"] or t in words(p["name"]) for t in types)]
        chosen = fits or chosen
    elif types:
        if "list" in topics:  # also those for women, students ...
            chosen = [p for p in here if any(t in words(p["type"]) or t in words(_plain(p["name"])) for t in types)]
        else:
            chosen = [p for p in here if not p["group"] and p["type"] in types]
    else:
        chosen = [p for p in here if not p["group"]]
    best = bool(re.search(BEST, message))
    if not named and how != "earlier":
        fees, rows = _only_fees(account, message, banks)
        if fees:  # never the facts of another account instead
            text, lists = compare.valid([[r] for r in rows], language)
            return {"sections": [{"kind": "note", "text": "\n".join([*notes, tell(language, "only fees", name=fees), *_fee_lines(rows, topics, language)]), "cases": []},
                                 {"kind": "valid", "text": text, "lists": lists}], "picked": [], "names": [_plain(fees)]}
        if _own_name(account) and not groups and not types:
            notes.append(tell(language, "none", bank=", ".join(dict.fromkeys(BANK_NAMES[c] for c, _ in wanted if c))))
            return {"sections": [{"kind": "note", "text": "\n".join(notes), "cases": []}], "picked": [], "names": []}
        if _own_name(account):
            notes.append(tell(language, "other name", name=account))
    if not how and (len({p["bank"] for p in here}) > 1 or not here):
        ask_kind = tell(language, "which kind", kinds=tell(language, "all kinds"))
        return {"sections": [{"kind": "note", "text": "\n".join([*notes, *([tell(language, "best kind")] if best else []), *([ask_kind] if here or not notes else [])]), "cases": []}], "picked": [], "names": []}

    without = [p for p in chosen if not p["name"]]
    chosen = [p for p in chosen if p["name"]]
    if len(chosen) > 1 and "free" not in topics:  # "HBL Nisa" without a second name stands for the others
        chosen = [p for p in chosen if not p["name"].startswith('"')] or chosen
    if how in ("group", "type"):  # each bank that was asked for gets a line
        lines_asked = {(p["bank"], p["line"]) for p in here if not p["only_on_website"]}
        missing = [(b, k) for b, k in dict.fromkeys((p["bank"], p["line"]) for p in here) if (b, k) in lines_asked and not any((p["bank"], p["line"]) == (b, k) for p in chosen)]
        silent = [tell(language, "none", bank=_bank({"bank": b, "line": k})) for b, k in missing]
        if len(groups) > 1:  # "senior or pensioner": also a group for which one bank has no name
            silent += [f"{_bank(p)}, {tell(language, p['group'])}: {tell(language, 'none', bank='').removeprefix(': ')}" for p in without if (p["bank"], p["line"]) not in missing]
        extra = [f for p in without for f in p["facts"] if f["status"] == "found" and f["web_name"]]
        silent += [f"{f['web_name']}: {_said(f, language).rstrip('.')} ({_source([f], language)})" for f in extra]
        used += extra
    else:
        silent = []

    sections = [{"kind": "note", "text": "\n".join([*notes, *([tell(language, "best")] if best and chosen else [])]), "cases": []}]
    asaan = "asaan" in types and any(p["type"] == "asaan" for p in chosen)
    after, more = [], False
    if comparing and 1 < len(chosen) <= MAX_TABLE:
        topics = ["open", "charge", "free"]
    names_only = topics == ["list"] and how in ("group", "type") and len(chosen) > 1  # a short list, and then the customer chooses
    if len(chosen) <= MAX_FULL and not comparing and not names_only:
        blocks = ["\n".join(_full(p, topics, question, language, used, every)) for p in chosen]
        if "limit" in topics and any(p["type"] == "asaan" for p in chosen):
            after.append(_state_bank(["limit"], language, used, every))
        sections.append({"kind": "note", "text": "\n\n".join(blocks), "cases": []})
        sections.append({"kind": "note", "text": "\n".join([*silent, *filter(None, after)]), "cases": []})
        more = len(chosen) > 1 and not set(topics) - {"list"}
    elif topics == ["list"] or len(chosen) > MAX_TABLE:
        head = tell(language, "for", group=", ".join(tell(language, g) for g in groups)) if groups else tell(language, "of")
        sections.append({"kind": "note", "text": "\n".join([head, *_list(chosen, language, used), *(f"- {s}" for s in silent)]), "cases": []})
        more = True
    else:
        if set(topics) - {"free"}:
            sections.append(compare._section([], [_table(chosen, topics, language, used)], []))
        if "free" in topics:  # too long for a column: under the table, account by account, with every condition
            blocks = ["\n".join([f"{_title(p, language)}:", *_free_lines(p, language, used, every, claims="charge" not in topics)]) for p in chosen]
            sections.append({"kind": "note", "text": "\n\n".join([tell(language, "each free"), *blocks]) + "\n", "cases": []})
        if asaan:
            after.append(_state_bank([t for t in topics if t != "list"], language, used, every))
        sections.append({"kind": "note", "text": "\n".join([*silent, *filter(None, after)]), "cases": []})
        more = True
    sections.append(_last(used, language))
    if more:
        sections.append({"kind": "question", "text": tell(language, "which")})
    return {"sections": sections, "picked": [(p["key"], p["name"]) for p in chosen], "names": [_plain(p["name"]) for p in chosen]}
