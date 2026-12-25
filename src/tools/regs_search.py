"""Tool 3: rules and conditions from the text of the SBP framework and the bank PDFs."""
from db import ask
from search import FIELDS, search
from tools.common import find_bank, has_fees, no_fees_of, unknown_bank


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
    for r in around:
        before, after = r.pop("before"), r.pop("after")
        chunks.append({**r, "role": "neighbor", "neighbor_of": [i for i in (before, after) if i in ids]})
    return {"status": "ok", "bank": code or "SBP", "chunks": chunks}
