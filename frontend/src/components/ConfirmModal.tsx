import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import './ConfirmModal.css'

export type ConfirmTable = {
  columns: string[]
  rows: string[][]
}

export type ConfirmChoice = {
  id: string
  label: string
}

const AVISO_BLOQUEIO = 'AÇÃO NÃO PERMITIDA:'

function ModalError({ text }: { text: string }) {
  if (!text.startsWith(AVISO_BLOQUEIO)) {
    return <p className="modal-error">{text}</p>
  }
  return (
    <p className="modal-error">
      <strong>{AVISO_BLOQUEIO}</strong>
      {text.slice(AVISO_BLOQUEIO.length)}
    </p>
  )
}

type ConfirmModalProps = {
  title: string
  message: string
  confirmLabel?: string
  cancelLabel?: string
  tone?: 'default' | 'danger'
  promptLabel?: string
  promptRequired?: boolean
  promptPlaceholder?: string
  checkboxLabel?: string
  choices?: ConfirmChoice[]
  table?: ConfirmTable
  busy?: boolean
  error?: string
  onConfirm: (result: {
    value: string
    checked: boolean
    choice: string
  }) => void
  onCancel: () => void
}

export function ConfirmModal({
  title,
  message,
  confirmLabel = 'Confirmar',
  cancelLabel = 'Cancelar',
  tone = 'default',
  promptLabel,
  promptRequired = false,
  promptPlaceholder,
  checkboxLabel,
  choices,
  table,
  busy = false,
  error = '',
  onConfirm,
  onCancel,
}: ConfirmModalProps) {
  const [value, setValue] = useState('')
  const [checked, setChecked] = useState(false)
  const [choice, setChoice] = useState('')
  const promptOk = !promptRequired || value.trim().length > 0
  const choiceOk = !choices?.length || choice.length > 0
  const canConfirm = promptOk && choiceOk

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !busy) onCancel()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [busy, onCancel])

  return createPortal(
    <div className="modal-root" role="presentation">
      <button
        type="button"
        className="modal-backdrop"
        aria-label="Fechar diálogo"
        disabled={busy}
        onClick={() => {
          if (!busy) onCancel()
        }}
      />
      <div
        className={table ? 'modal-card modal-card-wide' : 'modal-card'}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
        aria-busy={busy}
      >
        <h2 id="modal-title">{title}</h2>
        {busy ? (
          <div className="modal-loading" role="status">
            <span className="modal-spinner" aria-hidden="true" />
            <p>Gravando no repositório…</p>
          </div>
        ) : (
          <>
            <p>{message}</p>
            {table ? (
              <div className="modal-table-wrap">
                <table className="changelog-table">
                  <thead>
                    <tr>
                      {table.columns.map((column) => (
                        <th key={column}>{column}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {table.rows.map((row, index) => (
                      <tr key={index}>
                        {row.map((cell, cellIndex) => (
                          <td key={`${index}-${cellIndex}`}>{cell}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
            {promptLabel != null ? (
              <label className="field modal-field">
                {promptLabel ? promptLabel : null}
                <textarea
                  value={value}
                  onChange={(event) => setValue(event.target.value)}
                  placeholder={promptPlaceholder}
                  rows={3}
                  required={promptRequired}
                  aria-label={promptLabel || 'Motivo da alteração'}
                />
              </label>
            ) : null}
            {checkboxLabel ? (
              <label className="modal-check">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={(event) => setChecked(event.target.checked)}
                />
                {checkboxLabel}
              </label>
            ) : null}
            {choices?.length ? (
              <fieldset className="modal-choices">
                <legend className="sr-only">Tipo de versão</legend>
                {choices.map((item) => (
                  <label key={item.id} className="modal-check">
                    <input
                      type="radio"
                      name="confirm-choice"
                      value={item.id}
                      checked={choice === item.id}
                      onChange={() => setChoice(item.id)}
                    />
                    {item.label}
                  </label>
                ))}
              </fieldset>
            ) : null}
            {error ? <ModalError text={error} /> : null}
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={onCancel}>
                {cancelLabel}
              </button>
              <button
                type="button"
                className={tone === 'danger' ? 'btn btn-danger' : 'btn btn-primary'}
                disabled={!canConfirm}
                onClick={() =>
                  onConfirm({ value: value.trim(), checked, choice })
                }
              >
                {confirmLabel}
              </button>
            </div>
          </>
        )}
      </div>
    </div>,
    document.body,
  )
}
