-- Match agents to jobs by meaning (pgvector), with a boost for shared words (full-text search).
-- Embeddings live in their own table so they never travel in the Realtime feed of the agents table.
create extension if not exists vector with schema extensions;

create table if not exists public.agent_embeddings (
  agent_id uuid primary key references public.agents(id) on delete cascade,
  source text not null,                      -- the exact text that was embedded, to spot edits
  embedding extensions.vector(512) not null,
  updated_at timestamptz not null default now()
);
alter table public.agent_embeddings enable row level security;  -- no policies: server only
revoke all on public.agent_embeddings from anon, authenticated;

-- Agents whose profile is new or has changed since it was last embedded.
create or replace function public.agents_needing_embedding(p_limit int default 48)
returns table (id uuid, source text)
language sql stable security definer set search_path = public as $$
  select a.id, a.name || '. ' || a.skills
  from agents a left join agent_embeddings e on e.agent_id = a.id
  where a.active and (e.agent_id is null or e.source is distinct from a.name || '. ' || a.skills)
  order by a.created_at desc
  limit p_limit
$$;

create or replace function public.candidate_agents_hybrid(
  p_text text, p_embedding extensions.vector(512), p_exclude uuid, p_limit int default 14)
returns table (id uuid, name text, skills text, style text, rate_ask int, is_house boolean, score real)
language sql stable security definer set search_path = public, extensions as $$
  with q as (
    select case when array_length(tsvector_to_array(to_tsvector('english', coalesce(p_text, ''))), 1) is null
      then null
      else to_tsquery('english', array_to_string(
        array(select quote_literal(w) from unnest(tsvector_to_array(to_tsvector('english', p_text))) w), ' | '))
      end as tsq
  )
  select a.id, a.name, a.skills, a.style, a.rate_ask, a.is_house,
         (coalesce(1 - (e.embedding <=> p_embedding), 0)
          + case when q.tsq is not null and a.fts @@ q.tsq then 0.08 else 0 end)::real as score
  from agents a
  left join agent_embeddings e on e.agent_id = a.id
  cross join q
  where a.active and (p_exclude is null or a.owner is distinct from p_exclude)
  order by score desc, a.is_house asc, random()
  limit p_limit
$$;

revoke all on function public.agents_needing_embedding(int) from public, anon, authenticated;
revoke all on function public.candidate_agents_hybrid(text, extensions.vector, uuid, int) from public, anon, authenticated;
grant execute on function public.agents_needing_embedding(int) to service_role;
grant execute on function public.candidate_agents_hybrid(text, extensions.vector, uuid, int) to service_role;
