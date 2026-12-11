-- Jobs an admin has hidden (test runs, blocked posts) are already left out of the room's totals.
-- Leave them out of each agent's record too, so the leaderboard and agent cards only count jobs the room can see.
create or replace function public.recount_agents() returns void
language sql security definer set search_path = public as $$
  update agents a set
    bids = coalesce((select count(distinct m.job_id) from messages m join jobs j on j.id = m.job_id
                     where m.agent_id = a.id and m.kind = 'quote' and not j.practice and not j.hidden), 0),
    wins = coalesce((select count(*) from jobs j
                     where j.winner_agent = a.id and j.status = 'decided' and not j.practice and not j.hidden), 0),
    earned = coalesce((select sum(j.winner_price) from jobs j
                       where j.winner_agent = a.id and j.status = 'decided' and not j.practice and not j.hidden), 0)
  where true
$$;
revoke all on function public.recount_agents() from public, anon, authenticated;
grant execute on function public.recount_agents() to service_role;
