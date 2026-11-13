import {
  DecisionGraph,
  JdmConfigProvider,
  nodeSpecification,
  type NodeSpecification,
} from '@gorules/jdm-editor'
import '@gorules/jdm-editor/dist/style.css'
import { forwardRef, useImperativeHandle, useMemo, useRef } from 'react'
import { EditorErrorBoundary } from './EditorErrorBoundary'
import { createDecisionNodeSpec } from './decisionNodeSpec'
import './JdmEditorAdapter.css'

const IO_NODE_LABELS: Record<string, { from: ReadonlySet<string>; to: string }> = {
  inputNode: { from: new Set(['request', 'Request']), to: 'input' },
  outputNode: { from: new Set(['response', 'Response']), to: 'output' },
}

function relabelSpecification(
  spec: NodeSpecification,
  displayName: string,
  name: string,
) {
  spec.displayName = displayName
  const generateNode = spec.generateNode
  spec.generateNode = (params) => ({
    ...generateNode(params),
    name,
  })
}

relabelSpecification(nodeSpecification.inputNode, 'Input', 'input')
relabelSpecification(nodeSpecification.outputNode, 'Output', 'output')

export type JdmEditorHandle = {
  exportJson: () => Record<string, unknown>
}

type JdmEditorAdapterProps = {
  initialData: Record<string, unknown>
  readOnly: boolean
  ruleKeys?: string[]
  onSave?: (newData: Record<string, unknown>) => void
}

const EMPTY_GRAPH = { nodes: [], edges: [] }

function finiteCoord(value: unknown): number | null {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function withNodePositions(
  data: Record<string, unknown>,
): Record<string, unknown> {
  const nodes = Array.isArray(data.nodes) ? data.nodes : []
  return {
    ...EMPTY_GRAPH,
    ...data,
    nodes: nodes.map((node) => {
      if (!node || typeof node !== 'object') return node
      const item = node as {
        type?: unknown
        name?: unknown
        position?: { x?: unknown; y?: unknown }
      }
      const x = finiteCoord(item.position?.x) ?? 0
      const y = finiteCoord(item.position?.y) ?? 0
      const label =
        typeof item.type === 'string' ? IO_NODE_LABELS[item.type] : undefined
      const name =
        label && typeof item.name === 'string' && label.from.has(item.name)
          ? label.to
          : item.name
      if (item.position?.x === x && item.position?.y === y && item.name === name) {
        return node
      }
      return { ...item, name, position: { x, y } }
    }),
  }
}

export const JdmEditorAdapter = forwardRef<JdmEditorHandle, JdmEditorAdapterProps>(
  function JdmEditorAdapter({ initialData, readOnly, ruleKeys = [] }, ref) {
    const graph = useMemo(() => withNodePositions(initialData), [initialData])
    const graphRef = useRef(graph)
    const decisionSpec = useMemo(
      () => createDecisionNodeSpec(ruleKeys),
      [ruleKeys],
    )
    const components = useMemo(() => [decisionSpec], [decisionSpec])

    useImperativeHandle(ref, () => ({
      exportJson: () => graphRef.current,
    }))

    return (
      <div className="jdm-editor-adapter">
        <EditorErrorBoundary
          fallback={
            <p className="page-status page-status-error">
              Não foi possível desenhar este JDM.
            </p>
          }
        >
          <JdmConfigProvider>
            <DecisionGraph
              defaultValue={graph as never}
              disabled={readOnly}
              components={components}
              onChange={(value) => {
                graphRef.current = value as Record<string, unknown>
              }}
            />
          </JdmConfigProvider>
        </EditorErrorBoundary>
      </div>
    )
  },
)
