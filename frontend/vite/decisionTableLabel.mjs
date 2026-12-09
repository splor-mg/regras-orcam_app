const INPUT_LABEL = `        i === "create" && /* @__PURE__ */ _("div", { style: { marginTop: 12 }, children: [
          /* @__PURE__ */ r(L.Text, { style: { fontSize: 12, display: "block", marginBottom: 2 }, children: "Label" }),
          /* @__PURE__ */ r(
            De,
            {
              ref: I,
              value: h,
              onChange: (C) => g(C.target.value),
              placeholder: "Field label",
              disabled: o
            }
          )
        ] }),
`

const OUTPUT_LABEL = `        d === "create" && /* @__PURE__ */ _("div", { style: { marginTop: 12 }, children: [
          /* @__PURE__ */ r(L.Text, { style: { fontSize: 12, display: "block", marginBottom: 2 }, children: "Label" }),
          /* @__PURE__ */ r(
            De,
            {
              ref: w,
              value: m,
              onChange: (S) => T(S.target.value),
              placeholder: "Field label",
              disabled: e
            }
          )
        ] }),
`

const INPUT_NAME_EDITOR = `      /* @__PURE__ */ r(
        Yt,
        {
          className: B(["span-overflow", "grl-dt-text-primary"]),
          value: t.name,
          onChange: (s) => {
            o.updateColumn("inputs", t.id, { ...t, name: s });
          }
        }
      ),
`

const OUTPUT_NAME_EDITOR = `      /* @__PURE__ */ r(
        Yt,
        {
          className: B(["span-overflow", "grl-dt-text-primary"]),
          value: t.name,
          onChange: (a) => {
            o.updateColumn("outputs", t.id, { ...t, name: a });
          }
        }
      ),
`

const REORDER_LABEL = `      /* @__PURE__ */ r(L.Text, { children: e.name }),
      /* @__PURE__ */ r(L.Text, { type: "secondary", style: { fontSize: 12 }, children: e.field })`

const IMPORT_LABEL = `              /* @__PURE__ */ r(L.Text, { style: { fontSize: 13, lineHeight: "18px" }, children: e.name }),
              e.field && /* @__PURE__ */ r(L.Text, { type: "secondary", style: { fontSize: 11, lineHeight: "14px" }, children: e.field })`

function replaceOnce(code, from, to, label) {
  const start = code.indexOf(from)
  if (start < 0) {
    throw new Error(`Trecho do editor não encontrado: ${label}`)
  }
  if (code.indexOf(from, start + from.length) >= 0) {
    throw new Error(`Trecho do editor repetido: ${label}`)
  }
  return code.slice(0, start) + to + code.slice(start + from.length)
}

export function patchDecisionTableLabel(code) {
  if (!code.includes('placeholder: "Field label"')) return null
  let next = replaceOnce(code, INPUT_LABEL, '', 'label da coluna de entrada')
  next = replaceOnce(next, OUTPUT_LABEL, '', 'label da coluna de saída')
  next = replaceOnce(
    next,
    'i === "create" ? u?.(h || "New field", f ?? "", S()) : n?.(f ?? "", S()), b(!1);',
    'i === "create" ? u?.(f ?? "", f ?? "", S()) : n?.(f ?? "", S()), b(!1);',
    'nome da coluna de entrada',
  )
  next = replaceOnce(
    next,
    'd === "create" ? s?.(m || "Output", b ?? "output", Z()) : t?.(b ?? "", Z()), y(!1);',
    'd === "create" ? s?.(b || "output", b ?? "output", Z()) : t?.(b ?? "", Z()), y(!1);',
    'nome da coluna de saída',
  )
  next = replaceOnce(next, INPUT_NAME_EDITOR, '', 'editor do label de entrada')
  next = replaceOnce(next, OUTPUT_NAME_EDITOR, '', 'editor do label de saída')
  next = replaceOnce(
    next,
    'o.updateColumn("inputs", t.id, { ...t, field: s, fieldType: i });',
    'o.updateColumn("inputs", t.id, { ...t, name: s, field: s, fieldType: i });',
    'atualização do field de entrada',
  )
  next = replaceOnce(
    next,
    'o.updateColumn("outputs", t.id, { ...t, field: a, outputFieldType: d });',
    'o.updateColumn("outputs", t.id, { ...t, name: a, field: a, outputFieldType: d });',
    'atualização do field de saída',
  )
  next = replaceOnce(
    next,
    REORDER_LABEL,
    '      /* @__PURE__ */ r(L.Text, { children: e.field || e.name || "-" })',
    'reordenação de colunas',
  )
  next = replaceOnce(
    next,
    IMPORT_LABEL,
    '              /* @__PURE__ */ r(L.Text, { style: { fontSize: 13, lineHeight: "18px" }, children: e.field || e.name || "-" }),',
    'importação de colunas',
  )
  if (next.includes('placeholder: "Field label"') || next.includes('"New field"')) {
    throw new Error('O label da decision table continuou no editor.')
  }
  return next
}
