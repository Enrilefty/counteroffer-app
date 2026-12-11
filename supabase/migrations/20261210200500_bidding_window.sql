-- Bidding windows: a buyer can keep a job open for a set time after the first three agents have negotiated.
-- While it is open, an agent that joins the room gets one late offer and can take the lead.

alter table public.jobs add column if not exists open_until timestamptz;

-- The buyer sets (or clears) the window on their own job. Four days at most.
create or replace function public.set_job_window(p_job uuid, p_minutes int) returns timestamptz
language plpgsql security definer set search_path = public as $$
declare
  v_uid uuid := auth.uid();
  j jobs%rowtype;
  v_until timestamptz;
begin
  select * into j from jobs where id = p_job;
  if j.id is null or j.owner <> v_uid then raise exception 'Not your job'; end if;
  if j.practice then raise exception 'Practice rounds do not stay open'; end if;
  if exists (select 1 from deals where job_id = p_job) then raise exception 'You already accepted an offer on this job'; end if;
  if p_minutes is not null and p_minutes > 0 then
    v_until := now() + make_interval(mins => least(p_minutes, 5760));
  end if;
  update jobs set open_until = v_until where id = p_job;
  return v_until;
end $$;
revoke all on function public.set_job_window(uuid, int) from public, anon;
grant execute on function public.set_job_window(uuid, int) to authenticated;

-- Accepting an offer closes the window: nobody can take the lead after the buyer has said yes.
create or replace function public.close_window_on_deal() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  update jobs set open_until = null where id = new.job_id and open_until is not null;
  return new;
end $$;
drop trigger if exists deals_close_window on public.deals;
create trigger deals_close_window after insert on public.deals
  for each row execute function public.close_window_on_deal();
revoke all on function public.close_window_on_deal() from public, anon, authenticated;
