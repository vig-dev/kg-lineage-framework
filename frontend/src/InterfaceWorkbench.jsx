import { useCallback, useEffect, useMemo, useState } from 'react'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

async function api(path, options) {
  const response = await fetch(`${API_BASE_URL}${path}`, options)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'The request could not be completed.')
  return body
}

export default function InterfaceWorkbench({ interfaceInfo, onBack }) {
  const [direction, setDirection] = useState('request')
  const [graph, setGraph] = useState(null)
  const [selectedField, setSelectedField] = useState('')
  const [fieldFilter, setFieldFilter] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [analysis, setAnalysis] = useState(null)

  const loadMappings = useCallback(async () => {
    setLoading(true); setMessage('')
    try {
      const result = await api(`/graph/export?interface_id=${encodeURIComponent(interfaceInfo.id)}&direction=${direction}`)
      setGraph(result)
    } catch (error) {
      setGraph(null)
      setMessage(error.message.includes('Build the graph') ? 'The metadata is ready, but the knowledge graph needs refreshing.' : error.message)
    } finally { setLoading(false) }
  }, [direction, interfaceInfo.id])

  useEffect(() => { loadMappings() }, [loadMappings])

  const mappings = useMemo(() => (graph?.edges || []).filter((edge) => edge.rel === 'FIELD_MAPS_TO_FIELD'), [graph])
  const fields = useMemo(() => [...new Set(mappings.flatMap((mapping) => [mapping.source, mapping.target]))].sort(), [mappings])
  const filteredMappings = useMemo(() => {
    const query = fieldFilter.trim().toLowerCase()
    return !query ? mappings : mappings.filter((mapping) => `${mapping.source} ${mapping.target} ${mapping.message_leg || ''}`.toLowerCase().includes(query))
  }, [mappings, fieldFilter])

  async function rebuildGraph() {
    setLoading(true); setMessage('Refreshing the knowledge graph…')
    try {
      await api('/graph/build', { method: 'POST' })
      await loadMappings()
      setMessage('Knowledge graph refreshed from the current metadata.')
    } catch (error) { setMessage(error.message) } finally { setLoading(false) }
  }

  async function runAnalysis(kind) {
    if (!selectedField) { setMessage('Choose a field first.'); return }
    setLoading(true); setMessage(''); setAnalysis(null)
    try {
      const path = `/${kind}/${encodeURIComponent(selectedField)}?interface_id=${encodeURIComponent(interfaceInfo.id)}&direction=${direction}`
      const result = await api(path)
      const values = kind === 'lineage' ? result.path : result.impacted
      setAnalysis({ kind, values: values || [] })
    } catch (error) { setMessage(error.message) } finally { setLoading(false) }
  }

  return <main className="app-shell workbench-shell">
    <button className="back-button" onClick={onBack}>← Integration topology</button>
    <header className="workbench-header"><div><p className="eyebrow">Interface workspace</p><h1>{interfaceInfo.id}: {interfaceInfo.name}</h1><p className="subtitle">Use familiar mapping-sheet concepts to understand this interface. The knowledge graph works in the background.</p></div><button className="refresh-button" onClick={rebuildGraph} disabled={loading}>Refresh knowledge graph</button></header>
    <section className="interface-summary"><span>{interfaceInfo.protocol || 'Protocol not recorded'}</span>{interfaceInfo.participants.map((participant) => <span key={`${participant.system_id}-${participant.role}`}><b>{participant.system_id}</b> · {participant.role}</span>)}</section>
    <section className="task-bar"><div><p className="eyebrow">1. Choose message direction</p><div className="segmented"><button className={direction === 'request' ? 'active' : ''} onClick={() => setDirection('request')}>Request</button><button className={direction === 'response' ? 'active' : ''} onClick={() => setDirection('response')}>Response</button></div></div><label><span className="eyebrow">2. Find a field</span><input value={fieldFilter} onChange={(event) => setFieldFilter(event.target.value)} placeholder="Search mapping fields" /></label></section>
    {message && <div className="notice workbench-notice">{message}</div>}
    <section className="workbench-grid"><div className="mapping-area"><div className="section-heading"><div><p className="eyebrow">{direction} mappings</p><h2>Mapping sheet view</h2></div><span>{mappings.length} mappings</span></div>{loading && !graph ? <div className="empty-state">Loading interface metadata…</div> : filteredMappings.length ? <div className="mapping-table-wrap"><table><thead><tr><th>Source</th><th>Target</th><th>Mapping detail</th><th>Required</th></tr></thead><tbody>{filteredMappings.map((mapping) => <tr key={mapping.id} className={selectedField === mapping.source || selectedField === mapping.target ? 'selected-row' : ''}><td><button className="field-link" onClick={() => setSelectedField(mapping.source)}>{mapping.source}</button></td><td><button className="field-link" onClick={() => setSelectedField(mapping.target)}>{mapping.target}</button></td><td><span className="mapping-type">{mapping.mapping_type}</span><small>{mapping.message_leg}</small></td><td><small>Source: {mapping.source_mandatory ? 'Yes' : 'No'}<br />Target: {mapping.target_mandatory ? 'Yes' : 'No'}</small></td></tr>)}</tbody></table></div> : <div className="empty-state">No {direction} mappings are available for this interface.</div>}</div><aside className="analysis-panel"><p className="eyebrow">3. Analyse selected field</p><h2>{selectedField || 'Choose a field'}</h2><p>Select a source or target field from the mapping sheet, then choose the task you need.</p><button className="task-button lineage" onClick={() => runAnalysis('lineage')} disabled={!selectedField || loading}>Trace lineage</button><button className="task-button impact" onClick={() => runAnalysis('impact')} disabled={!selectedField || loading}>Assess change impact</button>{analysis && <div className={`analysis-result ${analysis.kind}`}><b>{analysis.kind === 'lineage' ? 'Upstream lineage' : 'Downstream impact'}</b>{analysis.values.length ? <ol>{analysis.values.map((value) => <li key={value}>{value}</li>)}</ol> : <p>No related fields were found in this direction.</p>}</div>}<p className="support-note">For a runtime issue, RCA will be added here as “Investigate a failed run” with a run-ID prompt.</p></aside></section>
  </main>
}
