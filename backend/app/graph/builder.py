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
    """Read the metadata repository into a typed directed graph."""
    graph = nx.DiGraph()

    for row in conn.execute("SELECT * FROM systems"):
        attrs = dict(row)
        attrs["system_type"] = attrs.pop("type")
        graph.add_node(row["id"], type="System", **attrs)
    for row in conn.execute("SELECT * FROM interfaces"):
        attrs = dict(row)
        graph.add_node(row["id"], type="Interface", **attrs)
    for row in conn.execute("SELECT * FROM interface_participants"):
        graph.add_edge(
            row["system_id"], row["interface_id"], rel="SYSTEM_PARTICIPATES_IN_INTERFACE",
            role=row["role"],
        )
    for row in conn.execute("SELECT * FROM fields"):
        graph.add_node(row["id"], type="Field", **dict(row))
        graph.add_edge(row["system_id"], row["id"], rel="SYSTEM_HAS_FIELD")
    for row in conn.execute("SELECT * FROM transformations"):
        graph.add_node(row["id"], type="Transformation", **dict(row))
        graph.add_edge(row["interface_id"], row["id"], rel="INTERFACE_HAS_TRANSFORMATION")
    for row in conn.execute("SELECT * FROM field_mappings"):
        graph.add_edge(
            row["source_field_id"], row["target_field_id"], rel="FIELD_MAPS_TO_FIELD",
            mapping_id=row["id"], mapping_type=row["mapping_type"],
            via_transformation_id=row["via_transformation_id"],
            source_mandatory=bool(row["source_mandatory"]),
            target_mandatory=bool(row["target_mandatory"]),
        )
    for row in conn.execute("SELECT * FROM rules"):
        graph.add_node(row["id"], type="Rule", **dict(row))
        graph.add_edge(row["transformation_id"], row["id"], rel="TRANSFORMATION_USES_RULE")
    for row in conn.execute("SELECT * FROM routing_rules"):
        graph.add_node(row["id"], type="RoutingRule", **dict(row))
        graph.add_edge(row["interface_id"], row["id"], rel="INTERFACE_USES_ROUTING_RULE")
    for row in conn.execute("SELECT * FROM runtime_values"):
        graph.add_node(row["id"], type="RuntimeValue", **dict(row))
        graph.add_edge(row["field_id"], row["id"], rel="FIELD_HAS_RUNTIME_VALUE", run_id=row["run_id"])
    return graph
