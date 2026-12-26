-- Bankora, part 4: shared limits, the log of the API, the conversations, and an own login for the API
-- Run once in the Supabase SQL editor, after 01, 02 and 03. It can be run again without harm.
-- It changes no fee, no rule and no account. The server uses it only when BANKORA_SHARED=1 is set.

begin;

-- 1. Limits ---------------------------------------------------------------
-- One row for each visitor, limit and time window. "who" is a code that changes every day, never an address.

create table if not exists public.api_count (
  name   text not null,
  who    text not null,
  starts timestamptz not null,
  used   int not null default 1,
  primary key (name, who, starts)
);
create index if not exists api_count_starts on public.api_count (starts);

-- Counts one more. 0 = allowed, else the seconds until the window ends. One statement, so two servers can not both take the last place.
create or replace function public.api_take(p_name text, p_who text, p_most int, p_seconds int) returns int
language plpgsql security definer set search_path = '' as $$
declare
  v_start timestamptz := to_timestamp(floor(extract(epoch from now()) / p_seconds) * p_seconds);
  v_used  int;
begin
  insert into public.api_count as c (name, who, starts) values (left(p_name, 40), left(p_who, 80), v_start)
  on conflict (name, who, starts) do update set used = c.used + 1
  returning c.used into v_used;
  if v_used <= p_most then
    return 0;
  end if;
  return greatest(1, ceil(extract(epoch from v_start + make_interval(secs => p_seconds) - now())))::int;
end $$;

-- 2. Log ------------------------------------------------------------------
-- What happened, not who asked or what. There is no column for a message, an address or a cookie.

create table if not exists public.api_log (
  log_id     bigint generated always as identity primary key,
  at         timestamptz not null default now(),
  request_id text,
  method     text,
  route      text,
  status     int,
  ms         int,
  topic      text,     -- fee, cost, rules ...
  model      text[],   -- the models that answered
  no_model   text,     -- limit or failed: the answer was the simple one
  blocked    text,     -- too many, daily, too large, forbidden, one at a time, busy
  invalid    text,     -- what was wrong with the request
  failed     text,     -- timeout, database or error, as the visitor saw it
  error      text      -- only the kind of the error, never its text
);
create index if not exists api_log_at on public.api_log (at);

-- Writes one line. Fields that are not named here are dropped. At most 10,000 lines a day, so that an attack can not fill the database.
create or replace function public.api_log_add(p_line jsonb) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if public.api_take('log', 'all', 10000, 86400) > 0 then
    return;
  end if;
  insert into public.api_log (request_id, method, route, status, ms, topic, model, no_model, blocked, invalid, failed, error)
  values (left(p_line->>'id', 40), left(p_line->>'method', 10), left(p_line->>'route', 60), (p_line->>'status')::int, (p_line->>'ms')::int, left(p_line->>'topic', 40),
          case when jsonb_typeof(p_line->'model') = 'array' then array(select left(m, 60) from jsonb_array_elements_text(p_line->'model') m limit 5) end,
          left(p_line->>'no_model', 40), left(p_line->>'blocked', 40), left(p_line->>'invalid', 40), left(p_line->>'failed', 40), left(p_line->>'error', 60));
end $$;

-- 3. Conversations --------------------------------------------------------
-- What the next message needs: the questions of the visitor and the chosen bank, card, amount ... The server has masked CNIC, card, account and
-- phone numbers before. No answer and no address. "id" is a code made from the cookie, so the cookie can not be taken from here.
-- A conversation lives 24 hours from its first message, never longer.

create table if not exists public.api_chat (
  id         text primary key,
  began      timestamptz not null default now(),
  busy_until timestamptz,            -- a server is writing an answer
  state      jsonb not null check (octet_length(state::text) < 200000)
);
create index if not exists api_chat_began on public.api_chat (began);

-- The conversation, and it is busy from now on. No row = there is none. Two servers can not both get it.
create or replace function public.api_chat_start(p_id text) returns table (busy boolean, state jsonb)
language plpgsql security definer set search_path = '' as $$
begin
  delete from public.api_chat c where c.id in (
    select o.id from public.api_chat o where o.began < now() - interval '24 hours' limit 500 for update skip locked);
  return query
    update public.api_chat c set busy_until = now() + interval '100 seconds'
    where c.id = p_id and c.began >= now() - interval '24 hours' and (c.busy_until is null or c.busy_until < now())
    returning false, c.state;
  if not found then
    return query select true, null::jsonb from public.api_chat c where c.id = p_id and c.began >= now() - interval '24 hours';
  end if;
end $$;

-- Saves it, and it is free again. A conversation that was ended in the meantime does not come back.
create or replace function public.api_chat_save(p_id text, p_state jsonb, p_new boolean) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if p_new then
    insert into public.api_chat (id, state) values (left(p_id, 80), p_state) on conflict (id) do nothing;
  else
    update public.api_chat set state = p_state, busy_until = null where id = p_id;
  end if;
