"""
Pydantic request/response models.
Design reference: docs/System_Design_Document.md, Section 5 (API Design — FINAL).
"""
from typing import Any, Optional, Literal
from pydantic import BaseModel


class System(BaseModel):
    id: str
    name: str
    type: Optional[str] = None
    description: Optional[str] = None


class InterfaceParticipant(BaseModel):
    system_id: str
    role: Literal["source", "middleware", "target"]


class Interface(BaseModel):
    id: str
    name: str
    protocol: Optional[str] = None
    description: Optional[str] = None
    participants: list[InterfaceParticipant]


class Field(BaseModel):
    id: str  # convention: "{system_id}.{field_name}"
    name: str
    data_type: Optional[str] = None
    system_id: str
    description: Optional[str] = None


class Transformation(BaseModel):
    id: str
    name: str
    interface_id: str
    sequence_order: Optional[int] = None
    logic_summary: Optional[str] = None


class FieldMapping(BaseModel):
    id: str
    source_field_id: str
    target_field_id: str
    via_transformation_id: str
    mapping_type: Literal["direct", "derived", "conditional"] = "direct"
    source_mandatory: bool = True
    target_mandatory: bool = True
    message_leg: Optional[str] = None
    direction: Literal["request", "response"] = "request"


class Rule(BaseModel):
    id: str
    name: Optional[str] = None
    condition_expr: Optional[str] = None
    action_expr: Optional[str] = None
    transformation_id: str


class RoutingRule(BaseModel):
    id: str
    interface_id: str
    condition_expr: str
    action_expr: str
    description: Optional[str] = None


class RuntimeValue(BaseModel):
    id: str
    field_id: str
    run_id: str
    value: str | None = None
    timestamp: str | None = None
    is_expected: bool = False
    stage: str | None = None


class PayloadSnapshot(BaseModel):
    stage: Literal["source", "esb_input", "esb_output", "target", "response"]
    system_id: str
    data: dict[str, Any]
    timestamp: str | None = None


class PayloadTrace(BaseModel):
    interface_id: str
    correlation_id: str
    direction: Literal["request", "response"] = "request"
    payloads: list[PayloadSnapshot]


class PayloadTraceImportResult(BaseModel):
    inserted: int
    updated: int
    run_id: str
    observed_field_count: int
    expected_field_count: int
    warnings: list[str] = []


class IngestResult(BaseModel):
    inserted: int
    updated: int


class GraphBuildResult(BaseModel):
    node_count: int
    edge_count: int
    build_time_ms: float
    global_graph_build_ms: float
    interface_graph_build_ms: float
    interface_graph_count: int
    runtime_value_count: int


class HotspotMetric(BaseModel):
    field_id: str
    interface_ids: list[str]
    upstream_count: int
    downstream_count: int
    direct_input_count: int
    direct_fan_out: int
    dependency_score: int


class HotspotGraphNode(BaseModel):
    field_id: str
    kind: Literal["upstream", "focus", "downstream"]
    interface_ids: list[str]


class HotspotGraphEdge(BaseModel):
    source: str
    target: str
    mapping_type: str


class HotspotNeighborhood(BaseModel):
    focus_field: str
    nodes: list[HotspotGraphNode]
    edges: list[HotspotGraphEdge]


class HotspotResult(BaseModel):
    interface_id: Optional[str] = None
    direction: Literal["request", "response", "all"]
    hotspots: list[HotspotMetric]
    neighborhood: HotspotNeighborhood


class LineageResult(BaseModel):
    field_id: str
    path: list[str]  # first stable origin-first branch; retained for compatibility
    paths: list[list[str]] = []  # every origin-first upstream branch


class ImpactResult(BaseModel):
    field_id: str
    impacted: list[str]


class ImpactBatchRequest(BaseModel):
    interface_id: str
    field_ids: list[str]
    direction: Literal["request", "response", "all"] = "request"


class ImpactHighlight(BaseModel):
    nodes: list[str]
    edges: list[dict[str, str]]


class ImpactBatchResult(BaseModel):
    interface_id: str
    selected_fields: list[str]
    summary: dict[str, int]
    impacted_fields: list[str]
    impacted_by: dict[str, list[str]]
    highlight: ImpactHighlight


class RCARequest(BaseModel):
    field_id: str
    run_id: str
    interface_id: str
    direction: Literal["request", "response", "all"] = "request"


class RCAResult(BaseModel):
    divergence_at: Optional[str] = None
    rule: Optional[dict] = None
    path_values: list[dict] = []


class RCAInterfaceRequest(BaseModel):
    run_id: str
    interface_id: str
    direction: Literal["request", "response", "all"] = "request"


class RCAInterfaceResult(BaseModel):
    interface_id: str
    run_id: str
    mismatch_count: int
    mismatches: list[dict]

