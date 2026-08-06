# Drone Activity Map Dashboard

A full-stack take-home exercise: a backend that ingests drone telemetry through a validating
pipeline, stores it as an append-only time series in PostgreSQL, and exposes it via a FastAPI
service; a frontend that renders drone positions on a map and lets a reviewer filter the fleet and
re-run ingestion.

**All drone data in this project is simulated.** Coordinates are real locations, but the activity
itself is fabricated for this take-home exercise and must never be presented as real drone
operations.

## Quick start

Requires Docker and Docker Compose. From the repo root:

```bash
docker compose up --build
```

Open **http://localhost:4200**. The database is seeded automatically on first start — if
`drone_records` is empty, the backend runs the ingestion pipeline against the bundled sample data
before it starts serving, so the map is populated the moment the page loads. On later restarts,
with data already present, the seed step is a no-op (it only ever checks and runs once against an
empty table).

| Service | Container port | Host port | URL |
|---|---|---|---|
| frontend (nginx) | 80 | 4200 | http://localhost:4200 |
| backend (uvicorn) | 8000 | 8000 | http://localhost:8000, docs at `/docs` |
| db (postgres) | 5432 | 5432 | `postgresql://drone:drone@localhost:5432/dronedb` |

The frontend's nginx proxies `/api/*` to the backend container, so the browser only ever talks to
port 4200.

To reset to a clean state: `docker compose down -v` (drops the named volume, so the next `up`
starts from an empty database and re-seeds).

## Local development setup

Running backend and frontend outside Docker, against a Postgres instance of your choice (the
`docker compose up` Postgres service on port 5432 works fine — start just that one with
`docker compose up db`).

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows; use `source .venv/bin/activate` on macOS/Linux
pip install -e ".[dev]"

copy .env.example .env        # Windows; `cp .env.example .env` on macOS/Linux
# edit .env if your DB isn't the default drone/drone@localhost:5432/dronedb

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

`.env` is read by `pydantic-settings` (`app/core/config.py`) and is git-ignored; `.env.example`
documents the three variables it expects (`DATABASE_URL`, `CORS_ORIGINS`, `SAMPLE_DATA_PATH`).
Copy it once per environment and adjust as needed — there's no other config file.

To seed data manually instead of waiting for the API, run the pipeline from the CLI:

```bash
python -m app.pipeline
```

### Frontend

```bash
cd frontend
npm install
npm start          # same as `ng serve`
```

Open http://localhost:4200. `proxy.conf.json` forwards `/api` to `http://localhost:8000` during
`ng serve` (see `angular.json` → `serve.options.proxyConfig`), so the dev server and the
production nginx container behave identically from the app's point of view — it only ever calls
relative `/api/...` paths (`environment.apiBaseUrl`), never a hardcoded host.

## Architecture

```
 input file (JSON/CSV)
        |
        v
+-------------------+
|  app/pipeline/     |   load -> validate -> normalize -> upsert
|  (framework-free)  |
+-------------------+
        |
        v
+-------------------+
|    PostgreSQL      |   drone_records (append-only time series)
|                     |   pipeline_runs (run history)
+-------------------+
        |
        v
+-------------------+
|     FastAPI         |   api/ -> repositories/ -> db/models.py
+-------------------+
        |
        v  HTTP (JSON)
+-------------------+
|      Angular        |   MapLibre map, filter panel, pipeline panel
+-------------------+
```

**Layering rule:** `api/` only does routing and request/response DTO translation — no query
building or business logic. `repositories/` owns all query construction and filter composition;
routes and the pipeline never build SQLAlchemy queries directly. `db/models.py` owns the ORM
models. Each layer only calls the one below it.

**Why the pipeline is framework-independent:** `app/pipeline/` never imports FastAPI. It takes a
`DroneRecordSource` and a SQLAlchemy `Session` and returns a run summary — nothing about its
interface assumes it's running inside a web request. That's what lets the exact same
`run_pipeline()` function be driven three different ways with zero modification:

- **CLI** — `python -m app.pipeline` (`app/pipeline/__main__.py`)
- **HTTP** — `POST /api/pipeline/run` (`app/api/v1/pipeline.py`), synchronous, returns the
  completed run
- **Startup hook** — the auto-seed check in `app/main.py`'s `lifespan`

If this were extended to run on a schedule, a Prefect flow (or any scheduler) would call
`run_pipeline(session, source)` the same way the CLI does — no new pipeline code, just a new
caller.

## Pipeline flow

1. **Source abstraction.** `DroneRecordSource` (`app/pipeline/sources/base.py`) is a `Protocol`
   with `name` and `read() -> Iterator[dict]`. `JsonFileSource` and `CsvFileSource` are the two
   implementations; both just yield raw dicts and know nothing about validation.
2. **Per-record validation, with rejection capture.** Each raw dict is validated by a Pydantic v2
   model (`RawDroneRecord` in `app/pipeline/validation.py`). A record that fails validation is
   never partially stored — it's dropped, and every failing field becomes a
   `(row_index, field, reason)` rejection, so a rejection count is always explainable, not just a
   number.
