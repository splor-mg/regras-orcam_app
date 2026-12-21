import { useEffect, useRef } from 'react'
import {
  HIGHLIGHTS,
  sanitizarNotas,
  textoVisivelNotas,
  type HighlightId,
} from '../notas'
import './RuleNotes.css'

type RuleNotesProps = {
  value: string
  readOnly: boolean
  onChange?: (value: string) => void
}

function aplicarComando(comando: string) {
  document.execCommand(comando, false)
}

function aplicarDestaque(classe: HighlightId | '') {
  const highlight = HIGHLIGHTS.find((item) => item.id === classe)
  document.execCommand('styleWithCSS', false, 'true')
  document.execCommand(
    'hiliteColor',
    false,
    highlight ? highlight.color : 'transparent',
  )
}

export function RuleNotes({ value, readOnly, onChange }: RuleNotesProps) {
  const editorRef = useRef<HTMLDivElement>(null)
  const html = sanitizarNotas(value)
  const vazio = textoVisivelNotas(value) === ''

  useEffect(() => {
    const editor = editorRef.current
    if (!editor || readOnly) return
    if (document.activeElement === editor) return
    if (sanitizarNotas(editor.innerHTML) !== html) {
      editor.innerHTML = html
    }
  }, [html, readOnly])

  function emitir() {
    const editor = editorRef.current
    if (!editor || !onChange) return
    onChange(editor.innerHTML)
  }

  function comando(acao: () => void) {
    const editor = editorRef.current
    if (!editor) return
    editor.focus()
    acao()
    emitir()
  }

  if (readOnly && !html) return null

  return (
    <section className="rule-notes" aria-labelledby="rule-notes-title">
      <div className="rule-notes-header">
        <h2 id="rule-notes-title">Anotações</h2>
        {readOnly ? null : (
          <p className="rule-notes-hint">
            Contexto legal, explicações e observações sobre a regra.
          </p>
        )}
      </div>
      {readOnly ? (
        <div
          className="rule-notes-view"
          dangerouslySetInnerHTML={{ __html: html }}
        />
      ) : (
        <div className="rule-notes-editor">
          <div className="rule-notes-toolbar" role="toolbar" aria-label="Formatação">
            <button
              type="button"
              className="rule-notes-tool"
              aria-label="Negrito"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => comando(() => aplicarComando('bold'))}
            >
              <strong>N</strong>
            </button>
            <button
              type="button"
              className="rule-notes-tool"
              aria-label="Itálico"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => comando(() => aplicarComando('italic'))}
            >
              <em>I</em>
            </button>
            <button
              type="button"
              className="rule-notes-tool"
              aria-label="Sublinhado"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => comando(() => aplicarComando('underline'))}
            >
              <span className="rule-notes-underline">S</span>
            </button>
            <span className="rule-notes-toolbar-sep" aria-hidden="true" />
            {HIGHLIGHTS.map((item) => (
              <button
                key={item.id}
                type="button"
                className="rule-notes-swatch"
                style={{ background: item.color }}
                aria-label={`Destacar em ${item.label.toLowerCase()}`}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => comando(() => aplicarDestaque(item.id))}
              />
            ))}
            <button
              type="button"
              className="rule-notes-tool"
              aria-label="Remover destaque"
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => comando(() => aplicarDestaque(''))}
            >
              ×
            </button>
          </div>
          <div
            ref={editorRef}
            className={
              vazio ? 'rule-notes-input is-empty' : 'rule-notes-input'
            }
            contentEditable
            role="textbox"
            aria-multiline="true"
            aria-label="Anotações"
            data-placeholder="Escreva anotações sobre a regra"
            onInput={emitir}
            onBlur={emitir}
            suppressContentEditableWarning
          />
        </div>
      )}
    </section>
  )
}
