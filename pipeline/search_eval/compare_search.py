"""Compares three setups of search.py on the 30 questions of the test, with the saved English rewrites: the search with
vectors alone, with keyword search (BM25) added, and with BM25 and the reranker. Reads the database, writes nothing.

python -m pipeline.search_eval.compare_search
"""
import json
import statistics
import time

import psutil

from pipeline.search_eval.compare_embeddings import QUESTIONS, ROMAN_URDU
from pipeline.search_eval.compare_retrieval import REWRITES
from search import load, reranker, search

SETUPS = {"current (vectors)": {"hybrid": False}, "BM25 added": {"hybrid": True, "rerank": False}, "BM25 + reranker": {"hybrid": True}}
ROUNDS = 1  # how often every question is asked; the time is the median of all


def memory():
    return psutil.Process().memory_info().rss / 2**20


def main():
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    rewrites = {r["no"]: r["rewrite"] for r in json.loads(REWRITES.read_text(encoding="utf-8"))["rewrites"]}
    groups = {"English": [q for q in questions if q["no"] not in ROMAN_URDU], "Roman Urdu": [q for q in questions if q["no"] in ROMAN_URDU], "All": questions}
    load()
    ask = lambda q, how, k=5: [r["id"] for r in search(q["question"], rewrites[q["no"]], q["bank"], k, **how)]
    for q in questions:  # so that the memory of the current search is complete before anything is added
        ask(q, SETUPS["current (vectors)"])
    before = memory()
    print(f"Memory of the process with the current search: {before:.0f} MB\n")
    for name, how in SETUPS.items():
        if how.get("hybrid") and how.get("rerank", True):
            start = time.perf_counter()
            if reranker() is None:
                raise SystemExit("The reranker can not be loaded, so there is nothing to compare.")
            print(f"Loading the reranker: {time.perf_counter() - start:.1f} s")
        ask(questions[0], how)
        places, times, misses = {}, [], []
        for turn in range(ROUNDS):
            for q in questions:
                start = time.perf_counter()
                found = ask(q, how)
                times.append(time.perf_counter() - start)
                if turn == 0:
                    places[q["no"]] = next((n for n, i in enumerate(found, 1) if i in q["expected_ids"]), 99)
        for q in questions:
            if places[q["no"]] > 5:
                every = ask(q, how, 1000)
                place = next(n for n, i in enumerate(every, 1) if i in q["expected_ids"])
                misses.append(f"    Q{q['no']} ({'Roman Urdu' if q['no'] in ROMAN_URDU else 'English'}, {q['bank'] or 'SBP'}) at place {place}: {q['question']}\n"
                              f"        expected {', '.join(q['expected_ids'])}; found {', '.join(every[:5])}")
        print(name)
        for group, asked in groups.items():
            print(f"    {group:<11}" + "   ".join(f"hit@{k} {sum(places[q['no']] <= k for q in asked):>2}/{len(asked)}" for k in (1, 3, 5)))
        late = [f"Q{n} (place {p})" for n, p in places.items() if 1 < p <= 5]
        print(f"    time per question {statistics.median(times) * 1000:.0f} ms (slowest {max(times) * 1000:.0f} ms), extra memory {memory() - before:.0f} MB")
        print(f"    found, but not first: {', '.join(late) or 'none'}")
        print("    not in the first 5:" + ("\n" + "\n".join(misses) if misses else " none") + "\n")


if __name__ == "__main__":
    main()
