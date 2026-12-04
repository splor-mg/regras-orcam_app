import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { ApiError } from '../api'
import { useUI } from '../contexts/UIContext'
import './ConfirmModal.css'

const DESCRIPTION_MAX = 300

type EditIdentityModalProps = {
  title: string
  nameLabel: string
  namePlaceholder: string
  namePattern: RegExp
  nameError: string
  initialName: string
  initialDescription?: string
  descriptionLabel?: string
  descriptionHint?: string
  showDescription?: boolean
  hint?: string
  onCancel: () => void
  onSubmit: (nome: string, descricao: string) => Promise<void>
}

export function EditIdentityModal({
  title,
  nameLabel,
  namePlaceholder,
  namePattern,
  nameError,
  initialName,
  initialDescription = '',
  descriptionLabel = 'Descrição',
  descriptionHint,
  showDescription = true,
  hint,
  onCancel,
  onSubmit,
}: EditIdentityModalProps) {
  const { confirm } = useUI()
  const [name, setName] = useState(initialName)
  const [description, setDescription] = useState(initialDescription)
  const [formError, setFormError] = useState('')
  const [busy, setBusy] = useState(false)
  const confirming = useRef(false)
  const dirty =
    name.trim() !== initialName.trim() ||
    (showDescription && description.trim() !== initialDescription.trim())

  const discard = useCallback(async () => {
    if (busy || confirming.current) return
    if (dirty) {
      confirming.current = true
      const ok = await confirm({
        title: 'Descartar alterações',
        message:
          'Todas as alterações serão perdidas. Deseja voltar mesmo assim?',
        confirmLabel: 'Descartar e voltar',
        tone: 'danger',
      })
      confirming.current = false
      if (!ok) return
    }
    onCancel()
  }, [busy, confirm, dirty, onCancel])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') void discard()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [discard])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const nome = name.trim()
    if (!namePattern.test(nome)) {
      setFormError(nameError)
      return
    }
    setFormError('')
    setBusy(true)
    try {
      await onSubmit(nome, description.trim())
    } catch (error) {
      setBusy(false)
      setFormError(
        error instanceof ApiError ? error.message : 'Não foi possível salvar.',
      )
    }
  }

  return createPortal(
    <div className="modal-root" role="presentation">
      <button
        type="button"
        className="modal-backdrop"
        aria-label="Fechar diálogo"
        disabled={busy}
        onClick={() => void discard()}
      />
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="edit-identity-title"
        aria-busy={busy}
      >
        <h2 id="edit-identity-title">{title}</h2>
        {busy ? (
          <div className="modal-loading" role="status">
            <span className="modal-spinner" aria-hidden="true" />
            <p>Gravando no repositório…</p>
          </div>
        ) : (
          <form onSubmit={(event) => void handleSubmit(event)}>
            <label className="field modal-field">
              {nameLabel}
              <input
                value={name}
                onChange={(event) => setName(event.target.value)}
                placeholder={namePlaceholder}
                required
              />
            </label>
            {hint ? <p className="field-hint">{hint}</p> : null}
            {showDescription ? (
              <label className="field modal-field">
                {descriptionLabel}
                <textarea
                  value={description}
                  onChange={(event) =>
                    setDescription(event.target.value.slice(0, DESCRIPTION_MAX))
                  }
                  maxLength={DESCRIPTION_MAX}
                  rows={3}
                />
                {descriptionHint ? (
                  <span className="field-hint">{descriptionHint}</span>
                ) : null}
              </label>
            ) : null}
            {formError ? <p className="modal-error">{formError}</p> : null}
            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => void discard()}
              >
                Cancelar
              </button>
              <button type="submit" className="btn btn-primary" disabled={!dirty}>
                Salvar
              </button>
            </div>
          </form>
        )}
      </div>
    </div>,
    document.body,
  )
}
