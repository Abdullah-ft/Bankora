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
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

import get_model
from db import ask

QUERY, PASSAGE = "query: ", "passage: "  # what multilingual-e5-small wants before a question and before a chunk
LONGEST = 512  # tokens that the model reads
TOGETHER = 8   # texts that it reads at the same time
# The switch for keyword search and reranker. Off: on the 30 questions of the test both make the search worse (compare_search.py)
HYBRID = False
RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RRF = 60
RERANKED = 20  # the reranker gets the best 20
FIELDS = "id, bank, document, pdf_page, pdf_page_end, section, text, question, source"


def passage(chunk, with_question):
    """The text of a chunk that is embedded"""
    parts = [chunk["bank"] or "SBP", chunk["section"], chunk["question"] if with_question else None, chunk["text"]]
    return "\n".join(p for p in parts if p)


def words(text):
    """Small letters and numbers; 50,000 is one word."""
    return re.findall(r"[^\W_]+", re.sub(r"(?<=\d),(?=\d)", "", text.lower()))


def order(own, scores):
    """Chunk numbers, best score first. Equal scores keep the order of the file."""
    return [own[i] for i in np.argsort(-np.asarray(scores), kind="stable")]


def by_words(texts, question):
    """BM25: the numbers of the texts that share a word with the question, best first"""
    from rank_bm25 import BM25Okapi
    texts, asked = [words(t) for t in texts], words(question)
    scores = BM25Okapi(texts).get_scores(asked)
    return [i for i in order(range(len(texts)), scores) if set(texts[i]) & set(asked)]


@lru_cache(maxsize=1)
def model():
    """(session, tokenizer) of multilingual-e5-small as ONNX, see get_model.py. On the 30 questions of the test it finds the same as with torch."""
    import onnxruntime
    from tokenizers import Tokenizer
    folder = Path(get_model.fetch())
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = min(4, os.cpu_count() or 1)
    return onnxruntime.InferenceSession(str(folder / "model_fp16.onnx"), options, providers=["CPUExecutionProvider"]), tokenizer


def tokens(text):
    """How long the text is for the model. It reads the first LONGEST only."""
    return len(model()[1].encode(text).ids)


def embed(texts):
    """Vectors of length 1, written the way pgvector reads them"""
    session, tokenizer = model()
    wanted, found = {i.name for i in session.get_inputs()}, []
    for start in range(0, len(texts), TOGETHER):
        read = tokenizer.encode_batch(texts[start:start + TOGETHER])
        size = min(LONGEST, max(len(r.ids) for r in read))
        ids, mask = (np.array([part(r)[:size] for r in read], dtype=np.int64) for part in (lambda r: r.ids, lambda r: r.attention_mask))
        for row, r in zip(ids, read):
            if sum(r.attention_mask) > size:  # a text that was cut still needs its end mark
                row[-1] = tokenizer.token_to_id("</s>")
        given = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        states = session.run(None, {name: value for name, value in given.items() if name in wanted})[0].astype(np.float64)
        means = (states * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        found += list(means / np.linalg.norm(means, axis=1, keepdims=True))
    return ["[" + ",".join(f"{x:.9g}" for x in v) + "]" for v in found]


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
