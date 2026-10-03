-- Metadata repository schema
-- Source of truth: docs/System_Design_Document.md, Section 3

CREATE TABLE IF NOT EXISTS systems (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT,
    description TEXT
);

CREATE TABLE IF NOT EXISTS interfaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    protocol TEXT,
    description TEXT
);

CREATE TABLE IF NOT EXISTS interface_participants (
    interface_id TEXT NOT NULL REFERENCES interfaces(id),
    system_id TEXT NOT NULL REFERENCES systems(id),
    role TEXT NOT NULL CHECK(role IN ('source', 'middleware', 'target')),
    PRIMARY KEY (interface_id, system_id, role)
);
CREATE INDEX IF NOT EXISTS idx_participants_system ON interface_participants(system_id);

CREATE TABLE IF NOT EXISTS fields (
    id TEXT PRIMARY KEY,              -- "{system_id}.{field_name}"
    name TEXT NOT NULL,
    data_type TEXT,
    system_id TEXT NOT NULL REFERENCES systems(id),
    description TEXT
);
CREATE INDEX IF NOT EXISTS idx_fields_system ON fields(system_id);

CREATE TABLE IF NOT EXISTS transformations (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    interface_id TEXT NOT NULL REFERENCES interfaces(id),
    sequence_order INTEGER,
    logic_summary TEXT
);
CREATE INDEX IF NOT EXISTS idx_transformations_interface ON transformations(interface_id);

CREATE TABLE IF NOT EXISTS field_mappings (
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
CREATE INDEX IF NOT EXISTS idx_mappings_source ON field_mappings(source_field_id);
CREATE INDEX IF NOT EXISTS idx_mappings_target ON field_mappings(target_field_id);
CREATE INDEX IF NOT EXISTS idx_mappings_transformation ON field_mappings(via_transformation_id);

CREATE TABLE IF NOT EXISTS rules (
    id TEXT PRIMARY KEY,
    name TEXT,
    condition_expr TEXT,
    action_expr TEXT,
    transformation_id TEXT NOT NULL REFERENCES transformations(id)
);
CREATE INDEX IF NOT EXISTS idx_rules_transformation ON rules(transformation_id);

CREATE TABLE IF NOT EXISTS routing_rules (
    id TEXT PRIMARY KEY,
    interface_id TEXT NOT NULL REFERENCES interfaces(id),
    condition_expr TEXT NOT NULL,
    action_expr TEXT NOT NULL,
    description TEXT
);
CREATE INDEX IF NOT EXISTS idx_routing_rules_interface ON routing_rules(interface_id);

CREATE TABLE IF NOT EXISTS runtime_values (
    id TEXT PRIMARY KEY,
    field_id TEXT NOT NULL REFERENCES fields(id),
    run_id TEXT NOT NULL,
    value TEXT,
    timestamp TEXT,
    is_expected BOOLEAN DEFAULT 0,
    stage TEXT
);
CREATE INDEX IF NOT EXISTS idx_runtime_field_run ON runtime_values(field_id, run_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_runtime_value_kind
    ON runtime_values(field_id, run_id, is_expected);
