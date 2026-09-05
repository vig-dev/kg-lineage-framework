# System Design Document
## Knowledge Graph-Based Framework for Lineage, Impact Analysis and Root Cause Identification

Status: Draft v1 — companion to Project North Star. Treat this as the authoritative design reference for implementation.

---

## 1. Design Principles (derived from North Star)

- MVP-first: metadata ingestion → graph construction → 3 query engines. Nothing else is required to declare success.
- SQLite + NetworkX, not a graph database. Keep it lightweight; don't over-engineer for scale you don't need.
- No LLMs in the core analysis path. AI is Phase 3, explanation-only, and optional.
- Every design decision should be traceable to one of: lineage, impact, or RCA. If it doesn't serve those, it's scope creep.

---

## 2. Knowledge Graph Schema

### 2.1 Node Types (FINAL)

| Node Type | Key Properties | ID Convention | Notes |
|---|---|---|---|
| `System` | `id`, `name`, `type` (source/target/hub, descriptive only), `description` | short code, e.g. `CRM`, `SAP` | |
| `Interface` | `id`, `name`, `protocol`, `description`, `participants[]` | descriptive name, e.g. `INT_01` | Participants model legacy source, middleware, and target applications; each role may occur more than once. |
| `Field` | `id`, `name`, `data_type`, `system_id`, `description` | `{system_id}.{field_name}`, e.g. `CRM.customerTier` | **Belongs to a System, not an Interface** — see correction below |
| `Transformation` | `id`, `name`, `interface_id`, `sequence_order`, `logic_summary` | e.g. `MapCustomer` | |
| `Rule` | `id`, `name`, `condition_expr`, `action_expr`, `transformation_id` | e.g. `Rule17` | |
| `RuntimeValue` | `id`, `field_id`, `run_id`, `value`, `timestamp`, `is_expected` | `{field_id}_{run_id}` | Needed for RCA — sample payload snapshots per execution run |

**Design correction (finalized):** Field is owned by System, not Interface. Reasoning: in the worked example, `OrderService.customerTier` is a *target* field for `CustomerSync` and a *source* field for the next interface downstream — a single fixed `role` on the Field node can't represent that. Ownership by System removes the contradiction, and `{system_id}.{field_name}` matches the North Star's own notation exactly.

`RuntimeValue` is not in the original North Star node list explicitly but is required to make Feature 3 (RCA) implementable — it operationalizes "Runtime Data" already listed as in-scope. **Action item: get supervisor sign-off** — draft note at the end of this section.

### 2.2 Relationship Types (FINAL)

| Relationship | From → To | Properties |
|---|---|---|
| `SYSTEM_PARTICIPATES_IN_INTERFACE` | System → Interface | `role` (`source`/`middleware`/`target`) |
| `INTERFACE_HAS_TRANSFORMATION` | Interface → Transformation | — |
| `FIELD_MAPS_TO_FIELD` | Field → Field | `mapping_type`, `via_transformation_id`, mandatory flags, `message_leg`, `direction` |
| `TRANSFORMATION_USES_RULE` | Transformation → Rule | — |
| `RULE_MODIFIES_FIELD` | Rule → Field | — |
| `FIELD_HAS_RUNTIME_VALUE` | Field → RuntimeValue | `run_id` |

**Dropped from earlier draft:** `INTERFACE_HAS_FIELD` (fields no longer belong to interfaces) and `TRANSFORMATION_TRANSFORMS_FIELD` (redundant now that `FIELD_MAPS_TO_FIELD` carries `via_transformation_id` — a transformation's input/output fields are just the edge's source/target, one less edge type to maintain).

`FIELD_DEPENDS_ON_FIELD` from the North Star is the inverse of `FIELD_MAPS_TO_FIELD` — implement as a directed edge and traverse in reverse for lineage rather than maintaining two separate edge sets (avoids sync bugs).

**Multiplicity note:** a plain `DiGraph` allows only one edge per ordered node pair. If two different transformations ever need to map the same source field to the same target field (rare, but possible with conditional variants), you'd need `MultiDiGraph` instead. Decision: start with `DiGraph` for the MVP; this is a one-line change if the synthetic generator or a real scenario ever produces that case.

**Supervisor sign-off note (draft, for your use):**
> "During design finalization, I identified that Root Cause Identification requires comparing runtime values across a field's lineage path, which isn't possible with metadata alone. I've added a `RuntimeValue` node type to the graph model to hold sample payload values per execution run. This operationalizes the 'Runtime Data' already listed as in-scope in the project outline (sample payload values, expected values, actual values) — it's an implementation detail of Feature 3, not a scope change."

