"""What one account costs in a year: "I have a UBL Asaan account. What will be cut from me?" The program writes it from the fee list, without an LLM.

It shows the costs that come every year or month, what is free, and what depends on use, each with its period, condition and page. It never adds them up,
because the card, the balance and the use of the customer are not known. A fee that the PDF does not give is listed on its own, and never called free or zero."""
import difflib
import re

import accounts
import compare
from accounts import _plain, _said as _fact, _source, tell
from answers import BANK_NAMES, _condition, _fee, _in_language, _tax, say, with_page
from db import ask
from tools.common import FEES, FILLERS, find_bank, show, words
from tools.fee_lookup import _kind, CURRENCY, KINDS

ANNUAL, ISSUE, CHARGE = "card annual fee", "card issuance fee", "account service charge"
REGULAR = (ANNUAL, "SMS alerts, branch transactions", "SMS alerts, digital transactions", CHARGE)
USE_IF_GIVEN = ("other-bank transfer (IBFT), ATM", "other-bank transfer (IBFT), branch", "own-bank transfer, branch")  # not missed if the PDF does not give them
USE = ("ATM withdrawal, other bank's ATM", "ATM withdrawal, own bank's ATM", "other-bank transfer (IBFT), app or internet", *USE_IF_GIVEN[:2], "own-bank transfer, app or internet",
       USE_IF_GIVEN[2], "Raast transfer, app or internet", "cheque book")
ONLY_FREE = ("mobile or WhatsApp banking subscription",)  # the paid ones are extras that the customer orders
EVERY = ("monthly", "quarterly", "yearly")
OTHER_ACCOUNTS = r"(?i)other than the regular"  # a rule for all accounts of a bank but the regular ones
# A free service that ends, or that needs something: then the normal fee is shown as well
FOR_A_TIME = r"(?i)\bfirst\b|else the normal|average balance|balance of|only (with|if)\b|\bage \d"
NOT_RUPEES = r"(?i)\s*(new FCY|frozen|foreign currency)"
REGULAR_ONLY = r"(?i)\s*(regular|conventional current)"
ONE_CARD_FEE = "One fee for issuance"  # Allied: the annual fee is also the issuance fee
# Words that also stand in other places of a question: they only name an account directly before the word "account"
EVERYDAY = accounts.WEAK | set(words("one express value smart direct daily easy good special all other two first cash management"))
NO_NAME = KINDS | CURRENCY | FILLERS | set(words("ameen islamic conventional bank account category product new simple ordinary main ek mera meri")) | {"hbl", "ubl", "mcb", "abl", "allied", "meezan"}

TEXT = {
    "en": {
        "head": "{account}: the regular costs.", "regular": "Every year or month:", "free": "Free:", "use": "Depends on your use:", "missing": "Not found in the PDF. This does not mean that it is free:",
        "your card": "You pay the annual fee of the card that you have.", "issue": "debit card issuance fee, one time for a new card{unless}: the same amount as the annual fee of that card",
        "unless": " if it is not free above", "not named": "The PDF does not name this account in this rule, so ask the bank if you pay it.", "site": " The bank's website says: {text}",
        "total": "I give no yearly total: it depends on your card, your balance and your use.", "ameen": "UBL Ameen (Islamic) has this account too, with its own fee list: {account}. Ask for it by this name.",
        "ameen normal": "UBL Ameen (Islamic) accounts have their own fee list. Ask for \"UBL Ameen\" to see it.", "which": "Which account do you mean: {names}?",
        "other cards": "other cards", "bank": "Which bank and which account do you have? For example: UBL Asaan account.", "normal": "normal account", "current": "current account", "saving": "saving account",
    },
    "ur": {
        "head": "{account}: aam kharche.", "regular": "Har saal ya mahine:", "free": "Free:", "use": "Istemal par depend karta hai:", "missing": "PDF mein nahi mila. Iska matlab yeh nahi ke yeh free hai:",
        "your card": "Jo card aap ke paas hai, usi ki annual fee lagti hai.", "issue": "debit card issuance fee, naye card par aik dafa{unless}: us card ki annual fee jitni",
        "unless": " agar oopar free nahi likha", "not named": "PDF ke is rule mein is account ka naam nahi hai, is liye bank se pooch lein ke yeh lagta hai ya nahi.", "site": " Bank ki website par likha hai: {text}",
        "total": "Saal ka total nahi deta: woh aap ke card, balance aur istemal par depend karta hai.", "ameen": "UBL Ameen (Islamic) mein bhi yeh account hai, uski apni fee list hai: {account}. Is naam se poochein.",
        "ameen normal": "UBL Ameen (Islamic) accounts ki apni fee list hai. Woh dekhne ke liye \"UBL Ameen\" likhein.", "which": "Kaunsa account hai: {names}?",
        "other cards": "baqi cards", "bank": "Kaunsa bank aur kaunsa account hai? Maslan: UBL Asaan account.", "normal": "aam account", "current": "current account", "saving": "saving account",
    },
}


