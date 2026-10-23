import { useCallback, useEffect, useMemo, useState } from 'react'
import ReactFlow, { Background, Controls, Handle, MarkerType, MiniMap, Position } from 'reactflow'
import 'reactflow/dist/style.css'
import './app.css'
import InterfaceWorkbench from './InterfaceWorkbench.jsx'
import IntegrationManager from './IntegrationManager.jsx'
import HotspotExplorer from './HotspotExplorer.jsx'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const roleLabels = { source: 'Source application', target: 'Target application' }

function NodeHandles({ type, position, prefix, count = 0 }) {
  return Array.from({ length: count }, (_, index) => <Handle key={`${prefix}-${index}`} id={`${prefix}-${index}`} type={type} position={position} style={{ top: `${((index + 1) / (count + 1)) * 100}%` }} />)
}

function SystemNode({ data }) {
  return <div className={`system-node ${data.role}`}>
    <NodeHandles type="target" position={Position.Left} prefix="in" count={data.inboundPorts} />
    <div className="node-type">{roleLabels[data.role] || 'Application'}</div>
    <strong>{data.label}</strong><span>{data.id}</span>
    <NodeHandles type="source" position={Position.Right} prefix="out" count={data.outboundPorts} />
  </div>
}

function InterfaceNode({ data }) {
  return <div className="interface-node">
    <NodeHandles type="target" position={Position.Left} prefix="in" count={data.inboundPorts} />
    <strong>{data.id}</strong><span>{data.label}</span>
    <NodeHandles type="source" position={Position.Right} prefix="out" count={data.outboundPorts} />
  </div>
}

const nodeTypes = { system: SystemNode, interface: InterfaceNode }

function rolesForSystem(system, interfaces) {
  return [...new Set(interfaces.flatMap((item) => item.participants
    .filter((participant) => participant.system_id === system.id && participant.role !== 'middleware')
    .map((participant) => participant.role)))]
}

function buildTopology(systems, interfaces, filter) {
  const term = filter.trim().toLowerCase()
  const shownInterfaces = interfaces.filter((item) => !term || [item.id, item.name, item.description, item.protocol, ...item.participants.map((p) => p.system_id)]
    .filter(Boolean).some((value) => value.toLowerCase().includes(term)))
  const systemIds = new Set(shownInterfaces.flatMap((item) => item.participants.filter((p) => p.role !== 'middleware').map((p) => p.system_id)))
  const shownSystems = systems.filter((system) => systemIds.has(system.id)).sort((left, right) => left.id.localeCompare(right.id))
  const displaySystems = shownSystems.flatMap((system) => rolesForSystem(system, shownInterfaces).map((role) => ({ system, role, key: `${system.id}:${role}` })))
  const interfaceSpacing = 170
  const interfaceY = (index) => 75 + index * interfaceSpacing
  const participantLinks = shownInterfaces.flatMap((item, interfaceIndex) => item.participants
    .filter((participant) => participant.role !== 'middleware')
    .map((participant) => ({ ...participant, interfaceId: item.id, interfaceIndex })))
  const systemY = (system, role) => {
    const linkedRows = participantLinks.filter((link) => link.system_id === system.id && link.role === role).map((link) => interfaceY(link.interfaceIndex))
    return linkedRows.length ? linkedRows.reduce((total, value) => total + value, 0) / linkedRows.length : 75
  }
  const systemNodeY = new Map()
  for (const role of ['source', 'target']) {
    let previousY = -Infinity
    displaySystems.filter((item) => item.role === role).sort((left, right) => systemY(left.system, role) - systemY(right.system, role)).forEach((item) => {
      const y = Math.max(systemY(item.system, role), previousY + 130)
      systemNodeY.set(item.key, y)
      previousY = y
    })
  }
  const systemNodes = displaySystems.map(({ system, role, key }) => {
    const links = participantLinks.filter((link) => link.system_id === system.id && link.role === role)
    const outboundPorts = role === 'source' ? links.length : 0
    const inboundPorts = role === 'target' ? links.length : 0
    return {
      id: `system:${key}`, type: 'system',
      position: { x: role === 'source' ? 70 : 1010, y: systemNodeY.get(key) },
      data: { ...system, role, kind: 'system', label: system.name, inboundPorts, outboundPorts },
    }
  })
  const interfaceNodes = shownInterfaces.map((item, index) => {
    const participants = participantLinks.filter((link) => link.interfaceId === item.id)
    return { id: `interface:${item.id}`, type: 'interface', position: { x: 535, y: interfaceY(index) }, data: { ...item, kind: 'interface', label: item.name, inboundPorts: participants.filter((link) => link.role === 'source').length, outboundPorts: participants.filter((link) => link.role === 'target').length } }
  })
  const portUse = new Map()
  const nextPort = (nodeId, direction) => {
    const key = `${nodeId}:${direction}`
    const index = portUse.get(key) || 0
    portUse.set(key, index + 1)
    return `${direction}-${index}`
  }
  const edges = participantLinks.map((participant) => {
    const systemId = `system:${participant.system_id}:${participant.role}`
    const interfaceId = `interface:${participant.interfaceId}`
    const isSource = participant.role === 'source'
    return {
      id: `${participant.interfaceId}:${participant.system_id}:${participant.role}`,
      source: isSource ? systemId : interfaceId,
      target: isSource ? interfaceId : systemId,
      sourceHandle: nextPort(isSource ? systemId : interfaceId, 'out'),
      targetHandle: nextPort(isSource ? interfaceId : systemId, 'in'),
      type: 'smoothstep', pathOptions: { borderRadius: 18, offset: 26 }, className: `topology-edge ${participant.role}`,
      markerEnd: { type: MarkerType.ArrowClosed, color: participant.role === 'source' ? '#17816a' : '#b75519' },
    }
  })
  return { nodes: [...systemNodes, ...interfaceNodes], edges, shownInterfaces, shownSystems, height: Math.max(650, shownInterfaces.length * interfaceSpacing + 90) }
}

