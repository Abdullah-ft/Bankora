# How the data was made

These scripts turned the PDFs in `data/raw_pdfs` into the tables that the app reads. The app does not need them to run.

Run them from the top folder, for example `.venv\Scripts\python -m pipeline.check.check_sbp`.

**The scripts in `load/` write to the database.** Use `--dry-run` first: it only checks the file. `load_sbp` has no `--dry-run` and writes at once.

## The order

| Data | Rows | Extract | Check | Load |
|---|---|---|---|---|
| Tables | | | | `sql/01_bankora_phase1.sql`, by hand in Supabase, then `check_supabase` |
| SBP rules | | `extract_sbp` | `check_sbp` | `load_sbp` |
| Card payments abroad | | `extract_banks_g1` | `check_banks_g1` | `load_banks_g1` |
| Money from and to other countries | | `extract_banks_g2` | `check_banks_g2` | `load_banks_g2` |
| Cards and account upkeep | `banks_partA_rows` | `extract_banks_partA` | `check_banks_partA` | `load_banks_partA` |
| Transfers, ATM and penalties | `banks_partB_rows` | `extract_banks_partB` | `check_banks_partB` | `load_banks_partB` |
| Taxes | in the load script | | | `load_tax_rate` |
| Text for the rule search | `rag_chunks_spec` | `make_rag_chunks` | `check_rag_chunks` | `load_rag_chunks` |
| Accounts | `accounts_g4_rows`, `accounts_g4_group_rows`, `accounts_g4_web_rows` | | `check_accounts_g4`, `check_accounts_g4_groups`, `check_accounts_g4_web` | `load_accounts_g4` |

`load_rag_chunks` runs `sql/02_bankora_phase2.sql` itself, and `load_accounts_g4` runs `sql/03_bankora_group4.sql`.

## Good to know

- The SBP rules and the first two groups of fees were extracted with a language model. Its answers are kept in `data/extracted/pages/`, so the extraction can be followed. Parts A and B and the accounts were read page by page with Claude Code and written into `rows/`.
- The extract scripts refuse to replace rows that were corrected by hand. `--overwrite` would lose those corrections.
- `check_accounts_g4_web` needs the saved websites in `data/raw_web`. They are not in the repository.
- `load/fee_fixes.py` was run once: it corrected 31 fees and added 19. The corrections are now in the files too, so it now stops with "0 rows in the JSON files". It is kept as a record.

## The search experiments

`search_eval/` shows how the search was chosen, with 30 test questions:

1. `compare_embeddings`: three models. multilingual-e5-small won.
2. `rewrite_questions`: one plain English version of each question.
3. `compare_retrieval`: original question, rewritten question, keyword search and reranker, in different combinations.
4. `compare_search`: the same for the finished `src/search.py`. Original and rewritten question together are best: the right text is among the first five for all 30. Keyword search and reranker made it worse, so they are switched off.
