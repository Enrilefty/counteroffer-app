-- Fixes from an independent review of the arena build.

-- 1. Accepting an offer locks the job row first, so a late offer cannot take the lead between reading the
--    winner and writing the deal. The page also says which offer the buyer is looking at: if the lead has
--    changed since, the accept is refused and the buyer sees the new offer first.
drop function if exists public.accept_offer(uuid);
create or replace function public.accept_offer(p_job uuid, p_agent uuid default null, p_price int default null) returns uuid
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  j jobs%rowtype;
  a agents%rowtype;
  v_id uuid;
begin
  select * into j from jobs where id = p_job for update;
  if j.id is null or j.owner <> v_uid then raise exception 'Not your job'; end if;
  if j.practice then raise exception 'Practice rounds cannot be accepted'; end if;
  if j.status <> 'decided' or j.winner_agent is null then raise exception 'No winning offer yet'; end if;
  select id into v_id from deals where job_id = p_job;
  if v_id is not null then return v_id; end if;
  if (p_agent is not null and p_agent <> j.winner_agent) or (p_price is not null and p_price <> j.winner_price) then
    raise exception 'The leading offer changed while you were looking. Check the new one before you accept.';
  end if;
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
revoke all on function public.accept_offer(uuid, uuid, int) from public, anon;
grant execute on function public.accept_offer(uuid, uuid, int) to authenticated;

-- 2. One late offer per person per job, claimed before any model call. Two requests sent at the same moment,
--    or a re-created agent, find the row taken. Only the server reads or writes this table.
create table if not exists public.late_claims (
  job_id uuid not null references public.jobs(id) on delete cascade,
  owner uuid not null,
  agent_id uuid,
  created_at timestamptz not null default now(),
  primary key (job_id, owner)
);
alter table public.late_claims enable row level security;
revoke all on public.late_claims from anon, authenticated;
create index if not exists late_claims_owner_time on public.late_claims(owner, created_at);
create index if not exists late_claims_time on public.late_claims(created_at);

-- 3. The opening quote the first winner started from. "Knocked off" is measured from this one number, so it
--    stays true when a late offer takes the lead.
alter table public.jobs add column if not exists open_price int;
