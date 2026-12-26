"""Phase 2 step 2b: compares search setups on the 30 test questions. No LLM and no database.
Run rewrite_questions.py first.

    python src/compare_retrieval.py --local                 # e5-small setups, on this computer
    python src/compare_retrieval.py --remote e5-large       # embeddings from OpenRouter
    python src/compare_retrieval.py --remote bge-m3
    add --json out.json to save every ranking

Every chunk is embedded as bank + section + question + text. Only chunks of the question's bank are searched.

Merging is reciprocal rank fusion: a chunk gets 1 / (60 + its place) from every list, and the sums are sorted.
All lists count the same. 60 is the usual constant. BM25 only lists chunks that share a word with the question.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

import httpx
import numpy as np
from dotenv import load_dotenv

from compare_embeddings import CHUNKS, MODELS, QUESTIONS, ROMAN_URDU, ROOT, passage

REWRITES = ROOT / "data/extracted/question_rewrites.json"
RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"
RRF = 60
RERANKED = 20  # the reranker gets the best 20 of setup c
REMOTE = {"e5-large": ("intfloat/multilingual-e5-large", "query: ", "passage: ", 512),
          "bge-m3": ("baai/bge-m3", "", "", 8192)}


def words(text):
    """Small letters and numbers; 50,000 is one word."""
    return re.findall(r"[^\W_]+", re.sub(r"(?<=\d),(?=\d)", "", text.lower()))


def order(own, scores):
    """Chunk numbers, best score first. Equal scores keep the order of the file."""
    return [own[i] for i in np.argsort(-np.asarray(scores), kind="stable")]


def merge(*lists):
    points = {}
    for one in lists:
        for place, i in enumerate(one, 1):
            points[i] = points.get(i, 0) + 1 / (RRF + place)
    return sorted(points, key=lambda i: (-points[i], i))


def by_words(texts, question):
    """BM25: the numbers of the texts that share a word with the question, best first"""
    from rank_bm25 import BM25Okapi
    texts, asked = [words(t) for t in texts], words(question)
    scores = BM25Okapi(texts).get_scores(asked)
    return [i for i in order(range(len(texts)), scores) if set(texts[i]) & set(asked)]


def remote_vectors(model, texts):
    """Vectors of length 1 from OpenRouter, or an error text without the key."""
    load_dotenv(ROOT / ".env")
    key = os.getenv("OPENROUTER_API_KEY") or os.getenv("OpenRouter_API_KEY")
    if not key:
        sys.exit("OPENROUTER_API_KEY is missing in .env")
    found = []
    for start in range(0, len(texts), 32):
        part = texts[start:start + 32]
        answer = httpx.post("https://openrouter.ai/api/v1/embeddings", headers={"Authorization": f"Bearer {key}"},
                            json={"model": model, "input": part, "encoding_format": "float"}, timeout=120)
        data = answer.json() if answer.status_code == 200 else {}
        if len(data.get("data", [])) != len(part):
            sys.exit(f"SKIPPED {model}: HTTP {answer.status_code}, {len(data.get('data', []))} of {len(part)} vectors")
        found += [d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"])]
    found = np.array(found, dtype=np.float32)
    return found / np.linalg.norm(found, axis=1, keepdims=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    what = args.add_mutually_exclusive_group(required=True)
    what.add_argument("--local", action="store_true")
    what.add_argument("--remote", choices=list(REMOTE))
    args.add_argument("--json", type=Path, help="save every ranking in this file")
    args = args.parse_args()

    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    rewrites = {r["no"]: r for r in json.loads(REWRITES.read_text(encoding="utf-8"))["rewrites"]}
    if any(rewrites[q["no"]]["question"] != q["question"] for q in questions):
        sys.exit("question_rewrites.json was made from other questions.")
    first = [q["question"] for q in questions]
    second = [rewrites[q["no"]]["rewrite"] for q in questions]
    texts = [passage(c, True) for c in chunks]
    own = [[i for i, c in enumerate(chunks) if c["bank"] == q["bank"]] for q in questions]

    if args.local:
        from sentence_transformers import CrossEncoder, SentenceTransformer
        name, ask, give = MODELS["e5"]
        model = SentenceTransformer(name, device="cpu")
        def embed(some):
            return model.encode(some, normalize_embeddings=True)
    else:
        name, ask, give, _ = REMOTE[args.remote]
        def embed(some):
            return remote_vectors(name, some)

    vectors = embed([give + t for t in texts])
    by_first, by_second = ([order(o, vectors[o] @ v) for o, v in zip(own, embed([ask + t for t in some]))]
                           for some in (first, second))
    both = [merge(a, b) for a, b in zip(by_first, by_second)]
    setups = {f"{name}: original only": by_first, f"{name}: original + rewrite": both}

    if args.local:
        by_word = [[o[i] for i in by_words([texts[i] for i in o], text)] for o, text in zip(own, second)]
        with_words = [merge(a, b, w) for a, b, w in zip(by_first, by_second, by_word)]
        reranker = CrossEncoder(RERANKER, device="cpu")
        reranked = [order(r[:RERANKED], reranker.predict([(text, texts[i]) for i in r[:RERANKED]], show_progress_bar=False))
                    for r, text in zip(with_words, second)]
        setups = {f"{name}: original only (old)": by_first, "a) rewrite only": by_second, "b) original + rewrite": both,
                  "c) b + BM25": with_words, "d) c + reranker": reranked}

    saved = []
    for title, ranking in setups.items():
        ids = {q["no"]: [chunks[i]["id"] for i in r] for q, r in zip(questions, ranking)}
        place = {q["no"]: next((n for n, i in enumerate(ids[q["no"]], 1) if i in q["expected_ids"]), None) for q in questions}
        cells = []
        for group in (lambda n: n not in ROMAN_URDU, lambda n: n in ROMAN_URDU, lambda n: True):
            places = [p or 999 for n, p in place.items() if group(n)]
            cells += [f"{sum(p <= k for p in places)}/{len(places)}" for k in (1, 3, 5)]
        print(f"{title:55} " + " ".join(f"{c:>6}" for c in cells))
        saved.append({"setup": title, "place": place, "ids": ids})
    if args.json:
        args.json.write_text(json.dumps(saved, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