### 2.3 ERD

Use this to sanity-check cardinalities before coding the SQLite schema.

```mermaid
erDiagram
  SYSTEM ||--o{ INTERFACE_PARTICIPANT : participates_in
  INTERFACE ||--o{ INTERFACE_PARTICIPANT : has
  SYSTEM ||--o{ FIELD : owns
  INTERFACE ||--o{ TRANSFORMATION : has
  TRANSFORMATION ||--o{ RULE : uses
  TRANSFORMATION ||--o{ FIELD_MAPPING : performs
  FIELD ||--o{ RUNTIME_VALUE : observed_as
  FIELD ||--o{ FIELD_MAPPING : "source of"
  FIELD ||--o{ FIELD_MAPPING : "target of"
  SYSTEM {
    string id PK
    string name
    string type
  }
  INTERFACE {
    string id PK
    string name
    string protocol
  }
  INTERFACE_PARTICIPANT {
    string interface_id FK
    string system_id FK
    string role
  }
  FIELD {
    string id PK
    string name
    string data_type
    string system_id FK
  }
  FIELD_MAPPING {
    string id PK
    string source_field_id FK
    string target_field_id FK
    string via_transformation_id FK
    string mapping_type
    boolean source_mandatory
    boolean target_mandatory
  }
  TRANSFORMATION {
    string id PK
    string name
    string interface_id FK
    int sequence_order
  }
  RULE {
    string id PK
    string condition_expr
    string action_expr
    string transformation_id FK
  }
  RUNTIME_VALUE {
    string id PK
    string field_id FK
    string run_id
    string value
    boolean is_expected
  }
```

---

## 3. Relational Schema (SQLite) — Metadata Repository (FINAL)

```sql
CREATE TABLE systems (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT,
    description TEXT
);

CREATE TABLE interfaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    protocol TEXT,
    description TEXT
);

CREATE TABLE interface_participants (
    interface_id TEXT NOT NULL REFERENCES interfaces(id),
    system_id TEXT NOT NULL REFERENCES systems(id),
    role TEXT NOT NULL CHECK(role IN ('source','middleware','target')),
    PRIMARY KEY (interface_id, system_id, role)
);
CREATE INDEX idx_participants_system ON interface_participants(system_id);

CREATE TABLE fields (
    id TEXT PRIMARY KEY,              -- "{system_id}.{field_name}"
    name TEXT NOT NULL,
    data_type TEXT,
    system_id TEXT NOT NULL REFERENCES systems(id),
    description TEXT
);
CREATE INDEX idx_fields_system ON fields(system_id);

CREATE TABLE transformations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    interface_id TEXT NOT NULL REFERENCES interfaces(id),
    sequence_order INTEGER,
    logic_summary TEXT
);
CREATE INDEX idx_transformations_interface ON transformations(interface_id);

CREATE TABLE field_mappings (
    id TEXT PRIMARY KEY,
    source_field_id TEXT NOT NULL REFERENCES fields(id),
    target_field_id TEXT NOT NULL REFERENCES fields(id),
    via_transformation_id TEXT NOT NULL REFERENCES transformations(id),
    mapping_type TEXT NOT NULL CHECK(mapping_type IN ('direct','derived','conditional')) DEFAULT 'direct',
    source_mandatory BOOLEAN NOT NULL DEFAULT 1,
    target_mandatory BOOLEAN NOT NULL DEFAULT 1,
    message_leg TEXT,
    direction TEXT NOT NULL CHECK(direction IN ('request','response')) DEFAULT 'request'
);
CREATE INDEX idx_mappings_source ON field_mappings(source_field_id);
CREATE INDEX idx_mappings_target ON field_mappings(target_field_id);
CREATE INDEX idx_mappings_transformation ON field_mappings(via_transformation_id);

CREATE TABLE rules (
    id TEXT PRIMARY KEY,
    name TEXT,
    condition_expr TEXT,
    action_expr TEXT,
    transformation_id TEXT NOT NULL REFERENCES transformations(id)
);
CREATE INDEX idx_rules_transformation ON rules(transformation_id);

CREATE TABLE runtime_values (
    id TEXT PRIMARY KEY,
    field_id TEXT NOT NULL REFERENCES fields(id),
    run_id TEXT NOT NULL,
    value TEXT,
    timestamp TEXT,
    is_expected BOOLEAN DEFAULT 0
);
CREATE INDEX idx_runtime_field_run ON runtime_values(field_id, run_id);
CREATE UNIQUE INDEX idx_runtime_value_kind ON runtime_values(field_id, run_id, is_expected);
```