3. **Normalization** (applied to every valid record, via Pydantic field validators):
   - trim whitespace and **uppercase** `drone_id` and `operator_id`
   - **lowercase** and trim `status`
   - coerce all timestamps to **timezone-aware UTC** (naive input is assumed UTC)
   - round `latitude`/`longitude` to **6** decimal places; round `altitude_m`, `speed_kmh`,
     `battery_percent` to **2** decimal places
4. **Idempotent upsert.** All valid records from the run are written in a single batched
   `INSERT ... ON CONFLICT (drone_id, timestamp) DO UPDATE` (`app/pipeline/sink.py`). Re-running
   the pipeline against the same file re-applies the same rows in place — it never creates
   duplicates, and mutable telemetry columns (position, battery, status, etc.) are refreshed to
   the latest input.
5. **Run bookkeeping.** A `PipelineRun` row is created at the start of the run and updated at the
   end with `total_records`, `valid_records`, `invalid_records`, and a `status` of `completed` or
   `failed`. On the failure path (e.g. the source file is missing or malformed), the exception is
   caught, the transaction is rolled back, `status` is set to `failed` with `error_message`
   populated, and the run row is still committed — callers (CLI, HTTP, startup hook) never see an
   unhandled exception; they always get a `PipelineRunResult` back.

Run it directly: `python -m app.pipeline` (reads `SAMPLE_DATA_PATH` from settings, defaults to
`data/sample_drones.json`).

## Data model

**`drone_records`** — append-only time series; one row per telemetry reading, not one row per
drone. A drone accumulates many rows over its lifetime, which is what lets `GET /api/drones/{id}`
return full position history and what makes "latest position" a query (`DISTINCT ON`), not a
stored fact.

| Column | Notes |
|---|---|
| `id` | PK |
| `drone_id` | indexed, NOT unique |
| `drone_type`, `operator_id` | nullable |
| `latitude`, `longitude` | checked ranges |
| `altitude_m` | checked >= 0 |
| `speed_kmh` | nullable |
| `battery_percent` | checked 0–100, indexed |
| `timestamp` | tz-aware UTC, indexed |
| `status` | enum: `active` / `landed` / `lost_signal`, indexed |
| `pipeline_run_id` | FK → `pipeline_runs.id`, `ON DELETE SET NULL` |
| `ingested_at` | server-set default `now()` |

- **Unique constraint:** `(drone_id, timestamp)` — this is the upsert key.
- **Indexes:** `drone_id`; `operator_id`; `battery_percent`; `timestamp`; `status`; a composite
  `(drone_id, timestamp DESC)` for the latest-per-drone query.

**`pipeline_runs`** — one row per pipeline execution.

| Column | Notes |
|---|---|
| `id` | PK |
| `started_at`, `finished_at` | tz-aware UTC |
| `status` | enum: `started` / `completed` / `failed` |
| `total_records`, `valid_records`, `invalid_records` | counts |
| `error_message` | set only on failure |
| `source` | e.g. `json_file:data/sample_drones.json` |

## API reference

Interactive OpenAPI docs are served at **`/docs`** (Swagger UI) and `/redoc`.

| Method | Path | Purpose | Query params |
|---|---|---|---|
| GET | `/api/drones` | List drones. Defaults to latest position per drone. | `drone_type`, `status`, `operator_id`, `min_battery`, `from`, `to`, `latest_only` (default `true`), `limit` (default 500, max 2000), `offset` |
| GET | `/api/drones/{drone_id}` | One drone's latest position plus full history | — |
| POST | `/api/pipeline/run` | Run the ingestion pipeline synchronously; returns the completed run + rejections | `source` (`json` or `csv`, default `json`) |
| GET | `/api/pipeline/runs` | List past pipeline runs | — |
| GET | `/api/stats` | Aggregate fleet stats (totals, by-status, by-type, low battery, last run) | — |
| GET | `/health` | Liveness + DB connectivity check | — |

