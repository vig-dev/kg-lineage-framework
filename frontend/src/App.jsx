import { useCallback, useEffect, useMemo, useState } from 'react'
import ReactFlow, { Background, Controls, Handle, MiniMap, Position } from 'reactflow'
import 'reactflow/dist/style.css'
import './app.css'
import InterfaceWorkbench from './InterfaceWorkbench.jsx'
import IntegrationManager from './IntegrationManager.jsx'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const roleLabels = { source: 'Source application', middleware: 'Middleware', target: 'Target application' }

function SystemNode({ data }) {
  return <div className={`system-node ${data.role}`}>
    <Handle type="target" position={Position.Left} />
    <div className="node-type">{roleLabels[data.role] || 'Application'}</div>
    <strong>{data.label}</strong><span>{data.id}</span>
    <Handle type="source" position={Position.Right} />
  </div>
}

function InterfaceNode({ data }) {
  return <div className="interface-node">
    <Handle type="target" position={Position.Left} />
    <strong>{data.id}</strong><span>{data.label}</span>
    <Handle type="source" position={Position.Right} />
  </div>
}

const nodeTypes = { system: SystemNode, interface: InterfaceNode }

function systemRole(system, interfaces) {
  if (system.type === 'hub' || system.id === 'ESB') return 'middleware'
  const roles = interfaces.flatMap((item) => item.participants.filter((p) => p.system_id === system.id).map((p) => p.role))
  return roles.includes('source') ? 'source' : 'target'
}

function buildTopology(systems, interfaces, filter) {
  const term = filter.trim().toLowerCase()
  const shownInterfaces = interfaces.filter((item) => !term || [item.id, item.name, item.description, item.protocol, ...item.participants.map((p) => p.system_id)]
    .filter(Boolean).some((value) => value.toLowerCase().includes(term)))
  const systemIds = new Set(shownInterfaces.flatMap((item) => item.participants.map((p) => p.system_id)))
  const shownSystems = systems.filter((system) => systemIds.has(system.id))
  const columns = ['source', 'middleware', 'target'].map((role) => shownSystems.filter((system) => systemRole(system, shownInterfaces) === role))
  const systemNodes = columns.flatMap((column, columnIndex) => column.map((system, rowIndex) => ({
    id: `system:${system.id}`, type: 'system',
    position: { x: 70 + columnIndex * 420, y: 120 + rowIndex * 165 },
    data: { ...system, role: systemRole(system, shownInterfaces), kind: 'system', label: system.name },
  })))
  const interfaceNodes = shownInterfaces.map((item, index) => {
    // Each integration gets its own row so labels never overlap in the topology.
    return { id: `interface:${item.id}`, type: 'interface', position: { x: 330, y: 65 + index * 145 }, data: { ...item, kind: 'interface', label: item.name } }
  })
  const edges = shownInterfaces.flatMap((item) => item.participants.map((participant) => ({
    id: `${item.id}:${participant.system_id}:${participant.role}`,
    source: participant.role === 'source' ? `system:${participant.system_id}` : `interface:${item.id}`,
    target: participant.role === 'source' ? `interface:${item.id}` : `system:${participant.system_id}`,
    type: 'smoothstep', animated: participant.role === 'middleware', className: `topology-edge ${participant.role}`,
    label: participant.role === 'middleware' ? 'via ESB' : undefined,
  })))
  return { nodes: [...systemNodes, ...interfaceNodes], edges, shownInterfaces, height: Math.max(650, shownInterfaces.length * 145 + 120) }
}

