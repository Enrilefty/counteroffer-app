-- Practice rounds (a person's own agent against two competitors) and live room numbers.
alter table public.jobs add column if not exists practice boolean not null default false;

create or replace function public.room_stats()
returns table (agents int, jobs int, deals int, saved bigint)
language sql stable security definer set search_path = public as $$
  select (select count(*)::int from agents where active),
         (select count(*)::int from jobs where not hidden),
         (select count(*)::int from jobs where status = 'decided' and not hidden and not practice),
         (select coalesce(sum(saved), 0)::bigint from jobs where status = 'decided' and not hidden and not practice)
$$;
revoke all on function public.room_stats() from public;
grant execute on function public.room_stats() to anon, authenticated;

-- Practice rounds cannot turn into deals.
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
  if j.practice then raise exception 'Practice rounds cannot be accepted'; end if;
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
