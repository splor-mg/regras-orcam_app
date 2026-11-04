import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import {
  ApiError,
  assignCategory,
  createCategory,
  deleteCategory,
  updateCategory,
} from '../api'
import { inkOn, normalizeHex } from '../color'
import { useUI } from '../contexts/UIContext'
import type { Categorias, Usuario } from '../types'
import { IconPencil, IconTrash } from './icons'
import { RgbMap } from './RgbMap'
import './CategoryModal.css'
import './ConfirmModal.css'

const NAME_PATTERN = /^[\p{L}\p{N}_][\p{L}\p{N} ._-]{0,39}$/u

type CategoryModalProps = {
  teamName: string
  packageName: string
  version: string
  categorias: Categorias
  ruleName: string
  token: string | null
  user: Usuario | null
  onClose: () => void
  onChanged: () => void
}

export function CategoryModal({
  teamName,
  packageName,
  version,
  categorias,
  ruleName,
  token,
  user,
  onClose,
  onChanged,
}: CategoryModalProps) {
  const { confirm } = useUI()
  const assigned = categorias.categoria_regra[ruleName] ?? ''
  const names = Object.keys(categorias.categoria_cor).sort((a, b) =>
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
          : 'Não foi possível gravar a categoria.',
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
    setCor(categorias.categoria_cor[name] ?? '#F54927')
    setError('')
    setPanel('edit')
  }

  function submitForm() {
    const nextName = nome.trim()
    const nextColor = normalizeHex(cor)
    if (!NAME_PATTERN.test(nextName)) {
      setError(
        'O nome da categoria só pode conter letras, números, espaço, hífen e sublinhado.',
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
          createCategory(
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
        updateCategory(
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
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="category-title">
        <h2 id="category-title">Categoria de {ruleName}</h2>
        {busy ? (
          <div className="modal-loading" role="status">
            <span className="modal-spinner" aria-hidden="true" />
            <p>Gravando no repositório…</p>
          </div>
        ) : panel === 'list' ? (
          <>
            <p>
              Clique em uma categoria para escolhê-la. A escolha só vale depois de
              Selecionar categoria.
            </p>
            <ul className="category-list">
              {assigned || picked === '' ? (
                <li>
                  <button
                    type="button"
                    className={
                      highlight === ''
                        ? 'category-option category-option-current'
                        : 'category-option'
                    }
                    aria-pressed={highlight === ''}
                    onClick={() => setPicked('')}
                  >
                    <span className="category-dot category-dot-empty" />
                    Sem categoria
                  </button>
                </li>
              ) : null}
              {names.map((name) => {
                const color = categorias.categoria_cor[name]
                const selected = name === highlight
                return (
                  <li key={name} className={selected ? 'category-row category-row-current' : 'category-row'}>
                    <button
                      type="button"
                      className="category-option"
                      aria-pressed={selected}
                      onClick={() => setPicked(name)}
                    >
                      <span className="category-dot" style={{ background: color }} />
                      {name}
                    </button>
                    <button
                      type="button"
                      className="category-icon"
                      aria-label={`Editar ${name}`}
                      onClick={() => startEdit(name)}
                    >
                      <IconPencil size={15} />
                    </button>
                    <button
                      type="button"
                      className="category-icon category-icon-danger"
                      aria-label={`Excluir ${name}`}
                      onClick={() => {
                        void (async () => {
                          const ok = await confirm({
                            title: 'Excluir categoria',
                            message: `A categoria "${name}" deixa de existir e as regras deixam de usá-la. Deseja continuar?`,
                            confirmLabel: 'Excluir',
                            tone: 'danger',
                          })
                          if (!ok) return
                          await run(
                            () =>
                              deleteCategory(teamName, packageName, version, name, {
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
              <p>Nenhuma categoria neste pacote.</p>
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
                        assignCategory(
                          teamName,
                          packageName,
                          version,
                          { nome: ruleName, categoria: picked ?? '' },
                          { token, user },
                        ),
                      true,
                    )
                  }
                >
                  Selecionar categoria
                </button>
              ) : (
                <button type="button" className="btn btn-primary" onClick={startCreate}>
                  Criar nova categoria
                </button>
              )}
            </div>
          </>
        ) : (
          <>
            <p>{panel === 'create' ? 'A nova categoria fica disponível para atribuir depois.' : `Editando ${editing}`}</p>
            <label className="field modal-field">
              Nome
              <input
                value={nome}
                onChange={(event) => setNome(event.target.value)}
                placeholder="ex: receita"
              />
            </label>
            <RgbMap value={normalizeHex(cor) ?? cor} onChange={setCor} />
            {panel === 'edit' && categorias.categoria_cor[editing] ? (
              <p>
                Cor atual{' '}
                <span
                  className="category-flag"
                  style={{
                    background: categorias.categoria_cor[editing],
                    color: inkOn(categorias.categoria_cor[editing]),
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
                {panel === 'create' ? 'Criar categoria' : 'Salvar categoria'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>,
    document.body,
  )
}