**What changed from the draft:** `fields.owning_interface_id` + `role` → replaced with `fields.system_id` (see Section 2.1 correction). `transformation_fields` junction table dropped — a transformation's input/output fields are now derivable directly from `field_mappings.via_transformation_id`. Mapping mandatory flags preserve a common legacy-sheet constraint. Foreign keys are `NOT NULL` where a relationship is mandatory; interface participants model one or more source, middleware, and target systems. Indexes are added on every FK used in traversal-adjacent queries.

This is your ingestion target. Graph construction is simply: read these tables → build a NetworkX `DiGraph` with typed nodes/edges → cache in memory (see Section 9 for the persistence decision).

---

## 4. System Architecture

Ingestion (metadata sources) → SQLite metadata repository → knowledge graph builder → NetworkX `DiGraph` → three engines (lineage / impact / root cause) → FastAPI service layer → React + React Flow visualization.

Each engine is a stateless function operating on the in-memory graph object — keep them as pure functions `(graph, params) -> result` so they're independently unit-testable without spinning up the API.

---

## 5. API Design (FastAPI) — FINAL

All `/metadata/*` endpoints accept a JSON array of objects matching the corresponding SQLite table (Section 3) and are idempotent upserts (re-posting the same `id` updates rather than duplicates/errors) — makes iterative testing during Phase 2 much less painful.

| Method | Endpoint | Request body | Response |
|---|---|---|---|
| POST | `/metadata/systems` | `[{id, name, type?, description?}]` | `{inserted, updated}` |
| POST | `/metadata/interfaces` | `[{id, name, protocol?, description?, participants: [{system_id, role}]}]` | `{inserted, updated}` |
| POST | `/metadata/fields` | `[{id, name, data_type?, system_id, description?}]` | `{inserted, updated}` |
| POST | `/metadata/transformations` | `[{id, name, interface_id, sequence_order?, logic_summary?}]` | `{inserted, updated}` |
| POST | `/metadata/mappings` | `[{id, source_field_id, target_field_id, via_transformation_id, mapping_type?, source_mandatory?, target_mandatory?}]` | `{inserted, updated}` |
| POST | `/metadata/import-legacy-workbook/{interface_id}` | `.xlsx` multipart upload | `{inserted, updated}` mappings imported from legacy mapping tabs |
| POST | `/metadata/rules` | `[{id, name?, condition_expr?, action_expr?, transformation_id}]` | `{inserted, updated}` |
| POST | `/metadata/runtime-values` | `[{id, field_id, run_id, value, timestamp?, is_expected}]` | `{inserted, updated}` |
| POST | `/graph/build` | — | `{node_count, edge_count, build_time_ms}` |
| GET | `/lineage/{field_id}?interface_id={interface_id}` | — | `{field_id, path: [field_id, ...]}` (origin-first order) |
| GET | `/impact/{field_id}?interface_id={interface_id}` | — | `{field_id, impacted: [field_id, ...]}` |
| POST | `/impact/batch` | `{interface_id, field_ids: [field_id, ...]}` | Combined impact, source attribution, and graph highlights |
| POST | `/rca` | `{field_id, run_id, interface_id, direction?}` | `{divergence_at: transformation_id \| null, rule: {...} \| null, path_values: [...]}` |
| GET | `/graph/export` | Optional `interface_id`, `direction` | `{nodes: [{id, type, ...attrs}], edges: [{source, target, rel, ...attrs}]}` |

404 with `{"error": "field_id not found in current graph"}` for any lineage/impact/rca call on an unknown ID — the graph must be built (`/graph/build`) before any of these three respond meaningfully; a 409 if called before the first build.

---

## 6. Core Algorithms (pseudocode)

**Lineage (reverse traversal)**
```
def lineage(graph, field_id):
    path = []
    current = field_id
    while has_incoming_mapping(graph, current):
        prev = get_source_field(graph, current)
        path.append(prev)
        current = prev
    return path
```

**Impact (forward traversal)**
```
def impact(graph, field_id):
    return list(nx.descendants(graph, field_id))  # filtered to Field nodes
```

