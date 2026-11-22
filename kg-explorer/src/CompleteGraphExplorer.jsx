import { useCallback, useEffect, useMemo, useState } from 'react'
import ReactFlow, { Background, Controls, Handle, MarkerType, MiniMap, Position } from 'reactflow'
import 'reactflow/dist/style.css'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const typeClass = { System: 'system', Interface: 'interface', Field: 'field', Transformation: 'transformation', Rule: 'rule', RoutingRule: 'routing-rule' }
const edgeColour = { SYSTEM_PARTICIPATES_IN_INTERFACE: '#637991', SYSTEM_HAS_FIELD: '#758ba1', INTERFACE_HAS_TRANSFORMATION: '#16805f', TRANSFORMATION_USES_RULE: '#aa4550', INTERFACE_USES_ROUTING_RULE: '#a87510', FIELD_MAPS_TO_FIELD: '#b46b18' }

async function api(path) {
  const response = await fetch(`${API_BASE_URL}${path}`)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'The request could not be completed.')
  return body
}

function KgNode({ data }) {
  const visibleInterfaces = data.interfaceIds.slice(0, 3)
  const additionalInterfaceCount = data.interfaceIds.length - visibleInterfaces.length
  return <div className={`complete-kg-node ${typeClass[data.type] || 'other'}${data.matches ? ' match' : ''}`}>
    <Handle type="target" position={Position.Left} /><span>{data.type === 'RoutingRule' ? 'Routing rule' : data.type}</span><strong>{data.label}</strong>
    {data.interfaceIds.length > 0 && <small>Used in: {visibleInterfaces.join(', ')}{additionalInterfaceCount > 0 ? ` +${additionalInterfaceCount}` : ''}</small>}
    <Handle type="source" position={Position.Right} />
  </div>
}

const nodeTypes = { kg: KgNode }

function mergeGraphs(graphs, interfaceIds) {
  const nodes = new Map()
  const edges = []
  graphs.forEach((graph, graphIndex) => {
    const interfaceId = interfaceIds[graphIndex]
    graph.nodes.forEach((node) => {
      const saved = nodes.get(node.id)
      if (saved) saved.interfaceIds.add(interfaceId)
      else nodes.set(node.id, { ...node, interfaceIds: new Set([interfaceId]) })
    })
    graph.edges.forEach((edge, index) => edges.push({ ...edge, interfaceId, key: `${interfaceId}:${edge.mapping_id || edge.id || index}:${edge.source}:${edge.target}` }))
  })
  return { nodes: [...nodes.values()].map((node) => ({ ...node, interfaceIds: [...node.interfaceIds].sort() })), edges }
}

function layout(nodes, edges, query) {
  const sources = new Set(edges.filter((edge) => edge.rel === 'FIELD_MAPS_TO_FIELD').map((edge) => edge.source))
  const targets = new Set(edges.filter((edge) => edge.rel === 'FIELD_MAPS_TO_FIELD').map((edge) => edge.target))
  const groups = { System: [], Interface: [], sourceField: [], sharedField: [], targetField: [], Transformation: [], Rule: [], RoutingRule: [], other: [] }
  nodes.forEach((node) => {
    if (node.type !== 'Field') groups[groups[node.type] ? node.type : 'other'].push(node)
    else if (sources.has(node.id) && targets.has(node.id)) groups.sharedField.push(node)
    else if (sources.has(node.id)) groups.sourceField.push(node)
    else groups.targetField.push(node)
  })
  const x = {
    System: 30,
    Interface: 280,
    sourceField: 530,
    sharedField: 780,
    targetField: 1030,
    Transformation: 1280,
    Rule: 1530,
    RoutingRule: 1780,
    other: 2030,
  }
  const rowSpacing = 135
  const term = query.trim().toLowerCase()
  const flowNodes = Object.entries(groups).flatMap(([group, items]) => items.sort((a, b) => a.id.localeCompare(b.id)).map((node, index) => ({
    id: node.id, type: 'kg', position: { x: x[group], y: 45 + index * rowSpacing }, selectable: false,
    data: { ...node, label: node.name || node.id, matches: Boolean(term && `${node.id} ${node.name || ''}`.toLowerCase().includes(term)) },
  })))
  const allowed = new Set(flowNodes.map((node) => node.id))
  const flowEdges = edges.filter((edge) => allowed.has(edge.source) && allowed.has(edge.target)).map((edge) => {
    const colour = edgeColour[edge.rel] || '#7c8795'
    return { id: edge.key, source: edge.source, target: edge.target, type: 'smoothstep', label: edge.rel === 'FIELD_MAPS_TO_FIELD' && edge.mapping_type !== 'direct' ? `${edge.mapping_type} map` : '', labelStyle: { fill: colour, fontSize: 10, fontWeight: 800 }, markerEnd: { type: MarkerType.ArrowClosed, color: colour }, style: { stroke: colour, strokeWidth: edge.rel === 'FIELD_MAPS_TO_FIELD' ? 2.4 : 1.5 } }
  })
  return { nodes: flowNodes, edges: flowEdges }
}

