"""Phase 2 step 3: text search in the rag_chunk table.

    from search import search
    search("Ghar bethe account khul sakta hai?", "Can I open an account from home?", None)

    python src/search.py --bank HBL "original question" "rewritten question"

The original question and its English rewrite are both compared with every chunk of one bank (None = SBP only).
The two lists are merged with reciprocal rank fusion: a chunk gets 1 / (60 + its place) from each list.
"""
import argparse
import sys
from functools import lru_cache

from compare_embeddings import MODELS  # the same model and prefixes as in the test
from db import ask

MODEL, QUERY, PASSAGE = MODELS["e5"]
RRF = 60
FIELDS = "id, bank, document, pdf_page, pdf_page_end, section, text, question, source"


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL, device="cpu")


def embed(texts):
    """Vectors of length 1, written the way pgvector reads them"""
    return ["[" + ",".join(f"{x:.9g}" for x in v) + "]"
            for v in model().encode(texts, normalize_embeddings=True, show_progress_bar=False)]


def search(original, rewrite, bank, k=5):
    """The k best chunks of one bank (None = SBP), best first, each with its fields and its score."""
    if not (original or "").strip():
        raise ValueError("The question is empty")
    if k < 1:
        raise ValueError("k must be 1 or more")
    asked = [t.strip() for t in (original, rewrite) if (t or "").strip()]
    vectors = embed([QUERY + t for t in asked])
    place = "1.0::float8 / (%s + row_number() over (order by embedding operator(extensions.<=>) %s::extensions.vector, id))"
    found = ask(
        f"""select {FIELDS}, {' + '.join([place] * len(vectors))} as score
            from public.rag_chunk where bank is not distinct from %s::text
            order by score desc, id limit %s""",
        [x for v in vectors for x in (RRF, v)] + [bank, k])
    if not found:  # a wrong bank code must not look like "nothing found"
        raise ValueError(f"No chunks for bank {bank!r}")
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
