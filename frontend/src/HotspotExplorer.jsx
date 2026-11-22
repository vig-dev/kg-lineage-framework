import { useCallback, useEffect, useMemo, useState } from 'react'
import ReactFlow, { Background, Controls, Handle, MarkerType, Position } from 'reactflow'
import 'reactflow/dist/style.css'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

async function api(path) {
  const response = await fetch(`${API_BASE_URL}${path}`)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'The request could not be completed.')
  return body
}

function fieldParts(fieldId) {
  const [systemId, ...name] = fieldId.split('.')
  return { systemId, name: name.join('.') }
}

function InterfaceUsage({ interfaceIds }) {
  return interfaceIds?.length ? <small className="hotspot-interfaces">Used in: {interfaceIds.join(', ')}</small> : null
}

function HotspotNode({ data }) {
  return <div className={`hotspot-node ${data.kind}`}>
    <Handle type="target" position={Position.Left} />
    <span>{data.systemId}</span><strong>{data.fieldName}</strong>
    <InterfaceUsage interfaceIds={data.interfaceIds} />
    {data.metric && <small className="hotspot-node-metric">{data.metric.direct_input_count} direct inputs · {data.metric.direct_fan_out} direct outputs</small>}
    <Handle type="source" position={Position.Right} />
  </div>
}

const nodeTypes = { hotspot: HotspotNode }

function buildVisual(neighborhood, metric) {
  const groups = { upstream: [], focus: [], downstream: [] }
  for (const item of neighborhood?.nodes || []) groups[item.kind]?.push(item)
  const x = { upstream: 65, focus: 425, downstream: 785 }
  const rowSpacing = 155
  const startY = 54
  const maxRows = Math.max(1, groups.upstream.length, groups.focus.length, groups.downstream.length)
  const focusY = startY + ((maxRows - 1) * rowSpacing) / 2
  const nodes = Object.entries(groups).flatMap(([kind, fields]) => fields.sort((left, right) => left.field_id.localeCompare(right.field_id)).map((item, index) => {
    const field = fieldParts(item.field_id)
    return {
      id: item.field_id,
      type: 'hotspot',
      position: { x: x[kind], y: kind === 'focus' ? focusY : startY + index * rowSpacing },
      data: { systemId: field.systemId, fieldName: field.name, kind, interfaceIds: item.interface_ids, metric: kind === 'focus' ? metric : null },
      selectable: false,
    }
  }))
  const edges = (neighborhood?.edges || []).map((edge, index) => ({
    id: `hotspot:${edge.source}:${edge.target}:${index}`,
    source: edge.source,
    target: edge.target,
    type: 'smoothstep',
    animated: true,
    label: edge.mapping_type === 'direct' ? 'maps to' : `${edge.mapping_type} map`,
    labelStyle: { fill: '#855c09', fontSize: 10, fontWeight: 800 },
    markerEnd: { type: MarkerType.ArrowClosed, color: '#b27b0e' },
    style: { stroke: '#b27b0e', strokeWidth: 2.5 },
  }))
  return {
    nodes,
    edges,
    directInputs: groups.upstream.length,
    directOutputs: groups.downstream.length,
    canvasHeight: Math.max(530, startY + (maxRows - 1) * rowSpacing + 155),
  }
}