function App() {
  const [systems, setSystems] = useState([])
  const [interfaces, setInterfaces] = useState([])
  const [filter, setFilter] = useState('')
  const [selected, setSelected] = useState(null)
  const [activeInterface, setActiveInterface] = useState(null)
  const [showManager, setShowManager] = useState(false)
  const [status, setStatus] = useState({ loading: true, error: '' })
  const loadTopology = useCallback(async () => {
    setStatus({ loading: true, error: '' })
    try {
      const [systemsResponse, interfacesResponse] = await Promise.all([fetch(`${API_BASE_URL}/metadata/systems`), fetch(`${API_BASE_URL}/metadata/interfaces`)])
      if (!systemsResponse.ok || !interfacesResponse.ok) throw new Error('The backend could not provide topology metadata.')
      setSystems(await systemsResponse.json()); setInterfaces(await interfacesResponse.json()); setStatus({ loading: false, error: '' })
    } catch (error) { setStatus({ loading: false, error: `Unable to load topology. Start the backend, then retry. (${error.message})` }) }
  }, [])
  useEffect(() => { loadTopology() }, [loadTopology])
  const topology = useMemo(() => buildTopology(systems, interfaces, filter), [systems, interfaces, filter])

  if (activeInterface) return <InterfaceWorkbench interfaceInfo={activeInterface} onBack={() => setActiveInterface(null)} />
  if (showManager) return <IntegrationManager onBack={() => setShowManager(false)} onChanged={loadTopology} />

  return <main className="app-shell">
    <header className="app-header"><div><p className="eyebrow">Legacy ESB knowledge graph</p><h1>Integration topology</h1><p className="subtitle">A readable map of the systems and deployed interfaces currently loaded into the metadata repository.</p></div><div className="header-actions"><button className="secondary-button" onClick={() => setShowManager(true)}>Manage integrations</button><button className="refresh-button" onClick={loadTopology} disabled={status.loading}>Refresh data</button></div></header>
    <section className="toolbar" aria-label="Topology controls"><label>Search systems or interfaces<input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="e.g. INT_03, FSM, Billing" /></label><div className="legend"><span><i className="source-dot" /> Source</span><span><i className="middleware-dot" /> ESB</span><span><i className="target-dot" /> Target</span><span><i className="interface-dot" /> Interface</span></div></section>
    {status.error && <div className="notice error" role="alert">{status.error}</div>}{status.loading && <div className="notice">Loading topology metadata…</div>}
    {!status.loading && !status.error && <section className="workspace"><div className="graph-panel" style={{ height: topology.height }}><div className="lane-labels"><span>Source applications</span><span>Interface flow</span><span>Target applications</span></div>{topology.nodes.length ? <ReactFlow key={filter.trim().toLowerCase() || 'all-topology'} nodes={topology.nodes} edges={topology.edges} nodeTypes={nodeTypes} onNodeClick={(_, node) => setSelected(node.data)} fitView minZoom={0.35} proOptions={{ hideAttribution: true }}><Background gap={22} color="#d6e1ec" /><Controls /><MiniMap pannable zoomable nodeColor={(node) => node.type === 'interface' ? '#533cc4' : '#1677b8'} /></ReactFlow> : <div className="empty-state">No interfaces match this search.</div>}</div><aside className="details-panel"><p className="eyebrow">Selection</p>{selected ? <SelectionDetails selected={selected} onOpen={setActiveInterface} /> : <><h2>Select a node</h2><p>Click a system or interface to inspect its metadata. Interface selection will later lead to field-level lineage, impact, and RCA views.</p></>}</aside></section>}
    <footer>{filter.trim() ? `Showing ${topology.shownInterfaces.length} interface${topology.shownInterfaces.length === 1 ? '' : 's'} matching “${filter.trim()}”` : `${topology.shownInterfaces.length} interfaces · ${systems.length} systems loaded`}</footer>
  </main>
}

function SelectionDetails({ selected, onOpen }) {
  return <><h2>{selected.id}</h2><h3>{selected.label}</h3><p>{selected.description || 'No description recorded.'}</p>{selected.kind === 'interface' ? <><dl><dt>Protocol</dt><dd>{selected.protocol || 'Not recorded'}</dd></dl><h3>Participants</h3><ul>{selected.participants.map((p) => <li key={`${p.system_id}-${p.role}`}><b>{p.system_id}</b><span>{p.role}</span></li>)}</ul><button className="open-workbench" onClick={() => onOpen(selected)}>Open interface workspace</button></> : <dl><dt>Role</dt><dd>{roleLabels[selected.role]}</dd><dt>System type</dt><dd>{selected.type || 'Not recorded'}</dd></dl>}</>
}

export default App
