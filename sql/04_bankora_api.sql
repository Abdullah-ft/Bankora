-- Bankora, part 4: shared limits, the log of the API, and an own login for the API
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
-- About one call in a hundred also deletes what is old: the log after 30 days, the counters after 2 days.
create or replace function public.api_log_add(p_line jsonb) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if random() < 0.01 then
    delete from public.api_log where at < now() - interval '30 days';
    delete from public.api_count where starts < now() - interval '2 days';
  end if;
  if public.api_take('log', 'all', 10000, 86400) > 0 then
    return;
  end if;
  insert into public.api_log (request_id, method, route, status, ms, topic, model, no_model, blocked, invalid, failed, error)
  values (left(p_line->>'id', 40), left(p_line->>'method', 10), left(p_line->>'route', 60), (p_line->>'status')::int, (p_line->>'ms')::int, left(p_line->>'topic', 40),
          case when jsonb_typeof(p_line->'model') = 'array' then array(select left(m, 60) from jsonb_array_elements_text(p_line->'model') m limit 5) end,
          left(p_line->>'no_model', 40), left(p_line->>'blocked', 40), left(p_line->>'invalid', 40), left(p_line->>'failed', 40), left(p_line->>'error', 60));
end $$;

-- 3. An own login for the API ----------------------------------------------
-- Today the server logs in as "postgres", which owns everything. This role can only read the published data and call the two functions.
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

-- 4. Security ---------------------------------------------------------------
-- RLS on, no policy: the two new tables can only be reached through the functions, or by you in the dashboard.

alter table public.api_count enable row level security;
alter table public.api_log enable row level security;
revoke all on public.api_count, public.api_log from public, anon, authenticated, service_role, bankora_api;
revoke all on function public.api_take(text, text, int, int), public.api_log_add(jsonb) from public, anon, authenticated, service_role;
grant execute on function public.api_take(text, text, int, int), public.api_log_add(jsonb) to bankora_api;

-- New tables give the public roles some rights by default, also to empty the table. From now on they get none.
alter default privileges for role postgres in schema public revoke all on tables from anon, authenticated;
alter default privileges for role postgres in schema public revoke all on sequences from anon, authenticated;

commit;

-- To look at the log:
--   select date_trunc('day', at) as day, route, count(*), count(blocked) as blocked, count(error) as errors, round(avg(ms)) as ms from public.api_log group by 1, 2 order by 1 desc, 3 desc;
-- To undo everything: set BANKORA_SHARED=0 and the old SUPABASE_DB_URL first, then
--   drop function public.api_log_add(jsonb), public.api_take(text, text, int, int); drop table public.api_log, public.api_count;
--   grant bankora_api to postgres; drop owned by bankora_api; drop role bankora_api;
