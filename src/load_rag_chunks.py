"""Phase 2 step 3: embeds rag_chunks.json on this computer and stores it in the rag_chunk table of Supabase.
Safe to run again: the old chunks are replaced. All or nothing. No other table is touched.

    python src/load_rag_chunks.py --dry-run   # embeds and checks, no database
    python src/load_rag_chunks.py

Run check_rag_chunks.py first. The text that is embedded is bank + section + question + text (no bank = "SBP").
"""
import argparse
import json
import sys

from compare_embeddings import CHUNKS, passage
from db import ROOT, connect
from search import FIELDS, PASSAGE, embed, model

SETUP = ROOT / "sql/02_bankora_phase2.sql"
COLUMNS = FIELDS.split(", ")


def main():
    args = argparse.ArgumentParser()
    args.add_argument("--dry-run", action="store_true")
    args = args.parse_args()

    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    if any(set(c) != set(COLUMNS) for c in chunks) or len({c["id"] for c in chunks}) != len(chunks) or not chunks:
        sys.exit("rag_chunks.json has other fields, or an id twice. Run check_rag_chunks.py.")
    texts = [PASSAGE + passage(c, True) for c in chunks]
    longest = max(len(ids) for ids in model().tokenizer(texts, truncation=False, verbose=False)["input_ids"])
    if longest > model().max_seq_length:
        sys.exit(f"A chunk has {longest} tokens, the model reads only {model().max_seq_length}.")
    vectors = embed(texts)
    print(f"{len(chunks)} chunks embedded, longest {longest} tokens.")
    if args.dry_run:
        print("Nothing was loaded.")
        return

    with connect() as conn:  # all or nothing
        conn.execute(SETUP.read_text(encoding="utf-8"))
        old = conn.execute("delete from public.rag_chunk").rowcount
        with conn.cursor() as cur:
            cur.executemany(f"insert into public.rag_chunk ({FIELDS}, embedding) "
                            f"values ({', '.join(['%s'] * len(COLUMNS))}, %s::extensions.vector)",
                            [(*(c[f] for f in COLUMNS), v) for c, v in zip(chunks, vectors)])
        new = conn.execute("select count(*) from public.rag_chunk").fetchone()[0]
        if new != len(chunks):  # an error here undoes everything
            raise RuntimeError(f"Expected {len(chunks)} chunks, database has {new}. Nothing changed.")
    print(f"rag_chunk: removed {old} old chunks, saved {new}.")


if __name__ == "__main__":
    main()
