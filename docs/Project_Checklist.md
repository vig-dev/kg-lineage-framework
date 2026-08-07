# Project Checklist — Sequence-Wise, Start to Finish

Work top to bottom. Each phase assumes the previous one is functionally done — don't skip ahead to engines before ingestion actually loads data end-to-end.

---

## Phase 0 — Design Finalization ✅ (pending one action item)

- [x] Confirm final node types and properties (System, Interface, Field, Transformation, Rule, RuntimeValue)
- [x] Confirm final relationship types and their properties
- [ ] **Get supervisor sign-off on the `RuntimeValue` node addition** — draft note ready in System_Design_Document.md Section 2.1; send it, don't just proceed silently
- [x] Finalize SQLite DDL (all tables, foreign keys, constraints, indexes)
- [x] Finalize API endpoint list and request/response shapes
- [x] Decide graph persistence strategy — in-memory, rebuilt on explicit `/graph/build` call, no disk caching
- [x] Decide how `mapping_type` is used — metadata-only for MVP
- [x] Write/finalize design doc as the single reference for all future implementation decisions

**Also corrected during finalization:** Field now belongs to System (not Interface) — a field can't have one fixed source/target role since it plays different roles across different interfaces. This changed the DDL, the ID convention (`{system_id}.{field_name}`), and simplified the RCA algorithm (transformation lookup is now a direct edge-attribute read via `via_transformation_id` on `FIELD_MAPS_TO_FIELD`, no separate join needed).

## Phase 1 — Repository & Environment Setup

- [ ] Create repo with structure: `backend/`, `frontend/`, `data/`, `docs/`
- [ ] Set up Python virtual environment, `requirements.txt` (FastAPI, NetworkX, SQLite driver, pytest)
- [ ] Set up FastAPI app skeleton (`main.py`, empty routers)
- [ ] Set up SQLite database file and apply DDL from design doc
- [ ] Set up pytest scaffold with a trivial passing test (confirms test runner works)
- [ ] Set up Docker Compose skeleton (even if empty services for now)
- [ ] Initialize frontend scaffold (React app, React Flow dependency installed)
- [ ] Commit initial scaffold, tag as `v0.1-scaffold`

## Phase 2 — Metadata Ingestion Layer

- [ ] Write Pydantic models for each metadata entity (System, Interface, Field, Mapping, Transformation, Rule)
- [ ] Implement `POST /metadata/systems` (insert into SQLite)
- [ ] Implement `POST /metadata/interfaces`
- [ ] Implement `POST /metadata/fields`
- [ ] Implement `POST /metadata/mappings`
- [ ] Implement `POST /metadata/transformations`
- [ ] Implement `POST /metadata/rules`
- [ ] Write unit tests for each ingestion endpoint (valid input, missing FK, duplicate ID)
- [ ] Hand-author a small 3-system seed JSON file (matches your worked CRM → SAP example)
- [ ] Validate: load the seed file through all endpoints, confirm rows land correctly in SQLite

## Phase 3 — Synthetic Dataset Generator

- [ ] Design generator parameters: `num_systems`, `num_mappings`, naming conventions
- [ ] Implement generator producing valid System/Interface/Field records
- [ ] Implement generator producing Mapping + Transformation + Rule records with realistic chains
- [ ] Implement generator producing RuntimeValue samples (including some intentional value divergences for RCA testing)
- [ ] Generate Small (3 systems / 10 mappings) dataset, save to `data/synthetic/`
- [ ] Generate Medium (8 systems / 50 mappings) dataset
- [ ] Generate Large (20 systems / 200 mappings) dataset
- [ ] Store ground-truth expected lineage/impact results alongside each dataset (for later accuracy checks)

## Phase 4 — Knowledge Graph Builder

- [ ] Implement `graph_builder.py`: read all SQLite tables, construct NetworkX `DiGraph`
- [ ] Implement node creation with type-prefixed IDs (`system:`, `field:`, etc.) and attributes
- [ ] Implement edge creation for all relationship types with `rel` attribute
- [ ] Implement `POST /graph/build` endpoint that triggers construction and reports node/edge counts
- [ ] Write unit test: build graph from small seed data, assert expected node/edge counts
- [ ] Write unit test: verify a known field-to-field path exists via `nx.has_path`
- [ ] Decide and implement caching (in-memory singleton, or pickle-to-disk keyed by data version)

