"""Phase 2 step 2: compares three local embedding models on the 30 test questions. No LLM, no database, no keys.
It only reads rag_chunks.json and retrieval_questions.json, and prints the result.

    python src/compare_embeddings.py                    # all three models
    python src/compare_embeddings.py --model bge        # one model
    python src/compare_embeddings.py --json out.json    # also saves every ranking

Needs sentence-transformers. The models are downloaded from Hugging Face the first time.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CHUNKS = ROOT / "data/extracted/rag_chunks.json"
QUESTIONS = ROOT / "data/extracted/retrieval_questions.json"
# short name: (model, prefix of a question, prefix of a chunk), as the model cards say
MODELS = {
    "minilm": ("sentence-transformers/all-MiniLM-L6-v2", "", ""),
    "bge": ("BAAI/bge-small-en-v1.5", "Represent this sentence for searching relevant passages: ", ""),
    "e5": ("intfloat/multilingual-e5-small", "query: ", "passage: "),
}
VERSIONS = {"with question": True, "without question": False}
# The question file has no language field. These numbers are Roman Urdu, sorted by hand; the others are English.
ROMAN_URDU = {1, 3, 5, 7, 9, 12, 13, 14, 16, 18, 20, 22, 23, 25, 26, 28, 30}


def passage(chunk, with_question):
    parts = [chunk["bank"] or "SBP", chunk["section"], chunk["question"] if with_question else None, chunk["text"]]
    return "\n".join(p for p in parts if p)


def rank(question, query_vector, chunks, vectors):
    """[(id, score)] of the chunks of the question's bank, best first. The vectors have length 1, so dot = cosine."""
    own = [i for i, c in enumerate(chunks) if c["bank"] == question["bank"]]
    scores = vectors[own] @ query_vector
    return [(chunks[own[i]]["id"], float(scores[i])) for i in np.argsort(-scores, kind="stable")]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    args = argparse.ArgumentParser()
    args.add_argument("--model", choices=list(MODELS), help="only this model")
    args.add_argument("--json", type=Path, help="save every ranking in this file")
    args = args.parse_args()
    from sentence_transformers import SentenceTransformer  # here, because the server imports this file and does not have it

    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in chunks}
    for q in questions:
        wrong = [i for i in q["expected_ids"] if i not in by_id or by_id[i]["bank"] != q["bank"]]
        if wrong or not q["expected_ids"]:
            sys.exit(f"Question {q['no']}: expected id missing or of another bank: {wrong}")
    groups = {"English": [q for q in questions if q["no"] not in ROMAN_URDU],
              "Roman Urdu": [q for q in questions if q["no"] in ROMAN_URDU], "all": questions}
    print(f"{len(chunks)} chunks, {len(questions)} questions: "
          + ", ".join(f"{len(v)} {k}" for k, v in groups.items() if k != "all"))

    saved = []
    for short in [args.model] if args.model else MODELS:
        name, query_prefix, passage_prefix = MODELS[short]
        model = SentenceTransformer(name, device="cpu")
        limit = model.max_seq_length
        asked = model.encode([query_prefix + q["question"] for q in questions], normalize_embeddings=True)
        for version, with_question in VERSIONS.items():
            texts = [passage_prefix + passage(c, with_question) for c in chunks]
            sizes = [len(ids) for ids in model.tokenizer(texts, truncation=False, verbose=False)["input_ids"]]
            long = {c["id"]: n for c, n in zip(chunks, sizes) if n > limit}
            vectors = model.encode(texts, normalize_embeddings=True)
            ranking = {q["no"]: rank(q, v, chunks, vectors) for q, v in zip(questions, asked)}
            place = {q["no"]: next(i for i, (id_, _) in enumerate(ranking[q["no"]], 1) if id_ in q["expected_ids"])
                     for q in questions}

            print(f"\n=== {name}, {version}")
            for group, own in groups.items():
                print(f"  {group:10}  " + "  ".join(
                    f"hit@{k} {sum(place[q['no']] <= k for q in own):2}/{len(own)}" for k in (1, 3)))
            print(f"  limit {limit} tokens, longest chunk {max(sizes)}: "
                  + (f"WARNING, {len(long)} chunks are cut: " + ", ".join(f"{i} {n}" for i, n in long.items()) if long else "no chunk is cut"))
            for q in questions:
                if place[q["no"]] > 1:
                    top = ", ".join(f"{i} {s:.3f}" for i, s in ranking[q["no"]][:3])
                    print(f"  {'miss@3' if place[q['no']] > 3 else 'miss@1'}  Q{q['no']} {q['question']}\n"
                          f"          expected {', '.join(q['expected_ids'])} (best place {place[q['no']]}); top 3: {top}")
            saved.append({"model": name, "version": version, "limit": limit, "too_long": long, "place": place,
                          "top3": {n: r[:3] for n, r in ranking.items()}})
    if args.json:
        args.json.write_text(json.dumps(saved, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
