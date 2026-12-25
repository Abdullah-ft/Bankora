"""Shared by the tools: finding a bank, a card or an account by its words, and showing a fee row."""
import re
from datetime import date
from decimal import Decimal

from db import ask

ALL_CARDS = "All cards"
CARD_TYPES = {"debit", "credit", "charge"}
FILLERS = {"card", "account", "the", "my", "a", "an", "of", "for", "with", "and", "s"}
BANK_FILLERS = {"bank", "limited", "ltd", "the"}
# v_fee has no card_type, and a debit and a credit card can both be "All cards"
FEES = "select v.*, f.card_type from public.v_fee v join public.fee_item f using (fee_id)"
MEANING = {
    "charged": "The bank charges this fee.",
    "free": "The bank's PDF says there is no charge, if condition_note is met.",
    "at_actual": "The real cost is passed on. The PDF gives no amount.",
    "not_offered": "The bank does not offer this.",
    "not_found": "The bank's PDF does not give this fee. This does not mean it is free.",
}
MCB_FREE = "At MCB, free means Rs. 1 plus tax, unless SBP has ordered the service to be free (MCB PDF page 5)."


OTHER_BRANDS = {"unionpay", "union", "upi", "visa", "mastercard", "master", "badge"}
PAYPAK_NOTE = "A PayPak-only card may not work abroad. Confirm with the bank."


def words(text):
    """Small letters, without the plural s: 'Savings Accounts' = 'saving account'"""
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in re.findall(r"[^\W_]+", (text or "").lower())]


def find_bank(text):
    """(code, product line or None). (None, None) = not one of the banks in the database. "HBL Islamic" is found too, see has_fees."""
    said = set(words(text)) - BANK_FILLERS
    ameen, conventional = "ameen" in said, "conventional" in said  # "UBL conventional" = not UBL Ameen
    islamic = ameen or bool(said & {"islamic", "islami"})
    said -= {"ameen", "conventional", "islamic", "islami"}
    if ameen and not said:
        said = {"ubl"}
    fits = [b["code"] for b in ask("select code, name from public.bank")
            if said and said <= {b["code"].lower(), *words(b["name"])}]
    if len(fits) != 1 or (ameen and fits != ["UBL"]):
        return None, None
    return fits[0], "islamic" if islamic else "conventional" if conventional else None


def has_fees(code, line):
    """False: this bank has only the other fee list in the data, for example HBL Islamic. That says nothing about the accounts of the bank."""
    return not line or bool(ask("select 1 from public.v_fee where bank = %s and product_line = %s limit 1", (code, line)))


def no_fees_of(code, line):
    return {"status": "no_data", "message": f"{line.capitalize()} fees for this bank ({code}) are not in the data. This does not mean that the bank has no {line} accounts."}


def unknown_bank(text):
    banks = ", ".join(f"{b['code']} ({b['name']})" for b in ask("select code, name from public.bank order by code"))
    return {"status": "unknown_bank", "message": f"No data for the bank {text!r}. Banks in the database: {banks}."}


def name_words(text, bank):
    """The words that tell one card or account from another, without the words of the bank"""
    return set(words(text)) - FILLERS - {bank.lower(), "allied"}


def paypak_only(card_name):
    """A PayPak card without a second brand. Allied calls all its PayPak cards co-badged with UPI (PDF page 9)."""
    said = set(words(card_name))
    return "paypak" in said and not said & OTHER_BRANDS


def hay(row):
    """All words of a row that a card or account name can use"""
    line = {"ameen", "islamic"} if row["product_line"] == "islamic" else {"conventional"}
    return line | set(words(" ".join(filter(None, [row["card_name"], row["card_type"], row["bank_product_name"],
                                                   (row["account_type"] or "").replace("_", " ")]))))


def matching(rows, name, bank):
    """Rows whose card or account has these words. A full name wins: 'Visa Gold' is not 'Visa Gold Plus'."""
    exact = [r for r in rows if any(name_words(r[f], bank) - CARD_TYPES == name for f in ("card_name", "bank_product_name"))]
    return exact or [r for r in rows if name <= hay(r)]


def fee_of_card(rows, card):
    """The rows for one card of the bank (card = row with card_name, card_type, product_line): its own fee, or else the fee
    of its kind ("FCY Business Category" for the "VISA FCY Business Debit Card"), or else the fee of "All cards"."""
    rows = [r for r in rows if r["product_line"] == card["product_line"]]
    whole = name_words(card["card_name"], "")
    own = [r for r in rows if r["card_name"] == card["card_name"]]
    kind = [r for r in rows if r["card_name"] and r["card_type"] == card["card_type"]
            and name_words(r["card_name"], "") - CARD_TYPES - {"category"} <= whole]
    return own or kind or [r for r in rows if r["card_name"] == ALL_CARDS]


def plain(value):
    """Decimal and date as number and text, so that the answer can be written as JSON"""
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    return [plain(v) for v in value] if isinstance(value, (list, tuple)) else value


def show(row):
    """One fee row for the answer"""
    notes = [MCB_FREE] if row["bank"] == "MCB" and row["status"] == "free" else []
    if row["is_up_to"]:
        notes.append("The PDF says 'up to': the amount is a maximum.")
    return plain({
        "fee_id": row["fee_id"], "bank": row["bank"], "fee_group": row["category"], "service": row["service_name"],
        "status": row["status"], "meaning": MEANING[row["status"]],
        "percent": row["percent"], "fixed_amount": row["fixed_amount"], "min_amount": row["min_amount"],
        "max_amount": row["max_amount"], "is_up_to": row["is_up_to"], "currency": row["currency"], "period": row["frequency"],
        "tax_included": row["tax_included"], "tax_note": row["tax_note"], "waiver_balance": row["waiver_balance"],
        "condition_note": row["condition_note"], "notes": notes,
        "account_type": row["account_type"], "account": row["bank_product_name"], "card_type": row["card_type"],
        "card": row["card_name"], "product_line": row["product_line"],
        "source": row["source"], "pdf_page": row["pdf_page"], "printed_page": row["printed_page"],
        "valid_from": row["effective_from"], "valid_to": row["effective_to"]})


def terms(row):
    """What the customer pays, without card, account and page. The currency only counts if there is an amount in it."""
    money = (row["fixed_amount"], row["min_amount"], row["max_amount"])
    return (row["status"], row["percent"], *money, row["is_up_to"], row["tax_included"],
            row["currency"] if any(m is not None for m in money) else None)
