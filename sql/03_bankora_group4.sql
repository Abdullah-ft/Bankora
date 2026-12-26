-- Bankora: Supabase setup, group 4 (account types and what the banks say about them). pipeline/load/load_accounts_g4.py runs this file.
-- No existing table is changed. Undo: python -m pipeline.load.load_accounts_g4 --undo

-- 1. Accounts -----------------------------------------------------------

create table if not exists public.account_product (
  account_key     text primary key,                       -- hbl_current; hbl_conventional_all = all normal accounts of the bank
  bank_id         bigint references public.bank(bank_id), -- null = the State Bank rules for all Asaan accounts
  product_line    text check (product_line in ('conventional','islamic')),
  account_group   text,                                   -- women, students ... null = a normal account
  group_from      text check (group_from in ('PDF','name','not stated','not found')),  -- who says that it is for this group
  account_type    text not null,                          -- current, saving, asaan ... or "not stated", "not found"
  type_note       text,
  name            text,                                   -- null = no account with one name was found. Never "not found"
  only_on_website boolean not null default false,
  constraint bank_and_line check ((bank_id is null) = (product_line is null))
);

-- 2. Facts: one statement about one account -----------------------------

alter table public.account_product alter column name drop not null;  -- the first version of this file had it

create table if not exists public.account_fact (
  fact_id         bigint generated always as identity primary key,
  account_key     text not null references public.account_product(account_key),
  kind            text not null check (kind in ('who_for','hold','charge','free','free_balance','perk','lower_fee','condition','open','limit','variant','claim')),
  status          text not null check (status in ('found','not_found','not_opened','not_stated')),
  text            text not null,
  service_name    text,                                   -- the name in fee_item
  card_name       text,
  min_balance     numeric(14,2),
  balance_basis   text,                                   -- monthly average, year-to-date average ...
  web_name        text,                                   -- the name on the website, if it differs
  note            text,
  source          text not null check (source in ('pdf','website','website_read_by_user','web_search_not_opened','sbp_rule')),
  doc_id          bigint references public.document(doc_id),
  pdf_page        int check (pdf_page >= 1),
  page_url        text,
  date_checked    date,
  quote           text,                                   -- words of the page; [...] joins parts of the same page
  seen_in_picture boolean not null default false,
  for_chat        boolean not null default true,
  is_checked      boolean not null default false,         -- only a mark for the review: it never hides a row
  constraint paper_or_web check (
    case when source in ('pdf','sbp_rule') then doc_id is not null and page_url is null and date_checked is null
         else doc_id is null and pdf_page is null end),
  constraint found_has_proof check (
    status <> 'found' or case when source in ('pdf','sbp_rule') then pdf_page is not null and quote is not null
                              else page_url is not null and date_checked is not null and (quote is null) = (source = 'web_search_not_opened') end),
  constraint nothing_found_has_no_proof check (
    status = 'found' or (pdf_page is null and page_url is null and quote is null and min_balance is null)),
  constraint status_fits_source check (
    case status when 'found' then true when 'not_stated' then source = 'pdf' when 'not_opened' then source = 'website' else source in ('pdf','website') end),
  constraint words_of_the_status check (
    (status = 'not_opened') = (text = 'not checked, the site refused access') and (status = 'not_found') = (text like 'not found%') and (status = 'not_stated') = (text like 'not stated%')),
  constraint web_search_not_for_chat check (source <> 'web_search_not_opened' or not for_chat)
);

create index if not exists fact_account_idx on public.account_fact(account_key);

-- 3. View for the chat --------------------------------------------------
-- Left out: rows with for_chat = false, and a website fact if the PDF has a fact about the same thing (the PDF wins).
-- If only a web search has a field, nobody has opened the page: the view says so, and never leaves a gap that reads like "does not exist".
-- is_checked is shown, not filtered.

create or replace view public.v_account_fact with (security_invoker = true) as
with shown as (
  select f.* from public.account_fact f
  where f.for_chat
    and not (f.source like 'website%' and f.status = 'found' and f.kind in ('who_for','open') and exists (
      select 1 from public.account_fact p
      where p.account_key = f.account_key and p.source = 'pdf' and p.status = 'found' and p.kind = case f.kind when 'open' then 'hold' else f.kind end))
), facts as (
  select fact_id, account_key, kind, status, text, service_name, card_name, min_balance, balance_basis, web_name, note, source, doc_id, pdf_page, page_url, date_checked,
         quote, seen_in_picture, is_checked from shown
  union all
  select distinct on (h.account_key, h.kind) null::bigint, h.account_key, h.kind, 'not_opened', 'not checked, the site refused access', null, null, null::numeric, null, null, null, 'website',
         null::bigint, null::int, null, null::date, null, false, false
  from public.account_fact h
  where h.source = 'web_search_not_opened' and h.kind in ('who_for','open')
    and not exists (select 1 from shown s where s.account_key = h.account_key and s.kind = h.kind)
)
select f.fact_id, b.code as bank, a.product_line, f.account_key, a.name as account_name, a.account_type, a.type_note, a.account_group, a.group_from, a.only_on_website,
       f.kind, f.status, f.text, f.service_name, f.card_name, f.min_balance, f.balance_basis, f.web_name, f.note,
       f.source, d.title as document, d.effective_from, d.effective_to, f.pdf_page, f.page_url, f.date_checked, f.quote, f.seen_in_picture, f.is_checked,
       coalesce(f.web_name, a.name) as shown_name  -- the name for the customer: the one of the website, if it has one. null = no such account in the data
from facts f
join public.account_product a on a.account_key = f.account_key
left join public.bank b on b.bank_id = a.bank_id
left join public.document d on d.doc_id = f.doc_id
where d.doc_id is null or d.status = 'active';

-- 4. Security, same as the other tables ---------------------------------
-- RLS on, no policy: the public key (anon) sees nothing and writes nothing. Backend secret key works.
-- New tables give anon a few rights by default, also to empty the table: "revoke all" takes them away.

alter table public.account_product enable row level security;
alter table public.account_fact enable row level security;
revoke all on public.account_product, public.account_fact, public.v_account_fact from public, anon, authenticated;
revoke all on sequence public.account_fact_fact_id_seq from public, anon, authenticated;
grant select, insert, update, delete on public.account_product, public.account_fact to service_role;
grant usage, select on sequence public.account_fact_fact_id_seq to service_role;
revoke all on public.v_account_fact from service_role;
grant select on public.v_account_fact to service_role;