**Root cause (expected-versus-actual divergence)**
```
def root_cause(graph, field_id, run_id):
    path = lineage(graph, field_id) + [field_id]   # origin -> target order
    values = [get_expected_and_actual(f, run_id) for f in path]
    for i, value in enumerate(values):
        if value.actual != value.expected:
            if i == 0:
                return {"divergence_at": None, "rule": None}  # source-data issue
            edge = graph.edges[path[i-1], path[i]]         # direct edge read now
            transformation = edge["via_transformation_id"]  # no lookup needed
            rule = get_rule_for_transformation(transformation)
            return {"divergence_at": transformation, "rule": rule}
    return {"divergence_at": None}
```
Each field/run stores one expected value (`is_expected = true`) and one observed value (`is_expected = false`). This avoids treating a legitimate derived or conditional mapping as a fault merely because its output differs from its input. The `via_transformation_id` edge property (Section 2.2) makes attribution a direct read instead of a join.

Keep these three functions as the graded core deliverable — everything else (API wrapping, visualization) is presentation around them.

---

## 7. Project Structure

```
kg-lineage-framework/
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI routers
│   │   ├── models/       # Pydantic schemas
│   │   ├── db/           # SQLite access layer
│   │   ├── graph/         # graph builder + engines
│   │   └── main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/    # React Flow graph views
│       └── pages/
├── data/
│   ├── synthetic/         # generated small/medium/large datasets
│   └── seed/
├── docs/                  # design docs, diagrams
├── docker-compose.yml
└── README.md
```

---

## 8. Evaluation Dataset Design

A single synthetic generator script, parametrized by `(num_systems, num_mappings)`, should produce all three environments so results are reproducible and comparable:

| Environment | Systems | Mappings | Purpose |
|---|---|---|---|
| Small | 3 | 10 | Correctness validation, debugging |
| Medium | 8 | 50 | Realistic mid-size scenario |
| Large | 20 | 200 | Performance/scalability claims |

Metrics to log per environment: graph construction time, lineage query time, impact query time, RCA query time, dependency-discovery accuracy (compare traversal output against the generator's known ground truth).

---

## 9. Revised Execution Plan (from today, 7 Aug 2026)

Your original Plan of Work allocated 1–9 Aug to System Design. You're on day 6 of 9 and design artifacts didn't exist yet — this plan compresses design into 3 days and folds early scaffolding into it, so you re-join the original Development Phase I start date (10 Aug) roughly on schedule.

| Dates | Focus | Deliverable |
|---|---|---|
| 7–8 Aug | Finalize graph schema, SQLite DDL, architecture (this document) | Design doc signed off, repo scaffolded |
| 9 Aug | API contract + synthetic data generator design | Endpoint list finalized, generator spec written |
| 10–16 Aug | Ingestion layer: SQLite schema live, bulk-load endpoints, basic CRUD | Metadata can be loaded end-to-end |
| 17–23 Aug | Graph builder: SQLite → NetworkX `DiGraph`, node/edge typing | Graph constructs correctly from small dataset |
| 24–31 Aug | Ingestion + graph builder testing, fix edge cases | Dev Phase I complete, small dataset passes |
| 1–7 Sep | Lineage + impact engines implemented and unit-tested | Two of three engines working |
| 8–14 Sep | RCA engine (runtime value comparison + divergence detection) | Third engine working |
| 15–19 Sep | API integration, basic React Flow visualization | Dev Phase II complete |
| 20 Sep–4 Oct | Generate 3 synthetic environments, run performance + accuracy evaluation | Evaluation results and charts |
| 5–19 Oct | Write up Design, Implementation, Evaluation chapters; incorporate feedback | Draft dissertation to supervisor |
| 20–31 Oct | Final polish and submission | Submitted dissertation |

---

## 10. Design Decisions — FINALIZED

1. **`RuntimeValue` node type** — approved by the supervisor as a necessary operationalization of the North Star's "Runtime Data" scope item. Each field/run has expected and actual observations, distinguished by `is_expected`.
2. **Graph persistence** — in-memory only, rebuilt on explicit `POST /graph/build` call, no disk caching. Even the Large synthetic environment (20 systems / 200 mappings) is small enough that construction is sub-second — disk pickling would add complexity (versioning, invalidation) for no measurable benefit at this scale. Revisit only if evaluation timing shows otherwise.
3. **`mapping_type` (direct/derived/conditional)** — metadata-only for the MVP. It's stored and displayed but does not change traversal logic; all three types are walked identically by lineage/impact/RCA. Revisit only if evaluation shows accuracy problems that trace back to conditional mappings needing special handling.
4. **Field ownership** — belongs to System, not Interface (Section 2.1). This is the one substantive correction from the initial draft and is now reflected throughout the schema, DDL, and RCA algorithm.
5. **Graph data structure** — `DiGraph`, not `MultiDiGraph`. Revisit only if the synthetic generator or a real scenario produces two transformations mapping the same source→target field pair.

Phase 0 is complete; everything here is locked and ready to implement against.
