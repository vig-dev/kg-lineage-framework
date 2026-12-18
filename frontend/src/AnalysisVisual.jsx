import { useMemo } from 'react'
import ReactFlow, { Background, Controls, Handle, MarkerType, Position } from 'reactflow'

function roleForSystem(systemId, participants) {
  return participants.find((participant) => participant.system_id === systemId)?.role || 'target'
}

function FieldNode({ data }) {
  return <div className={`analysis-node ${data.mode}${data.mismatch ? ' mismatch' : ''}${data.selected ? ' selected-field' : ''}`}><Handle type="target" position={Position.Left} /><span className="field-system">{data.systemId} · {data.role}</span><strong>{data.fieldName}</strong>{data.selected && <em>Selected field</em>}<Handle type="source" position={Position.Right} /></div>
}

const nodeTypes = { field: FieldNode }

function modeDetails(analysis, selectedField) {
  if (analysis.kind === 'lineage') {
    const paths = analysis.paths?.length ? analysis.paths : [analysis.values || []]
    const fields = [...new Set([...paths.flat(), selectedField].filter(Boolean))]
    return {
      title: paths.length > 1 ? 'Lineage branches' : 'Lineage path',
      text: paths.length > 1
        ? 'Every documented upstream branch that contributes to the selected field.'
        : 'Fields that contribute to the selected field.',
      color: '#16805f', fields, mismatch: '',
    }
  }
  if (analysis.kind === 'impact') return { title: 'Impact path', text: 'Fields that may be affected by a change.', color: '#bd641c', fields: [selectedField, ...(analysis.values || [])], mismatch: '' }
  return { title: 'RCA path', text: 'The highlighted field is the first expected-versus-actual mismatch.', color: '#b33a3a', fields: analysis.path_values?.map((item) => item.field_id) || [selectedField], mismatch: analysis.path_values?.at(-1)?.field_id || '' }
}

export default function AnalysisVisual({ analysis, selectedField, mappings, interfaceInfo, direction }) {
  const details = useMemo(() => modeDetails(analysis, selectedField), [analysis, selectedField])
  const { nodes, edges } = useMemo(() => {
    const fields = [...new Set(details.fields.filter(Boolean))]
    const roleOrder = direction === 'response'
      ? { target: 0, middleware: 1, source: 2 }
      : { source: 0, middleware: 1, target: 2 }
    const groups = fields.reduce((result, field) => {
      const systemId = field.split('.')[0]
      const role = roleForSystem(systemId, interfaceInfo.participants)
      result[role].push(field)
      return result
    }, { source: [], middleware: [], target: [] })
    const nodeList = Object.entries(groups).flatMap(([role, group]) => group.sort().map((field, index) => {
      const [systemId, ...nameParts] = field.split('.')
      return { id: field, type: 'field', position: { x: 45 + roleOrder[role] * 360, y: 45 + index * 100 }, data: { systemId, fieldName: nameParts.join('.'), role, mode: analysis.kind, mismatch: field === details.mismatch, selected: field === selectedField }, selectable: false }
    }))
    const fieldSet = new Set(fields)
    const edgeList = mappings.filter((mapping) => fieldSet.has(mapping.source) && fieldSet.has(mapping.target)).map((mapping) => ({ id: `visual:${mapping.id}`, source: mapping.source, target: mapping.target, type: 'smoothstep', markerEnd: { type: MarkerType.ArrowClosed, color: details.color }, style: { stroke: details.color, strokeWidth: 2.5 }, animated: analysis.kind !== 'rca', label: mapping.mapping_type === 'direct' ? '' : mapping.mapping_type, labelStyle: { fill: details.color, fontSize: 10, fontWeight: 700 } }))
    return { nodes: nodeList, edges: edgeList }
  }, [analysis.kind, details, direction, interfaceInfo.participants, mappings, selectedField])

  const sourceSystems = interfaceInfo.participants.filter((item) => item.role === 'source').map((item) => item.system_id).join(', ')
  const targetSystems = interfaceInfo.participants.filter((item) => item.role === 'target').map((item) => item.system_id).join(', ')
  const flowDescription = direction === 'response'
    ? `${targetSystems} → ESB → ${sourceSystems}`
    : `${sourceSystems} → ESB → ${targetSystems}`
  const laneLabels = direction === 'response'
    ? ['Target fields', 'ESB transformation layer', 'Source fields']
    : ['Source fields', 'ESB transformation layer', 'Target fields']
  const visualKey = `${analysis.kind}:${selectedField}:${details.fields.join('|')}:${direction}`
  if (analysis.error) return null
  return <section className="analysis-visual"><div className="visual-header"><div><p className="eyebrow">Visual explanation</p><h2>{details.title}</h2><p>{details.text}</p></div><span className={`visual-key ${analysis.kind}`}>{analysis.kind === 'lineage' ? 'Green: upstream' : analysis.kind === 'impact' ? 'Orange: downstream' : 'Red: divergence'}</span></div><div className="interface-context"><span><b>{interfaceInfo.id}</b> · {interfaceInfo.name}</span><span>{interfaceInfo.protocol || 'Protocol not recorded'}</span><span>{direction} flow</span><span>{flowDescription}</span></div><div className="visual-lanes">{laneLabels.map((label) => <span key={label}>{label}</span>)}</div><div className="visual-canvas">{nodes.length ? <ReactFlow key={visualKey} nodes={nodes} edges={edges} nodeTypes={nodeTypes} fitView minZoom={0.4} maxZoom={1.3} nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}><Background gap={20} color="#dce5ef" /><Controls showInteractive={false} /></ReactFlow> : <div className="empty-state">No field path is available to visualise.</div>}</div></section>
}
