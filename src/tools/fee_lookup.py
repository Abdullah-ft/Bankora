"""Tool 1: the fees of one bank, from v_fee."""
import re

from db import ask
from tools.common import ALL_CARDS, CARD_TYPES, FEES, fee_of_card, find_bank, has_fees, hay, matching, name_words, no_fees_of, paypak_only, PAYPAK_NOTE, show, terms, unknown_bank, words

SERVICE_FILLERS = {"fee", "charge", "cost", "price", "the", "my", "a", "an", "of", "for", "on", "in"}
PLAIN = set("aam sada simple ordinary usual mera meri mere apna apni wala wali wale ka ke ki".split())  # "my ordinary account", also in Roman Urdu. No card or account has these words in its name
KINDS = {"current", "saving", "pls", "regular", "normal"} | PLAIN  # not the name of one product
CURRENCY = {"rupee", "pkr", "pak", "local", "foreign", "currency", "fcy", "fc", "lcy", "usd", "dollar", "gbp", "pound", "eur", "euro"}  # neither is what money the account holds


def _find_services(service, bank):
    """(service names that fit, all service names of the bank)"""
    every = ask("select distinct v.category, c.name as category_name, v.service_name from public.v_fee v "
                "join public.service_category c on c.code = v.category where v.bank = %s order by 1, 3", (bank,))
    names = [r["service_name"] for r in every]
    asked = words(service)
    group = [r["service_name"] for r in every if asked in (words(r["category"].replace("_", " ")), words(r["category_name"]))]
    if group:
        return group, names
    asked = set(asked) - SERVICE_FILLERS - {"debit", "credit"}
    exact = [n for n in names if set(words(n)) - SERVICE_FILLERS == asked]
    return exact or [n for n in names if asked and asked <= set(words(n))], names


def _kind(row):
    """current, saving or None, from condition_note. A sentence with 'Not for' is about the others. A sentence about who
    pays nothing ("A Current Account pays nothing with ...", "Free only with ... else ...") does not make it a fee of one kind."""
    def of(text):
        current, saving = "current" in text.lower(), bool(re.search(r"(?i)saving|\bpls\b", text))
        return None if current == saving else "current" if current else "saving"

    note = re.sub(r"(?i)\bnot for[^.]*\.?", "", row["condition_note"] or "")
    rest = " ".join(s for s in re.split(r"(?<=\.)\s+(?=[A-Z])", note) if not re.search(r"(?i)pays nothing|free (?:only )?with", s))
    return of(note) and of(rest)


def _names_account(row, given):
    """The customer named this special account, and not only the card: 'Visa Silver' must not bring the free card of a salary account."""
    account = set(words(f"{row['bank_product_name'] or ''} {(row['account_type'] or '').replace('_', ' ')}"))
    return given <= account or bool(given & (account - set(words(row["card_name"]))))


def _own_words(name, bank):
    """The words of a special account that make its name: without the brackets, the currency and the kind"""
    return name_words(re.sub(r"\([^)]*\)", " ", name), bank) - KINDS - CURRENCY


def _is_sure(row, given, bank, only):
    """The customer's words are enough to say that this special account is meant: its whole name, its short name in brackets (NRAN) or its type.
    only = no other account fits: then half of the name is enough, but not to say that the bank does not offer something."""
    name = row["bank_product_name"] or ""
    kind = set(words((row["account_type"] or "").replace("_", " "))) - {"named", "account"}
    short = [set(words(s)) for s in re.findall(r"\(([A-Z]{2,})\)", name)]
    whole = [w for w in (_own_words(part, bank) for part in name.split("/")) if w]
    if any(w and w <= given for w in [kind, *short, *whole]):
        return True
    return only and row["status"] != "not_offered" and any(len(w & given) * 2 >= len(w) for w in whole)


def _questions(rows, special, kind_given):
    """What to ask the customer, because the answer changes the fee"""
    ask_, several = [], len(rows) > 1

    def add(what, options):
        ask_.append({"what": what, "options": sorted(set(filter(None, options)))})

    def differ(field):
        return several and len({r[field] for r in rows}) > 1

    for field, what in (("service_name", "service"), ("card_type", "debit or credit card"), ("card_name", "card"),
                        ("product_line", "conventional or Islamic banking")):
        if differ(field):
            add(what, [r[field] for r in rows])
    if differ("bank_product_name") or special:
        add("account", [r["bank_product_name"] or r["account_type"] for r in [*rows, *special]])
    kinds = {_kind(r) for r in rows}
    if several and len(kinds) > 1 and not kind_given:
        add("current or saving account", ["current", "saving"])
    if any(r["waiver_balance"] is not None or re.search(r"(?i)average.{0,20}balance|balance.{0,20}average", r["condition_note"] or "") for r in rows):
        ask_.append({"what": "average balance", "options": []})
    same = {}
    for r in rows:
        key = tuple(r[f] for f in ("service_name", "card_type", "card_name", "product_line", "bank_product_name")) + (_kind(r),)
        same.setdefault(key, []).append(r)
    cases = [r["condition_note"] or "no condition" for group in same.values() if len(group) > 1 for r in group]
    if cases:
        add("which case", cases)
    return ask_


