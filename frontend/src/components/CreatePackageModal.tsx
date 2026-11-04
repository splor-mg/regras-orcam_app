import { useEffect, useState, type FormEvent } from 'react'
import { createPortal } from 'react-dom'
import { ApiError, createPackage } from '../api'
import { useAuth } from '../contexts/AuthContext'
import './ConfirmModal.css'

const PACKAGE_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/
const DESCRIPTION_MAX = 300

type CreatePackageModalProps = {
  teamName: string
  onCancel: () => void
  onCreated: (nome: string) => void
}

export function CreatePackageModal({
  teamName,
  onCancel,
  onCreated,
}: CreatePackageModalProps) {
  const { token, user } = useAuth()
  const [newName, setNewName] = useState('')
  const [newDescription, setNewDescription] = useState('')
  const [formError, setFormError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !busy) onCancel()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [busy, onCancel])

  async function handleCreate(event: FormEvent) {
    event.preventDefault()
    const nome = newName.trim()
    if (!PACKAGE_NAME_RE.test(nome)) {
      setFormError(
        'O nome só pode conter letras, números, ponto, hífen e sublinhado, e não pode ter barra.',
      )
      return
    }
    setFormError('')
    setBusy(true)
    try {
      const created = await createPackage(
        teamName,
        { nome, descricao: newDescription.trim() },
        { token, user },
      )
      onCreated(created.nome)
    } catch (error) {
      setBusy(false)
      setFormError(
        error instanceof ApiError
          ? error.message
          : 'Não foi possível criar o pacote.',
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
        onClick={() => {
          if (!busy) onCancel()
        }}
      />
      <div
        className="modal-card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="create-package-title"
        aria-busy={busy}
      >
        <h2 id="create-package-title">Criar novo pacote</h2>
        {busy ? (
          <div className="modal-loading" role="status">
            <span className="modal-spinner" aria-hidden="true" />
            <p>Gravando no repositório…</p>
          </div>
        ) : (
          <form onSubmit={(event) => void handleCreate(event)}>
            <label className="field modal-field">
              Nome do pacote
              <input
                value={newName}
                onChange={(event) => setNewName(event.target.value)}
                placeholder="ex: relatorios"
                required
              />
            </label>
            <label className="field modal-field">
              Descrição do pacote
              <textarea
                value={newDescription}
                onChange={(event) =>
                  setNewDescription(event.target.value.slice(0, DESCRIPTION_MAX))
                }
                maxLength={DESCRIPTION_MAX}
                rows={3}
              />
              <span className="field-hint">
                Descreva em poucas palavras o objetivo do pacote e que tipo de
                regras irá conter.
              </span>
            </label>
            {formError ? <p className="modal-error">{formError}</p> : null}
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={onCancel}>
                Cancelar
              </button>
              <button type="submit" className="btn btn-primary">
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