export default function HotspotExplorer({ interfaces, onBack }) {
  const [interfaceId, setInterfaceId] = useState('')
  const [direction, setDirection] = useState('request')
  const [result, setResult] = useState(null)
  const [selectedField, setSelectedField] = useState('')
  const [status, setStatus] = useState({ loading: true, error: '' })

  const loadHotspots = useCallback(async (focusField = '') => {
    setStatus({ loading: true, error: '' })
    const params = new URLSearchParams({ direction, limit: '20' })
    if (interfaceId) params.set('interface_id', interfaceId)
    if (focusField) params.set('focus_field', focusField)
    try {
      const data = await api(`/graph/hotspots?${params.toString()}`)
      setResult(data)
      setSelectedField(data.neighborhood.focus_field)
      setStatus({ loading: false, error: '' })
    } catch (error) {
      setResult(null)
      setSelectedField('')
      setStatus({ loading: false, error: error.message })
    }
  }, [direction, interfaceId])

  useEffect(() => { loadHotspots() }, [loadHotspots])

  const selectedMetric = useMemo(
    () => result?.hotspots.find((item) => item.field_id === selectedField) || null,
    [result, selectedField],
  )
  const visual = useMemo(() => buildVisual(result?.neighborhood, selectedMetric), [result, selectedMetric])

  return <main className="app-shell hotspot-shell">
    <button className="back-button" onClick={onBack}>← Integration topology</button>
    <header className="workbench-header"><div><p className="eyebrow">Knowledge-graph analysis</p><h1>Dependency hotspots</h1><p className="subtitle">Fields are ranked by documented mapping reach. Start with one message direction, then select All directions only when you need to compare both flows.</p></div><button className="refresh-button" onClick={() => loadHotspots(selectedField)} disabled={status.loading}>Refresh hotspot view</button></header>
    <section className="hotspot-controls"><label>Scope<select value={interfaceId} onChange={(event) => setInterfaceId(event.target.value)} disabled={status.loading}><option value="">All imported interfaces</option>{interfaces.map((item) => <option value={item.id} key={item.id}>{item.id} — {item.name}</option>)}</select></label><label>Message direction<select value={direction} onChange={(event) => setDirection(event.target.value)} disabled={status.loading}><option value="request">Request</option><option value="response">Response</option><option value="all">All directions</option></select></label>{selectedMetric && <div className="hotspot-metric-summary"><span>Selected hotspot</span><b>{selectedMetric.field_id}</b><InterfaceUsage interfaceIds={selectedMetric.interface_ids} /></div>}</section>
    {status.error && <div className="notice error">{status.error}</div>}
    {!status.loading && !status.error && !result?.hotspots.length && <div className="notice">No mapped fields are available in this scope. Import a mapping workbook and refresh the knowledge graph first.</div>}
    {!status.loading && result?.hotspots.length > 0 && <section className="hotspot-workspace"><aside className="hotspot-ranking"><p className="eyebrow">Ranked fields</p><h2>Dependency reach</h2><p>Score = total upstream fields + total downstream fields. Direct inputs and outputs are shown separately.</p><ol>{result.hotspots.map((item, index) => <li key={item.field_id}><button className={item.field_id === selectedField ? 'selected' : ''} onClick={() => loadHotspots(item.field_id)}><span>#{index + 1}</span><b>{item.field_id}</b><InterfaceUsage interfaceIds={item.interface_ids} /><small>{item.upstream_count} upstream · {item.downstream_count} downstream · score {item.dependency_score}</small></button></li>)}</ol></aside><section className="hotspot-visual-panel"><div className="visual-header"><div><p className="eyebrow">Why this field is a hotspot</p><h2>{selectedField || 'Select a hotspot'}</h2><p>This diagram shows only immediate mappings. The score below includes all reachable mappings, including later hops.</p></div><span className="visual-key hotspot">Amber arrows: direct mappings</span></div>{selectedMetric && <div className="hotspot-explanation"><span><b>{visual.directInputs}</b> direct inputs</span><span><b>{visual.directOutputs}</b> direct outputs</span><span><b>{selectedMetric.upstream_count}</b> total upstream</span><span><b>{selectedMetric.downstream_count}</b> total downstream</span><span><b>{selectedMetric.dependency_score}</b> dependency score</span></div>}<div className="hotspot-lanes"><span>Immediate mapped inputs</span><span>Selected hotspot</span><span>Immediate mapped outputs</span></div><div className="hotspot-canvas" style={{ height: visual.canvasHeight }}>{visual.nodes.length ? <ReactFlow key={`${interfaceId}:${direction}:${selectedField}`} nodes={visual.nodes} edges={visual.edges} nodeTypes={nodeTypes} fitView minZoom={0.35} maxZoom={1.35} nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}><Background gap={20} color="#dce5ef" /><Controls showInteractive={false} /></ReactFlow> : <div className="empty-state">This field has no mapped neighbours in the selected direction.</div>}</div></section></section>}
  </main>
}
