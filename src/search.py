"""Phase 2 step 3: text search in the rag_chunk table.

    from search import search
    search("Ghar bethe account khul sakta hai?", "Can I open an account from home?", None)

    python src/search.py --bank HBL "original question" "rewritten question"

The original question and its English rewrite are both compared with every chunk of one bank (None = SBP only).
The two lists are merged with reciprocal rank fusion: a chunk gets 1 / (60 + its place) from each list.

HYBRID = True adds two things for a question with an English rewrite: a third list from keyword search (BM25), and a
cross-encoder that reads the best 20 again and puts them in a new order. compare_search.py shows what each adds.
"""
import argparse
import logging
import sys
from functools import lru_cache

from compare_embeddings import MODELS, passage  # the same model, prefixes and texts as in the test
from compare_retrieval import RERANKED, RERANKER, RRF, by_words, order
from db import ask

MODEL, QUERY, PASSAGE = MODELS["e5"]
# The switch for keyword search and reranker. Off: on the 30 questions of the test both make the search worse (compare_search.py)
HYBRID = False
FIELDS = "id, bank, document, pdf_page, pdf_page_end, section, text, question, source"


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL, device="cpu")


def embed(texts):
    """Vectors of length 1, written the way pgvector reads them"""
    return ["[" + ",".join(f"{x:.9g}" for x in v) + "]"
            for v in model().encode(texts, normalize_embeddings=True, show_progress_bar=False)]


@lru_cache(maxsize=1)
def reranker():
    """The cross-encoder, or None if it can not be loaded. It is tried once: the search then goes on without it."""
    try:
        from sentence_transformers import CrossEncoder
        return CrossEncoder(RERANKER, device="cpu")
    except Exception as e:
        logging.getLogger("uvicorn.error").warning("The reranker can not be loaded (%s). The search goes on with vectors alone.", type(e).__name__)
        return None


def load():
    """Loads what the first question needs"""
    embed(["ready"])
    if HYBRID:
        reranker()


def _with_words(found, rewrite):
    """All chunks of the bank with the places of BM25 added, best first"""
    points = {i: 1 / (RRF + place) for place, i in enumerate(by_words([passage(r, True) for r in found], rewrite), 1)}
    found = [{**r, "score": r["score"] + points.get(i, 0)} for i, r in enumerate(found)]
    return sorted(found, key=lambda r: (-r["score"], r["id"]))


def _reranked(found, rewrite):
    """The best 20 in the order of the cross-encoder, then the others"""
    best = found[:RERANKED]
    scores = reranker().predict([(rewrite, passage(r, True)) for r in best], show_progress_bar=False)
    return [{**best[i], "score": float(scores[i])} for i in order(range(len(best)), scores)] + found[RERANKED:]


def search(original, rewrite, bank, k=5, hybrid=None, rerank=True):
    """The k best chunks of one bank (None = SBP), best first, each with its fields and its score.
    hybrid: with keyword search and reranker; None = as HYBRID says. rerank=False: keyword search alone, for the comparison."""
    if not (original or "").strip():
        raise ValueError("The question is empty")
    if k < 1:
        raise ValueError("k must be 1 or more")
    rewrite = (rewrite or "").strip()
    hybrid = bool(HYBRID if hybrid is None else hybrid) and bool(rewrite) and (not rerank or reranker() is not None)
    asked = [t.strip() for t in (original, rewrite) if t.strip()]
    vectors = embed([QUERY + t for t in asked])
    place = "1.0::float8 / (%s + row_number() over (order by embedding operator(extensions.<=>) %s::extensions.vector, id))"
    found = ask(
        f"""select {FIELDS}, {' + '.join([place] * len(vectors))} as score
            from public.rag_chunk where bank is not distinct from %s::text
            order by score desc, id limit %s""",
        [x for v in vectors for x in (RRF, v)] + [bank, None if hybrid else k])  # no limit = all chunks of the bank
    if not found:  # a wrong bank code must not look like "nothing found"
        raise ValueError(f"No chunks for bank {bank!r}")
    if hybrid:
        found = _with_words(found, rewrite)
        found = (_reranked(found, rewrite) if rerank else found)[:k]
    return found


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("original")
    args.add_argument("rewrite", nargs="?")
    args.add_argument("--bank", help="HBL, UBL, MCB, ABL or MEEZAN. Leave it out for the SBP rules.")
    args.add_argument("-k", type=int, default=5)
    args = args.parse_args()
    for r in search(args.original, args.rewrite, args.bank, args.k):
        print(f"{r['id']}  {r['score']:.4f}  {r['document']}, PDF page {r['pdf_page']}\n    {r['question']}\n    {r['text'][:200]!r}")


if __name__ == "__main__":
    main()
