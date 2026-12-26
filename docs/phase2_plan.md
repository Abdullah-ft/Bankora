# Bankora: Phase 2 Plan (RAG, router, chat)

> **History.** This is the plan from before the work. Some things were built in another way, for example the website is Next.js and not Streamlit. The README describes what exists.

## Split of work
- "How much?" and "Which is cheapest?" -> SQL tables (Phase 1).
- "Why?", "What if?", rules and conditions -> RAG (text search).
- A LangGraph router picks tables, RAG, or both.

## What goes into RAG (core plan, section 5)
Put in:
- SBP Framework (consolidated PDF): sections C, D, E, F, G, I, J
- Notes of Annex B and Annex D
- 5 bank PDFs: only notes about waivers and conditions

Leave out:
- SBP sections A, H, K
- The blank form in Annex A
- Notes 5 and 6 of Annex D
- The 2-page SBP Annex (shows old rules beside new ones)

## How to cut the text (core plan, section 5)
1. Cut by section, not by a fixed number of characters.
2. Keep each footnote with its rule.
3. Add one plain user question to each chunk.

Then compare RAG designs, embedding models and LLMs.

## Tools (from the proposal)
- sentence-transformers embeddings, model set in config; score several on a small retrieval test
- Supabase pgvector
- Keyword + vector search, with a cross-encoder reranker
- LangGraph router with three tools: fee_lookup, regs_search, cost_calculator
- FastAPI + Streamlit

## Rules for every answer
- Show source page. Refuse when the information is not found. Never guess.
- Tax comes from the tax_rate table, never from a bank PDF. Search by "banking services" and region; exactly one row.
- Ask for region, filer status and average balance when they change the result.
- Current or saving account is only in condition_note: ask, or show both.
- Exchange rate gap: "extra, not published".
- "Up to" is a maximum. "Not found" is not "free".

## Order of steps
1. Make chunks (no embeddings, no database writes). Check them by hand.  <- now
2. Test embedding models on a small question set, pick one.
3. Store chunks in Supabase and build search.
4. Router and three tools.
5. Chat screen.
6. Test with about 50 questions with hand-written answers.

## Step 1 output
data/extracted/rag_chunks.json. Each chunk: bank (null for SBP), document, pdf_page, section, text (word for word), question.
A check script confirms each chunk's text is on its page. Report counts per document and anything unreadable.
No LLM API calls in step 1. Never print, log or commit keys. Never edit .env or .gitignore.
