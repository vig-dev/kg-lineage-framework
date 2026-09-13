import { useCallback, useEffect, useMemo, useState } from 'react'
import 'reactflow/dist/style.css'
import AnalysisVisual from './AnalysisVisual.jsx'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

async function api(path, options) {
  const response = await fetch(`${API_BASE_URL}${path}`, options)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || 'The request could not be completed.')
  return body
}

function fieldParts(field) {
  const [system, ...name] = field.split('.')
  return { system, name: name.join('.') }
}

export default function InterfaceWorkbench({ interfaceInfo, onBack }) {
  const [direction, setDirection] = useState('request')
  const [graph, setGraph] = useState(null)
  const [selectedField, setSelectedField] = useState('')
  const [fieldFilter, setFieldFilter] = useState('')
  const [runId, setRunId] = useState('')
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [analysis, setAnalysis] = useState(null)

  const loadMappings = useCallback(async () => {
    setLoading(true); setMessage('')
    try { setGraph(await api(`/graph/export?interface_id=${encodeURIComponent(interfaceInfo.id)}&direction=${direction}`)) }
    catch (error) { setGraph(null); setMessage(error.message.includes('Build the graph') ? 'The metadata is ready, but the knowledge graph needs refreshing.' : error.message) }
    finally { setLoading(false) }
  }, [direction, interfaceInfo.id])

  useEffect(() => { setAnalysis(null); loadMappings() }, [loadMappings])

  const mappings = useMemo(() => (graph?.edges || []).filter((edge) => edge.rel === 'FIELD_MAPS_TO_FIELD'), [graph])
  const filteredMappings = useMemo(() => {
    const query = fieldFilter.trim().toLowerCase()
    return !query ? mappings : mappings.filter((mapping) => `${mapping.source} ${mapping.target} ${mapping.message_leg || ''}`.toLowerCase().includes(query))
  }, [mappings, fieldFilter])
  const mappingGroups = useMemo(() => filteredMappings.reduce((groups, mapping) => {
    const key = mapping.message_leg || `${direction} mappings`
    groups[key] = [...(groups[key] || []), mapping]
    return groups
  }, {}), [filteredMappings, direction])

  async function rebuildGraph() {
    setLoading(true); setMessage('Refreshing the knowledge graph…')
    try { await api('/graph/build', { method: 'POST' }); await loadMappings(); setMessage('Knowledge graph refreshed from the current metadata.') }
    catch (error) { setMessage(error.message) } finally { setLoading(false) }
  }

  async function runAnalysis(kind) {
    if (!selectedField) { setMessage('Choose a field first.'); return }
    setLoading(true); setMessage(''); setAnalysis(null)
    try {
      const result = await api(`/${kind}/${encodeURIComponent(selectedField)}?interface_id=${encodeURIComponent(interfaceInfo.id)}&direction=${direction}`)
      setAnalysis({ kind, values: kind === 'lineage' ? result.path : result.impacted })
    } catch (error) { setMessage(error.message) } finally { setLoading(false) }
  }

  async function runRca() {
    if (!selectedField) { setMessage('Choose the field where the issue was observed first.'); return }
    if (!runId.trim()) { setMessage('Enter the runtime run ID from the failed message or support log.'); return }
    setLoading(true); setMessage(''); setAnalysis(null)
    try {
      const result = await api('/rca', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ field_id: selectedField, run_id: runId.trim(), interface_id: interfaceInfo.id, direction }) })
      setAnalysis({ kind: 'rca', ...result })
    } catch (error) { setMessage(error.message) } finally { setLoading(false) }
  }

  return <main className="app-shell workbench-shell">
    <button className="back-button" onClick={onBack}>← Integration topology</button>
    <header className="workbench-header"><div><p className="eyebrow">Interface workspace</p><h1>{interfaceInfo.id}: {interfaceInfo.name}</h1><p className="subtitle">Start with a familiar mapping view, then use the knowledge graph only when you need an answer.</p></div><button className="refresh-button" onClick={rebuildGraph} disabled={loading}>Refresh knowledge graph</button></header>
    <section className="interface-summary"><span>{interfaceInfo.protocol || 'Protocol not recorded'}</span>{interfaceInfo.participants.map((participant) => <span key={`${participant.system_id}-${participant.role}`}><b>{participant.system_id}</b> · {participant.role}</span>)}</section>
    <section className="task-bar"><div><p className="eyebrow">1. Choose message direction</p><div className="segmented"><button className={direction === 'request' ? 'active' : ''} onClick={() => setDirection('request')}>Request</button><button className={direction === 'response' ? 'active' : ''} onClick={() => setDirection('response')}>Response</button></div></div><label><span className="eyebrow">2. Find a field</span><input value={fieldFilter} onChange={(event) => setFieldFilter(event.target.value)} placeholder="Search mapping fields" /></label></section>
    {message && <div className="notice workbench-notice">{message}</div>}
    {analysis && <AnalysisVisual analysis={analysis} selectedField={selectedField} mappings={mappings} interfaceInfo={interfaceInfo} direction={direction} />}
    <section className="workbench-grid"><div className="mapping-area"><div className="section-heading"><div><p className="eyebrow">{direction} mappings</p><h2>Field mapping browser</h2></div><span>{mappings.length} mappings</span></div>{loading && !graph ? <div className="empty-state">Loading interface metadata…</div> : filteredMappings.length ? <div className="mapping-browser">{Object.entries(mappingGroups).map(([leg, items]) => <section className="mapping-group" key={leg}><h3>{leg}</h3>{items.map((mapping) => <MappingCard key={mapping.id} mapping={mapping} selectedField={selectedField} onSelect={setSelectedField} />)}</section>)}</div> : <div className="empty-state">No {direction} mappings are available for this interface.</div>}</div><aside className="analysis-panel"><p className="eyebrow">3. Analyse selected field</p><h2>{selectedField || 'Choose a field'}</h2><p>Click any source or target field in the mapping browser, then choose the task you need.</p><button className="task-button lineage" onClick={() => runAnalysis('lineage')} disabled={!selectedField || loading}>Trace lineage</button><button className="task-button impact" onClick={() => runAnalysis('impact')} disabled={!selectedField || loading}>Assess change impact</button><div className="rca-task"><p className="eyebrow">Investigate a failed run</p><label>Runtime run ID<input value={runId} onChange={(event) => setRunId(event.target.value)} placeholder="e.g. telecom-run-001" /></label><button className="task-button rca" onClick={runRca} disabled={!selectedField || !runId.trim() || loading}>Investigate failed run</button></div>{analysis?.kind !== 'rca' && analysis && <PathResult result={analysis} />}{analysis?.kind === 'rca' && <RcaResult result={analysis} />}</aside></section>
  </main>
}

