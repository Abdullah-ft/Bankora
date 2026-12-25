"""Side-by-side answers: several banks in one table, and the cards of one bank. Written by the program from the results of the tools, without an LLM.

A table is {"over", "title", "first", "columns", "rows": [{"name", "cells"}]}. A cell is a list of blocks {"fees": [{"who", "fee"}], "more", "note", "page"}.
The website draws the table, the terminal gets the same facts from grid().
"""
import re
import textwrap
from collections import Counter
from decimal import Decimal

from answers import BANK_NAMES, _condition, _in_language, _money, _tax, _valid, NOT_STATED, say, with_page
from tools.common import ALL_CARDS, MCB_FREE
from tools.cost_calculator import work_out

WIDTH = 112  # characters of a table in the terminal
MAX_NAMES = 2  # special accounts of one bank that are named
AMOUNTS = ("percent", "fixed_amount", "min_amount", "max_amount")
LINES = {"islamic": "Ameen", "conventional": "conventional"}  # UBL is the only bank with both kinds in the data


def money(value, currency):
    return _money(value, currency).replace("USD ", "US$")


def short_fee(row, language):
    """The fee in as few words as possible: "up to 0.1% (min US$5, max US$100)" """
    if row["status"] != "charged":
        if row["status"] == "not_found":
            return say(language, "missing")
        if row["status"] == "at_actual":
            return NOT_STATED if (row["condition_note"] or "").startswith(NOT_STATED) else "actual cost, amount not stated"
        return {"free": "free", "not_offered": "not offered"}[row["status"]]
    text = " + ".join(filter(None, [row["percent"] is not None and f"{row['percent']}%", row["fixed_amount"] is not None and money(row["fixed_amount"], row["currency"])]))
    limits = ", ".join(f"{word} {money(row[field], row['currency'])}" for field, word in (("min_amount", "min"), ("max_amount", "max")) if row[field] is not None)
    return ("up to " if row["is_up_to"] else "") + text + (f" ({limits})" if limits else "")


def _sentences(note):
    return [s for s in re.split(r"(?<=\.)\s+(?=[A-Z])", note or "") if s]


def _card(row):
    """The name of the card. "UBL VISA ..." and "UBL Ameen VISA ..." are the same card of the two kinds of banking."""
    name = row["card"] or ""
    return re.sub(r"^UBL (Ameen )?", "", name) if row["bank"] == "UBL" else name


def cell(rows, language, without_swift=False, cards=True):
    """The blocks for these fee rows. Rows that differ only in card and amount share a block. without_swift: SWIFT has its own column"""
    both, merged = len({r["product_line"] for r in rows}) > 1, {}
    for r in rows:
        note = _condition(r) if r["status"] != "not_found" else None
        if note and without_swift:
            note = re.sub(r"SWIFT[^.]*charges(?: of Rs\. [\d,]+)? are added\.\s*", "", note).strip() or None
        tax = _tax(r) if r["status"] == "charged" else None
        period = r["period"].replace("_", " ") if r["period"] and r["period"] != "none" and r["status"] in ("charged", "free") else None
        who = ", ".join(filter(None, [_card(r) if cards and r["card"] != ALL_CARDS else None, r["account"]]))
        key = (who, short_fee(r, language), period, None if tax == "tax is extra" else tax, note)
        merged.setdefault(key, []).append(r)
    blocks = {}
    for (who, fee, period, tax, note), same in merged.items():
        lines = {r["product_line"] for r in same}
        tag = LINES[lines.pop()] if both and len(lines) == 1 else None
        block = blocks.setdefault((period, tax, note, tag), {"fees": {}, "pages": {}})
        block["fees"].setdefault(fee, []).append(who)
        for r in same:
            if r["pdf_page"]:
                block["pages"].setdefault(r["product_line"], set()).add(r["pdf_page"])
    notes = [_sentences(note) for _, _, note, _ in blocks]
    common = [s for s in notes[0] if all(s in n for n in notes)] if len(notes) > 2 else []  # said once, below the others
    return [{"fees": [{"who": _who(whos, tag), "fee": fee} for fee, whos in b["fees"].items()],
             "more": ", ".join(filter(None, [period, _in_language(tax, language)])) or None, "note": " ".join(s for s in _sentences(note) if s not in common) or None,
             "page": _pages(b["pages"])} for (period, tax, note, tag), b in blocks.items()
            ] + [{"fees": [], "more": None, "note": say(language, "all", text=" ".join(common)), "page": None}] * bool(common)


