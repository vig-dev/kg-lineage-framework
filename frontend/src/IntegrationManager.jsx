import { useEffect, useState } from 'react'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const emptyParticipant = { system_id: '', role: 'source' }

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, options)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'The request could not be completed.')
  return body
}

export default function IntegrationManager({ onBack, onChanged }) {
  const [systems, setSystems] = useState([])
  const [systemForm, setSystemForm] = useState({ id: '', name: '', type: 'application', description: '' })
  const [interfaceForm, setInterfaceForm] = useState({ id: '', name: '', protocol: '', description: '', participants: [{ ...emptyParticipant }, { system_id: 'ESB', role: 'middleware' }, { ...emptyParticipant, role: 'target' }] })
  const [workbook, setWorkbook] = useState(null)
  const [uploadInterfaceId, setUploadInterfaceId] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function loadSystems() {
    try { setSystems(await request('/metadata/systems')) } catch (error) { setMessage(error.message) }
  }
  useEffect(() => { loadSystems() }, [])

  async function addSystem(event) {
    event.preventDefault(); setBusy(true); setMessage('')
    try {
      await request('/metadata/systems', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify([systemForm]) })
      setSystemForm({ id: '', name: '', type: 'application', description: '' }); await loadSystems(); setMessage('System saved. It is now available when creating an interface.'); onChanged()
    } catch (error) { setMessage(error.message) } finally { setBusy(false) }
  }

  function setParticipant(index, key, value) {
    setInterfaceForm((current) => ({ ...current, participants: current.participants.map((participant, participantIndex) => participantIndex === index ? { ...participant, [key]: value } : participant) }))
  }

  async function addInterface(event) {
    event.preventDefault(); setBusy(true); setMessage('')
    const record = { ...interfaceForm, id: interfaceForm.id.trim(), participants: interfaceForm.participants.filter((participant) => participant.system_id) }
    try {
      if (!record.participants.some((participant) => participant.role === 'source') || !record.participants.some((participant) => participant.role === 'middleware') || !record.participants.some((participant) => participant.role === 'target')) throw new Error('Add at least one source, one middleware system, and one target system.')
      await request('/metadata/interfaces', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify([record]) })
      setUploadInterfaceId(record.id); setMessage(`${record.id} is saved. Upload its mapping workbook next, then refresh the graph.`); onChanged()
    } catch (error) { setMessage(error.message) } finally { setBusy(false) }
  }

  async function uploadWorkbook(event) {
    event.preventDefault()
    if (!workbook || !uploadInterfaceId.trim()) { setMessage('Choose an interface ID and its .xlsx mapping workbook.'); return }
    setBusy(true); setMessage('')
    try {
      const data = new FormData(); data.append('workbook', workbook)
      const result = await request(`/metadata/import-legacy-workbook/${encodeURIComponent(uploadInterfaceId.trim())}`, { method: 'POST', body: data })
      setMessage(`Workbook imported: ${result.inserted} records added and ${result.updated} updated. Refresh the knowledge graph to use the mappings.`); onChanged()
    } catch (error) { setMessage(error.message) } finally { setBusy(false) }
  }

  async function buildGraph() {
    setBusy(true); setMessage('')
    try {
      const result = await request('/graph/build', { method: 'POST' })
      setMessage(`Knowledge graph refreshed: ${result.node_count} nodes and ${result.edge_count} relationships are ready for analysis.`); onChanged()
    } catch (error) { setMessage(error.message) } finally { setBusy(false) }
  }

  return <main className="app-shell manager-shell">
    <button className="back-button" onClick={onBack}>← Integration topology</button>
    <header className="workbench-header"><div><p className="eyebrow">Integration management</p><h1>Add and prepare an ESB interface</h1><p className="subtitle">Follow the normal designer workflow: register applications, define the interface, load the existing mapping sheet, then refresh the knowledge graph.</p></div><button className="refresh-button" onClick={buildGraph} disabled={busy}>Refresh knowledge graph</button></header>
    {message && <div className="notice manager-notice" role="status">{message}</div>}
    <section className="guided-steps"><article><span>1</span><div><b>Register a system</b><small>Only needed when the application is not already listed.</small></div></article><article><span>2</span><div><b>Create the interface</b><small>Set source, middleware, and target roles here.</small></div></article><article><span>3</span><div><b>Import the mapping workbook</b><small>Use the legacy Excel mapping sheets.</small></div></article><article><span>4</span><div><b>Refresh the graph</b><small>Make the new metadata ready for analysis.</small></div></article></section>
    <section className="manager-grid">
      <form className="manager-card" onSubmit={addSystem}><p className="eyebrow">Step 1 · Optional</p><h2>Register system</h2><p>Add a new legacy application only when it is absent from the available-system list. Its source or target role is set separately for each interface.</p><label>System ID<input required value={systemForm.id} onChange={(event) => setSystemForm({ ...systemForm, id: event.target.value.toUpperCase().replace(/\s/g, '') })} placeholder="e.g. FSM" /></label><label>System name<input required value={systemForm.name} onChange={(event) => setSystemForm({ ...systemForm, name: event.target.value })} placeholder="e.g. Field Service Management" /></label><label>System category<select value={systemForm.type} onChange={(event) => setSystemForm({ ...systemForm, type: event.target.value })}><option value="application">Business application</option><option value="hub">Integration middleware / ESB</option></select></label><label>Description<textarea value={systemForm.description} onChange={(event) => setSystemForm({ ...systemForm, description: event.target.value })} /></label><button className="primary-action" disabled={busy}>Save system</button></form>
      <form className="manager-card interface-form" onSubmit={addInterface}><p className="eyebrow">Step 2</p><h2>Create interface</h2><div className="form-two-columns"><label>Interface ID<input required value={interfaceForm.id} onChange={(event) => setInterfaceForm({ ...interfaceForm, id: event.target.value.toUpperCase().replace(/\s/g, '') })} placeholder="e.g. INT_04" /></label><label>Protocol<input required value={interfaceForm.protocol} onChange={(event) => setInterfaceForm({ ...interfaceForm, protocol: event.target.value })} placeholder="e.g. REST over HTTPS" /></label></div><label>Interface name<input required value={interfaceForm.name} onChange={(event) => setInterfaceForm({ ...interfaceForm, name: event.target.value })} placeholder="e.g. Update Work Order" /></label><label>Description<textarea required value={interfaceForm.description} onChange={(event) => setInterfaceForm({ ...interfaceForm, description: event.target.value })} placeholder="What business capability does this interface support?" /></label><p className="field-label">Participants</p>{interfaceForm.participants.map((participant, index) => <div className="participant-row" key={index}><select value={participant.system_id} onChange={(event) => setParticipant(index, 'system_id', event.target.value)} required><option value="">Choose system</option>{systems.map((system) => <option key={system.id} value={system.id}>{system.id} — {system.name}</option>)}</select><select value={participant.role} onChange={(event) => setParticipant(index, 'role', event.target.value)}><option value="source">Source</option><option value="middleware">Middleware</option><option value="target">Target</option></select><button type="button" className="remove-row" onClick={() => setInterfaceForm({ ...interfaceForm, participants: interfaceForm.participants.filter((_, participantIndex) => participantIndex !== index) })} disabled={interfaceForm.participants.length <= 3}>Remove</button></div>)}<button type="button" className="add-row" onClick={() => setInterfaceForm({ ...interfaceForm, participants: [...interfaceForm.participants, { ...emptyParticipant, role: 'target' }] })}>+ Add participant</button><button className="primary-action" disabled={busy}>Save interface</button></form>
      <form className="manager-card workbook-card" onSubmit={uploadWorkbook}><p className="eyebrow">Step 3</p><h2>Import mapping workbook</h2><p>Upload one legacy Excel workbook after its interface record has been created.</p><label>Interface ID<input required value={uploadInterfaceId} onChange={(event) => setUploadInterfaceId(event.target.value.toUpperCase().replace(/\s/g, ''))} placeholder="e.g. INT_04" /></label><label>Mapping workbook<input required type="file" accept=".xlsx" onChange={(event) => setWorkbook(event.target.files?.[0] || null)} /></label><small>The workbook must use the standard mapping-sheet tabs and required columns.</small><button className="primary-action" disabled={busy || !workbook}>Import workbook</button></form>
    </section>
  </main>
}
