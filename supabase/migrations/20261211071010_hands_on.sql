-- Hands-on control: a person can steer their agent at each stage of a negotiation.
-- The engine drafts a move, hands it to the person for a few seconds, and sends the agent's own move if
-- nobody answers. Only the server writes these tables; a person reads their own rows and answers through RPCs.

-- Who is at the wheel right now. The page renews its row every 30 seconds while it is open with hands-on on,
-- so a closed tab lapses within about a minute and negotiations stop waiting for that person.
create table if not exists public.drivers (
  owner uuid primary key,
  until timestamptz not null
);
alter table public.drivers enable row level security;
drop policy if exists "own driver row" on public.drivers;
create policy "own driver row" on public.drivers for select using (owner = auth.uid());
revoke all on public.drivers from anon, authenticated;
grant select on public.drivers to authenticated;

create or replace function public.set_driving(p_on boolean) returns timestamptz
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  v_until timestamptz;
begin
  if v_uid is null then raise exception 'Sign-in needed'; end if;
  if not coalesce(p_on, false) then
    delete from drivers where owner = v_uid;
    return null;
  end if;
  v_until := now() + interval '75 seconds';
  insert into drivers(owner, until) values (v_uid, v_until)
    on conflict (owner) do update set until = excluded.until;
  return v_until;
end $$;
revoke all on function public.set_driving(boolean) from public, anon;
grant execute on function public.set_driving(boolean) to authenticated;

-- One decision the engine is waiting on. The proposal can hold the actor's own private numbers (a seller's
-- floor price for the job, a buyer's maximum), so a row is readable by its actor only.
create table if not exists public.turns (
  id uuid primary key default gen_random_uuid(),
  job_id uuid not null references public.jobs(id) on delete cascade,
  actor uuid not null,
  agent_id uuid references public.agents(id) on delete cascade,
  kind text not null check (kind in ('quote','final','push','pick')),
  proposal jsonb not null,
  choice jsonb,
  status text not null default 'waiting' check (status in ('waiting','answered','expired')),
  expires_at timestamptz not null,
  created_at timestamptz not null default now(),
  answered_at timestamptz
);
create index if not exists turns_actor on public.turns(actor, status, created_at desc);
alter table public.turns enable row level security;
drop policy if exists "own turns" on public.turns;
create policy "own turns" on public.turns for select using (actor = auth.uid());
revoke all on public.turns from anon, authenticated;
grant select on public.turns to authenticated;

-- The answer. It counts only while the turn is still waiting and inside its time; the engine checks the
-- numbers against the same referee rules as an agent's own move.
create or replace function public.play_turn(p_turn uuid, p_choice jsonb) returns boolean
language plpgsql security definer set search_path = public as $$
declare
  n int;
begin
  if p_choice is null or jsonb_typeof(p_choice) <> 'object' or length(p_choice::text) > 400 then
    raise exception 'That move could not be read';
  end if;
  update turns set choice = p_choice, status = 'answered', answered_at = now()
   where id = p_turn and actor = auth.uid() and status = 'waiting' and expires_at > now();
  get diagnostics n = row_count;
  return n = 1;
end $$;
revoke all on function public.play_turn(uuid, jsonb) from public, anon;
grant execute on function public.play_turn(uuid, jsonb) to authenticated;

-- The room sees that a person is choosing (never what), so a pause reads as a person thinking.
alter table public.jobs add column if not exists human text;

do $$ begin
  alter publication supabase_realtime add table public.turns;
exception when duplicate_object then null; end $$;