def _pages(of_line):
    """"14", or "41 conventional, 81 Ameen" if the same fee stands in both lists of UBL. of_line = {product line: pages}"""
    return ", ".join(", ".join(map(str, sorted(pages))) + (f" {LINES[line]}" if len(of_line) > 1 else "") for line, pages in sorted(of_line.items(), key=lambda i: min(i[1]))) or None


def _who(names, tag):
    names = ", ".join(filter(None, names))
    return (f"{names} ({tag})" if names and tag else names or tag) or None


def words_cell(text, page=None, note=None):
    return [{"fees": [{"who": None, "fee": text}], "more": None, "note": note, "page": page}]


def cell_text(blocks):
    out = []
    for b in blocks:
        text = "; ".join(f"{f['who']}: {f['fee']}" if f["who"] else f["fee"] for f in b["fees"])
        text += f", {b['more']}" if b["more"] else ""
        out.append(with_page(text, b["note"], b["page"]))
    return "\n".join(out)


def grid(table):
    """The table for the terminal: columns next to each other, long cells on several lines"""
    lines = [[table["first"], *table["columns"]], *([r["name"], *map(cell_text, r["cells"])] for r in table["rows"])]
    columns = list(zip(*lines))
    room = WIDTH - 3 * (len(columns) - 1)
    longest = [max(len(part) for text in column for part in text.split("\n")) for column in columns]
    widths = [min(longest[0], 48), *longest[1:]]
    least = [min(20, max(len(w) for text in column for w in text.split() or [""])) for column in columns]
    while sum(widths) > room and any(w > m for w, m in zip(widths, least)):  # the widest column gives way, but no word is cut
        widths[max((n for n in range(len(widths)) if widths[n] > least[n]), key=widths.__getitem__)] -= 1
    out, tall = [], any(len(b) > 1 or b and b[0]["note"] for r in table["rows"] for b in r["cells"])
    for n, line in enumerate(lines):
        cells = [[p for part in text.split("\n") for p in (textwrap.wrap(part, w, break_on_hyphens=False) or [""])] for text, w in zip(line, widths)]
        for i in range(max(map(len, cells))):
            out.append(" | ".join((c[i] if i < len(c) else "").ljust(w) for c, w in zip(cells, widths)).rstrip())
        if n == 0 or tall and n < len(lines) - 1:
            out.append("-+-".join("-" * w for w in widths))
    return "\n".join(out)


def valid(results, language):
    """(the line with the sources, the lists). Banks with the same period share a line."""
    lists = list({v["source"]: v for rows in results if (v := _valid([r for r in rows if r["source"]]))}.values())
    periods = {}
    for v in lists:
        periods.setdefault((v["valid"], v["future"]), []).append(v["source"])
    return "\n".join(say(language, "valid", source="; ".join(names), valid=period) + (say(language, "future") if future else "")
                     for (period, future), names in periods.items()), lists


def _section(before, tables, after):
    before, after = list(filter(None, before)), list(dict.fromkeys(filter(None, after)))
    return {"kind": "table", "text": "\n".join([*before, *("\n" + grid(t) + "\n" for t in tables), *after]), "compare": tables, "before": before, "after": after}


# ---------- fees of several banks ----------

def _which(row):
    """What tells this row from the others of the bank, in a few words"""
    note = (_condition(row) or "").rstrip(".")
    label = _card(row) if row["card"] and row["card"] != ALL_CARDS else None
    if label:
        return label + (", with a condition" if "free only" in note.lower() else "")
    return note if len(note) <= 60 else "with a condition" if note else None


