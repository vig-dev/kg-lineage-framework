"""
Knowledge graph construction: SQLite metadata -> NetworkX DiGraph.

STUB — full implementation is Phase 4 of the project checklist.
Design reference: docs/System_Design_Document.md, Section 2 (schema) & Section 4 (architecture).

Node ID convention (see Section 2.1):
    System:         "{system_id}"                  e.g. "CRM"
    Field:          "{system_id}.{field_name}"      e.g. "CRM.customerTier"
    Interface:      "{interface_id}"
    Transformation: "{transformation_id}"
    Rule:           "{rule_id}"

All nodes carry a `type` attribute; edges carry a `rel` attribute (see Section 2.2).
"""
import networkx as nx


def build_graph(conn) -> nx.DiGraph:
    """Read all metadata tables from the given SQLite connection and construct
    the knowledge graph. Not yet implemented — Phase 4."""
    raise NotImplementedError("Graph construction is implemented in Phase 4")