# ---------- which account ----------

def names():
    """[(bank, line, name)]: every special account of the fee lists"""
    rows = ask("select distinct bank, product_line, bank_product_name from public.v_fee where bank_product_name is not null order by 1, 2, 3")
    return [(r["bank"], r["product_line"], r["bank_product_name"]) for r in rows if not re.search(OTHER_ACCOUNTS, r["bank_product_name"])]


def _core(name):
    """The words that make the name of an account"""
    return frozenset(set(words(_plain(name))) - NO_NAME)


def _candidates(bank, line):
    """[{"core", "title", "fees": name in the fee list or None, "facts": product or None}]. "Asaan Account / Smart Digital Account" are two names."""
    out = []
    for name in (n for b, k, n in names() if (b, k) == (bank, line)):
        out += [{"core": _core(part), "title": _plain(part), "fees": name, "facts": None} for part in _plain(name).split(" / ")]
    for p in accounts.products():
        if (p["bank"], p["line"]) == (bank, line) and p["name"] and p["type"] != "all normal accounts" and not p["only_on_website"]:
            sites = [f["web_name"] for f in p["facts"] if f["web_name"]]
            out += [{"core": _core(n), "title": _plain(n).strip('"'), "fees": None, "facts": p} for n in dict.fromkeys([*_plain(p["name"]).split(" / "), *sites])]
    return [c for c in out if c["core"]]


def _words_of(text, own):
    """The words of the text that can name an account. own = all words of the names of this bank, for small spelling mistakes."""
    every = words(text)
    said = set(every) - EVERYDAY if len(every) > 6 else set(every)
    for before in re.findall(r"(?i)((?:[\w@'-]+\s+){1,4})(?:accounts?|acc?t|khat[aeo]n?)\b", text):
        said |= set(words(before))
    said |= {near for w in said - NO_NAME if len(w) >= 5 for near in difflib.get_close_matches(w, own, 1, 0.85)}
    return said | ({"asaan"} if "asaan" in accounts.types_in(text) else set())


def _find(texts, bank, line):
    """The names that fit best, in the newest text that names an account: all with the same words, or several to choose from"""
    every = _candidates(bank, line)
    own = {w for c in every for w in c["core"]}
    for text in texts:
        said, scores = _words_of(text, own), {}
        for c in every:
            hit = c["core"] & said
            if hit and (len(hit) * 2 >= len(c["core"])):
                scores.setdefault((len(hit), len(hit) - len(c["core"])), []).append(c)
        if scores:
            return scores[max(scores)]
    return []


def _title(fits):
    """The name in the fee list, or else the shortest full name"""
    return min(fits, key=lambda c: (not c["fees"], "account" not in c["title"].lower(), len(c["title"])))["title"]


def _kind_said(texts):
    for text in texts:
        kinds = {k for k in ("current", "saving") if re.search(f"(?i){accounts.TYPES[k]}", text)}
        if kinds:
            return kinds.pop() if len(kinds) == 1 else None
    return None


# ---------- its fees ----------

def _own_condition(row):
    note = _condition(row) or ""
    return re.sub(rf"^Only for {re.escape(row['account'] or '')}\.\s*", "", note).rstrip(".") if row["account"] else note.rstrip(".")


def _debit(service):
    """All cards here are debit cards"""
    return f"debit {service}" if service in (ANNUAL, ISSUE) else service


def _lines(rows, language, label=(), join=False):
    """One line for all cards with the same fee, condition and page. label = the rows that need the name of the account. join: services with the same words share a line"""
    groups = {}
    for r in rows:
        who = r["account"] if r["fee_id"] in label else None
        period = r["period"].replace("_", " ") if r["period"] and r["period"] != "none" else None
        key = (None if join and not r["card"] else r["service"], who, _fee(r), period, _tax(r), _own_condition(r), r["pdf_page"])
        groups.setdefault(key, []).append(r)
    out = []
    for (_, who, fee, period, tax, note, page), same in groups.items():
        cards = ", ".join(dict.fromkeys(r["card"] for r in same if r["card"]))
        subject = ", ".join(filter(None, ["; ".join(dict.fromkeys(_debit(r["service"]) for r in same)), cards, who]))
        out.append("- " + with_page(_in_language(f"{subject}: " + ", ".join(filter(None, [fee, period, tax])), language), note, page))
    return list(dict.fromkeys(out))