def _named(rows_of, language):
    """"HBL; Meezan Bank (Current account)" """
    out = []
    for name, (rows, every) in rows_of.items():
        which = list(dict.fromkeys(filter(None, map(_which, rows)))) if len({short_fee(r, language) for r in every}) > 1 else []
        out.append(f"{name} ({'; '.join(which)})" if which else name)
    return "; ".join(out)


WAIVED = r"(?i)pays nothing|\bwaived with|\bis free with"


def waived(by_bank, language):
    """The banks whose fee is not taken with a condition, such as an average balance"""
    names = [name for name, rows in by_bank.items() if any(r["status"] == "charged" and re.search(WAIVED, r["condition_note"] or "") for r in rows)]
    return say(language, "free with", banks="; ".join(names)) if names else None


def lowest(by_bank, language):
    """The free ones, or else the lowest fee. None if the fees can not be compared: another currency, period or kind of fee."""
    found = {name: [r for r in rows if r["status"] in ("charged", "free")] for name, rows in by_bank.items()}
    found = {name: rows for name, rows in found.items() if rows}
    if len(found) < 2:
        return None
    free = {name: ([r for r in rows if r["status"] == "free"], rows) for name, rows in found.items() if any(r["status"] == "free" for r in rows)}
    if free:
        return say(language, "free at", banks=_named(free, language))
    every = [r for rows in found.values() for r in rows]
    if all(r["percent"] is not None and r["fixed_amount"] is None and r["currency"] == "PKR" and r["max_amount"] is None and not r["is_up_to"] for r in every):
        best = min(every, key=lambda r: (r["percent"], r["min_amount"] or 0))
        if any((r["min_amount"] or 0) < (best["min_amount"] or 0) for r in every):
            return None
        same = [r for r in every if (r["percent"], r["min_amount"]) == (best["percent"], best["min_amount"])]
        banks = {name: ([r for r in rows if r in same], rows) for name, rows in found.items() if any(r in same for r in rows)}
        return say(language, "lowest", banks=_named(banks, language), fee=short_fee(best, language))
    simple = [r for r in every if r["percent"] is None and r["fixed_amount"] is not None and r["currency"] == "PKR"]
    if not simple:
        return None
    period = Counter(r["period"] for r in simple).most_common(1)[0][0]
    simple = [r for r in simple if r["period"] == period]
    if sum(any(r in simple for r in rows) for rows in found.values()) < 2 or any(not any(r in simple for r in rows) for rows in found.values()):
        return None
    best = min(r["fixed_amount"] for r in simple)
    banks = {name: (mine, rows) for name, rows in found.items() if (mine := [r for r in rows if r in simple and r["fixed_amount"] == best])}
    fee = ", ".join(filter(None, [money(best, "PKR"), period and period.replace("_", " ")]))
    return say(language, "lowest" if len(simple) == len(every) else "lowest rupees", banks=_named(banks, language), fee=fee)


def in_rupees(rows, amount):
    """What these rows cost for this amount, before tax. None if it is not one amount in rupees."""
    fees = {work_out({**r, **{f: None if r[f] is None else Decimal(str(r[f])) for f in AMOUNTS}}, Decimal(amount), 0, 0)[0] for r in rows}
    return fees.pop() if len(fees) == 1 else None


def _why_no_total(rows, language):
    money_ = {r["currency"] for r in rows if r["status"] == "charged" and r["currency"] != "PKR" and any(r[f] is not None for f in AMOUNTS[1:])}
    why = [say(language, "in dollars", currency="US$" if c == "USD" else c) for c in sorted(money_)]
    return [*why, *([NOT_STATED] if any(short_fee(r, language) == NOT_STATED for r in rows) else [])]


