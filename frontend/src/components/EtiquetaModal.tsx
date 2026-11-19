import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  ApiError,
  assignEtiqueta,
  createEtiqueta,
  deleteEtiqueta,
  updateEtiqueta,
} from '../api'
import { inkOn, normalizeHex } from '../color'
import { useUI } from '../contexts/UIContext'
import type { Etiquetas, Usuario } from '../types'
import { IconPencil, IconTrash } from './icons'
import { RgbMap } from './RgbMap'
import './EtiquetaModal.css'
import './ConfirmModal.css'

const NAME_PATTERN = /^[\p{L}\p{N}_][\p{L}\p{N} ._-]{0,39}$/u

type EtiquetaModalProps = {
  teamName: string
  packageName: string
  version: string
  etiquetas: Etiquetas
  ruleName: string
  token: string | null
  user: Usuario | null
  onClose: () => void
  onChanged: () => void
}

export function EtiquetaModal({
  teamName,
  packageName,
  version,
  etiquetas,
  ruleName,
  token,
  user,
  onClose,
  onChanged,
}: EtiquetaModalProps) {
  const { confirm } = useUI()
  const assigned = etiquetas.etiqueta_regra[ruleName] ?? ''
  const names = Object.keys(etiquetas.etiqueta_cor).sort((a, b) =>
    a.localeCompare(b, 'pt'),
  )
  const [panel, setPanel] = useState<'list' | 'create' | 'edit'>('list')
  const [editing, setEditing] = useState('')
  const [nome, setNome] = useState('')
  const [cor, setCor] = useState('#F54927')
  const [picked, setPicked] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const highlight = picked ?? assigned
  const selecting = picked !== null && picked !== assigned

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape' && !busy) onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [busy, onClose])

  async function run(action: () => Promise<void>, closeAfter: boolean) {
    setBusy(true)
    setError('')
    try {
      await action()
      onChanged()
      if (closeAfter) onClose()
      else {
        setPicked(null)
        setPanel('list')
      }
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : 'Não foi possível gravar a etiqueta.',
      )
    } finally {
      setBusy(false)
    }
  }

  function startCreate() {
    setNome('')
    setCor('#F54927')
    setError('')
    setPanel('create')
  }

  function startEdit(name: string) {
    setEditing(name)
    setNome(name)
    setCor(etiquetas.etiqueta_cor[name] ?? '#F54927')
    setError('')
    setPanel('edit')
  }

  function submitForm() {
    const nextName = nome.trim()
    const nextColor = normalizeHex(cor)
    if (!NAME_PATTERN.test(nextName)) {
      setError(
        'O nome da etiqueta só pode conter letras, números, espaço, hífen e sublinhado.',
      )
      return
    }
    if (!nextColor) {
      setError('Informe uma cor no formato #RRGGBB.')
      return
    }
    if (panel === 'create') {
      void run(
        () =>
          createEtiqueta(
            teamName,
            packageName,
            version,
            { nome: nextName, cor: nextColor },
            { token, user },
          ),
        false,
      )
      return
    }
    void run(
      () =>
        updateEtiqueta(
          teamName,
          packageName,
          version,
          { nome: editing, novo_nome: nextName, cor: nextColor },
          { token, user },
        ),
      false,
    )
  }

  return createPortal(
    <div className="modal-root" role="presentation">
      <button
        type="button"
        className="modal-backdrop"
        aria-label="Fechar diálogo"
        disabled={busy}
        onClick={() => {
          if (!busy) onClose()
        }}
      />
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="etiqueta-title">
        <h2 id="etiqueta-title">Etiqueta de {ruleName}</h2>
        {busy ? (
          <div className="modal-loading" role="status">
            <span className="modal-spinner" aria-hidden="true" />
            <p>Gravando no repositório…</p>
          </div>
        ) : panel === 'list' ? (
          <>
            <p>
              Clique em uma etiqueta para escolhê-la. A escolha só vale depois de
              Selecionar etiqueta.
            </p>
            <ul className="etiqueta-list">
              {assigned || picked === '' ? (
                <li>
                  <button
                    type="button"
                    className={
                      highlight === ''
                        ? 'etiqueta-option etiqueta-option-current'
                        : 'etiqueta-option'
                    }
                    aria-pressed={highlight === ''}
                    onClick={() => setPicked('')}
                  >
                    <span className="etiqueta-dot etiqueta-dot-empty" />
                    Sem etiqueta
                  </button>
                </li>
              ) : null}
              {names.map((name) => {
                const color = etiquetas.etiqueta_cor[name]
                const selected = name === highlight
                return (
                  <li key={name} className={selected ? 'etiqueta-row etiqueta-row-current' : 'etiqueta-row'}>
                    <button
                      type="button"
                      className="etiqueta-option"
                      aria-pressed={selected}
                      onClick={() => setPicked(name)}
                    >
                      <span className="etiqueta-dot" style={{ background: color }} />
                      {name}
                    </button>
                    <button
                      type="button"
                      className="etiqueta-icon"
                      aria-label={`Editar ${name}`}
                      onClick={() => startEdit(name)}
                    >
                      <IconPencil size={15} />
                    </button>
                    <button
                      type="button"
                      className="etiqueta-icon etiqueta-icon-danger"
                      aria-label={`Excluir ${name}`}
                      onClick={() => {
                        void (async () => {
                          const ok = await confirm({
                            title: 'Excluir etiqueta',
                            message: `A etiqueta "${name}" deixa de existir e as regras deixam de usá-la. Deseja continuar?`,
                            confirmLabel: 'Excluir',
                            tone: 'danger',
                          })
                          if (!ok) return
                          await run(
                            () =>
                              deleteEtiqueta(teamName, packageName, version, name, {
                                token,
                                user,
                              }),
                            false,
                          )
                        })()
                      }}
                    >
                      <IconTrash size={15} />
                    </button>
                  </li>
                )
              })}
            </ul>
            {names.length === 0 ? (
              <p>Nenhuma etiqueta neste pacote.</p>
            ) : null}
            {error ? <p className="modal-error">{error}</p> : null}
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={onClose}>
                Fechar
              </button>
              {selecting ? (
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() =>
                    void run(
                      () =>
                        assignEtiqueta(
                          teamName,
                          packageName,
                          version,
                          { nome: ruleName, etiqueta: picked ?? '' },
                          { token, user },
                        ),
                      true,
                    )
                  }
                >
                  Selecionar etiqueta
                </button>
              ) : (
                <button type="button" className="btn btn-primary" onClick={startCreate}>
                  Criar nova etiqueta
                </button>
              )}
            </div>
          </>
        ) : (
          <>
            <p>{panel === 'create' ? 'A nova etiqueta fica disponível para atribuir depois.' : `Editando ${editing}`}</p>
            <label className="field modal-field">
              Nome
              <input
                value={nome}
                onChange={(event) => setNome(event.target.value)}
                placeholder="ex: receita"
              />
            </label>
            <RgbMap value={normalizeHex(cor) ?? cor} onChange={setCor} />
            {panel === 'edit' && etiquetas.etiqueta_cor[editing] ? (
              <p>
                Cor atual{' '}
                <span
                  className="etiqueta-flag"
                  style={{
                    background: etiquetas.etiqueta_cor[editing],
                    color: inkOn(etiquetas.etiqueta_cor[editing]),
                  }}
                >
                  {editing}
                </span>
              </p>
            ) : null}
            {error ? <p className="modal-error">{error}</p> : null}
            <div className="modal-actions">
              <button type="button" className="btn btn-ghost" onClick={() => setPanel('list')}>
                Voltar
              </button>
              <button type="button" className="btn btn-primary" onClick={submitForm}>
                {panel === 'create' ? 'Criar etiqueta' : 'Salvar etiqueta'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>,
    document.body,
  )
}
