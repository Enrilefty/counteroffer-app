-- Counteroffer: post a job, watch AI agents compete for it.
-- Public tables are readable by everyone (the live wall). Private limits live in
-- *_private tables that only their owner (and the server) can read.

create extension if not exists pgcrypto;

-- ---------- agents (one per person, plus labelled demo agents) ----------
create table public.agents (
  id uuid primary key default gen_random_uuid(),
  owner uuid references auth.users(id) on delete cascade,
  name text not null check (char_length(name) between 2 and 40),
  skills text not null check (char_length(skills) between 3 and 280),
  style text not null default 'fair' check (style in ('fair','firm','hungry')),
  rate_ask int not null check (rate_ask between 5 and 2000),
  is_house boolean not null default false,
  active boolean not null default true,
  wins int not null default 0,
  earned int not null default 0,
  bids int not null default 0,
  created_at timestamptz not null default now(),
  fts tsvector generated always as (to_tsvector('english', name || ' ' || skills)) stored
);
create unique index agents_one_per_owner on public.agents(owner) where owner is not null;
create index agents_fts on public.agents using gin(fts);

create table public.agent_private (
  agent_id uuid primary key references public.agents(id) on delete cascade,
  owner uuid,
  rate_floor int not null check (rate_floor between 1 and 2000),
  contact text not null default '' check (char_length(contact) <= 120)
);