Filters on `/api/drones` are applied **before** the latest-per-drone reduction — see
[Assumptions & trade-offs](#assumptions--trade-offs).

## Testing

### Backend

```bash
cd backend
pip install -e ".[dev]"
pytest
```

53 tests, `pytest` + `pytest-asyncio` + `httpx.AsyncClient` against a real Postgres test database
(`conftest.py` creates a `<db>_test` database and tears down tables per session). Coverage:
validation and normalization rules field-by-field (`test_validation.py`), pipeline runs including
idempotency and the missing-file failure path (`test_pipeline.py`), the health check
(`test_health.py`), and the full API surface — filtering, pagination, drone detail, pipeline
endpoints, stats (`test_api.py`).

### Frontend

```bash
cd frontend
npm test          # same as `ng test` — do not call `vitest` directly, it skips Angular's TestBed setup
```

6 tests via Vitest (Angular 21's default test runner). Coverage is currently the filter panel's
form-to-filter conversion, debounce, and date-range validation, plus the generated app-shell smoke
test. The map view has no automated tests — see the trade-offs section below.

## Assumptions and trade-offs

- **`{id}` in `GET /api/drones/{id}` is the `drone_id`**, not the row's primary key — matches how
  a reviewer would look up a drone (by its callsign), not an internal row id.
- **Latest-per-drone is the default list view** (`latest_only=true`). Set `latest_only=false` to
  get full position history instead. Latest-per-drone is what a map view wants by default; full
  history is opt-in because it can be large.
- **`drone_type`, `operator_id`, `speed_kmh` are optional and nullable.** The exercise's validation
  rules only specify constraints for `drone_id`, `latitude`, `longitude`, `altitude_m`,
  `battery_percent`, `timestamp`, and `status` — so these three are never a rejection reason.
- **The pipeline upsert is idempotent** on `(drone_id, timestamp)`. Re-running it against the same
  file (or an updated version of it) never creates duplicate rows — it refreshes the mutable
  columns in place.
- **Invalid records are never persisted**, not even partially. Each rejection is returned as
  `(row_index, field, reason)` so a rejection count is always explainable.
- **Filters are applied before the latest-per-drone reduction.** Filtering by `status=active`
  therefore returns each drone's most recent *active* position, rather than only drones whose
  current status is active. This keeps filters meaningful on time-series data; the alternative
  (filter after reduction) would make `status=landed` return almost nothing.
- **`POST /api/pipeline/run` is synchronous** — it runs inline and returns the completed summary,
  no polling. This is fine at this data volume (hundreds of records). At real scale, the endpoint
  would enqueue the run (e.g. to a Prefect flow or a task queue) and return a run id immediately,
  with `GET /api/pipeline/runs/{id}` for status — `run_pipeline()` itself wouldn't need to change,
  since it's already decoupled from its caller.
- **No authentication.** Every endpoint is open. In a real deployment this would be an API-key or
  OAuth2 dependency injected via FastAPI's `Depends`, added at the router level in
  `app/api/v1/*.py` — the layering already isolates that from `repositories/` and the pipeline.
- **Map tiles are free OSM raster tiles via an inline MapLibre style object**, not a hosted vector
  style, specifically so a reviewer can run this with zero API keys or config.
- **The frontend production bundle budget was raised** (1MB → 1.5MB warning, 1.5MB → 2MB error) to
  reflect the real, expected weight of bundling MapLibre GL JS — the build was warning on every
  run despite nothing being unnecessarily bloated.
- **The map view has no automated tests.** It's driven by imperative MapLibre DOM APIs
  (`Marker`, `Popup`) that need a real WebGL context; jsdom (Vitest's DOM environment here) has no
  WebGL support, so a meaningful test would need a browser-based runner this project doesn't have.
  Tests instead focus on the parts that are pure logic — filter conversion/validation — per
  project convention.
- **`npm audit` reports advisories in the Angular CLI's transitive dev dependencies.**
  `npm audit --omit=dev` is clean, so the production bundle is unaffected. Deliberately not
  running `npm audit fix --force` — it would push the CLI outside this project's supported version
  range.

## Bonus features implemented

- Low-battery marker styling (ring indicator below 20%)
- Lost-signal status highlighting (distinct marker color)
- Latest-position-per-drone as the default map/list view, with opt-out to full history
- Pagination on `GET /api/drones` (`limit`/`offset`)
- Full Docker Compose stack (db + backend + frontend) with health-checked startup ordering
- Backend and frontend automated test suites

Left out for time, with how each would be approached:

- **Path history on the map** (drawing a drone's past track as a line). Would add a MapLibre
  `GeoJSON` line-string source per selected drone, fed by the existing
  `GET /api/drones/{id}` history response — no backend change needed, just a new map layer that
  activates on marker selection.
- **A real background worker (Prefect or a task queue) for the pipeline.** Would wrap the existing
  `run_pipeline(session, source)` call in a Prefect flow/task or an RQ/Celery job, with
  `POST /api/pipeline/run` enqueuing instead of executing inline and returning a run id to poll.
  The framework-independence of `app/pipeline/` was built specifically so this slots in without
  touching pipeline internals.

## Project structure

```
backend/
  app/
    api/v1/          # routing + DTO translation only (drones, pipeline, stats)
    repositories/     # all query construction (drone_repository, pipeline_repository)
    db/               # ORM models (models.py) + engine/session (session.py)
    pipeline/         # framework-free ingestion: sources/, validation.py, sink.py, runner.py
    schemas/          # Pydantic request/response DTOs
    core/config.py    # pydantic-settings, reads .env
    main.py           # FastAPI app assembly + startup auto-seed
  alembic/versions/    # migrations
  data/                 # sample_drones.json / .csv — example input, valid + invalid records
  tests/                # pytest suite

frontend/
  src/app/
    core/api/           # HTTP services (DroneApiService, PipelineApiService, StatsApiService)
    core/models/         # shared TS types
    features/dashboard/  # Dashboard (container) + MapView, FilterPanel, PipelinePanel (presentational)
  proxy.conf.json        # dev-server -> backend proxy
  nginx.conf              # prod container -> backend proxy

docker-compose.yml
```
