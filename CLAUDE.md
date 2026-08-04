# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A full-stack take-home exercise: a **Drone Activity Map Dashboard**. Backend ingests drone telemetry
records through a validating pipeline, stores them as an append-only time series in PostgreSQL, and
exposes them via a FastAPI. The frontend renders drone positions on a map and lets a reviewer filter
and re-run the ingestion pipeline.

**All drone data is simulated.** Coordinates are real locations but the activity is fabricated and
must never be presented as real drone operations — say so anywhere this data is described (README,
UI copy, comments).

### Stack

- Backend: FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL
- Frontend: Angular 21 (standalone components, signals) + MapLibre GL JS
- Orchestration: Docker Compose (postgres / backend / frontend)
- Dev host: Windows. **All shell scripts must use LF line endings** — they run inside Linux containers.

### Deliverables required by the exercise

- Backend source, frontend source
- README with setup/run commands, and documented assumptions/trade-offs
- DB migrations (Alembic)
- An example input file containing both valid and invalid records
- A written explanation of the pipeline flow
- Basic tests (backend + frontend)

## Backend layering

Strict separation — do not let logic leak across these boundaries:

- **`api/`** — routing and DTO translation only. No business logic in route handlers.
- **`repositories/`** — owns all query construction and filter composition. Routes and pipeline code
  never build queries directly.
- **`db/models.py`** — owns the ORM models.
- **`app/pipeline/`** — the ingestion pipeline. **Must never import FastAPI.** It accepts a source
  object and a DB session and returns a run summary. It must be callable unmodified from a CLI, an
  HTTP endpoint, or a Prefect flow — this is why it stays framework-agnostic.

Conventions across all backend modules:

- Pydantic v2 for all validation and DTOs.
- SQLAlchemy 2.0 typed `Mapped[]` style declarations.
- `from __future__ import annotations` at the top of every module.

## Domain model — resolved decisions (treat as fixed requirements)

- `drone_records` is an **append-only time-series table**. `drone_id` is NOT unique — a drone
  accumulates many position records over time.
- Unique constraint on **`(drone_id, timestamp)`**. The pipeline performs an idempotent **upsert**
  on that key, so re-running it never duplicates data.
- `GET /api/drones/{id}` — `{id}` is the `drone_id`. Returns that drone's latest position plus its
  full position history.
- `GET /api/drones` returns the **latest position per drone by default**
  (`DISTINCT ON (drone_id) ... ORDER BY drone_id, timestamp DESC`). Query param `latest_only`
  defaults to `true`; set it `false` to get full history instead.
- Required and validated fields:
  - `drone_id` — non-empty
  - `latitude` — -90..90
  - `longitude` — -180..180
  - `altitude_m` — >= 0
  - `battery_percent` — 0..100
  - `timestamp` — parseable datetime
  - `status` — one of `active`, `landed`, `lost_signal`
  - `drone_type`, `operator_id`, `speed_kmh` are **optional and nullable** — never reject a record
    for missing them.
- Normalization applied during ingestion (this list must also be mirrored in the README):
  - trim whitespace and **uppercase** `drone_id` and `operator_id`
  - **lowercase** and trim `status`
  - coerce all timestamps to **timezone-aware UTC** (naive input is assumed UTC)
  - round `latitude`/`longitude` to **6** decimal places; round `altitude_m`, `speed_kmh`,
    `battery_percent` to **2** decimal places
- All timestamps are stored and served in **UTC**. The frontend renders in browser local time.
- Invalid records are **never** stored as drone records. Each rejection is captured as
  `(row_index, field, reason)` and returned in the pipeline run response — rejection counts must
  always be explainable, not just a number.
- `POST /api/pipeline/run` is **synchronous** — it executes the pipeline and returns the completed
  run summary (no background job / polling).
- **No authentication.** The README notes where it would slot in.

## Frontend conventions

- Angular 21, standalone components, signals, new control flow syntax (`@if`, `@for`). No NgModules.
- **Container/presentational split**: the map, filter panel, and pipeline panel are presentational —
  inputs in, outputs out, no HTTP calls inside them. The dashboard container owns state and
  orchestration.
- Filter state lives in signals, **debounced 300ms** before hitting the API. All filtering is
  server-side (no client-side filtering of already-fetched data).
- Every data-driven view renders explicit **loading, error, and empty** states.
- Map tiles: free OpenStreetMap raster tiles via an **inline MapLibre style object** — no API key
  required, so a reviewer can run it with zero configuration. OSM attribution must be displayed on
  the map.
- Expected scale is a few hundred markers — marker clustering is not needed; don't add it.

## Testing

- Backend: `pytest` + `pytest-asyncio` + `httpx.AsyncClient` against a test database.
- Frontend: **Vitest** (the Angular 21 default in this scaffold) — do not introduce Karma or
  Jasmine. Focus tests on API services and filter logic.

## Known issue

`npm audit` flags advisories in the Angular CLI's transitive dev dependencies.
`npm audit --omit=dev` is clean, so the production bundle is unaffected. **Do not run
`npm audit fix --force`** — it would downgrade/upgrade the CLI outside the project's supported
range.

## Progress

- [x] Phase 0-1: Scaffold, models, Alembic, Docker Compose. Migration verified against clean DB.
- [ ] Phase 2: Pipeline package (app/pipeline/)
- [ ] Phase 3: API endpoints
- [ ] Phase 4-6: Angular dashboard, map, filters, pipeline panel
- [ ] Phase 7-8: Bonuses, README, fresh-clone verification

Deadline: Thursday Aug 6, afternoon.

## Progress

- [x] Phase 0-1: Scaffold, models, Alembic, Docker Compose. Migration verified against clean DB.
- [ ] Phase 2: Pipeline package (app/pipeline/)
- [ ] Phase 3: API endpoints
- [ ] Phase 4-6: Angular dashboard, map, filters, pipeline panel
- [ ] Phase 7-8: Bonuses, README, fresh-clone verification

Deadline: Thursday Aug 6, afternoon.
