"""Tool 3: rules and conditions from the text of the SBP framework and the bank PDFs."""
import re

from db import ask
from search import FIELDS, search
from tools.common import find_bank, has_fees, no_fees_of, unknown_bank, words

# Words in the names of the account types that do not tell one type from another
COMMON = {"account", "banking", "business", "remittance", "digital", "value", "rupee", "non", "resident", "repatriable", "and"}

# The customers in the table of SBP for papers (Annex C), by the words of a question or its English rewrite
CUSTOMERS = {"sole_proprietor": r"\bproprietor", "small_business_freelancer": r"\bfreelanc|\bsmall business", "partnership": r"\bpartner(?!ship \(?llp)", "llp": r"\bllp\b|\blimited liability partner",
             "limited_company": r"\b(?:limited|private|public|pvt|my|our|a) (?:\w+ )?compan|\bcorporation", "foreign_company_office": r"\bforeign compan|\bliaison", "trust_club_society": r"\btrusts?\b|\bclubs?\b|\bsociet|\bassociation",
             "ngo_npo_charity": r"\bi?ngos?\b|\bnpos?\b|\bcharit|\bnon-?profit"}


def paper_rules(text):
    """The papers that SBP wants from each kind of customer that the text names (Annex C), as chunks. The search has only the footnotes of this table too."""
    chunks = {}
    for r in ask("""select r.customer_type, r.need, d.title, r.pdf_page, r.original_text from public.account_requirement r join public.document d using (doc_id)
                    where d.source_type = 'SBP' and r.kind = 'document' and r.customer_type = any(%s) order by r.req_id""", (list(CUSTOMERS),)):
        if re.search(f"(?i){CUSTOMERS[r['customer_type']]}", text):
            name, choice = r["customer_type"].replace("_", " "), r["need"] == "any_one"
            chunk = chunks.setdefault((name, r["pdf_page"]), {"id": f"table {name} {r['pdf_page']}", "document": r["title"], "pdf_page": r["pdf_page"], "pdf_page_end": r["pdf_page"],
                                                              "section": f"Annex - C > Documents/ papers to be obtained > {name}", "text": "", "role": "hit"})
            head = "2) Any one of the following documents:"  # the words of the PDF above such a list
            line = r["original_text"] if re.match(r"\w\) ", r["original_text"]) or not choice else f"- {r['original_text']}"
            chunk["text"] = "\n".join(filter(None, [chunk["text"], head if choice and head not in chunk["text"] else "", line]))
    return list(chunks.values())


def account_rules(text):
    """What the table of SBP (Annex D) says about each account type that the text names, as chunks: who can open it, limits, conditions. The words are those of
    the PDF. The search does not have this table, only its footnotes: the rows are in account_requirement."""
    said, chunks = set(words(text)), {}
    for r in ask("""select t.name, d.title, r.pdf_page, r.original_text from public.account_requirement r join public.account_type t using (account_type_id)
                    join public.document d using (doc_id) where d.source_type = 'SBP' order by r.req_id"""):
        if said & (set(words(r["name"])) - COMMON):
            chunk = chunks.setdefault((r["name"], r["pdf_page"]), {"id": f"table {r['name']} {r['pdf_page']}", "document": r["title"], "pdf_page": r["pdf_page"], "pdf_page_end": r["pdf_page"],
                                                                   "section": f"Annex - D > {r['name']} (in the limits, D = per day, M = per month; MFB = microfinance bank)", "text": "", "role": "hit"})
            chunk["text"] = "\n".join(filter(None, [chunk["text"], r["original_text"]]))
    return list(chunks.values())


def regs_search(original, rewrite=None, bank=None, k=5):
    """The k best chunks and, for each one, the chunk before and after it in the same document.

    bank    None or "SBP" = only the SBP rules
    chunks  first the hits, best first (role "hit", with place and score), then the others in the order of the document
            (role "neighbor", with neighbor_of). A neighbor that is a hit itself is only there as a hit.
    """
    if not (original or "").strip():
        return {"status": "ask", "ask": [{"what": "question", "options": []}], "chunks": []}
    code = None
    if (bank or "").strip() and bank.strip().upper() != "SBP":
        code, line = find_bank(bank)
        if not code:
            return unknown_bank(bank)
        if not has_fees(code, line):  # the PDF is the conventional one
            return {**no_fees_of(code, line), "chunks": []}
    hits = search(original, rewrite, code, k)
    ids = [h["id"] for h in hits]
    around = ask(f"""with all_chunks as (
                       select {FIELDS}, lag(id) over w as before, lead(id) over w as after from public.rag_chunk
                       where bank is not distinct from %s::text window w as (partition by document order by id))
                     select * from all_chunks where (before = any(%s) or after = any(%s)) and not id = any(%s)
                     order by document, id""", (code, ids, ids, ids))
    chunks = [{**h, "role": "hit", "place": n} for n, h in enumerate(hits, 1)]
    for r in around:  # the rows are kept for the whole message (db.once), so they are copied and not changed
        chunks.append({**{k: v for k, v in r.items() if k not in ("before", "after")}, "role": "neighbor", "neighbor_of": [i for i in (r["before"], r["after"]) if i in ids]})
    return {"status": "ok", "bank": code or "SBP", "chunks": chunks}