def fees(found, services, language, amount=None, summed=()):
    """found = [(name of the bank, {service: result of fee_lookup, or a text})]. summed = services that are paid together: with an amount, a total."""
    first, mcb_free, missing, taxed, own, before = {s: {} for s in services}, False, False, False, [], []
    rows, totals = [], {}
    swift = "SWIFT charge" in services and len(services) > 1
    for name, results in found:
        cells, special = [], []
        for s in services:
            result = results[s]
            if isinstance(result, str):
                cells.append(words_cell(result))
                continue
            mine = result.get("rows") or [r for r in result.get("other_rows", []) if not r["account_type"]]
            first[s][name] = mine
            mcb_free |= any(MCB_FREE in r["notes"] for r in mine)
            taxed |= any(_tax(r) == "tax is extra" for r in mine)
            missing |= not mine or any(r["status"] == "not_found" for r in mine)
            cells.append(cell(mine, language, swift and s != "SWIFT charge") if mine else words_cell(say(language, "missing")))
            special += [r["account"] for r in result.get("other_rows", []) if r["account"]]
        if amount and summed:
            parts = [first[s].get(name) or [] for s in summed]
            sums = [in_rupees(p, amount) if p else None for p in parts]
            if None not in sums:
                totals[name] = sum(sums)
            why = _why_no_total([r for p in parts for r in p], language) or [say(language, "missing")]
            cells.append(words_cell(_total(totals[name]) if name in totals else say(language, "no total", why="; ".join(why))))
        rows.append({"name": name, "cells": cells})
        if special := list(dict.fromkeys(special)):
            names = ", ".join(special[:MAX_NAMES])
            own.append(f"{name}: " + (say(language, "and more", names=names, n=len(special) - MAX_NAMES) if len(special) > MAX_NAMES else names))
    if amount and summed:
        if totals:
            best = min(totals.values())
            others = [r["name"] for r in rows if r["name"] not in totals]
            before.append(say(language, "lowest total" if others else "lowest", banks=", ".join(n for n, t in totals.items() if t == best), fee=_total(best), others=", ".join(others)))
    else:
        for s in services:
            line = lowest(first[s], language)
            line = " ".join(filter(None, [line, line and waived(first[s], language)]))
            before.append(f"{s}: {line}" if line and len(services) > 1 else line)
    columns = [*services, *([say(language, "total for", amount=_total(Decimal(amount)))] if amount and summed else [])]
    table = {"over": say(language, "comparison"), "title": "; ".join(services), "first": say(language, "bank column"), "columns": columns, "rows": rows}
    after = [taxed and say(language, "tax extra"), mcb_free and say(language, "mcb free"), missing and say(language, "not free"), own and say(language, "own fees", names="; ".join(own))]
    return _section(before, [table], after)


def _total(value):
    return _money(int(value) if value == value.to_integral_value() else float(value))


# ---------- the cost of a purchase abroad ----------

def costs(found, amount, card, language):
    """found = [(name, [(provinces, result of cost_calculator)] or a text)]"""
    known = [(name, cases) for name, cases in found if not isinstance(cases, str)]
    columns = {}  # {(tax status, the totals of all banks): (provinces, numbers of the cases)}: provinces where every bank costs the same share a column
    for n, (places, result) in enumerate(known[0][1] if known else []):
        same = columns.setdefault((result["filer"], *(cases[n][1]["total"] for _, cases in known)), ([], []))
        same[0].extend(places)
        same[1].append(n)
    heads = {numbers[0]: f"{', '.join(places)}; {key[0].replace('_', '-')}" for key, (places, numbers) in columns.items()}
    rows, lists, paypak, conditions = [], [], [], []
    for name, cases in found:
        if isinstance(cases, str):
            rows.append({"name": name, "cells": [words_cell(cases)] + [[] for _ in heads]})
            continue
        fee, result = cases[0][1]["parts"][0], cases[0][1]
        notes = list(dict.fromkeys(filter(None, (r["condition_note"] for r in result["fee_rows"] if len(result["fee_rows"]) == 1 or r["card"] == ALL_CARDS))))
        conditions += [f"{name}: {n[:1].upper()}{n[1:]}" for n in notes]
        rate = words_cell(f"{_money(fee['amount'])} = {short_fee(result['fee_rows'][0], language)}", ", ".join(map(str, fee["pdf_pages"])))
        rows.append({"name": name, "cells": [rate, *(words_cell(_money(cases[n][1]["total"])) for n in heads)]})
        lists.append(result["fee_rows"])
        paypak += [f"{name}: {', '.join(result['paypak_only_cards'])}"] if result["paypak_only_cards"] else []
    before, after = [], []
    if known:
        least = [min(cases[n][1]["total"] for _, cases in known) for n in range(len(known[0][1]))]
        best = [(name, cases) for name, cases in known if [c["total"] for _, c in cases] == least]
        if best and len(known) > 1:
            before = [say(language, "lowest cost", banks="; ".join(name for name, _ in best), fee=_money(best[0][1][0][1]["parts"][0]["amount"]))]
        cases = known[0][1]
        on_fee = dict.fromkeys(f"{', '.join(places)} {c['parts'][1]['rate']}" for places, c in cases)
        advance = dict.fromkeys(f"{c['filer'].replace('_', '-')} {c['parts'][2]['rate']}" for _, c in cases)
        after = [f"Extra = bank fee + tax on the bank fee ({'; '.join(on_fee)}) + advance tax 236Y on the payment ({', '.join(advance)}).", say(language, "gap"), *conditions,
                 paypak and say(language, "paypak total", cards="; ".join(paypak))]
    title = say(language, "purchase abroad", amount=_total(Decimal(amount)), card=card)
    columns = [say(language, "bank fee"), *(say(language, "total case", case=h) for h in heads.values())]
    table = {"over": say(language, "comparison"), "title": title, "first": say(language, "bank column"), "columns": columns, "rows": rows}
    return _section([f"{title}:", *before], [table], after), lists


