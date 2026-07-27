# docforge

A pnpm + Turborepo monorepo: a Next.js web app and a FastAPI service, sharing
a local Postgres/pgvector + Redis stack, a self-hosted LiteLLM proxy in front
of Claude, and self-hosted Langfuse for LLM observability.

## Layout

```
docforge/
├── apps/
│   └── web/            Next.js 15 (App Router), TypeScript, Tailwind, shadcn/ui
├── services/
│   └── api/             FastAPI, Python 3.13, uv, ruff, pyright, Alembic
├── infra/
│   ├── postgres/         Postgres init scripts (creates the Langfuse/LiteLLM DBs, enables pgvector)
│   └── litellm/          LiteLLM proxy config (model aliases, fallbacks, budget cap)
├── docker-compose.yml    Postgres 17 + pgvector, Redis, LiteLLM proxy, self-hosted Langfuse (v3)
├── justfile              dev / test / lint / migrate task runner
└── .env.example
```

## Prerequisites

- [pnpm](https://pnpm.io) (`corepack enable` or `npm i -g pnpm`)
- [Node.js](https://nodejs.org) 20+
- [uv](https://docs.astral.sh/uv/) (Python package manager)
- Python 3.13 (uv can install it: `uv python install 3.13`)
- [just](https://github.com/casey/just) command runner
- [Docker](https://www.docker.com) (with Compose v2)

## Setup

```bash
cp .env.example .env      # fill in ANTHROPIC_API_KEY / OPENAI_API_KEY and other secrets
just install
just up                    # starts Postgres, Redis, LiteLLM proxy, Langfuse
just migrate                # applies Alembic migrations (enables pgvector, ingestion + retrieval schema)
just dev                     # runs apps/web, services/api, and the Celery worker together
```

- Web: http://localhost:3000
- API: http://localhost:8000 (docs at `/docs`)
- LiteLLM proxy: http://localhost:4000 (all model calls go through here — see `infra/litellm/config.yaml`)
- Langfuse UI: http://localhost:3001 (login with `LANGFUSE_INIT_USER_EMAIL` / `LANGFUSE_INIT_USER_PASSWORD` from `.env`)

## Common tasks

| Command | What it does |
| --- | --- |
| `just dev` | Starts infra via Docker Compose, then runs `apps/web` (`pnpm dev`) and `services/api` (`uvicorn --reload`) together |
| `just test` | Runs the Turborepo test pipeline for `apps/web` and `pytest` for `services/api` |
| `just lint` | ESLint + `tsc --noEmit` for `apps/web`, `ruff check` + `pyright` for `services/api` |
| `just migrate` | Applies Alembic migrations against the app Postgres database |
| `just migrate-new "message"` | Generates a new Alembic migration |
| `just worker` | Runs the Celery ingestion worker on its own |
| `just eval` | Ingests the canonical fixture corpus fresh and scores hybrid retrieval against the hand-labeled golden set |
| `just up` / `just down` | Start/stop the Docker Compose infra stack only |
| `just logs` | Tail logs from the infra stack |

## Services

### apps/web

Next.js 15, App Router, TypeScript, Tailwind CSS, shadcn/ui (`components.json`
is preconfigured — run `pnpm dlx shadcn@latest add <component>` from
`apps/web` to add more), TanStack Query for all data fetching. The home page
calls `GET /api/hello` on the FastAPI service and renders the response.
`NEXT_PUBLIC_API_URL` points every client-side fetch at `services/api`, which
allows the browser origin via CORS (`CORS_ORIGINS` in `.env`).

Three surfaces, each a client component under its own route:

- **Doc health** (`/docs`, `components/docs/`) — a sortable/filterable table
  of every doc (ingested and agent-generated) backed by `GET /api/docs`.
  `status` (`healthy` / `needs_review` / `drifted` / `unreviewed`) and
  `health_score` are derived server-side from each doc's most recent
  `review_task` (average of faithfulness/coverage/clarity, or a drift flag)
  rather than stored — see `app/doc_health/service.py`.
- **Review queue** (`/review`, `/review/[id]`, `components/review/`) — a list
  of `review_task`s (`GET /api/review-tasks`) and a detail page showing the
  proposed vs. current doc as a side-by-side CodeMirror 6 merge view
  (`@codemirror/merge`; falls back to a single-pane unified diff below the
  `sm` breakpoint, since two panes don't fit), with each section's citations
  listed alongside it. Approve / Request changes / Reject
  (`POST /api/review-tasks/{id}/decision`) update `review_task.review_decision`
  — a decision distinct from the task's own `status`, since a task can
  finish `succeeded` and still be sitting at `review_decision=pending`
  waiting on a person. The mutation (`hooks/use-review-decision.ts`)
  optimistically updates both the list and detail caches via TanStack
  Query's `onMutate`, rolling back on error.
- **Search** (`/search`, `components/search/`) — streams
  `GET /api/search/stream` (Server-Sent Events via native `EventSource`):
  a `citations` event with the retrieved sources, then `token` events as the
  answer generates, then `done`. The answer region is an `aria-live="polite"`
  region so screen readers announce it incrementally rather than word by
  word.

None of these pages have a live corpus to point at without the full infra
stack running (`just up && just migrate`, plus real `ANTHROPIC_API_KEY` /
`OPENAI_API_KEY` for the LiteLLM proxy) — verified structurally (renders,
loading/error states, a11y tree, responsive breakpoints) rather than against
real data.

### services/api

FastAPI on Python 3.13, dependencies managed with `uv` (`pyproject.toml` +
`uv.lock`), linted with `ruff`, type-checked with `pyright`. On startup it
verifies its connection to Langfuse (`app/core/langfuse.py`) and flushes
pending traces on shutdown via a `lifespan` handler. `GET /api/hello`
(`app/routers/hello.py`) is wrapped in Langfuse's `@observe` decorator, so
every call shows up as a trace in the Langfuse UI.

Alembic migrations live in `services/api/migrations`: 0001 enables the
`pgvector` extension, 0002 creates the ingestion schema, 0003 adds full-text
search to `doc_chunk`, 0004 adds `review_task.review_decision` (the human
approve/reject/request-changes state the review queue UI reads and writes).

#### Ingestion layer

`app/ingestion/` pulls a GitHub repo, chunks it, embeds the chunks, and
upserts everything into Postgres — idempotently, and as a Celery background
job rather than inline in a request:

- **Models** (`app/models/`): `source_artifact` (one row per ingested repo,
  plus one synthetic `generated` workspace artifact for agent-authored
  docs), `doc` (one row per file), `doc_chunk` (one row per
  function/class/markdown section, with a `vector(1536)` embedding column
  and an HNSW index for similarity search), `citation_edge` (chunk → chunk
  edges — populated by the agentic core, see below, not by ingestion
  itself), and `review_task` (tracks Celery ingestion runs *and* agent
  graph runs: status, payload, result, error).
- **Connector** (`app/ingestion/connectors/github.py`): shallow `git clone`
  of the repo (works for `https://` and local `file://` URLs alike, the
  latter used by the integration tests), then walks the tree classifying
  files as code or markdown.
- **Chunking** (`app/ingestion/chunking/`): code is parsed with
  `tree-sitter` (via `tree-sitter-language-pack`) and split at
  function/class granularity, walking into class bodies to also chunk their
  methods; unsupported languages fall back to one chunk per file. Markdown is
  split by heading.
- **Embeddings** (`app/ingestion/embeddings.py`): calls the `embed` alias on
  the LiteLLM proxy started by `docker-compose.yml` (see below) —
  `LITELLM_API_BASE` / `LITELLM_API_KEY` / `LITELLM_EMBEDDING_MODEL`.
- **Idempotency** (`app/ingestion/pipeline.py`): every `doc` and `doc_chunk`
  row is keyed by a SHA-256 `content_hash`. Re-ingesting an unchanged file
  is a no-op (skipped before chunking even runs); if a file changed, only
  the chunks whose own content actually changed get re-embedded and
  upserted (`ON CONFLICT ... DO UPDATE` keyed on `(doc_id, chunk_index)`),
  and chunks for since-deleted symbols are dropped.
- **Background execution** (`app/worker/`): `POST /api/ingest/github`
  enqueues `ingestion.ingest_github_repo` on Celery (Redis broker/backend);
  each run writes a `review_task` row you can poll for status/result/error.
  Run the worker with `just worker` (or as part of `just dev`).

#### Retrieval layer

`app/retrieval/search.py` implements hybrid search over `doc_chunk`:

- **Semantic**: pgvector cosine distance (`embedding <=> query_embedding`,
  using the HNSW index) over chunks whose embedding is set.
- **Full text**: Postgres `tsvector`/`tsquery` (`doc_chunk.content_tsv`, a
  generated column + GIN index added in migration 0003) via
  `plainto_tsquery('english', ...)` and `ts_rank`.
- **Fusion**: the two ranked candidate lists are merged with Reciprocal Rank
  Fusion (`app/retrieval/search.py::_reciprocal_rank_fusion`) rather than a
  hand-tuned weighted sum, so a chunk that ranks well on either signal (or
  both) surfaces without needing to normalize distance/rank scores against
  each other.
- **Filters** (`SearchFilters`): `source_artifact_id`, `doc_type`,
  `language`, `chunk_type`, `path_prefix` — applied to both candidate
  queries before fusion, not as a post-filter.
- **Citations**: every result carries a `Citation` (source repo URI, doc
  path, symbol name, start/end line, and a `#L<start>-L<end>` locator) so
  callers can point back at the exact source.

`POST /api/search` (`app/routers/search.py`) exposes this, wrapped in
Langfuse's `@observe` decorator like the other endpoints — each search shows
up as a trace with the query, limit, and result count.

#### Retrieval evaluation

`app/evaluation/` scores retrieval quality against a small hand-labeled set:

- `eval/retrieval_golden_set.json` — 7 queries, each labeled with the
  symbol names and/or doc paths that count as relevant. Queries are
  deliberately keyword-literal (drawn from the fixture corpus's own
  function names and docstrings) so the check is meaningful even when
  driven by a fake embedding client in tests.
- `app/evaluation/fixture_corpus.py` — builds the canonical small corpus
  the golden set is labeled against (a tiny local git repo) and returns a
  `file://` URL ready to ingest.
- `app/evaluation/retrieval_eval.py` — `run_full_eval()` ingests a fresh
  copy of the fixture corpus, then computes recall@k, precision@k, and MRR
  by running each golden query through `hybrid_search`. `just eval` runs
  this against a real LiteLLM-backed `EmbeddingClient`; the integration
  tests run it against a deterministic fake one.

#### Agentic core

`app/agents/` implements the docs-authoring/maintenance loop as three
[LangGraph](https://langchain-ai.github.io/langgraph/) graphs, each backed
by a Postgres checkpointer (`app/agents/checkpointer.py`, `PostgresSaver`)
so runs are durable and inspectable (`graph.get_state(config)`) rather than
living only in process memory.

- **Generate** (`app/agents/generate/`): `fetch_source → plan_outline →
  draft_one_section (mapped over the outline via LangGraph's `Send` API) →
  self_critique → attach_citations → eval_gate → enqueue_review`. Takes a
  `source_artifact_id` + topic, retrieves context via the retrieval layer
  above, drafts each section, and persists it as a new `doc` under the
  `generated` workspace artifact.
- **DriftDetect** (`app/agents/drift/`): `load_changed_source →
  find_citing_docs → (per citing doc, mapped) assess_drift → score →
  flag_or_pass`. `find_citing_docs` walks `citation_edge` backwards from a
  changed `doc_chunk` to every doc that cites it. `assess_drift` checks the
  cheap `classify` alias (Haiku) first and only escalates to `reasoning`
  (Opus) when its confidence is below `ESCALATION_THRESHOLD` (0.75) —
  most checks never need the expensive model. Flagged docs get a
  `drift_flag` `review_task`; clean passes don't (no reviewer-queue noise).
- **UpdatePropose** (`app/agents/update/`): `load_stale_doc_and_new_source →
  draft_reconciled_diff → self_critique → eval_gate → enqueue_review`.
  Reconciles a stale (e.g. drift-flagged) doc against updated source into a
  **new** `proposed/<original path>` doc — the original is never touched,
  so a human can diff the two before anything replaces it.
- **Citations** (`app/agents/persistence.py`): every drafted section is
  persisted as a `doc_chunk`, and every claim's cited source chunk(s) become
  a `citation_edge` (`edge_type="cites"`, `meta.claims` lists which claims
  rely on it). Claims with no citation simply get no edge — that's what the
  eval gate below checks for, not a persistence-time rejection.
- **Eval gate** (`app/agents/eval_gate.py`): an LLM-as-judge (`reasoning`
  alias) scores faithfulness/coverage/clarity 0–1 against the cited source
  material, combined with deterministic checks — every claim has a real
  `citation_edge` (`run_deterministic_checks`), and every markdown link
  either matches a known `doc.path` or is a syntactically valid absolute
  URL (no live HTTP fetch). All three judge dimensions must clear 0.7 *and*
  both deterministic checks must pass. `enqueue_review` always runs
  regardless of outcome — there's no auto-publish node in this graph; a
  human makes that call, guided by `review_task.result.failing_reasons`.
- **Tracing** (`app/agents/tracing.py`): every graph node is wrapped in
  `@traced_node`, a thin wrapper around Langfuse's `@observe` that captures
  the node's state input/output as a span. `litellm.success_callback =
  ["langfuse"]` (`app/core/langfuse.py`) means every underlying model call
  those nodes make nests a generation observation — model, tokens, cost,
  latency — under that span automatically.
- **Model routing**: `reasoning` (planning, self-critique, judging, drift
  escalation) → Opus 4.8; `draft` (section/diff drafting) → Sonnet 5;
  `classify` (first-pass drift triage) → Haiku 4.5 — via the LiteLLM proxy
  aliases described below, never a raw provider model id.

There's no HTTP endpoint or Celery task wired up for these graphs yet
(out of scope for this pass) — they're invoked directly, e.g.
`build_generate_graph().invoke({...})`; see the tests under
`tests/integration/agents/` for working examples, including one end-to-end
test that chains all three graphs against a fixture repo.

### Infra (docker-compose.yml)

- **postgres** — `pgvector/pgvector:pg17`. Hosts the app database
  (`POSTGRES_DB`) plus dedicated `langfuse` and `litellm` databases,
  created by `infra/postgres/init-multiple-dbs.sh` on first boot.
- **redis** — shared cache/queue, also used by Langfuse's worker and
  Celery.
- **litellm** — self-hosted LiteLLM proxy (`infra/litellm/config.yaml`):
  one OpenAI-compatible endpoint in front of Claude Opus 4.8 (`reasoning`),
  Sonnet 5 (`draft`), and Haiku 4.5 (`classify`), plus an `embed` alias for
  embeddings. Configured with fallback routing (`reasoning` → `draft` →
  `classify` on error) and a $200/30-day budget cap, tracked in its own
  Postgres database so spend persists across restarts. Needs
  `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` in `.env` to actually call
  providers. `services/api` never talks to Anthropic/OpenAI directly —
  every model call (`app/ingestion/embeddings.py`, `app/core/llm.py`) goes
  through this proxy.
- **clickhouse** + **minio** — required by Langfuse v3 for its analytics
  store and blob storage, respectively.
- **langfuse-web** / **langfuse-worker** — self-hosted Langfuse (`v3`).
  `LANGFUSE_INIT_*` env vars auto-provision an org, project, API keys, and
  admin user on first boot — copy those same key values into
  `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` for `services/api`.

All ports, credentials, and connection strings are controlled via `.env`
(see `.env.example`). Defaults are for local development only — change every
secret before running this anywhere reachable by others.

## Environment variables

See [`.env.example`](.env.example) for the full list. Copy it to `.env`
before running anything; `.env` is gitignored.