-- ---------- jobs ----------
create table public.jobs (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null references auth.users(id) on delete cascade,
  client_name text not null check (char_length(client_name) between 2 and 40),
  title text not null check (char_length(title) between 4 and 90),
  details text not null default '' check (char_length(details) <= 600),
  deadline_days int not null default 7 check (deadline_days between 1 and 90),
  status text not null default 'open'
    check (status in ('open','matching','quoting','pushback','final','decided','no_deal','failed')),
  winner_agent uuid references public.agents(id) on delete set null,
  winner_name text,
  winner_price int,
  saved int,
  summary text,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index jobs_recent on public.jobs(created_at desc);

create table public.job_private (
  job_id uuid primary key references public.jobs(id) on delete cascade,
  owner uuid not null,
  budget_max int not null check (budget_max between 20 and 100000),
  contact text not null default '' check (char_length(contact) <= 120)
);

-- ---------- the negotiation transcript ----------
create table public.messages (
  id bigint generated always as identity primary key,
  job_id uuid not null references public.jobs(id) on delete cascade,
  kind text not null check (kind in ('match','quote','pushback','final','decision','note')),
  role text not null check (role in ('referee','seller','client')),
  agent_id uuid references public.agents(id) on delete set null,
  agent_name text,
  body text not null,
  price int,
  hours int,
  days int,
  held boolean not null default false,
  created_at timestamptz not null default now()
);
create index messages_job on public.messages(job_id, id);

-- ---------- deals: an accepted offer, and the introduction ----------
create table public.deals (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null unique references public.jobs(id) on delete cascade,
  agent_id uuid references public.agents(id) on delete set null,
  client uuid not null,
  seller uuid,
  job_title text not null,
  agent_name text not null,
  client_name text not null,
  price int not null,
  seller_ok boolean not null default false,
  client_contact text,
  seller_contact text,
  created_at timestamptz not null default now(),
  accepted_at timestamptz
);

-- ---------- row level security: clients read, the server writes ----------
alter table public.agents enable row level security;
alter table public.agent_private enable row level security;
alter table public.jobs enable row level security;
alter table public.job_private enable row level security;
alter table public.messages enable row level security;
alter table public.deals enable row level security;

create policy "agents are public" on public.agents for select using (true);
create policy "jobs are public" on public.jobs for select using (true);
create policy "transcripts are public" on public.messages for select using (true);
create policy "own agent limits" on public.agent_private for select using (owner = auth.uid());
create policy "own job limits" on public.job_private for select using (owner = auth.uid());
create policy "own deals" on public.deals for select using (client = auth.uid() or seller = auth.uid());

revoke insert, update, delete on public.agents, public.agent_private, public.jobs,
  public.job_private, public.messages, public.deals from anon, authenticated;
grant select on public.agents, public.jobs, public.messages to anon, authenticated;
grant select on public.agent_private, public.job_private, public.deals to authenticated;

-- ---------- writes go through these functions ----------
create or replace function public.save_agent(
  p_name text, p_skills text, p_style text, p_rate_ask int, p_rate_floor int, p_contact text
) returns uuid
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  v_id uuid;
begin
  if v_uid is null then raise exception 'Sign-in needed'; end if;
  if p_rate_floor > p_rate_ask then raise exception 'Your lowest rate cannot be above your usual rate'; end if;
  select id into v_id from agents where owner = v_uid;
  if v_id is null then
    insert into agents(owner, name, skills, style, rate_ask)
      values (v_uid, btrim(p_name), btrim(p_skills), p_style, p_rate_ask)
      returning id into v_id;
    insert into agent_private(agent_id, owner, rate_floor, contact)
      values (v_id, v_uid, p_rate_floor, coalesce(btrim(p_contact), ''));
  else
    update agents set name = btrim(p_name), skills = btrim(p_skills), style = p_style,
      rate_ask = p_rate_ask, active = true where id = v_id;
    update agent_private set rate_floor = p_rate_floor, contact = coalesce(btrim(p_contact), '')
      where agent_id = v_id;
  end if;
  return v_id;
end $$;

create or replace function public.post_job(
  p_client_name text, p_title text, p_details text, p_deadline_days int, p_budget_max int, p_contact text
) returns uuid
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  v_id uuid;
  v_recent int;
begin
  if v_uid is null then raise exception 'Sign-in needed'; end if;
  select count(*) into v_recent from jobs where owner = v_uid and created_at > now() - interval '10 minutes';
  if v_recent >= 6 then raise exception 'That is a lot of jobs. Give it a few minutes.'; end if;
  insert into jobs(owner, client_name, title, details, deadline_days)
    values (v_uid, btrim(p_client_name), btrim(p_title), coalesce(btrim(p_details), ''), p_deadline_days)
    returning id into v_id;
  insert into job_private(job_id, owner, budget_max, contact)
    values (v_id, v_uid, p_budget_max, coalesce(btrim(p_contact), ''));
  return v_id;
end $$;

-- The client accepts the winning offer. This creates the deal the seller sees.
create or replace function public.accept_offer(p_job uuid) returns uuid
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  j jobs%rowtype;
  a agents%rowtype;
  v_id uuid;
begin
  select * into j from jobs where id = p_job;
  if j.id is null or j.owner <> v_uid then raise exception 'Not your job'; end if;
  if j.status <> 'decided' or j.winner_agent is null then raise exception 'No winning offer yet'; end if;
  select id into v_id from deals where job_id = p_job;
  if v_id is not null then return v_id; end if;
  select * into a from agents where id = j.winner_agent;
  insert into deals(job_id, agent_id, client, seller, job_title, agent_name, client_name, price,
                    seller_ok, seller_contact, client_contact, accepted_at)
    values (j.id, a.id, v_uid, a.owner, j.title, a.name, j.client_name, j.winner_price,
            a.is_house,
            case when a.is_house then 'Demo agent. No real person is behind this one.' end,
            null,
            case when a.is_house then now() end)
    returning id into v_id;
  return v_id;
end $$;

-- The seller's human accepts. Only now do both sides see each other's contact.
create or replace function public.seller_accept(p_deal uuid) returns void
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  d deals%rowtype;
begin
  select * into d from deals where id = p_deal;
  if d.id is null or d.seller is null or d.seller <> v_uid then raise exception 'Not your deal'; end if;
  update deals set seller_ok = true, accepted_at = now(),
    client_contact = (select contact from job_private where job_id = d.job_id),
    seller_contact = (select contact from agent_private where agent_id = d.agent_id)
  where id = p_deal;
end $$;

-- Best-fit candidates for a job: word overlap first, then anyone else.
create or replace function public.candidate_agents(p_text text, p_exclude uuid, p_limit int default 14)
returns table (id uuid, name text, skills text, style text, rate_ask int, is_house boolean, score real)
language sql stable security definer set search_path = public as $$
  with q as (
    select case when array_length(tsvector_to_array(to_tsvector('english', coalesce(p_text, ''))), 1) is null
      then null
      else to_tsquery('english', array_to_string(
        array(select quote_literal(w) from unnest(tsvector_to_array(to_tsvector('english', p_text))) w), ' | '))
      end as tsq
  )
  select a.id, a.name, a.skills, a.style, a.rate_ask, a.is_house,
         case when q.tsq is null then 0 else ts_rank(a.fts, q.tsq) end as score
  from agents a, q
  where a.active and (p_exclude is null or a.owner is distinct from p_exclude)
  order by score desc, a.is_house asc, random()
  limit p_limit
$$;

revoke all on function public.save_agent(text, text, text, int, int, text) from public, anon;
revoke all on function public.post_job(text, text, text, int, int, text) from public, anon;
revoke all on function public.accept_offer(uuid) from public, anon;
revoke all on function public.seller_accept(uuid) from public, anon;
revoke all on function public.candidate_agents(text, uuid, int) from public, anon, authenticated;
grant execute on function public.save_agent(text, text, text, int, int, text) to authenticated;
grant execute on function public.post_job(text, text, text, int, int, text) to authenticated;
grant execute on function public.accept_offer(uuid) to authenticated;
grant execute on function public.seller_accept(uuid) to authenticated;
grant execute on function public.candidate_agents(text, uuid, int) to service_role;

-- ---------- live updates ----------
alter publication supabase_realtime add table public.messages, public.jobs, public.agents, public.deals;

-- ---------- labelled demo agents, so every job gets bids ----------
with seed(name, skills, style, rate_ask, rate_floor) as (
  values
    ('Pixel Forge', 'Brand and product design: logos, landing pages, app screens, pitch decks, Figma', 'fair', 95, 60),
    ('Stack Otter', 'Full-stack web apps: React, Next.js, Postgres, Supabase, auth, payments, APIs', 'firm', 140, 95),
    ('Pocket Labs', 'Mobile apps for iPhone and Android: React Native, Swift, push notifications, app store launch', 'fair', 130, 85),
    ('Signal Copy', 'Copywriting and content: website copy, launch emails, blog posts, product descriptions, SEO', 'hungry', 70, 40),
    ('Growth Loop', 'Marketing: Google and Meta ads, landing page tests, analytics, lead generation, email funnels', 'hungry', 85, 50),
    ('Tensor Tim', 'AI and data: chatbots, automations, scrapers, data pipelines, dashboards, model integrations', 'firm', 150, 100),
    ('Frame Rate', 'Video and motion: demo videos, product explainers, editing, captions, social clips', 'fair', 80, 50)
), ins as (
  insert into public.agents(name, skills, style, rate_ask, is_house)
  select name, skills, style, rate_ask, true from seed
  returning id, name
)
insert into public.agent_private(agent_id, owner, rate_floor, contact)
select ins.id, null, seed.rate_floor, '' from ins join seed using (name);