export default function CompleteGraphExplorer({ interfaces }) {
  const [graph, setGraph] = useState(null)
  const [interfaceId, setInterfaceId] = useState('all')
  const [direction, setDirection] = useState('all')
  const [showFields, setShowFields] = useState(false)
  const [showRules, setShowRules] = useState(true)
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState({ loading: true, error: '' })
  const loadGraph = useCallback(async () => {
    setStatus({ loading: true, error: '' })
    try {
      const ids = interfaces.map((item) => item.id)
      if (!ids.length) throw new Error('No interfaces are loaded yet.')
      const exports = await Promise.all(ids.map((id) => api(`/graph/export?interface_id=${encodeURIComponent(id)}&direction=all`)))
      setGraph(mergeGraphs(exports, ids)); setStatus({ loading: false, error: '' })
    } catch (error) {
      setGraph(null); setStatus({ loading: false, error: error.message.includes('Build the graph') ? 'Refresh the knowledge graph before opening this explorer.' : error.message })
    }
  }, [interfaces])
  useEffect(() => { loadGraph() }, [loadGraph])

  const displayGraph = useMemo(() => {
    if (!graph) return { nodes: [], edges: [] }
    const types = new Set(['System', 'Interface', 'Transformation', 'RoutingRule'])
    if (showRules) types.add('Rule')
    if (showFields) types.add('Field')
    const candidates = graph.edges.filter((edge) => (interfaceId === 'all' || edge.interfaceId === interfaceId) && (edge.rel !== 'FIELD_MAPS_TO_FIELD' || direction === 'all' || edge.direction === direction))
    const nodeById = new Map(graph.nodes.map((node) => [node.id, node]))
    const seen = new Set()
    const edges = candidates.filter((edge) => {
      const source = nodeById.get(edge.source); const target = nodeById.get(edge.target)
      if (!source || !target || !types.has(source.type) || !types.has(target.type)) return false
      const key = edge.rel === 'FIELD_MAPS_TO_FIELD' ? edge.key : `${edge.rel}:${edge.source}:${edge.target}`
      if (seen.has(key)) return false
      seen.add(key); return true
    })
    const ids = new Set(edges.flatMap((edge) => [edge.source, edge.target]))
    return layout(graph.nodes.filter((node) => ids.has(node.id) && types.has(node.type)), edges, query)
  }, [direction, graph, interfaceId, query, showFields, showRules])

  return <main className="app-shell">
    <header className="app-header"><div><p className="eyebrow">Separate technical explorer</p><h1>Complete knowledge graph</h1><p className="subtitle">A browser-side combined view of all imported interface graphs. Use filters to reveal detail progressively.</p></div><button className="refresh-button" onClick={loadGraph} disabled={status.loading}>Reload graph</button></header>
    <section className="complete-kg-controls"><label>Interface<select value={interfaceId} onChange={(event) => setInterfaceId(event.target.value)}><option value="all">All imported interfaces</option>{interfaces.map((item) => <option key={item.id} value={item.id}>{item.id} — {item.name}</option>)}</select></label><label>Direction<select value={direction} onChange={(event) => setDirection(event.target.value)}><option value="all">All directions</option><option value="request">Request</option><option value="response">Response</option></select></label><label>Find node<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="System, field, rule..." /></label><label className="complete-kg-toggle"><input type="checkbox" checked={showFields} onChange={(event) => setShowFields(event.target.checked)} /> Show fields and mappings</label><label className="complete-kg-toggle"><input type="checkbox" checked={showRules} onChange={(event) => setShowRules(event.target.checked)} /> Show business rules</label></section>
    {status.error && <div className="notice error">{status.error}</div>}
    {!status.loading && !status.error && <section className="complete-kg-view"><div className="complete-kg-legend"><span><i className="system" />System</span><span><i className="interface" />Interface</span><span><i className="field" />Field</span><span><i className="transformation" />Transformation</span><span><i className="rule" />Rule</span><span><i className="mapping" />Field mapping</span><small>{displayGraph.nodes.length} nodes · {displayGraph.edges.length} relationships shown</small></div><div className="complete-kg-canvas">{displayGraph.nodes.length ? <ReactFlow key={`${interfaceId}:${direction}:${showFields}:${showRules}`} nodes={displayGraph.nodes} edges={displayGraph.edges} nodeTypes={nodeTypes} fitView minZoom={0.15} maxZoom={1.4} nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}><Background gap={20} color="#dce5ef" /><Controls /><MiniMap pannable zoomable /></ReactFlow> : <div className="empty-state">No graph elements match the selected filters.</div>}</div></section>}
  </main>
}
