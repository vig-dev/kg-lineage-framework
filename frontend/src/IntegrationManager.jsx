import { useEffect, useState } from 'react'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, options)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'The request could not be completed.')
  return body
}

export default function IntegrationManager({ onBack, onChanged }) {
  const [interfaces, setInterfaces] = useState([])
  const [interfaceId, setInterfaceId] = useState('')
  const [workbook, setWorkbook] = useState(null)
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    request('/metadata/interfaces')
      .then((items) => { setInterfaces(items); setInterfaceId(items[0]?.id || '') })
      .catch((error) => setMessage(error.message))
  }, [])

  async function uploadWorkbook(event) {
    event.preventDefault()
    if (!interfaceId || !workbook) { setMessage('Choose an interface and its prepared .xlsx workbook.'); return }
    setBusy(true); setMessage('')
    try {
      const data = new FormData()
      data.append('workbook', workbook)
      const result = await request(`/metadata/import-legacy-workbook/${encodeURIComponent(interfaceId)}`, { method: 'POST', body: data })
      setMessage(`Workbook imported: ${result.inserted} records added and ${result.updated} updated. Refresh the graph to analyse it.`)
      onChanged()
    } catch (error) { setMessage(error.message) } finally { setBusy(false) }
  }

  async function buildGraph() {
    setBusy(true); setMessage('')
    try {
      const result = await request('/graph/build', { method: 'POST' })
      setMessage(`Knowledge graph refreshed: ${result.node_count} nodes and ${result.edge_count} relationships are ready for analysis.`)
      onChanged()
    } catch (error) { setMessage(error.message) } finally { setBusy(false) }
  }

  return <main className="app-shell manager-shell">
    <button className="back-button" onClick={onBack}>← Integration topology</button>
    <header className="workbench-header">
      <div><p className="eyebrow">Prepared artefact import</p><h1>Import legacy mapping workbook</h1><p className="subtitle">Choose an existing interface, upload its prepared legacy Excel mapping sheet, then refresh the knowledge graph.</p></div>
      <button className="refresh-button" onClick={buildGraph} disabled={busy}>Refresh knowledge graph</button>
    </header>
    {message && <div className="notice manager-notice" role="status">{message}</div>}
    <form className="manager-card workbook-card" onSubmit={uploadWorkbook}>
      <p className="eyebrow">Workbook import</p><h2>Load prepared mapping sheet</h2>
      <label>Interface<select value={interfaceId} onChange={(event) => setInterfaceId(event.target.value)} disabled={busy}><option value="">Choose interface</option>{interfaces.map((item) => <option key={item.id} value={item.id}>{item.id} — {item.name}</option>)}</select></label>
      <label>Mapping workbook<input required type="file" accept=".xlsx" onChange={(event) => setWorkbook(event.target.files?.[0] || null)} /></label>
      <small>The workbook must use the standard mapping-sheet tabs and required columns.</small>
      <button className="primary-action" disabled={busy || !interfaceId || !workbook}>Import workbook</button>
    </form>
  </main>
}