function MappingCard({ mapping, selectedField, onSelect }) {
  const source = fieldParts(mapping.source); const target = fieldParts(mapping.target)
  const isSelected = selectedField === mapping.source || selectedField === mapping.target
  return <article className={`mapping-card ${isSelected ? 'selected-row' : ''}`}><button onClick={() => onSelect(mapping.source)}><span>{source.system}</span><b>{source.name}</b><small>{mapping.source_mandatory ? 'Required' : 'Optional'}</small></button><div className="mapping-arrow"><i>→</i><small>{mapping.mapping_type}</small></div><button onClick={() => onSelect(mapping.target)}><span>{target.system}</span><b>{target.name}</b><small>{mapping.target_mandatory ? 'Required' : 'Optional'}</small></button></article>
}

function PathResult({ result }) {
  return <div className={`analysis-result ${result.kind}`}><b>{result.kind === 'lineage' ? 'Upstream lineage' : 'Downstream impact'}</b>{result.values?.length ? <ol>{result.values.map((value) => <li key={value}>{value}</li>)}</ol> : <p>No related fields were found in this direction.</p>}</div>
}

function RcaResult({ result }) {
  const mismatch = result.path_values?.at(-1)
  return <div className="analysis-result rca-result"><b>{result.divergence_at ? 'Mismatch found' : 'No downstream mismatch found'}</b>{mismatch && <dl><dt>Observed at</dt><dd>{mismatch.field_id}</dd><dt>Expected value</dt><dd>{String(mismatch.expected)}</dd><dt>Actual value</dt><dd>{String(mismatch.actual)}</dd></dl>}{result.divergence_at && <><p>The divergence is associated with <b>{result.divergence_at}</b>.</p>{result.rule && <div className="rule-context"><b>Related rule</b><span>{result.rule.name || result.rule.id}</span><small>{result.rule.action_expr || result.rule.condition_expr}</small></div>}</>}</div>
}
