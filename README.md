## Agentic Paper Reader

Agentic Paper Reader is a multi-agent research assistant that:

- Understands a natural-language research query
- Searches **arXiv + OpenAlex + Crossref + Tavily**
- Stores papers in **Supabase + pgvector**
- Ranks and reflects on results
- Lets you select papers and then runs deeper analysis/insight agents

The system is built with **FastAPI**, **Supabase (Postgres + pgvector)**, **DeepSeek** (for LLM reasoning / optional embeddings), and a small HTML/JS frontend.

---

## 1. Quick start

### 1.1. Prerequisites

- Python 3.11+ (you’re on 3.13 already)
- A Supabase project with:
  - `SUPABASE_URL`
  - `SUPABASE_SERVICE_ROLE_KEY`

### 1.2. Install dependencies

From the project root:

```bash
python -m pip install -r requirements.txt
```

### 1.3. Configure environment

Edit `.env`:

```env
APP_NAME=Agentic Paper Reader
APP_ENV=dev

SUPABASE_URL=...your supabase url...
SUPABASE_SERVICE_ROLE_KEY=...your service role key...

# DeepSeek (chat + optional embeddings)
DEEPSEEK_API_KEY=...your deepseek key...        # optional, but recommended for best agent behaviour
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_CHAT_MODEL=deepseek-chat
DEEPSEEK_EMBEDDING_MODEL=text-embedding-3-small

# Tavily (web search)
TAVILY_API_KEY=...your tavily key...

PROMPTS_MD_PATH=        # usually leave blank

HOST=127.0.0.1
PORT=8000
```

> If `DEEPSEEK_API_KEY` is missing or DeepSeek’s embedding model fails, the system falls back to a deterministic embedding so everything still runs.

### 1.4. Create the database schema

In the Supabase dashboard → **SQL Editor**, paste and run the contents of:

- `database/migrations/init.sql`

This creates:

- `users`, `user_preferences`
- `papers` (with `vector(1536)` + IVFFLAT index)
- `sessions`, `user_paper_interactions`, `insights`
- RPCs: `match_papers`, `increment_topic_weight`, `decrement_topic_weight`, `update_author_score`

### 1.5. (Optional) Verify keys

```bash
python test_keys.py
```

You should see:

- DeepSeek test (JSON echo, if key is set)
- Tavily test (2–3 arXiv URLs)
- Supabase test (users query OK)

### 1.6. Run the app

```bash
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open:

- `http://127.0.0.1:8000/frontend/index.html`

Workflow:

1. Enter a **research query** and click **Search**.
2. Wait for loading skeleton → see ranked results.
3. For papers you want to analyze, copy one or more **identifiers** into the **Selected paper identifiers / URLs** box once it appears:
   - Prefer the `identifier:` line shown in each result card (arXiv ID / DOI / internal UUID), or
   - Use `Open source` links you see in the UI.
4. Click **Analyze selected** to trigger the analysis / citation / synthesis pipeline.
5. The analyzer only works for papers that have been **saved into Supabase**. Normally this happens automatically during search; if you paste a URL that was never seen or failed to insert (e.g. due to a transient Supabase or API error), you’ll see a warning:  
   **"No matching papers found for provided IDs/DOIs/arxiv_ids/URLs."**  
   In that case, re-run the search for that paper (so it gets stored) or check Supabase’s `papers` table to confirm the row exists.

---

## 2. Architecture overview

### 2.1. High-level flow

**Phase 1 – Search & Discovery**

1. `SystemOrchestrator.phase1_search_and_discovery(...)`:
   - Loads user/session context from Supabase via `MemoryCoordinator`
   - Runs `QueryUnderstandingAgent` (DeepSeek-backed if available)
   - Runs `MultiSourceSearchAgent` to query:
     - `utils/arxiv_client.py` (arXiv API)
     - `utils/openalex_client.py` (OpenAlex Works API)
     - `utils/crossref_client.py` (Crossref works)
     - `utils/tavily_client.py` (general web search)
   - Upserts new papers into `papers` (with embeddings)
   - Calls `PaperRankingAgent` to rank by relevance/recency/citations/preferences
   - Calls `ReflectionAgent` to decide whether to refine or finalize
   - Returns a formatted list via `SelectionInterfaceAgent` for display

**Phase 2 – Selection**

- The frontend shows the top-ranked papers.
- After results appear, the “Selected paper IDs” card is revealed.
- User pastes 1+ `papers.id` values and clicks **Analyze selected**.

**Phase 3 – Deep Analysis & Beyond**

For selected papers:

- `StanfordPhDAgent` produces deep (currently abstract-level) analysis.
- `CitationNetworkAnalyst`, `CorrelationEngineAgent`, and `InsightSynthesisAgent` are wired and return structured stubs that you can enrich later with real citation graphs and statistics.
- `FeedbackLearningAgent` is scaffolded for future explicit/implicit feedback handling.

