# Visualization Strategy — Knowledge Graph Network Representation

## Purpose

The visualisation must make the knowledge graph understandable at two levels:

1. **Enterprise network level:** Which applications, ESB interfaces, and business flows are connected?
2. **Field dependency level:** Which fields, mappings, transformations, and rules are important within a selected interface?

The visualisation is an analytical view over the knowledge graph. It does not attempt to
show every field from every interface at once.

---

## 1. Physical Network Representation

The default screen will be a **system-and-interface topology map**. It is a physical
representation of the integration network: each application is a visible system node,
and each ESB interface is a labelled connection between participating systems.

```mermaid
flowchart LR
    CCARE[Customer Care]
    CMOB[Customer Mobile App]
    ESB[Integration ESB]
    BILLING[Billing Platform]
    ORDERMGMT[Order Management]

    INT01((INT_01\nCustomer Profile))
    INT02((INT_02\nCustomer Order))

    CCARE --- INT01 --- ESB --- BILLING
    CCARE --- INT02
    CMOB --- INT02
    INT02 --- ESB
    INT02 --- ORDERMGMT
    INT02 --- BILLING
```

### Visual encoding

| Graph entity | Physical representation | Meaning |
|---|---|---|
| System | Large rounded rectangle with application icon | A real business application or ESB |
| ESB | Larger central hexagon / hub | Middleware through which interfaces pass |
| Interface | Labelled connection or small circular node | A deployed integration flow such as `INT_01` |
| Interface direction | Arrowheads | Request, response, or fan-out direction |
| Business capability | Optional enclosing group / swimlane | Customer profile, order submission, billing, etc. |

This overview intentionally displays **one connection per interface**, not one edge per
field. It remains readable even when the environment has hundreds of interfaces.

---

## 2. Progressive Drill-Down

Selecting an interface on the topology map opens an **Interface Detail View**. This view
uses three horizontal lanes:

```text
Source application(s)  →  ESB transformation and routing  →  Target application(s)
```

For `INT_01`:

```text
CCARE request fields → ESB canonical fields → BILLING request fields
BILLING response fields → ESB response fields → CCARE response fields
```

The detail view shows:

- Individual field nodes and mapping arrows
- Transformation nodes between field mappings
- Business-rule and routing-rule callouts
- Request and response layers separated visually
- A side panel with field type, mandatory flags, mapping type, and rule text

This approach gives a physical network representation first, then exposes field-level
detail only when the user asks for it.

---

## 3. Dense Field Visualisation Using Colour Mapping

Large interfaces can have many field mappings. Showing all of them with the same colour
creates visual noise. The field-detail view will use a **dependency-density colour map**.

### Density score

For each field node:

```text
dependency density = incoming mapping count + outgoing mapping count
```

Optional later measures:

- Number of transformations/rules affecting the field
- Number of downstream impacted fields
- Number of RCA incidents associated with the field

### Colour scale

Use a colour-blind-friendly sequential scale with a visible legend:

| Density | Colour | Meaning |
|---:|---|---|
| 0–1 dependencies | Light blue | Simple / low-dependency field |
| 2–3 dependencies | Teal | Moderate dependency |
| 4–5 dependencies | Amber | High dependency; inspect before change |
| 6+ dependencies | Dark orange / red-orange | Critical dependency hub |

Colour will show **density only**. Node shape and border will continue to show node type,
so the display does not rely on colour alone.

### Additional visual cues

- **Node size:** proportional to dependency density
- **Edge width:** proportional to the number of grouped mappings between two systems
- **Dashed edge:** conditional mapping or optional source/target field
- **Solid edge:** direct/mandatory mapping
- **Purple transformation node:** transformation logic exists
- **Red outline:** field currently highlighted by RCA
- **Green outline:** selected lineage path
- **Orange outline:** impacted downstream path

---

## 4. Avoiding the “Hairball” Problem

A graph with 400 interfaces must not be rendered as 400 expanded field-level subgraphs.
The interface will use these controls:

1. **Level of detail:** Start at system/interface topology; expand only selected interfaces.
2. **Clustering:** Group interfaces by business capability, domain, or source/target system.
3. **Edge bundling:** Show one aggregated edge between systems; display mapping count on it.
4. **Filters:** System, interface, business capability, request/response direction, mapping type, and mandatory status.
5. **Search:** Search by field ID, interface ID, system, transformation, or rule.
6. **Path focus:** When lineage, impact, or RCA is run, fade unrelated nodes and highlight only the result path.
7. **Virtualisation:** Render only nodes currently visible in the selected subgraph, not the full field graph.

---

## 5. Interaction Design for the Three Engines

| User action | Visual response |
|---|---|
| Search/select a field, then run lineage | Highlight upstream path in green; dim unrelated nodes |
| Search/select a field, then run impact | Highlight all downstream nodes and edges in orange |
| Run RCA for a field and run ID | Highlight the first mismatched field in red; show expected vs actual values, transformation, and rule in the side panel |
| Click an interface | Open its request/response field-mapping detail view |
| Click a dense field | Show dependency count, upstream/downstream count, rules, and related interfaces |

---

## 6. Implementation Plan

The frontend will use **React Flow** with the existing `/graph/export` endpoint.

### Phase A — Topology view

- Convert `System`, `Interface`, and `SYSTEM_PARTICIPATES_IN_INTERFACE` graph data into React Flow nodes and edges.
- Use a hub-and-spoke layout for ESB-centric environments.
- Colour systems by role: source, middleware, or target.
- Add system/interface search and basic filters.

### Phase B — Interface detail view

- On interface selection, request or filter the relevant graph subgraph.
- Render source, ESB, and target lanes.
- Display mapping arrows, transformations, rules, request fields, and response fields.

### Phase C — Analytical overlays

- Calculate field dependency density from mapping edges.
- Apply the density colour scale and node-size encoding.
- Apply lineage, impact, and RCA highlights returned by backend APIs.
- Add legend, tooltips, and an accessible non-colour text summary.

### Phase D — Evaluation

- Measure initial render time for small, medium, and large synthetic graphs.
- Measure task completion time for finding a lineage path or impacted field set.
- Collect qualitative feedback on whether the topology and density encoding improve comprehension.

---

## 7. Demonstration Plan for the Examiner

1. Open the **topology view** and show CCARE, CMOB, ESB, Billing, and Order Management.
2. Click `INT_02` to show its two sources and two targets.
3. Open the field-detail view and point out dense ESB fields using the colour scale.
4. Run impact analysis on `ESB.orderReference`; show fan-out to Order Management and Billing.
5. Run RCA on `BILLING.billingSegment`; show the red mismatch at `ESB.customerCategory` and the linked normalisation rule.

---

## Key Message for the Dissertation

The strategy uses **progressive disclosure**: a readable physical integration-network map
at enterprise level, followed by a dense-field analytical view only for the selected
interface or query path. This makes the knowledge graph practical for both small demos
and larger legacy ESB landscapes.
