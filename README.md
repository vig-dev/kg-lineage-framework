# Legacy ESB Knowledge Graph Explorer

A working prototype for turning legacy integration artefacts into a queryable knowledge graph.

Enterprise integration teams often have mapping workbooks, interface documents, routing rules, and runtime payload logs, but no single way to answer questions such as: *Which fields feed this value? What breaks if this field changes? Where did a runtime value first diverge from the documented design?*

This project ingests those artefacts, builds an in-memory knowledge graph, and exposes lineage, impact analysis, root-cause analysis (RCA), hotspot discovery, and interactive visualisations for a telecom-style ESB landscape.

## What it does

- Imports multi-sheet legacy ESB mapping workbooks (`.xlsx`), including request, response, transformation, and routing-rule metadata.
- Models systems, interfaces, fields, transformations, business rules, routing rules, and runtime observations as graph entities.
- Traces **upstream lineage** for a selected field.
- Finds **downstream impact**, including fan-out and batch impact analysis.
- Performs **expected-versus-actual RCA** from correlated source/ESB/target JSON payloads.
- Ranks dependency hotspots by documented upstream/downstream reach.
- Provides two React Flow visualisations:
  - an integration-topology and field-analysis workspace;
  - a separate complete-KG Explorer for inspecting typed graph entities and relationships.

## Highlights

- **Legacy-first ingestion:** Mapping workbooks are the input, not hand-authored graph records.
- **Scoped and enterprise graph views:** Analyse one interface without losing the ability to inspect the combined landscape.
- **Explainable RCA:** The prototype compares a derived expectation with observed payload values and returns the first divergence plus its related transformation/rule context.
- **Multi-system flows:** Demonstrates linear, fan-out, fan-in, and dual-role application scenarios.
- **Interactive graph UX:** Custom node types, directed edges, zoom, pan, mini-maps, search, direction filters, and progressive disclosure.
- **Reusable demo data:** The repository includes a versioned telecom catalogue with 21 systems, 30 interfaces, mapping workbooks, and sample runtime traces.

## Architecture

![System architecture](docs/system_architecture.png)

SQLite is the persistent source of truth. NetworkX graphs are rebuilt in backend memory after metadata changes, keeping graph queries fast while the underlying artefacts remain durable.

## Tech stack

| Layer | Technology |
|---|---|
| API and ingestion | Python, FastAPI, Pydantic, OpenPyXL |
| Graph processing | NetworkX |
| Persistent metadata | SQLite |
| Main UI | React, Vite, React Flow |
| Complete KG Explorer | Separate React + React Flow application |
| Packaging | Docker Compose |
| Tests | Pytest |

## Run it with Docker

Prerequisite: Docker Desktop must be running.

```bash
docker compose up --build
```

If your installation uses the legacy Compose command, use:

```bash
docker-compose up --build
```

Open:

| Service | URL |
|---|---|
| Integration topology and analysis workspace | http://localhost:5173 |
| Complete KG Explorer | http://localhost:5174 |
| FastAPI Swagger UI | http://localhost:8000/docs |
| Health endpoint | http://localhost:8000/health |

Stop the stack with `Ctrl+C`, then run:

```bash
docker compose down
```

The SQLite database at `backend/data/metadata.db` is preserved between runs. Delete that file only when you intentionally want a clean demo database.

## Quick demo flow

On a clean database, use Swagger UI to load the system/interface catalogue from [telecom_esb.json](data/seed/telecom_esb.json), then:

1. Import [INT_01_Legacy_ESB_Mapping_Sheets.xlsx](data/legacy_artifacts/mapping_sheets/INT_01_Legacy_ESB_Mapping_Sheets.xlsx).
2. Import [INT_02_Legacy_ESB_Mapping_Sheets.xlsx](data/legacy_artifacts/mapping_sheets/INT_02_Legacy_ESB_Mapping_Sheets.xlsx).
3. Build the graph with `POST /graph/build`.
4. Open the main UI and select an interface from the topology.
5. Try one of the following:
   - lineage from `BILLING.billingSegment` in `INT_01`;
   - impact from `CCARE.customerCategory` in `INT_01`;
   - fan-out impact from `ESB.orderReference` in `INT_02`;
   - RCA using [int_01_payload_trace.json](data/seed/int_01_payload_trace.json).

For the RCA example, the documented rule expects `VIP -> PREMIUM`, while the ESB trace contains `STANDARD`. The engine surfaces the divergence and links it back to the relevant transformation and rule.

## Core API surface

| Area | Endpoints |
|---|---|
| Metadata | `POST /metadata/systems`, `POST /metadata/interfaces` |
| Workbook ingestion | `POST /metadata/import-legacy-workbook/{interface_id}` |
| Runtime trace ingestion | `POST /metadata/import-payload-trace` |
| Graph lifecycle | `POST /graph/build`, `GET /graph/export` |
| Lineage | `GET /lineage/{field_id}` |
| Impact | `GET /impact/{field_id}`, `POST /impact/batch` |
| RCA | `POST /rca`, `POST /rca/interface` |
| Graph insights | `GET /graph/hotspots` |

Swagger examples are included for the core endpoints.

## Repository layout

```text
backend/       FastAPI service, SQLite schema, graph builder, and analysis engines
frontend/      Main React application: topology, workbench, RCA, impact, hotspots
kg-explorer/   Separate complete knowledge-graph explorer
data/          Versioned telecom catalogue, mapping workbooks, and payload traces
scripts/       Helpers for generating and evaluating demo datasets
backend/tests/ Parser, graph-engine, and vertical-slice tests
```

## Development checks

With Python dependencies installed:

```bash
python -m pytest backend/tests -v
```

## Prototype boundaries

This is a working exploration prototype, not an ESB runtime or production observability platform.

- It does not execute ESB flows or arbitrary workbook expressions.
- Expected values are derived only for direct mappings and supported simple equality rules; unsupported transformation text is reported rather than executed.
- The graph is held in backend memory and rebuilt from SQLite after metadata changes.
- Authentication, multi-user collaboration, and production-grade access control are intentionally outside the current scope.

## Why this project

I built this to explore a practical use of knowledge graphs in integration-heavy systems: making undocumented or scattered ESB dependencies easier to inspect, query, and explain. It combines backend graph modelling, API design, data ingestion, testable analysis functions, and interactive graph visualisation in one end-to-end prototype.

## License

Copyright © 2026 Vighnesh. All rights reserved. This repository is shared for portfolio and evaluation purposes only.