end $$;

create or replace function public.api_chat_free(p_id text) returns void
language sql security definer set search_path = '' as $$
  update public.api_chat set busy_until = null where id = p_id;
$$;

create or replace function public.api_chat_end(p_id text) returns void
language sql security definer set search_path = '' as $$
  delete from public.api_chat where id = p_id;
$$;

-- 4. Deleting what is old -------------------------------------------------
-- Conversations after 24 hours, counters after 2 days, the log after 30 days. The database does it by itself every 10 minutes, also if nobody visits.

create or replace function public.api_clean() returns void
language sql security definer set search_path = '' as $$
  delete from public.api_chat where began < now() - interval '24 hours';
  delete from public.api_count where starts < now() - interval '2 days';
  delete from public.api_log where at < now() - interval '30 days';
$$;

do $$
begin
  create extension if not exists pg_cron with schema pg_catalog;
  grant usage on schema cron to postgres;
  grant all privileges on all tables in schema cron to postgres;
  perform cron.schedule('bankora-clean', '*/10 * * * *', 'select public.api_clean()');
exception when others then
  raise warning 'NO AUTOMATIC DELETION: pg_cron could not be set up (%). Everything else is done. See docs/DEPLOY.md, step 2.', sqlerrm;
end $$;

-- 5. An own login for the API ----------------------------------------------
-- Today the server logs in as "postgres", which owns everything. This role can only read the published data and call the functions above.
-- It has no password yet, so nobody can use it. Before the deploy, set one yourself (do not save it in a file of the project):
--   alter role bankora_api password '...';
-- Then use it in SUPABASE_DB_URL on the host, with the transaction pooler (port 6543): user bankora_api.<project ref>

do $$
begin
  if not exists (select from pg_roles where rolname = 'bankora_api') then
    create role bankora_api login noinherit connection limit 20;  -- no other right: not to create roles or databases, not to pass RLS
  end if;
end $$;
alter role bankora_api set statement_timeout = '15s';

grant usage on schema public, extensions to bankora_api;
grant select on public.bank, public.document, public.service_category, public.account_type, public.fee_item, public.account_perk, public.account_requirement,
  public.tax_rate, public.rag_chunk, public.account_product, public.account_fact, public.v_fee, public.v_account_fact to bankora_api;

-- RLS stays on. These policies let this one role read, and nobody else.
do $$
declare
  t text;
begin
  foreach t in array array['bank','document','service_category','account_type','fee_item','account_perk','account_requirement','tax_rate','rag_chunk','account_product','account_fact'] loop
    execute format('drop policy if exists bankora_api_reads on public.%I', t);
    execute format('create policy bankora_api_reads on public.%I for select to bankora_api using (true)', t);
  end loop;
end $$;

-- 6. Security ---------------------------------------------------------------
-- RLS on, no policy: the three new tables can only be reached through the functions, or by you in the dashboard.

alter table public.api_count enable row level security;
alter table public.api_log enable row level security;
alter table public.api_chat enable row level security;
revoke all on public.api_count, public.api_log, public.api_chat from public, anon, authenticated, service_role, bankora_api;
revoke all on function public.api_take(text, text, int, int), public.api_log_add(jsonb), public.api_chat_start(text), public.api_chat_save(text, jsonb, boolean),
  public.api_chat_free(text), public.api_chat_end(text), public.api_clean() from public, anon, authenticated, service_role;
grant execute on function public.api_take(text, text, int, int), public.api_log_add(jsonb), public.api_chat_start(text), public.api_chat_save(text, jsonb, boolean),
  public.api_chat_free(text), public.api_chat_end(text) to bankora_api;

-- New tables give the public roles some rights by default, also to empty the table. From now on they get none.
alter default privileges for role postgres in schema public revoke all on tables from anon, authenticated;
alter default privileges for role postgres in schema public revoke all on sequences from anon, authenticated;

commit;

-- To see if old rows are deleted: select status, start_time from cron.job_run_details order by start_time desc limit 5;
-- To look at the log:
--   select date_trunc('day', at) as day, route, count(*), count(blocked) as blocked, count(error) as errors, round(avg(ms)) as ms from public.api_log group by 1, 2 order by 1 desc, 3 desc;
-- To undo everything: set BANKORA_SHARED=0 and the old SUPABASE_DB_URL first, then
--   select cron.unschedule('bankora-clean');
--   drop function public.api_log_add(jsonb), public.api_take(text, text, int, int), public.api_chat_start(text), public.api_chat_save(text, jsonb, boolean),
--     public.api_chat_free(text), public.api_chat_end(text), public.api_clean();
--   drop table public.api_log, public.api_count, public.api_chat;
--   grant bankora_api to postgres; drop owned by bankora_api; drop role bankora_api;