def fee_lookup(bank, service, name=None):
    """All fees that fit.

    bank     code or name: HBL, "Allied Bank", "UBL Ameen"
    service  words of the service ("cheque book") or a fee group ("pay_abroad")
    name     card or account, if the customer gave one: "Visa Silver", "Teenager", "debit card"

    status   ok, no_own_fee (nothing for this card or account), ask (an input is missing), unknown_bank, unknown_service, unknown_name,
             no_data (the Islamic fees of HBL, MCB and Allied)
    rows     the fees that fit. Without a name: only the general fees
    other_rows   with an account or account_type: only for that special account, never to be given to a normal customer.
                 The others are general fees of the bank, or for the kind of account (current, saving) that was not asked for
    guess    special accounts that only share some words with the name, so that the customer must confirm
    need_to_ask, ask   several cards, accounts or conditions fit. same_fee = True: all rows cost the same
    """
    missing = [{"what": what, "options": []} for what, value in (("bank", bank), ("service", service)) if not (value or "").strip()]
    if missing:
        return {"status": "ask", "need_to_ask": True, "ask": missing, "rows": [], "other_rows": []}
    code, line = find_bank(bank)
    if not code:
        return unknown_bank(bank)
    if not has_fees(code, line):
        return no_fees_of(code, line)
    services, every = _find_services(service, code)
    if not services:
        return {"status": "unknown_service", "message": f"No service of {code} fits {service!r}. This does not mean it is free.",
                "services": every}

    found = ask(f"{FEES} where v.bank = %s and v.service_name = any(%s) and (%s::text is null or v.product_line = %s) order by v.fee_id",
                (code, services, line, line))
    given = name_words(name, code)
    types = (given | set(words(service))) & (CARD_TYPES - {"charge"})
    if types:
        found = [r for r in found if r["card_type"] in types or r["card_type"] is None]
    kind_given = {"saving" if w == "pls" else w for w in given & {"current", "saving", "pls"}}
    given -= {"debit", "credit"}
    if given <= KINDS | CURRENCY and not (given & CURRENCY and any(name_words(r["bank_product_name"], code) == given for r in found)):
        given = set()  # "rupee account", but not "Rupee Current Account" at the bank that has an account with exactly this name
    general = [r for r in found if not r["account_type"]]
    special = [r for r in found if r["account_type"]]
    status, message, guess = "ok", None, []
    if not given:
        rows, other = general, special
    else:
        known = ask("""select distinct v.card_name, f.card_type, v.bank_product_name, v.account_type, v.product_line
                       from public.v_fee v join public.fee_item f using (fee_id) where v.bank = %s and (%s::text is null or v.product_line = %s)""", (code, line, line))
        real = matching(known, given, code)
        if not real and given - KINDS:  # "Freedom current account": the bank only calls it "Freedom Account"
            given -= KINDS
            real = matching(known, given, code)
        if not real:
            return {"status": "unknown_name", "message": f"{code} has no card or account {name!r} in the database.",
                    "names": sorted({n for r in known for n in (r["card_name"], r["bank_product_name"]) if n and n != ALL_CARDS})}
        fits = matching(found, given, code)
        rows = [r for r in fits if not r["account_type"] or _names_account(r, given)]
        cards = [c for c in real if c["card_name"] and given <= set(words(c["card_name"])) | hay({**c, "bank_product_name": None, "account_type": None})]
        for each in services:  # a card without its own fee has the fee of its kind, or of "All cards"
            offered = [r for r in general if r["service_name"] == each and r["card_name"]]
            rows += [r for c in cards for r in fee_of_card(offered, c) if r["card_type"] == c["card_type"]]
        named = {r["bank_product_name"] for r in rows if r["account_type"]}
        if named and not cards and not any(_is_sure(r, given, code, len(named) == 1) for r in rows if r["account_type"]) \
                and not any(name_words(r["bank_product_name"], code) == given for r in rows):
            guess = sorted(filter(None, named))
        if not rows and given & KINDS and given - KINDS:  # "Young Current Account": the bank writes some of its fees only under "Young Account"
            rows = [r for r in found if r["account_type"] and name_words(r["bank_product_name"], code) == given - KINDS - CARD_TYPES]
        chosen = {r["fee_id"] for r in rows}
        rows = [r for r in found if r["fee_id"] in chosen]
        account = any(r["account_type"] and _names_account(r, given) for r in real)
        other = [r for r in fits if r["fee_id"] not in chosen] + [r for r in general if (account or not rows) and r["fee_id"] not in chosen]
        special = [r for r in other if r["account_type"]]
        if cards and all(paypak_only(c["card_name"]) for c in cards) and any(r["category"] == "pay_abroad" for r in rows):
            message = PAYPAK_NOTE
        if not rows:
            status = "no_own_fee"
    if len(kind_given) == 1:  # the customer said which kind: the other kind is not a main row
        opposite = [r for r in rows if _kind(r) not in (None, *kind_given)]
        rows, other = [r for r in rows if r not in opposite], other + opposite
    questions = _questions(rows or [r for r in other if not r["account_type"]], special, bool(kind_given))
    return {"status": status, "message": message, "bank": code, "services": services, "guess": guess,
            "need_to_ask": bool(questions), "ask": questions, "same_fee": len({terms(r) for r in rows}) == 1,
            "rows": [show(r) for r in rows], "other_rows": [show(r) for r in other]}
