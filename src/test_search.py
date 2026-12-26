"""Phase 2 step 3: tests search.py on the 30 questions, through the database. Read only, no LLM.

    python src/test_search.py
"""
import json
import sys

import search as program
from compare_embeddings import CHUNKS, QUESTIONS, ROMAN_URDU, ROOT
from compare_retrieval import by_words
from db import ask
from search import FIELDS, HYBRID, search

REWRITES = ROOT / "data/extracted/question_rewrites.json"
KS = (1, 3, 5)
WANTED = {"original + rewrite": (24, 28, 30), "original only": (21, 24, 25),  # result of compare_retrieval.py
          "with BM25": (22, 27, 29), "with BM25 and reranker": (25, 27, 28)}
SETUPS = {"with BM25": {"hybrid": True, "rerank": False}, "with BM25 and reranker": {"hybrid": True}}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    failed = 0

    def show(ok, text, problem=""):
        nonlocal failed
        failed += not ok
        print("PASS " if ok else "FAIL ", text + (f": {problem}" if problem and not ok else ""))

    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    rewrites = {r["no"]: r for r in json.loads(REWRITES.read_text(encoding="utf-8"))["rewrites"]}

    stored = ask(f"select {FIELDS} from public.rag_chunk order by id", [])
    show(stored == sorted(chunks, key=lambda c: c["id"]), f"the table has the same {len(chunks)} chunks as rag_chunks.json", f"{len(stored)} rows")
    [size] = ask("select min(extensions.vector_dims(embedding)) as a, max(extensions.vector_dims(embedding)) as b, "
                 "min(extensions.vector_norm(embedding)) as c, max(extensions.vector_norm(embedding)) as d from public.rag_chunk", [])
    show(size["a"] == size["b"] == 384 and abs(size["c"] - 1) < 1e-5 and abs(size["d"] - 1) < 1e-5, "every vector has 384 numbers and length 1", str(size))
    [safe] = ask("""select c.relrowsecurity as rls, (select count(*) from pg_policies p where p.tablename = 'rag_chunk' and p.roles <> '{bankora_api}') as policies,
                    (select array_agg(distinct r.rolname::text) from aclexplode(c.relacl) a left join pg_roles r on r.oid = a.grantee
                     where a.grantee <> c.relowner and r.rolname is distinct from 'bankora_api') as roles
                    from pg_class c where c.oid = 'public.rag_chunk'::regclass""", [])
    show(safe == {"rls": True, "policies": 0, "roles": ["service_role"]}, "RLS is on, rights only for service_role, and for the login of the API (sql/04) if it is there", str(safe))

    for name, wanted in WANTED.items():
        places, strangers = {}, []
        for q in questions:
            found = search(q["question"], rewrites[q["no"]]["rewrite"] if name != "original only" else None, q["bank"], **SETUPS.get(name, {"hybrid": False}))
            strangers += [r["id"] for r in found if r["bank"] != q["bank"]]
            places[q["no"]] = next((n for n, r in enumerate(found, 1) if r["id"] in q["expected_ids"]), 99)
            if places[q["no"]] > 3 and name != "original only":
                print(f"       Q{q['no']} place {places[q['no']]}: expected {', '.join(q['expected_ids'])}; found {', '.join(r['id'] for r in found)}")
        hits = tuple(sum(p <= k for p in places.values()) for k in KS)
        urdu = tuple(sum(p <= k for n, p in places.items() if n in ROMAN_URDU) for k in KS)
        show(hits == wanted, f"{name}: hit@1 {hits[0]}, hit@3 {hits[1]}, hit@5 {hits[2]} of {len(questions)} "
             f"(Roman Urdu {urdu[0]}, {urdu[1]}, {urdu[2]} of {len(ROMAN_URDU)})", f"expected {wanted}")
        show(not strangers, f"{name}: only chunks of the asked bank", ", ".join(strangers))

    ids = lambda **how: [[r["id"] for r in search(q["question"], rewrites[q["no"]]["rewrite"], q["bank"], **how)] for q in questions[:6]]
    texts = ["Fee of a locker", "Fee of 50,000 rupees", "Nothing in common"]
    show(by_words(texts, "locker fee") == [0, 1] and by_words(texts, "50000") == [1] and by_words(texts, "zebra") == [], "BM25: the best text first, 50,000 is one word, and only texts that share a word")
    show(ids() == ids(hybrid=HYBRID), f"without a choice the switch decides (HYBRID = {HYBRID})")
    program.HYBRID = not HYBRID
    show(ids() == ids(hybrid=not HYBRID) != ids(hybrid=HYBRID), "    also when it is changed")
    program.HYBRID = HYBRID
    q = questions[0]
    show(search(q["question"], None, q["bank"], hybrid=True) == search(q["question"], None, q["bank"], hybrid=False), "without an English rewrite it is the search with vectors alone")
    loads = []
    for on in (False, True):
        program.HYBRID = on
        program.reranker.cache_clear()
        program.load()
        loads.append(program.reranker.cache_info().currsize)
    program.HYBRID = HYBRID
    show(loads == [0, 1], "at the start the reranker is loaded only if the switch is on", str(loads))
    more = search(q["question"], rewrites[q["no"]]["rewrite"], q["bank"], 25, hybrid=True)
    show(len({r["id"] for r in more}) == 25 and set(more[0]) == {*FIELDS.split(", "), "score"}, "more results than the reranker reads: none is lost or twice")
    import sentence_transformers
    real, tries = sentence_transformers.CrossEncoder, []

    def broken(*a, **k):
        tries.append(1)
        raise OSError("no such model")

    sentence_transformers.CrossEncoder = broken
    program.reranker.cache_clear()
    try:
        show(ids(hybrid=True) == ids(hybrid=False) and len(tries) == 1, "the reranker can not be loaded: the search of before, and only one try", f"{len(tries)} tries")
    finally:
        sentence_transformers.CrossEncoder = real
        program.reranker.cache_clear()
    q = questions[0]
    show(search(q["question"], "  ", q["bank"]) == search(q["question"], None, q["bank"]), "an empty rewrite is the same as no rewrite")
    show([len(search(q["question"], None, "HBL", k)) for k in (1, 5, 10)] == [1, 5, 10], "k sets the number of results")
    for name, call in {"an unknown bank": (q["question"], None, "XYZ"), "an empty question": (" ", "text", "HBL")}.items():
        try:
            search(*call)
            show(False, f"{name} gives an error")
        except ValueError:
            show(True, f"{name} gives an error")
    sys.exit(f"\n{failed} tests FAILED" if failed else print("\nAll tests passed."))


if __name__ == "__main__":
    main()
