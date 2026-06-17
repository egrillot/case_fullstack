# Data Analysis Agent — Web App

A web app around a data-analysis agent: ask questions about your CSV datasets and
watch the agent work in real time — its reasoning, the **SQL** it runs (DuckDB),
the **Plotly** charts and CSV tables it generates, and the final answer — all
streamed live. Built with [PydanticAI](https://ai.pydantic.dev/), FastAPI, and React.

## Stack

- **Backend** — FastAPI, async SQLAlchemy + Alembic (Postgres), S3/MinIO for files,
  the agent (PydanticAI) under `backend/app/services/agent/`.
- **Frontend** — React + Vite + Tailwind, streaming chat over SSE, interactive
  Plotly figures, Markdown answers.
- **Streaming** — Server-Sent Events; the agent's reasoning, tool calls, figures
  and answer are emitted as structured events.

## Run it locally (Docker)

You only need Docker and an Anthropic API key.

1. **Set the configuration.** Two `.env` files, copied from the examples:

   ```bash
   cp .env.example .env                  # Postgres credentials (compose-level)
   cp backend/.env.example backend/.env  # backend config + your API key
   ```

   Then edit **`backend/.env`** and set your key:

   ```dotenv
   ANTHROPIC_API_KEY=sk-ant-...
   # MODEL is optional; defaults to a fast Claude model:
   MODEL=anthropic:claude-haiku-4-5-20251001
   ```

   That's the only value you must provide. The database and MinIO settings in the
   examples already match what docker-compose wires up.

2. **Start everything:**

   ```bash
   docker compose up --build
   ```

   This brings up Postgres, MinIO, the backend (which auto-runs migrations), and
   the frontend dev server. Wait until the backend logs `Application startup complete`.

3. **Open the app:** <http://localhost:5173>

   - Frontend: <http://localhost:5173>
   - Backend API + docs: <http://localhost:8000/api/health>, <http://localhost:8000/docs>
   - MinIO console: <http://localhost:9001> (`minioadmin` / `minioadmin`)

### Get some data in

Upload a CSV from the **Datasets** panel in the UI, then ask a question.

Or seed a few ready-made demo conversations (with reasoning, SQL, charts and
generated CSVs) plus sample datasets:

```bash
docker compose exec backend uv run python -m scripts.seed --reset
```

## Configuration reference

`backend/.env` — backend + agent settings:

| Variable            | Purpose                                              | Default                                  |
| ------------------- | ---------------------------------------------------- | ---------------------------------------- |
| `ANTHROPIC_API_KEY` | **Required.** Your Anthropic API key.                | —                                        |
| `MODEL`             | PydanticAI model id.                                 | `anthropic:claude-haiku-4-5-20251001`    |
| `POSTGRES_*`        | DB connection parts (compose overrides with a DSN).  | local Postgres                           |
| `S3_*`              | Object storage (compose overrides to the MinIO svc). | local MinIO                              |

`.env` (repo root) — compose-level Postgres credentials shared by the `db` service
and the backend's `DATABASE_URL`.

## Local development (without Docker)

Requires [uv](https://docs.astral.sh/uv/) and Node 20+. The `Makefile` wraps the
common tasks; Postgres and MinIO still run via Docker.

```bash
make install     # backend deps (uv) + frontend deps (npm)
make backend     # starts db + minio, migrates, runs uvicorn on :8000
make frontend    # Vite dev server on :5173
make seed        # demo data (needs MinIO up; ARGS=--reset to wipe)
make test        # backend (pytest) + frontend (vitest)
```

Run `make help` for the full list.

## Project layout

```
backend/
  app/
    api/            # routers: conversations (+ chat streaming), csv_files, artifacts
    models/         # SQLAlchemy: conversation, message, message_artifact, csv_file
    services/
      agent/        # the PydanticAI agent (prompt, tools, runner, model, datasets)
      chat.py       # orchestration: run a turn, stream events, persist artifacts
      storage.py    # S3 / MinIO client
  alembic/          # migrations
  scripts/seed.py   # demo data seeder
  tests/
frontend/
  src/
    components/     # ChatPanel, AssistantMessage (timeline), PlotlyFigure, Markdown, …
    services/       # api client (SSE), useChatStream, useMessages, …
docker-compose.yml
```

## How a chat turn works

1. `POST /api/conversations/{id}/messages` persists the user message and starts a run.
2. The agent streams **structured SSE events**: `reasoning`, `tool_call` (the SQL),
   `tool_result`, `artifact` (figures inline, tables downloadable), `text`, plus a
   `title` for brand-new conversations.
3. The frontend renders these live as a collapsible step timeline + interactive
   chart + Markdown answer.
4. On completion the assistant message and its full artifact timeline are persisted,
   so reloading a conversation reconstructs the same view.
