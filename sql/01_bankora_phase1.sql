-- Bankora: Supabase setup, Phase 1 only (structured extraction).
-- Paste all of it in SQL Editor and press Run. Safe to run again.

-- 1. Base tables -------------------------------------------------------

create table if not exists public.bank (
  bank_id     bigint generated always as identity primary key,
  code        text not null unique,             -- HBL, UBL ...
  name        text not null,
  type        text not null check (type in ('conventional','islamic')),
  website_url text
);

create table if not exists public.document (
  doc_id         bigint generated always as identity primary key,
  bank_id        bigint references public.bank(bank_id),   -- null = SBP
  source_type    text not null check (source_type in ('SOC','SBP','WEB')),
  title          text not null,
  file_name      text unique,
  url            text,
  file_hash      text,                          -- spots a changed PDF
  effective_from date,
  effective_to   date,
  status         text not null default 'active'
                 check (status in ('active','old','reference_only')),
  added_at       timestamptz not null default now()
);

create table if not exists public.service_category (
  category_id bigint generated always as identity primary key,
  code        text not null unique,
  name        text not null,
  parent_id   bigint references public.service_category(category_id)
);

create table if not exists public.account_type (
  account_type_id bigint generated always as identity primary key,
  code            text not null unique,         -- asaan, freelancer ...
  name            text not null,
  target_segment  text
);

-- 2. Phase 1: structured extraction ------------------------------------

create table if not exists public.fee_item (
  fee_id            bigint generated always as identity primary key,
  doc_id            bigint not null references public.document(doc_id),
  category_id       bigint not null references public.service_category(category_id),
  account_type_id   bigint references public.account_type(account_type_id),
  bank_product_name text,                       -- "Freedom Account"
  card_name         text,                       -- "Visa Classic"
  product_line      text not null default 'conventional'
                    check (product_line in ('conventional','islamic')),
  service_name      text not null,
  status            text not null
                    check (status in ('charged','free','at_actual','not_offered','not_found')),
  percent           numeric(8,4),               -- 4.5 means 4.5%
  fixed_amount      numeric(14,2),
  min_amount        numeric(14,2),              -- "4% or Rs 300, higher"
  max_amount        numeric(14,2),              -- "0.1% or Rs 200, lower"
  is_up_to          boolean not null default false,  -- PDF says "up to"
  currency          text not null default 'PKR',
  frequency         text,                       -- per_transaction, yearly ...
  tax_included      boolean,                    -- null = PDF does not say
  tax_note          text,
  waiver_balance    numeric(14,2),              -- average balance needed
  condition_note    text,
  pdf_page          int,                        -- page in the PDF viewer
  printed_page      text,                       -- number printed on page
  original_text     text,
  is_checked        boolean not null default false,
  created_at        timestamptz not null default now(),
  constraint charged_needs_amount
    check (status <> 'charged' or percent is not null or fixed_amount is not null),
  constraint found_needs_page
    check (status = 'not_found' or pdf_page is not null)
);

create table if not exists public.account_perk (
  perk_id           bigint generated always as identity primary key,
  bank_id           bigint not null references public.bank(bank_id),
  doc_id            bigint references public.document(doc_id),
  account_type_id   bigint references public.account_type(account_type_id),
  bank_product_name text,
  card_name         text,
  perk              text not null,
  min_balance       numeric(14,2),
  condition_note    text,
  source_url        text,
  pdf_page          int,
  seen_on           date not null default current_date,
  is_checked        boolean not null default false,
  constraint perk_needs_source check (source_url is not null or doc_id is not null)
);

create table if not exists public.account_requirement (
  req_id          bigint generated always as identity primary key,
  doc_id          bigint not null references public.document(doc_id),
  account_type_id bigint references public.account_type(account_type_id),
  customer_type   text,                         -- salaried, partnership ...
  kind            text not null
                  check (kind in ('document','limit','eligibility','process')),
  group_label     text,                         -- "proof of income"
  need            text check (need in ('any_one','all')),
  text            text not null,
  amount          numeric(16,2),
  currency        text,
  period          text,                         -- day, month, balance
  exception_note  text,
  pdf_page        int,
  printed_page    text,
  is_checked      boolean not null default false
);

create table if not exists public.tax_rate (
  tax_id         bigint generated always as identity primary key,
  tax_name       text not null,
  applies_to     text not null,
  region         text,
  filer_status   text not null default 'any'
                 check (filer_status in ('filer','non_filer','any')),
  percent        numeric(6,3) not null,
  effective_from date not null,
  effective_to   date,
  source_url     text not null,
  is_checked     boolean not null default false
);

-- 3. Indexes -----------------------------------------------------------