function App() {
  const [systems, setSystems] = useState([])
  const [interfaces, setInterfaces] = useState([])
  const [filter, setFilter] = useState('')
  const [selected, setSelected] = useState(null)
  const [activeInterface, setActiveInterface] = useState(null)
  const [showManager, setShowManager] = useState(false)
  const [showHotspots, setShowHotspots] = useState(false)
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
  if (showHotspots) return <HotspotExplorer interfaces={interfaces} onBack={() => setShowHotspots(false)} />
  if (showManager) return <IntegrationManager onBack={() => setShowManager(false)} onChanged={loadTopology} />

  return <main className="app-shell">
    <header className="app-header"><div><p className="eyebrow">Legacy ESB knowledge graph</p><h1>Integration topology</h1><p className="subtitle">A readable map of the systems and deployed interfaces currently loaded into the metadata repository.</p></div><div className="header-actions"><button className="secondary-button" onClick={() => setShowHotspots(true)}>Dependency hotspots</button><button className="secondary-button" onClick={() => setShowManager(true)}>Manage integrations</button><button className="refresh-button" onClick={loadTopology} disabled={status.loading}>Refresh data</button></div></header>
    <section className="toolbar" aria-label="Topology controls"><label>Search systems or interfaces<input value={filter} onChange={(event) => setFilter(event.target.value)} placeholder="e.g. INT_03, FSM, Billing" /></label><div className="legend"><span><i className="source-dot" /> Source</span><span><i className="target-dot" /> Target</span><span><i className="interface-dot" /> ESB interface</span></div></section>
    {status.error && <div className="notice error" role="alert">{status.error}</div>}{status.loading && <div className="notice">Loading topology metadata…</div>}
    {!status.loading && !status.error && <section className="workspace"><div className="graph-panel" style={{ height: topology.height }}><div className="lane-labels"><span>Source applications</span><span>Interface flow</span><span>Target applications</span></div>{topology.nodes.length ? <ReactFlow key={filter.trim().toLowerCase() || 'all-topology'} nodes={topology.nodes} edges={topology.edges} nodeTypes={nodeTypes} onNodeClick={(_, node) => setSelected(node.data)} fitView minZoom={0.35} proOptions={{ hideAttribution: true }}><Background gap={22} color="#d6e1ec" /><Controls /><MiniMap pannable zoomable nodeColor={(node) => node.type === 'interface' ? '#533cc4' : '#1677b8'} /></ReactFlow> : <div className="empty-state">No interfaces match this search.</div>}</div><aside className="details-panel"><p className="eyebrow">Selection</p>{selected ? <SelectionDetails selected={selected} onOpen={setActiveInterface} /> : <><h2>Select a node</h2><p>Click a system or interface to inspect its metadata. Interface selection will later lead to field-level lineage, impact, and RCA views.</p></>}</aside></section>}
    <footer>{filter.trim() ? `Showing ${topology.shownInterfaces.length} interface${topology.shownInterfaces.length === 1 ? '' : 's'} matching “${filter.trim()}”` : `${topology.shownInterfaces.length} interfaces · ${systems.length} systems loaded`}</footer>
  </main>
}

function SelectionDetails({ selected, onOpen }) {
  return <><h2>{selected.id}</h2><h3>{selected.label}</h3><p>{selected.description || 'No description recorded.'}</p>{selected.kind === 'interface' ? <><dl><dt>Protocol</dt><dd>{selected.protocol || 'Not recorded'}</dd></dl><h3>Participants</h3><ul>{selected.participants.map((p) => <li key={`${p.system_id}-${p.role}`}><b>{p.system_id}</b><span>{p.role}</span></li>)}</ul><button className="open-workbench" onClick={() => onOpen(selected)}>Open interface workspace</button></> : <dl><dt>Role</dt><dd>{roleLabels[selected.role]}</dd><dt>System type</dt><dd>{selected.type || 'Not recorded'}</dd></dl>}</>
}

export default App
