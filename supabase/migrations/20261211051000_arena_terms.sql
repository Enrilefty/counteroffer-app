-- The arena and terms beyond price.
-- Offers carry the number of revision rounds included. The match message carries who was picked,
-- with the referee's fit score and each agent's style, so the room can draw them before the quotes land.
alter table public.messages add column if not exists revisions int;
alter table public.messages add column if not exists meta jsonb;

-- What the buyer cares about most. It steers the buyer's agent when it pushes back and when it ranks.
alter table public.jobs add column if not exists priority text not null default 'balanced';
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'jobs_priority_check') then
    alter table public.jobs add constraint jobs_priority_check
      check (priority in ('balanced', 'price', 'speed', 'quality'));
  end if;
end $$;

-- post_job gains an optional priority. The old six-argument form is dropped so calls by name stay unambiguous;
-- a page that still sends six arguments gets the default.
drop function if exists public.post_job(text, text, text, int, int, text);
create or replace function public.post_job(
  p_client_name text, p_title text, p_details text, p_deadline_days int, p_budget_max int, p_contact text,
  p_priority text default 'balanced'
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
  insert into jobs(owner, client_name, title, details, deadline_days, priority)
    values (v_uid, btrim(p_client_name), btrim(p_title), coalesce(btrim(p_details), ''), p_deadline_days,
            case when p_priority in ('price', 'speed', 'quality') then p_priority else 'balanced' end)
    returning id into v_id;
  insert into job_private(job_id, owner, budget_max, contact)
    values (v_id, v_uid, p_budget_max, coalesce(btrim(p_contact), ''));
  return v_id;
end $$;
revoke all on function public.post_job(text, text, text, int, int, text, text) from public, anon;
grant execute on function public.post_job(text, text, text, int, int, text, text) to authenticated;