All agents load their **system prompts** from your markdown files in the repo root (e.g. `QUERY_UNDERSTANDING_AGENT.md`, `STANFORD_PHD_AGENT.md`, `SYSTEM_ORCHESTRATOR.md`, etc.).

### 2.2. Directories

- `config/`
  - `settings.py`: loads `.env` and exposes `settings`
  - `prompts/agent_prompts.py`: loads all `*.md` in repo root into an in-memory dict; `get_agent_prompt(key)` returns the right prompt.
- `database/`
  - `migrations/init.sql`: Postgres/pgvector schema + RPCs
  - `supabase_client.py`: returns a singleton Supabase client
  - `models.py`: Pydantic models mirroring DB entities (UserProfile, Paper, etc.)
- `agents/`
  - `base_agent.py`: base class + `AgentResult`
  - `memory_coordinator.py`: utility around Supabase memory tables
  - `query_understanding_agent.py`: builds enhanced queries & parameters
  - `multi_source_search_agent.py`: calls Arxiv/OpenAlex/Crossref/Tavily and upserts into `papers`
  - `paper_ranking_agent.py`: computes multi-factor ranking scores
  - `reflection_agent.py`: evaluates search quality and suggests refinements
  - `selection_interface_agent.py`: shapes ranked papers for UI
  - `stanford_phd_agent.py`: deep research analysis (currently abstract-level)
  - `citation_network_analyst.py`, `correlation_engine_agent.py`, `insight_synthesis_agent.py`, `feedback_learning_agent.py`: structured stubs that follow your prompt specs
  - `system_orchestrator.py`: orchestrates phases and ties everything together
- `api/`
  - `routes.py`: FastAPI routes (`/api/search`, `/api/analyze`)
  - `websocket.py`: minimal `/ws/progress` echo websocket
- `utils/`
  - `embeddings.py`: DeepSeek embeddings with deterministic fallback
  - `arxiv_client.py`, `openalex_client.py`, `crossref_client.py`: API wrappers
  - `tavily_client.py`: Tavily search wrapper
  - `deepseek_client.py`: OpenAI-compatible DeepSeek chat + embeddings helper
  - `json_utils.py`: robust JSON extraction from LLM responses
- `frontend/`
  - `index.html`: single-page UI
  - `styles.css`: modern dark UI styling
  - `app.js`: orchestrates calls to `/api/search` and `/api/analyze`
- `main.py`
  - Creates the FastAPI app, mounts `api` routers, serves `/frontend`.

---

## 3. API documentation

### 3.1. POST `/api/search`

**Request body**

```json
{
  "user_query": "string",
  "session_id": "optional-session-uuid-or-null"
}
```

If `session_id` is omitted, a new session is created.

**Response body**

```json
{
  "user_id": "uuid",
  "session_id": "uuid",
  "phase1": {
    "query_understanding": { ... },
    "search": {
      "papers": [ /* unified paper objects */ ],
      "search_summary": {
        "total_found": 0,
        "unique_papers": 0,
        "new_papers_added": 0,
        "sources": {
          "arxiv": 0,
          "openalex": 0,
          "crossref": 0,
          "tavily": 0
        }
      }
    },
    "ranking": { "ranked_papers": [ ... ], "ranking_summary": { ... } },
    "reflection": { ... },
    "selection_ui": {
      "papers": [
        {
          "paper_id": "uuid",
          "title": "string",
          "year": 2024,
          "venue": "NeurIPS",
          "authors": ["A", "B"],
          "score": 0.93,
          "explanation": "string",
          "abstract_preview": "string"
        }
      ],
      "next_action": "await_user_selection"
    }
  }
}
```

### 3.2. POST `/api/analyze`

**Request body**

```json
{
  "user_id": "uuid",
  "session_id": "uuid",
  "paper_ids": ["uuid1", "uuid2"]
}
```

**Response body (simplified)**

```json
{
  "results": [
    {
      "analysis": { ... from StanfordPhDAgent ... },
      "citation": { ... from CitationNetworkAnalyst ... },
      "correlation": { ... from CorrelationEngineAgent ... },
      "synthesis": { ... from InsightSynthesisAgent ... }
    }
  ]
}
```

---

## 4. Extending the system

Some ideas for next steps:

- **Full-text ingestion**: add PDF download + parsing (e.g. via arXiv `pdf_url`) and store sectioned text in a new `paper_sections` table, then feed that into `StanfordPhDAgent`.
- **Richer citation data**: connect OpenAlex’s citation endpoints or Semantic Scholar’s graph endpoints and plug real `citation_data` into `CitationNetworkAnalyst`.
- **Better preferences**: wire `SelectionInterfaceAgent` and `FeedbackLearningAgent` to actually call the preference RPCs (`increment_topic_weight`, etc.) when users select/reject or rate insights.
- **Authentication**: replace implicit user IDs with real auth (Supabase Auth, OAuth, etc.) and propagate a logged-in user context end-to-end.

The current codebase is structured so each of these can be implemented by extending a small number of files without disturbing the overall agent workflow.