create index if not exists fee_doc_idx       on public.fee_item(doc_id);
create index if not exists fee_category_idx  on public.fee_item(category_id);
create index if not exists fee_account_idx   on public.fee_item(account_type_id);
create index if not exists req_account_idx   on public.account_requirement(account_type_id);
create index if not exists perk_bank_idx     on public.account_perk(bank_id);

-- 4. Easy view for the fee_lookup tool ---------------------------------

create or replace view public.v_fee with (security_invoker = true) as
select f.fee_id, b.code as bank, p.code as fee_group, c.code as category,
       a.code as account_type, f.bank_product_name, f.card_name, f.product_line,
       f.service_name, f.status, f.percent, f.fixed_amount, f.min_amount,
       f.max_amount, f.is_up_to, f.currency, f.frequency, f.tax_included,
       f.tax_note, f.waiver_balance, f.condition_note, f.pdf_page,
       f.printed_page, f.original_text, f.is_checked,
       d.title as source, d.effective_from, d.effective_to
from public.fee_item f
join public.document d on d.doc_id = f.doc_id
join public.bank b on b.bank_id = d.bank_id
join public.service_category c on c.category_id = f.category_id
left join public.service_category p on p.category_id = coalesce(c.parent_id, c.category_id)
left join public.account_type a on a.account_type_id = f.account_type_id
where d.status = 'active';

-- 5. Security ----------------------------------------------------------
-- RLS on, no policy: public key sees nothing. Backend secret key works.

do $$
declare t text;
begin
  foreach t in array array['bank','document','service_category','account_type',
    'fee_item','account_perk','account_requirement','tax_rate']
  loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select, insert, update, delete on public.%I to service_role', t);
  end loop;
end $$;

revoke all on public.v_fee from anon, authenticated;
grant select on public.v_fee to service_role;
grant usage on schema public to service_role;
grant usage, select on all sequences in schema public to service_role;

-- 6. Starter rows -----------------------------------------------------

insert into public.bank (code, name, type) values
  ('HBL','Habib Bank Limited','conventional'),
  ('UBL','United Bank Limited','conventional'),
  ('MCB','MCB Bank Limited','conventional'),
  ('ABL','Allied Bank Limited','conventional'),
  ('MEEZAN','Meezan Bank Limited','islamic')
on conflict (code) do nothing;

insert into public.service_category (code, name) values
  ('pay_abroad','Paying abroad by card'),
  ('remittance','Remittances, out and in'),
  ('card','Card fees and perks'),
  ('account','Account types and perks'),
  ('upkeep','Account upkeep'),
  ('transfer_atm','Moving money and ATM'),
  ('penalty','Penalties'),
  ('credit_card','Credit card basics')
on conflict (code) do nothing;

insert into public.document
  (bank_id, source_type, title, file_name, effective_from, effective_to, status)
select b.bank_id, 'SOC', v.title, v.file_name, date '2027-01-01', date '2027-06-30', 'active'
from (values
  ('HBL','HBL Schedule of Bank Charges, Jan-Jun 2027','HBL-Conventional-2027.pdf'),
  ('UBL','UBL Schedule of Charges, Jan-Jun 2027','UBL-2027.pdf'),
  ('MCB','MCB Schedule of Charges, Jan-Jun 2027','MCB-Conventional-2027.pdf'),
  ('ABL','Allied Bank Schedule of Charges, Jan-Jun 2027','Allied-Conventional-2027.pdf'),
  ('MEEZAN','Meezan Schedule of Service Charges, Jan-Jun 2027','Meezan-2027.pdf')
) as v(code, title, file_name)
join public.bank b on b.code = v.code
on conflict (file_name) do nothing;

insert into public.document (source_type, title, file_name, effective_from, status) values
  ('SBP','SBP Consolidated Customer Onboarding Framework',
   'BPRD-2026-CL9-Consolidated-Customer-Onboarding-Framework.pdf', date '2026-03-24','active'),
  ('SBP','SBP Annexure to BPRD Circular Letter 09 of 2026 (old and new text)',
   'BPRD-2026-CL9-Annex.pdf', date '2026-03-24','reference_only')
on conflict (file_name) do nothing;

-- 7. Result. You must see: 5 banks, 8 groups, 7 documents, 8 tables.
select
  (select count(*) from public.bank)             as banks,
  (select count(*) from public.service_category) as groups,
  (select count(*) from public.document)         as documents,
  (select count(*) from pg_tables where schemaname='public' and rowsecurity
     and tablename in ('bank','document','service_category','account_type',
     'fee_item','account_perk','account_requirement','tax_rate'))  as tables_with_rls;