def _issue_lines(general, annual, free_above, language):
    """The issuance fee, in one line if it is the same as the annual fee"""
    if any(ONE_CARD_FEE in (r["condition_note"] or "") for r in annual):
        return []
    yearly = {r["card"]: (r["status"], r["fixed_amount"]) for r in annual}
    charged = [r for r in general if r["service"] == ISSUE and r["status"] == "charged"]
    same = [r for r in charged if yearly.get(r["card"]) == (r["status"], r["fixed_amount"])]
    lines = _lines([r for r in charged if r not in same], language)
    if same:
        text = TEXT[language]["issue"].format(unless=TEXT[language]["unless"] if free_above else "")
        lines.insert(0, f"- {text} (PDF page {', '.join(map(str, sorted({r['pdf_page'] for r in same})))})")
    return lines


def _one(texts, account, bank, language):
    """{"sections", "rows", "facts", "names"} for the account at one bank"""
    t, (code, line) = TEXT[language], find_bank(bank)
    lines = [r["product_line"] for r in ask("select distinct product_line from public.v_fee where bank = %s order by 1", (code,))]
    said_line, line = line, line or lines[0]
    fits, kind = _find(texts, code, line), _kind_said(texts)
    cores = {c["core"] for c in fits}
    if len(cores) > 1 and not any(cores <= {c["core"] for c in fits if c["fees"] == name} for name in {c["fees"] for c in fits} - {None}):  # not names of one entry
        options = list(dict.fromkeys(c["title"] for c in fits))
        return {"sections": [{"kind": "question", "text": t["which"].format(names=", ".join(options))}], "rows": [], "facts": [], "names": options}
    if not fits and _core(account or "") - {"account"}:
        return {"sections": [{"kind": "note", "text": tell(language, "none", bank=accounts._bank({"bank": code, "line": line})), "cases": []}], "rows": [], "facts": [], "names": []}
    own_names, products = {c["fees"] for c in fits if c["fees"]}, [c["facts"] for c in fits if c["facts"]]
    if not kind and fits:
        kinds = [{k for k in ("current", "saving") if k in c["title"].lower()} for c in fits]
        kind = next(iter(kinds[0])) if len(kinds[0]) == 1 and all(k == kinds[0] for k in kinds) else None

    found = [show(r) for r in ask(f"{FEES} where v.bank = %s and v.product_line = %s order by v.fee_id", (code, line))]
    found = [r for r in found if r["card_type"] in (None, "debit") and (not kind or _kind(r) in (None, kind))]
    own = [r for r in found if r["account"] in own_names]
    general = [r for r in found if not r["account_type"] and r["currency"] in (None, "PKR") and not re.match(NOT_RUPEES, r["condition_note"] or "") and "foreign currency" not in (r["card"] or "").lower()]
    if fits:  # "free for the regular account" says nothing about this one
        general = [r for r in general if not (r["service"] == CHARGE and re.match(REGULAR_ONLY, r["condition_note"] or ""))]
    rule = [r for r in found if fits and re.search(OTHER_ACCOUNTS, r["account"] or "") and r["service"] == CHARGE] if not any(r["service"] == CHARGE for r in own) else []

    regular, free, use, missing, label = [], [], [], [], {r["fee_id"] for r in rule}
    for service in (*REGULAR, *USE, ISSUE, *ONLY_FREE):
        mine, others = [r for r in own if r["service"] == service], [r for r in general if r["service"] == service]
        lasting = [r for r in mine if r["status"] != "not_found" and not re.search(FOR_A_TIME, _own_condition(r))]
        if any(not r["card"] for r in lasting):
            others = []
        others = [r for r in others if r["card"] not in {m["card"] for m in lasting if m["card"]}]
        if mine and others and not any(r["card"] for r in mine):
            label |= {r["fee_id"] for r in mine}
        given = [r for r in others if r["status"] != "not_found"]
        if service == ISSUE:
            if not given and (others or not mine):
                missing.append(_debit(service) + (f" ({t['other cards']})" if mine else ""))
            continue
        if service in ONLY_FREE:
            free += [r for r in given if r["status"] == "free"]
            continue
        if service == ANNUAL:
            regular += given
        else:
            free += [r for r in given if r["status"] == "free"]
            (regular if service in REGULAR else use).extend(r for r in given if r["status"] != "free")
        if service not in USE_IF_GIVEN and not given and not any(r["status"] != "not_found" for r in mine) and not (service == CHARGE and rule):
            missing.append(service)
    unknown = [r for r in own if r["status"] == "not_found" and _own_condition(r)]
    free = [r for r in own if r["status"] == "free"] + free
    for r in own:
        if not kind and len({k for k in ("current", "saving") if k in r["account"].lower()}) == 1:  # the name says that it is not for the other kind
            label.add(r["fee_id"])
        if r["status"] not in ("free", "not_found") and "locker" not in r["service"] and r["fee_group"] in ("upkeep", "transfer_atm", "card") and r["service"] != ISSUE:
            (regular if r["period"] in EVERY else use).append(r)

    cards = sorted((r for r in regular if r["service"] == ANNUAL), key=lambda r: (r["status"] != "charged", r["fixed_amount"] or 0))
    every = [*_lines(cards, language), *_lines([r for r in regular if r["service"] != ANNUAL], language, label)]
    facts = []
    if rule:
        facts = [f for p in products for f in p["facts"] if f["status"] == "found" and (f["kind"] == "claim" or f["kind"] == "open" and "minimum balance" in f["text"])]
        site = t["site"].format(text=" ".join(_fact(f, language) for f in facts) + f" ({_source(facts, language)})") if facts else ""
        every += [*_lines(rule, language, label), f"- {t['not named']}{site}"]
    if cards:
        every.append(t["your card"])
    issue_free = any(r["service"] == ISSUE and r["status"] == "free" for r in own)
    use_lines = [*_lines(use, language, label), *_issue_lines(general, cards, issue_free, language)]
    free_note = [say(language, "mcb free")] if code == "MCB" and free else []
    blocks = [(t["regular"], every), (t["free"], _lines(free, language, label, join=True) + free_note), (t["use"], use_lines),
              (t["missing"], [f"- {s}" for s in missing] + _lines(unknown, language))]

    title = _title(fits) if fits else f"{accounts._bank({'bank': code, 'line': line})}, {t[kind or 'normal']}"
    if fits and not {code.lower(), "allied", "meezan", "ameen"} & set(words(title)):
        title = f"{accounts._bank({'bank': code, 'line': line}).removesuffix(' Bank')} {title}"
    last = [t["total"]]
    if len(lines) > 1 and not said_line and line == "conventional":
        there = _find(texts, code, "islamic") if fits else []
        there = [c for c in there if fits and c["core"] == fits[0]["core"]]
        if there:
            last.append(t["ameen"].format(account=_title(there)))
        elif not fits:
            last.append(t["ameen normal"])
    sections = [{"kind": "note", "text": t["head"].format(account=f"{title} ({tell(language, line)})"), "cases": []}]
    sections += [{"kind": "note", "text": "\n".join([head, *texts_]), "cases": []} for head, texts_ in blocks if texts_]
    sections.append({"kind": "note", "text": "\n".join(last), "cases": []})
    return {"sections": sections, "rows": [*regular, *rule, *free, *use], "facts": facts, "names": [title]}


# ---------- the answer ----------

def answer(question, account, banks, language):
    """{"sections", "names"}. question = the customer's messages, the newest last. account = the name that the customer gave. banks = in the customer's
    words; [] if the customer named none."""
    known = [b for b in banks if find_bank(b)[0]]
    sections = [{"kind": "note", "text": say(language, "unknown bank", name=b), "cases": []} for b in banks if b not in known]
    if not known:
        return {"sections": [*sections, {"kind": "question", "text": TEXT[language]["bank"]}], "names": []}
    texts = [m for m in [*reversed(question.split("\n")), account] if m]
    each = [_one(texts, account, b, language) for b in known]
    rows = [r for one in each for r in one["rows"]]
    for one in each:
        sections += one["sections"]
    if rows:
        text, lists = compare.valid([[r] for r in rows], language)
        sites = accounts._last([f for one in each for f in one["facts"]], language)["text"]
        sections.append({"kind": "valid", "text": "\n".join(filter(None, [text, sites])), "lists": lists})
    return {"sections": sections, "names": [n for one in each for n in one["names"]]}