# ---------- the cards of one bank ----------

def cards(name, issue, annual, kind, language):
    """The cards of a bank with both fees. issue and annual = results of fee_lookup. None if the list has no card."""
    rows = {k: [r for r in result.get("rows", []) if r["card"] and r["card"] != ALL_CARDS and r["status"] != "not_found"] for k, result in (("annual", annual), ("issuance", issue))}
    names = {}
    for k in ("annual", "issuance"):
        for r in rows[k]:
            names.setdefault((r["card"], r["product_line"]), {}).setdefault(k, []).append(r)
    if not names:
        return None
    shown = [k for k in ("annual", "issuance") if rows[k]]
    common = [s for s in _sentences(_condition(rows[shown[0]][0])) if len(names) > 1 and all(s in _sentences(_condition(r)) for r in rows[shown[0]])]
    out = []
    for (card, _), found in names.items():
        cells, pages = [], sorted({r["pdf_page"] for mine in found.values() for r in mine})
        said = set(common)
        for k in shown:
            blocks = []
            for r in found.get(k, []):
                rest = " ".join(s for s in _sentences(_condition(r)) if s not in said)
                said |= set(_sentences(_condition(r)))  # the same condition is not written for both fees
                blocks += words_cell(short_fee(r, language), None, rest or None)
                blocks[-1]["more"] = r["period"].replace("_", " ") if k == "annual" and r["period"] != "yearly" else None
            cells.append(blocks or words_cell(say(language, "missing")))
        out.append({"name": card, "cells": [*cells, words_cell(", ".join(map(str, pages)))]})
    special = [r["card"] for result in (annual, issue) for r in result.get("other_rows", []) if r["account_type"] and r["card"] and r["card"] != ALL_CARDS and " / " not in r["card"]
               and r["card"] not in {c for c, _ in names}]
    columns = [*(say(language, k) for k in shown), say(language, "page column")]
    title = say(language, "cards title", bank=name, n=len(names), kind=f"{kind} card".strip())
    table = {"over": name, "title": f"{kind} cards".strip(), "first": say(language, "card column"), "columns": columns, "rows": out}
    after = [common and say(language, "all have", what=say(language, shown[0]), text=" ".join(common).rstrip(".")), say(language, "tax extra"),
             *(say(language, "column missing", what=say(language, k)) for k in ("annual", "issuance") if k not in shown),
             special and say(language, "special cards", names=", ".join(sorted(set(special))))]
    return _section([f"{title}:"], [table], after)


def bank_name(code, line=None):
    return BANK_NAMES[code] + (f" {LINES[line]}" if code == "UBL" and line else "")
