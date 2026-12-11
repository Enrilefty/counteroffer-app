-- Server-only counter updates for the leaderboard.
create or replace function public.bump_agent(p_id uuid, p_bids int, p_wins int, p_earned int)
returns void language sql security definer set search_path = public as $$
  update agents set bids = bids + p_bids, wins = wins + p_wins, earned = earned + p_earned where id = p_id
$$;
revoke all on function public.bump_agent(uuid, int, int, int) from public, anon, authenticated;
grant execute on function public.bump_agent(uuid, int, int, int) to service_role;

-- Let the server hide a job from the wall (for junk posts).
alter table public.jobs add column if not exists hidden boolean not null default false;
