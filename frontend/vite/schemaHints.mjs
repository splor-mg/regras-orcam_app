import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const converterSource = readFileSync(
  join(dirname(fileURLToPath(import.meta.url)), 'schemaVariableType.mjs'),
  'utf8',
).replace(/^export function /m, 'function ')

const INPUT_NODE = `      if (i.type === "inputNode")
        return;`

const INPUT_NODE_SCHEMA = `      if (i.type === "inputNode") {
        const schemaType = schemaVariableType(i.content?.schema);
        if (schemaType && !s?.[i.id]?.[te.InferredOutput]?.equal(schemaType))
          d = !0, s[i.id] ??= {}, s[i.id][te.InferredOutput] = schemaType;
        continue;
      }`

const MISSING_INFER = `      const m = Ce[i.type]?.inferTypes ?? t.find((v) => v.kind === i.type)?.inferTypes;
      if (!m)
        return;`

const MISSING_INFER_CONTINUE = `      const m = Ce[i.type]?.inferTypes ?? t.find((v) => v.kind === i.type)?.inferTypes;
      if (!m)
        continue;`

const STABLE_OUTPUT = `      if (!(m.needsUpdate(i.content, h) || !T.equal(b)) && s?.[i.id]?.[te.InferredOutput])
        return;`

const STABLE_OUTPUT_CONTINUE = `      if (!(m.needsUpdate(i.content, h) || !T.equal(b)) && s?.[i.id]?.[te.InferredOutput])
        continue;`

const GRAPH_CHANGES = `}, gl = ({ decisionGraph: e, customNodes: n }, t) => e.nodes.map((a) => {
  const d = Ce[a.type]?.inferTypes ?? n.find((s) => s.kind === a.type)?.inferTypes;`

const GRAPH_CHANGES_SCHEMA = `}, gl = ({ decisionGraph: e, customNodes: n }, t) => e.nodes.map((a) => {
  if (a.type === "inputNode") {
    const prev = t.decisionGraph.nodes.find((s) => s.id === a.id);
    return (a.content?.schema ?? "") !== (prev?.content?.schema ?? "");
  }
  const d = Ce[a.type]?.inferTypes ?? n.find((s) => s.kind === a.type)?.inferTypes;`

const HELPERS = `function schemaVariableType(raw) {
  const json = schemaToVariableTypeJson(raw);
  if (!json) return null;
  try {
    return fe.fromJson(json);
  } catch {
    return null;
  }
}
${converterSource}
const Ce = {`

const INFERENCE_START = `fl = () => {
  const { stateStore: e } = Me();
  return V(() => {
    if (le())
      return e.subscribe(({ simulate: n, nodeTypes: t, decisionGraph: o }, a) => {`

const INFERENCE_READY = `fl = () => {
  const wasmReady = Nr();
  const { stateStore: e } = Me();
  return V(() => {
    if (wasmReady && le())
      return e.subscribe(({ simulate: n, nodeTypes: t, decisionGraph: o }, a) => {`

const INFER_ONCE = `  }, []), V(() => {
    if (!le())
      return;
    const n = Nd();
    return e.subscribe((t, o) => {
      try {
        const a = Ko(t), d = Ko(o), l = gl(t, o);
        if (ce(a, d) && !l)
          return;
        const s = ml(t, o, n);
        s.isModified && e.setState({ nodeTypes: s.nodeTypes });
      } catch (a) {
        console.error("error occurred during node type inference", a);
      }
    });
  }, []), V(() => {
    if (le())
      return e.subscribe((n, t) => {`

const INFER_ONCE_READY = `  }, [wasmReady]), V(() => {
    if (!(wasmReady && le()))
      return;
    const n = Nd();
    const inferTypes = (t, o) => {
      try {
        const a = Ko(t), d = Ko(o), l = gl(t, o);
        if (t !== o && ce(a, d) && !l)
          return;
        const s = ml(t, o, n);
        s.isModified && e.setState({ nodeTypes: s.nodeTypes });
      } catch (a) {
        console.error("error occurred during node type inference", a);
      }
    };
    inferTypes(e.getState(), e.getState());
    return e.subscribe(inferTypes);
  }, [wasmReady]), V(() => {
    if (wasmReady && le())
      return e.subscribe((n, t) => {`

const TABLE_HOOKS = `Md = ({ id: e, manager: n }) => {
  const t = ue(), o = q(null), a = q(null);`

const TABLE_HOOKS_TYPE = `Md = ({ id: e, manager: n }) => {
  const t = ue(), o = q(null), a = q(null), inputType = at(e);`

const TABLE_PROPS = `      mode: p,
      debug: T,
      onChange: (b) => {`

const TABLE_PROPS_TYPE = `      mode: p,
      debug: T,
      inputVariableType: l ? void 0 : inputType,
      onChange: (b) => {`

function replaceOnce(code, from, to, label) {
  const start = code.indexOf(from)
  if (start < 0) throw new Error(`Trecho do editor não encontrado: ${label}`)
  if (code.indexOf(from, start + from.length) >= 0) {
    throw new Error(`Trecho do editor repetido: ${label}`)
  }
  return code.slice(0, start) + to + code.slice(start + from.length)
}

const GLOBAL_TYPES_END = `          console.error("error occurred while global node types", o);
        }
      });
  }, []), null;`

const GLOBAL_TYPES_END_READY = `          console.error("error occurred while global node types", o);
        }
      });
  }, [wasmReady]), null;`

export function patchSchemaHints(code) {
  if (!code.includes('error occurred during node type inference')) return null
  let next = replaceOnce(code, 'const Ce = {', HELPERS, 'conversão do schema')
  next = replaceOnce(next, INFERENCE_START, INFERENCE_READY, 'início da inferência')
  next = replaceOnce(next, INFER_ONCE, INFER_ONCE_READY, 'inferência inicial')
  next = replaceOnce(next, INPUT_NODE, INPUT_NODE_SCHEMA, 'tipo do input schema')
  next = replaceOnce(next, MISSING_INFER, MISSING_INFER_CONTINUE, 'nó sem inferência')
  next = replaceOnce(next, STABLE_OUTPUT, STABLE_OUTPUT_CONTINUE, 'saída estável')
  next = replaceOnce(next, GRAPH_CHANGES, GRAPH_CHANGES_SCHEMA, 'mudança do schema')
  next = replaceOnce(next, TABLE_HOOKS, TABLE_HOOKS_TYPE, 'tipo da tabela')
  next = replaceOnce(next, TABLE_PROPS, TABLE_PROPS_TYPE, 'hint da tabela')
  next = replaceOnce(next, GLOBAL_TYPES_END, GLOBAL_TYPES_END_READY, 'tipos globais')
  if (!next.includes('function schemaToVariableTypeJson') || !next.includes('inputVariableType: l ? void 0 : inputType')) {
    throw new Error('O hint do input schema não entrou no editor.')
  }
  return next
}
