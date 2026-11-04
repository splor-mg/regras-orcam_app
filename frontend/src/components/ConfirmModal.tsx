import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import './ConfirmModal.css'

export type ConfirmTable = {
  columns: string[]
  rows: string[][]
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
  table?: ConfirmTable
  busy?: boolean
  error?: string
  onConfirm: (result: { value: string; checked: boolean }) => void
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
  table,
  busy = false,
  error = '',
  onConfirm,
  onCancel,
}: ConfirmModalProps) {
  const [value, setValue] = useState('')
  const [checked, setChecked] = useState(false)
  const promptOk = !promptRequired || value.trim().length > 0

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
            {promptLabel ? (
              <label className="field modal-field">
                {promptLabel}
                <textarea
                  value={value}
                  onChange={(event) => setValue(event.target.value)}
                  placeholder={promptPlaceholder}
                  rows={3}
                  required={promptRequired}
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
            {error ? <p className="modal-error">{error}</p> : null}
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={onCancel}>
                {cancelLabel}
              </button>
              <button
                type="button"
                className={tone === 'danger' ? 'btn btn-danger' : 'btn btn-primary'}
                disabled={!promptOk}
                onClick={() => onConfirm({ value: value.trim(), checked })}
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
