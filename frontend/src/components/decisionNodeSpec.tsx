import {
  GraphNode,
  useDecisionGraphActions,
  useDecisionGraphState,
  type MinimalNodeProps,
  type MinimalNodeSpecification,
  type NodeSpecification,
} from '@gorules/jdm-editor'
import { EditorErrorBoundary } from './EditorErrorBoundary'
import { IconFolder } from './icons'

const DECISION_NODE_COLOR = '#e45a8c'
const DECISION_DOCS_URL =
  'https://gorules.io/docs/user-manual/decision-modeling/decisions'

type DecisionContent = {
  key?: string
  passThrough?: boolean
  inputField?: string | null
  outputPath?: string | null
  executionMode?: 'single' | 'loop'
}

type DecisionNodeViewProps = MinimalNodeProps & {
  specification: MinimalNodeSpecification
  ruleKeys: string[]
}

function stopFlowEvents(event: { stopPropagation: () => void }) {
  event.stopPropagation()
}

function DecisionNodeView({
  id,
  selected,
  specification,
  ruleKeys,
}: DecisionNodeViewProps) {
  const { updateNode } = useDecisionGraphActions()
  const { disabled, name, currentKey } = useDecisionGraphState(
    ({ disabled: isDisabled, decisionGraph }) => {
      const node = (decisionGraph?.nodes ?? []).find((item) => item.id === id)
      const content = (node?.content ?? {}) as DecisionContent
      return {
        disabled: isDisabled,
        name: node?.name ?? 'decision',
        currentKey: content.key ?? '',
      }
    },
  )
  const options =
    currentKey && !ruleKeys.includes(currentKey)
      ? [currentKey, ...ruleKeys]
      : ruleKeys

  return (
    <GraphNode
      id={id}
      specification={specification}
      name={name}
      isSelected={selected}
    >
      <label className="decision-node-field nodrag nopan">
        Regra
        <select
          className="nodrag nopan nowheel"
          disabled={disabled}
          value={currentKey}
          onPointerDown={stopFlowEvents}
          onMouseDown={stopFlowEvents}
          onClick={stopFlowEvents}
          onChange={(event) => {
            event.stopPropagation()
            const key = event.target.value
            updateNode(id, (draft) => {
              const previous =
                draft.content && typeof draft.content === 'object'
                  ? (draft.content as DecisionContent)
                  : {}
              draft.content = {
                passThrough: true,
                inputField: null,
                outputPath: null,
                executionMode: 'single',
                ...previous,
                key,
              }
              return draft
            })
          }}
        >
          <option value="">Selecione uma regra</option>
          {options.map((key) => (
            <option key={key} value={key}>
              {key}
            </option>
          ))}
        </select>
      </label>
    </GraphNode>
  )
}

function DecisionNodeFallback({ name }: { name: string }) {
  return (
    <div className="grl-graph-node" style={{ minWidth: 220, padding: 8 }}>
      {name}
    </div>
  )
}

export function createDecisionNodeSpec(ruleKeys: string[]): NodeSpecification {
  return {
    type: 'decisionNode',
    displayName: 'Decision',
    shortDescription: 'Chama outra regra do pacote',
    documentationUrl: DECISION_DOCS_URL,
    color: DECISION_NODE_COLOR,
    icon: <IconFolder size={16} />,
    generateNode: () => ({
      name: 'decision',
      content: {
        key: '',
        passThrough: true,
        inputField: null,
        outputPath: null,
        executionMode: 'single',
      },
    }),
    renderNode: (props) => (
      <EditorErrorBoundary
        fallback={<DecisionNodeFallback name={props.data?.name || 'decision'} />}
      >
        <DecisionNodeView {...props} ruleKeys={ruleKeys} />
      </EditorErrorBoundary>
    ),
  }
}