## Phase 5 — Lineage Engine

- [ ] Implement `lineage(graph, field_id)` — reverse traversal, filtered to Field nodes
- [ ] Implement `GET /lineage/{field_id}` endpoint
- [ ] Unit test against small dataset: known field → expected origin chain
- [ ] Edge case test: field with no upstream mapping (should return empty/itself)
- [ ] Edge case test: field with multiple upstream sources (if your model allows fan-in)

## Phase 6 — Impact Engine

- [ ] Implement `impact(graph, field_id)` — forward traversal via `nx.descendants`, filtered to Field nodes
- [ ] Implement `GET /impact/{field_id}` endpoint
- [ ] Unit test against small dataset: known field → expected downstream set
- [ ] Edge case test: field with no downstream mappings (leaf field)
- [ ] Edge case test: field with fan-out to multiple systems

## Phase 7 — Root Cause Engine

- [ ] Implement runtime value lookup by `field_id` + `run_id`
- [ ] Implement `root_cause(graph, field_id, run_id)` — ordered lineage walk + value comparison
- [ ] Implement divergence detection (first index where value changes)
- [ ] Implement mapping from divergence point → responsible Transformation → Rule
- [ ] Implement `POST /rca` endpoint
- [ ] Unit test: reproduce the CRM.customerTier → Silver example from North Star, confirm correct rule identified
- [ ] Edge case test: no divergence found (values consistent end-to-end)
- [ ] Edge case test: missing runtime value for a node in the path

## Phase 8 — API Completion & Integration

- [ ] Implement `GET /graph/export` (nodes/edges JSON for frontend)
- [ ] Add input validation and error responses (404 for unknown field_id, etc.) across all endpoints
- [ ] Write integration test: full flow — ingest small dataset → build graph → query all three engines
- [ ] Run integration test against medium dataset
- [ ] Run integration test against large dataset
- [ ] API documentation via FastAPI's auto-generated OpenAPI/Swagger — review for completeness

## Phase 9 — Frontend Visualization

- [ ] Build basic React app shell, connect to `/graph/export`
- [ ] Render full graph using React Flow (nodes colored/shaped by type)
- [ ] Build lineage path highlight view (input a field, highlight path from `/lineage`)
- [ ] Build impact path highlight view
- [ ] Build RCA result view (show divergence point + rule)
- [ ] Basic styling pass — not a design priority, but should be legible for demo/screenshots

## Phase 10 — Testing & Performance Evaluation

- [ ] Run graph construction timing across Small/Medium/Large — record results
- [ ] Run lineage query timing across all three environments
- [ ] Run impact query timing across all three environments
- [ ] Run RCA query timing across all three environments
- [ ] Compute dependency-discovery accuracy vs. generator ground truth
- [ ] Produce charts: query time vs. graph size (for dissertation Evaluation chapter)
- [ ] Document any failure cases or limitations discovered during testing

## Phase 11 — Dissertation Write-Up

- [ ] Write/finalize Design chapter (schema, architecture — largely drawn from this design doc)
- [ ] Write Implementation chapter (ingestion, graph builder, three engines)
- [ ] Write Evaluation chapter (methodology, results, charts from Phase 10)
- [ ] Write Conclusion/Future Work (tie back to Phase 2–4 optional enhancements: Excel import, AI explanations, incident repository)
- [ ] Cross-check every claim in the write-up against actual test/evaluation results
- [ ] Internal review pass — does every chapter map back to the Core Research Question?
- [ ] Send draft to supervisor for review
- [ ] Incorporate supervisor + examiner feedback
- [ ] Final formatting pass, submission

## Optional — Only After All Above Is Done (Phase 2–4 from North Star)

- [ ] Excel/CSV metadata importer
- [ ] AI-assisted natural-language explanation of RCA results (explanatory only, not decision-making)
- [ ] Historical incident repository / similarity search
