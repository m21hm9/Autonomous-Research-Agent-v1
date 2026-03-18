-- Agentic Paper Reader - Supabase/Postgres schema

-- Extensions
create extension if not exists "uuid-ossp";
create extension if not exists vector;

-- USERS
create table if not exists public.users (
  id uuid primary key default uuid_generate_v4(),
  email text unique,
  expertise_level text check (expertise_level in ('beginner', 'intermediate', 'expert')) default 'intermediate',
  research_interests jsonb default '{}'::jsonb,
  settings jsonb default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- USER PREFERENCES (M4)
create table if not exists public.user_preferences (
  user_id uuid primary key references public.users(id) on delete cascade,
  topic_weights jsonb not null default '{}'::jsonb,
  author_weights jsonb not null default '{}'::jsonb,
  venue_weights jsonb not null default '{}'::jsonb,
  keyword_blacklist text[] not null default array[]::text[],
  updated_at timestamptz not null default now()
);

-- PAPERS (M3)
create table if not exists public.papers (
  id uuid primary key default uuid_generate_v4(),
  arxiv_id text unique,
  doi text unique,
  title text not null,
  authors text[] not null default array[]::text[],
  abstract text,
  venue text,
  year int,
  citation_count int not null default 0,
  pdf_url text,
  metadata jsonb not null default '{}'::jsonb,
  embedding vector(1536),
  created_at timestamptz not null default now()
);

create index if not exists papers_arxiv_id_idx on public.papers(arxiv_id);
create index if not exists papers_doi_idx on public.papers(doi);

-- Approximate nearest neighbor (requires pgvector)
-- Note: IVFFLAT requires ANALYZE and enough rows to be effective.
create index if not exists papers_embedding_ivfflat_idx
on public.papers using ivfflat (embedding vector_cosine_ops)
with (lists = 100);

-- SESSIONS (M1)
create table if not exists public.sessions (
  id uuid primary key default uuid_generate_v4(),
  user_id uuid references public.users(id) on delete cascade,
  current_query text,
  selected_papers uuid[] not null default array[]::uuid[],
  search_history jsonb not null default '[]'::jsonb,
  context_embedding vector(1536),
  created_at timestamptz not null default now(),
  expires_at timestamptz
);

-- USER-PAPER INTERACTIONS (M5)
create table if not exists public.user_paper_interactions (
  id uuid primary key default uuid_generate_v4(),
  user_id uuid references public.users(id) on delete cascade,
  paper_id uuid references public.papers(id) on delete cascade,
  interaction_type text check (interaction_type in ('viewed','selected','rejected','saved','read','rated')) not null,
  rating int check (rating >= 1 and rating <= 5),
  feedback_text text,
  rejection_reason text,
  created_at timestamptz not null default now(),
  session_id uuid references public.sessions(id) on delete set null
);

create index if not exists user_paper_interactions_user_idx on public.user_paper_interactions(user_id, created_at desc);

-- INSIGHTS
create table if not exists public.insights (
  id uuid primary key default uuid_generate_v4(),
  paper_id uuid references public.papers(id) on delete cascade,
  insight_text text not null,
  insight_type text check (insight_type in ('contribution','methodology','result','limitation','future_work')) not null,
  confidence_score double precision,
  citation_impact_score double precision,
  created_at timestamptz not null default now()
);

create index if not exists insights_paper_idx on public.insights(paper_id, created_at desc);

-- ===============
-- RPC: match_papers
-- ===============
-- Returns similar papers by cosine distance (lower is better).
create or replace function public.match_papers(
  query_embedding vector(1536),
  match_threshold double precision default 0.30,
  match_count int default 20
)
returns table (
  id uuid,
  title text,
  authors text[],
  abstract text,
  venue text,
  year int,
  citation_count int,
  pdf_url text,
  metadata jsonb,
  arxiv_id text,
  doi text,
  similarity double precision
)
language sql
stable
as $$
  select
    p.id,
    p.title,
    p.authors,
    p.abstract,
    p.venue,
    p.year,
    p.citation_count,
    p.pdf_url,
    p.metadata,
    p.arxiv_id,
    p.doi,
    1 - (p.embedding <=> query_embedding) as similarity
  from public.papers p
  where p.embedding is not null
    and (1 - (p.embedding <=> query_embedding)) >= match_threshold
  order by p.embedding <=> query_embedding
  limit match_count;
$$;

-- ==========================
-- RPC helpers for preferences
-- ==========================
create or replace function public.increment_topic_weight(user_id uuid, topic text, increment double precision)
returns void
language plpgsql
as $$
begin
  insert into public.user_preferences(user_id) values (increment_topic_weight.user_id)
  on conflict (user_id) do nothing;

  update public.user_preferences
  set topic_weights = jsonb_set(
      topic_weights,
      array[topic],
      to_jsonb(coalesce((topic_weights ->> topic)::double precision, 0) + increment),
      true
    ),
    updated_at = now()
  where public.user_preferences.user_id = increment_topic_weight.user_id;
end;
$$;

create or replace function public.decrement_topic_weight(user_id uuid, topic text, decrement double precision)
returns void
language plpgsql
as $$
begin
  perform public.increment_topic_weight(user_id, topic, -decrement);
end;
$$;

create or replace function public.update_author_score(user_id uuid, author text, score_increase double precision)
returns void
language plpgsql
as $$
begin
  insert into public.user_preferences(user_id) values (update_author_score.user_id)
  on conflict (user_id) do nothing;

  update public.user_preferences
  set author_weights = jsonb_set(
      author_weights,
      array[author],
      to_jsonb(coalesce((author_weights ->> author)::double precision, 0) + score_increase),
      true
    ),
    updated_at = now()
  where public.user_preferences.user_id = update_author_score.user_id;
end;
$$;
