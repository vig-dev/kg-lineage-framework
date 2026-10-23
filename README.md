# Knowledge Graph-Based Framework for Lineage, Impact Analysis and Root Cause Identification

BITS Pilani WILP MTech Dissertation project. The implementation demonstrates how
legacy telecom ESB artefacts can be represented as a knowledge graph and queried for
data lineage, impact analysis, and root-cause analysis (RCA).

Current status: **backend MVP implemented.** It includes metadata ingestion,
knowledge-graph construction, lineage, impact analysis, and expected-versus-actual RCA
for a small telecom + ESB demonstration dataset.

## Structure

```
backend/    FastAPI service: metadata ingestion, graph construction, analysis engines
frontend/   React + React Flow visualization
kg-explorer/ Separate React + React Flow complete-KG explorer
data/       Versioned telecom seed data and future synthetic evaluation datasets
docs/       System design and project checklist
```

## Demonstration: Docker only

Prerequisite: install and start Docker Desktop. You do not need a local Python virtual
environment, Node.js installation, or separate backend/frontend commands.

From the repository root, run this single command:

```bash
docker-compose up --build
```

Keep that terminal open while demonstrating. Docker starts the services:

- Frontend: `http://localhost:5173`
- Complete KG explorer: `http://localhost:5174`
- Backend health check: `http://localhost:8000/health`
- Interactive API demonstration: `http://localhost:8000/docs`

## Stop the demonstration safely

First, stop the live logs and services with `Ctrl+C` in the terminal running Compose.
Then remove the stopped containers and network:

```bash
docker-compose down
```

This preserves `backend/data/metadata.db`, so the loaded demonstration data remains
available for the next run. Do **not** use `docker-compose down -v` unless you
intentionally want to delete Docker-managed volumes. To reset this project's demo data,
stop Docker first and delete `backend/data/metadata.db` manually.

## API demonstration flow

The versioned telecom artefact is [data/seed/telecom_esb.json](data/seed/telecom_esb.json).
It models two legacy ESB interfaces:

- `INT_01`: `CCARE -> ESB -> BILLING`
- `INT_02`: `[CCARE, CMOB] -> ESB -> [ORDERMGMT, BILLING]`

## Swagger UI demonstration script

Open `http://localhost:8000/docs`. For the system and interface endpoints, select
**Try it out**, paste the matching JSON array from the seed file, then select
**Execute**. Use this sequence:

1. `GET /health` — expect `{"status": "ok"}`.
2. `POST /metadata/systems` — load `systems` from the seed. On a new database, expect `inserted: 5`.
3. `POST /metadata/interfaces` — load `interfaces`. Explain that `INT_01` is a linear interface and `INT_02` has two sources and two targets.
4. `POST /metadata/import-legacy-workbook/INT_01` — upload `INT_01_Legacy_ESB_Mapping_Sheets.xlsx` from `data/legacy_artifacts/mapping_sheets/`.
5. `POST /metadata/import-legacy-workbook/INT_02` — upload `INT_02_Legacy_ESB_Mapping_Sheets.xlsx` from the same folder.
6. `POST /metadata/import-payload-trace` — upload `int_01_payload_trace.json` from `data/seed/` using the `trace_file` form field.
7. `POST /graph/build` — build the graph from the imported legacy mapping artefacts and payload trace.
8. `GET /graph/export?interface_id=INT_01` — optionally show the typed graph nodes and relationships returned to the frontend.

### Core capability checks

1. **Data lineage** — run `GET /lineage/BILLING.billingSegment?interface_id=INT_01`.
   Expect the upstream path `CCARE.customerCategory → ESB.customerCategory`.

2. **Impact analysis** — run `GET /impact/CCARE.customerCategory?interface_id=INT_01`.
   Expect `ESB.customerCategory` and `BILLING.billingSegment` as impacted fields.

3. **Multi-target impact** — run `GET /impact/ESB.orderReference?interface_id=INT_02`.
   Expect `ORDERMGMT.orderReference` and `BILLING.orderReference`, demonstrating the `INT_02` fan-out. Response mappings in the same interface can also appear as downstream fields.

4. **Batch impact analysis** — run `POST /impact/batch` with:

   ```json
   {
     "interface_id": "INT_02",
     "direction": "request",
     "field_ids": [
       "CCARE.orderReference",
       "CCARE.productOfferCode",
       "CCARE.serviceType"
     ]
   }
   ```

   The response combines duplicate impacts, shows which selected field caused each
   impact in `impacted_by`, and provides `highlight.nodes` and `highlight.edges` for
   the graph view.

5. **Root-cause analysis** — run `POST /rca` with:

   ```json
   {
     "field_id": "BILLING.billingSegment",
     "run_id": "MSG-2026-000123",
     "interface_id": "INT_01",
     "direction": "request"
   }
   ```

   Expect `divergence_at: "NormalizeCustomerCategory"` and the rule
   `rule-normalize-category`. Explain that the expected ESB category is `PREMIUM`, but
   its actual runtime value is `STANDARD`; RCA therefore attributes the first mismatch
   to the normalization transformation.

If you upload a revised mapping workbook again, the importer replaces only the earlier
metadata it created for that interface. This demonstrates how revised legacy artefacts
can be safely re-imported without leaving stale mappings in the graph.

## Payload-based RCA demonstration

The prototype can import one JSON file containing correlated source, ESB, and target
payload snapshots. Its `correlation_id` becomes the RCA `run_id`, so this flow does
not require manually authored runtime-value records.

1. Import `data/seed/int_01_payload_trace.json` using
   `POST /metadata/import-payload-trace` (file form field: `trace_file`).
2. Run `POST /graph/build`.
3. Run `POST /rca` for `BILLING.billingSegment`, `INT_01`, and run ID
   `MSG-2026-000123`.

The importer safely derives expectations for direct mappings and simple documented
equality rules. Unsupported rule text is reported as a warning rather than executed.

## Database

SQLite is created automatically at `backend/data/metadata.db` on backend startup. It
persists between Docker runs through the `backend/data` volume. Delete it only when you
intend to reset the demo. The live runtime database is separate from the versioned
fixtures under `data/seed/` and `data/synthetic/`.

## Design references

- [System design](docs/System_Design_Document.md)
- [Project checklist](docs/Project_Checklist.md)
- [INT_01 knowledge-graph diagram](docs/INT_01_Knowledge_Graph.md)
