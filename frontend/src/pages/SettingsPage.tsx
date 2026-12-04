import { useCallback, useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { ApiError, getAcessos, saveAcessos } from '../api'
import { IconChevron } from '../components/icons'
import { PageHeader, PageShell } from '../components/PageHeader'
import { useAuth } from '../contexts/AuthContext'
import { useFetch } from '../hooks/useFetch'
import { usePermissions } from '../hooks/usePermissions'
import { paths } from '../paths'
import type { EquipeOpcao } from '../types'
import './SettingsPage.css'

export function SettingsPage() {
  const { isAdmin } = usePermissions()
  const { token } = useAuth()
  const navigate = useNavigate()
  const fetcher = useCallback(
    (signal: AbortSignal) => getAcessos({ signal, token }),
    [token],
  )
  const state = useFetch(isAdmin ? '/settings/acessos' : null, fetcher)
  const [edits, setEdits] = useState<Record<number, string[]> | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [messageError, setMessageError] = useState(false)
  const carregadas = state.status === 'ready' ? state.data.linhas : null
  const linhas =
    carregadas?.map((linha) => ({
      ...linha,
      equipes: edits?.[linha.id] ?? linha.equipes,
    })) ?? null

  if (!isAdmin) {
    return <Navigate to={paths.teams} replace />
  }

  const organizacao = state.status === 'ready' ? state.data.organizacao : ''
  const equipesAtivas = state.status === 'ready' ? state.data.equipes_ativas : []
  const dirty = Boolean(
    carregadas?.some((linha) => {
      const escolhidas = edits?.[linha.id]
      return (
        escolhidas !== undefined &&
        JSON.stringify(escolhidas) !== JSON.stringify(linha.equipes)
      )
    }),
  )

  function atualizar(id: number, equipes: string[]) {
    setEdits((atual) => ({ ...atual, [id]: equipes }))
    setMessage('')
  }

  function descartar() {
    setEdits(null)
    setMessage('')
    setMessageError(false)
  }

  function voltar() {
    descartar()
    navigate(-1)
  }

  async function salvar() {
    if (!linhas) return
    setBusy(true)
    setMessage('')
    setMessageError(false)
    try {
      await saveAcessos(linhas, { token })
      setEdits(null)
      setMessage('Acessos atualizados.')
      state.refetch()
    } catch (error) {
      setMessageError(true)
      setMessage(
        error instanceof ApiError
          ? error.message
          : 'Não foi possível gravar os acessos.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <PageShell>
      <PageHeader
        title="Configurações"
        subtitle={
          organizacao ? (
            <>
              Gestão de equipes e seus acessos: configure os acessos de{' '}
              <strong>edição</strong> no sistema dos times da organização{' '}
              {organizacao}
            </>
          ) : (
            'Gestão de equipes e seus acessos.'
          )
        }
        onBack={voltar}
      />
      {state.status === 'loading' || (state.status === 'ready' && linhas === null) ? (
        <p className="page-status">Carregando times…</p>
      ) : null}
      {state.status === 'error' ? (
        <p className="page-status page-status-error">{state.message}</p>
      ) : null}
      {state.status === 'ready' && linhas ? (
        <>
          {linhas.length === 0 ? (
            <p className="page-status">Nenhum time na organização.</p>
          ) : (
            <table className="access-table">
              <thead>
                <tr>
                  <th>Time GitHub</th>
                  <th>Equipes do sistema</th>
                </tr>
              </thead>
              <tbody>
                {linhas.map((linha) => (
                  <tr key={linha.id}>
                    <td>{linha.rotulo}</td>
                    <td>
                      <EquipeMultiSelect
                        options={equipesAtivas}
                        selected={linha.equipes}
                        onChange={(equipes) => atualizar(linha.id, equipes)}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <p className="access-help">
            Se um time tiver permissão de editar mais de uma equipe no sistema,
            selecione as equipes correspondentes. Um time sem equipes
            selecionadas não edita nada. Quem não está em nenhum time só
            visualiza. Times novos entram sem seleção. Time excluído some da
            lista e time renomeado muda de nome.
          </p>
          <div className="access-actions">
            <button
              type="button"
              className="btn btn-danger"
              disabled={!dirty || busy}
              onClick={descartar}
            >
              Cancelar
            </button>
            <button
              type="button"
              className="btn btn-primary"
              disabled={!dirty || busy}
              onClick={() => void salvar()}
            >
              {busy ? 'Salvando…' : 'Salvar'}
            </button>
            {message ? (
              <p className={messageError ? 'page-status page-status-error' : 'page-status'}>
                {message}
              </p>
            ) : null}
          </div>
        </>
      ) : null}
    </PageShell>
  )
}

function EquipeMultiSelect({
  options,
  selected,
  onChange,
}: {
  options: EquipeOpcao[]
  selected: string[]
  onChange: (ids: string[]) => void
}) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const todas = options.length > 0 && selected.length === options.length
  const hint = selected.length
    ? selected
        .map((id) => options.find((item) => item.id === id)?.nome ?? id)
        .join(', ')
    : 'Nenhuma'

  useEffect(() => {
    const fechar = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false)
    }
    window.addEventListener('mousedown', fechar)
    return () => window.removeEventListener('mousedown', fechar)
  }, [])

  function alternar(id: string) {
    if (selected.includes(id)) {
      onChange(selected.filter((item) => item !== id))
      return
    }
    onChange(
      options
        .filter((item) => item.id === id || selected.includes(item.id))
        .map((item) => item.id),
    )
  }

  return (
    <div className="rule-picker" ref={rootRef}>
      <button
        type="button"
        className={
          selected.length ? 'rule-picker-button' : 'rule-picker-button is-empty'
        }
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((atual) => !atual)}
      >
        <span className="rule-picker-hint">{hint}</span>
        <IconChevron size={16} />
      </button>
      {open ? (
        <div className="rule-picker-menu" role="listbox" aria-multiselectable="true">
          <label className="rule-picker-option">
            <input
              type="checkbox"
              checked={todas}
              disabled={options.length === 0}
              onChange={() => onChange(todas ? [] : options.map((item) => item.id))}
            />
            Selecionar todas
          </label>
          {options.map((opcao) => (
            <label key={opcao.id} className="rule-picker-option">
              <input
                type="checkbox"
                checked={selected.includes(opcao.id)}
                onChange={() => alternar(opcao.id)}
              />
              {opcao.nome}
            </label>
          ))}
        </div>
      ) : null}
    </div>
  )
}
