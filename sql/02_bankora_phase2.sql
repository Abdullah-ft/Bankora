-- Bankora: Supabase setup, Phase 2 (text search). pipeline/load/load_rag_chunks.py runs this file.
-- It can also be pasted in SQL Editor. Safe to run again.

-- 1. pgvector, in the same schema as the other extensions ---------------

create extension if not exists vector with schema extensions;

-- 2. Text chunks: the fields of data/extracted/rag_chunks.json ----------

create table if not exists public.rag_chunk (
  id           text primary key,                          -- moves when the chunks are rebuilt
  bank         text references public.bank(code),         -- null = SBP
  document     text not null,
  pdf_page     int  not null check (pdf_page >= 1),
  pdf_page_end int  not null,
  section      text not null,
  text         text not null,                             -- word for word from the PDF
  question     text not null,
  source       text not null check (source in ('text','image')),
  embedding    extensions.vector(384) not null,           -- intfloat/multilingual-e5-small
  check (pdf_page_end >= pdf_page)
);
-- No vector index: a search reads only the chunks of one bank (under 100), and an index would make it inexact.

-- 3. Security, same as the other tables ---------------------------------
-- RLS on, no policy: public key sees nothing. Backend secret key works.

alter table public.rag_chunk enable row level security;
revoke all on public.rag_chunk from anon, authenticated;
grant select, insert, update, delete on public.rag_chunk to service_role;
