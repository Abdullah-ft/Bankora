"""Takes private numbers out of a visitor's message: CNIC, card, account (also IBAN) and phone numbers.

router.reply calls mask() before anything else, so neither a language model, nor the memory of a conversation, nor a log gets them.
Amounts must stay, because the calculator reads them. When a long number can be either, it counts as private unless a word next to it, or its zeros, say that it is money.
A number written in words, a name or an address is not found."""
import re

HIDDEN = "[removed]"

S = r"[\s.\-_/\u2010-\u2015\u2212\u200b-\u200f]{0,3}"  # what people type between the groups of a number
CURRENCY = r"rs|pkr|usd|rupees?|rupa?y\w*|rupia\w*|dollars?|lakhs?|lacs?|crores?|روپ\w*|لاکھ|کروڑ"
BEFORE = re.compile(rf"(?:\b(?:{CURRENCY}|balance|amount)\b\.?|[$€£₨])\s*(?:is|of|hai|:|=)?\s*$", re.I)
AFTER = re.compile(rf"\s*(?:(?:{CURRENCY})\b|/-)", re.I)
ACCOUNT = r"account|acct|a/c|khaa?ta|card|cnic|phone|mobile|اکاؤنٹ|کھاتہ|کارڈ|فون"
NUMBER = r"number|numbers|num|no|nambar|نمبر"

# Clear by their shape alone. \d also finds Urdu and Arabic digits.
SHAPES = re.compile("|".join([
    rf"(?<![A-Za-z0-9])PK{S}\d{{2}}{S}[A-Z]{{4}}(?:{S}[A-Z0-9]){{16}}(?![A-Za-z0-9])",  # IBAN
    rf"(?<!\d)\d{{5}}{S}\d{{7}}{S}\d(?!\d)",                                               # CNIC
    rf"(?<!\d)\d{{4}}(?:(?:,|{S})\d{{4}}){{3}}(?:{S}\d{{1,3}})?(?!\d)",                    # card, 16 to 19 digits
    rf"(?<!\d)\d{{4}}{S}\d{{6}}{S}\d{{5}}(?!\d)",                                          # card, 15 digits
    r"(?<!\d)\d{4}(?:[ -]\d{4}){2}[ -]\d{1,3}(?!\d)",                                      # account in groups of four
    rf"(?:\+|(?<!\d)00){S}\d{{1,3}}(?:{S}\d){{7,12}}(?!\d)",                               # phone with a country code
    rf"(?<!\d)(?:92{S}|0)3\d{{2}}{S}\d{{3}}{S}\d{{4}}(?!\d)",                              # mobile
    rf"(?<!\d)0\d{{2,4}}{S}\d{{6,8}}(?!\d)",                                               # landline
]), re.I)
LABELLED = re.compile(rf"((?:\b(?:{ACCOUNT})\s*(?:{NUMBER}|#)|\b(?:{NUMBER}))\b[\s.:=#-]*(?:is|hai|ہے)?[\s:=]*)(\d(?:[ -]?\d){{4,}})", re.I)
BARE = re.compile(rf"(\b(?:{ACCOUNT})[\s:=#-]+)(\d{{6,8}})(?!\d)", re.I)
RUN = re.compile(r"(?<!\d)\d+(?:-\d+)*")


def _money(text, start, end):
    return bool(BEFORE.search(text[max(0, start - 30):start]) or AFTER.match(text, end))


def _labelled(match):
    if _money(match.string, match.start(2), match.end(2)):
        return match.group()
    return match.group(1) + HIDDEN


def _bare(match):
    return match.group() if match.group(2).endswith("000") else _labelled(match)


def _run(match):
    """A long row of digits, with or without dashes"""
    parts = match.group().split("-")
    digits = "".join(parts)
    if len(parts) > 1:
        amounts = len(parts) == 2 and all(p[0] != "0" and p.endswith("00") for p in parts)  # 50000-100000
        private = len(digits) >= 10 and max(map(len, parts)) >= 4 and not amounts
    elif len(digits) > 11 or digits.startswith("0"):
        private = len(digits) >= 9
    else:
        private = len(digits) >= 9 and not digits.endswith("0000") and not _money(match.string, *match.span())
    return HIDDEN if private else match.group()


def mask(text):
    """The text with every private number replaced"""
    text = SHAPES.sub(HIDDEN, text)
    text = LABELLED.sub(_labelled, text)
    return RUN.sub(_run, BARE.sub(_bare, text))
