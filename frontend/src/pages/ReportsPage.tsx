import { useQuery } from '@tanstack/react-query'
import { useCallback, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router'
import {
  ApiError,
  generateReportPdf,
  getPackageVersions,
  getPackages,
  getRulesByVersion,
  getTeams,
} from '../api'
import { PageHeader, PageShell } from '../components/PageHeader'
import { IconChevron, IconReport } from '../components/icons'
import { useAuth } from '../contexts/AuthContext'
import { paths, returnLocationFrom, type ReturnLocation } from '../paths'
import { catalogKeys } from '../query/catalog'
import type { Regra } from '../types'

const MENSAGEM_SEM_REGRA =
  'Nenhuma regra selecionada. Selecione uma ou mais regras para gerar o pdf'
const MENSAGEM_EQUIPES = 'Não foi possível carregar as equipes.'
const MENSAGEM_SERVIDOR =
  'Não foi possível falar com o servidor para gerar o relatório.'
const ANO_INICIAL = 2002

function anosDoFiltro(hoje = new Date()) {
  const atual = hoje.getFullYear()
  const anos: number[] = []
  for (let ano = atual; ano >= ANO_INICIAL; ano -= 1) anos.push(ano)
  return anos
}

function explicacaoDoRelatorio(error: unknown) {
  if (error instanceof ApiError && error.message.trim()) {
    return error.message
  }
  if (error instanceof TypeError) {
    return MENSAGEM_SERVIDOR
  }
  return 'Não foi possível gerar o relatório.'
}

function RulePicker({
  rules,
  selected,
  onChange,
}: {
  rules: Regra[]
  selected: string[]
  onChange: (nomes: string[]) => void
}) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLDivElement>(null)
  const ordenadas = [...rules].sort((a, b) => a.nome.localeCompare(b.nome, 'pt'))
  const nomes = ordenadas.map((rule) => rule.nome)
  const escolhidas = nomes.filter((nome) => selected.includes(nome))
  const todas = nomes.length > 0 && escolhidas.length === nomes.length
  const hint = todas
    ? 'Todas as regras do pacote'
    : escolhidas.length
      ? escolhidas.join(', ')
      : 'Selecionar regra...'

  useEffect(() => {
    const fechar = (event: MouseEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    window.addEventListener('mousedown', fechar)
    return () => window.removeEventListener('mousedown', fechar)
  }, [])

  function alternar(nome: string) {
    if (escolhidas.includes(nome)) {
      onChange(escolhidas.filter((item) => item !== nome))
      return
    }
    onChange(nomes.filter((item) => item === nome || escolhidas.includes(item)))
  }

  return (
    <div className="rule-picker" ref={rootRef}>
      <button
        type="button"
        className={
          escolhidas.length
            ? 'rule-picker-button'
            : 'rule-picker-button is-empty'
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
              disabled={nomes.length === 0}
              onChange={() => onChange(todas ? [] : nomes)}
            />
            Selecionar Todas
          </label>
          {ordenadas.map((rule) => (
            <label key={rule.nome} className="rule-picker-option">
              <input
                type="checkbox"
                checked={escolhidas.includes(rule.nome)}
                onChange={() => alternar(rule.nome)}
              />
              {rule.nome}
            </label>
          ))}
        </div>
      ) : null}
    </div>
  )
}

export function ReportsPage() {
  const [params, setParams] = useSearchParams()
  const navigate = useNavigate()
  const location = useLocation()
  const origemRef = useRef<ReturnLocation | null>(returnLocationFrom(location.state))
  const stateRef = useRef(location.state)
  const { token } = useAuth()
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [messageError, setMessageError] = useState(false)

  const teamName = params.get('team') ?? ''
  const packageName = params.get('package') ?? ''
  const version = params.get('version') ?? ''
  const selectedRules = params.getAll('rule')
  const anos = anosDoFiltro()
  const yearParam = params.get('year') ?? ''
  const year = anos.some((ano) => String(ano) === yearParam) ? yearParam : ''

  const update = useCallback(
    (patch: Record<string, string | undefined>) => {
      const next = new URLSearchParams(params)
      for (const [key, value] of Object.entries(patch)) {
        if (value) next.set(key, value)
        else next.delete(key)
      }
      next.delete('rule')
      setParams(next, { replace: true, state: stateRef.current })
    },
    [params, setParams],
  )

  const setYear = useCallback(
    (valor: string) => {
      const next = new URLSearchParams(params)
      if (valor) next.set('year', valor)
      else next.delete('year')
      setMessage('')
      setMessageError(false)
      setParams(next, { replace: true, state: stateRef.current })
    },
    [params, setParams],
  )

  const setSelectedRules = useCallback(
    (nomes: string[]) => {
      const next = new URLSearchParams(params)
      next.delete('rule')
      for (const nome of nomes) next.append('rule', nome)
      setMessage('')
      setMessageError(false)
      setParams(next, { replace: true, state: stateRef.current })
    },
    [params, setParams],
  )

  const teamsQuery = useQuery({
    queryKey: catalogKeys.teams(token),
    queryFn: ({ signal }) => getTeams({ signal, token }),
  })
  const packagesQuery = useQuery({
    queryKey: catalogKeys.packages(token, teamName),
    queryFn: ({ signal }) => getPackages(teamName, { signal, token }),
    enabled: Boolean(teamName),
  })
  const versionsQuery = useQuery({
    queryKey: catalogKeys.versions(token, teamName, packageName),
    queryFn: ({ signal }) =>
      getPackageVersions(teamName, packageName, { signal, token }),
    enabled: Boolean(teamName && packageName),
  })
  const rulesQuery = useQuery({
    queryKey: catalogKeys.rules(token, teamName, packageName, version, 'active'),
    queryFn: ({ signal }) =>
      getRulesByVersion(teamName, packageName, version, { signal, token }),
    enabled: Boolean(teamName && packageName && version),
  })

  const teams = (teamsQuery.data ?? []).filter((team) => team.ativa)
  const packages = teamName
    ? (packagesQuery.data ?? []).filter((item) => item.ativa)
    : []
  const selectedPackage = (packagesQuery.data ?? []).find(
    (item) => item.nome === packageName,
  )
  const packageInactive = selectedPackage?.ativa === false
  const versions =
    teamName && packageName && !packageInactive ? (versionsQuery.data ?? []) : []
  const rules = (rulesQuery.data ?? []).filter((rule) => rule.ativa)
  const rulesLoaded = Boolean(teamName && packageName && version) && rulesQuery.isFetched
  const feedback = message || (teamsQuery.isError ? MENSAGEM_EQUIPES : '')
  const feedbackError = message ? messageError : teamsQuery.isError

  async function handleGenerate() {
    if (packageInactive) {
      setMessageError(true)
      setMessage('Não é possível gerar relatório de um pacote inativo.')
      return
    }
    const escolhidas = [...rules]
      .sort((a, b) => a.nome.localeCompare(b.nome, 'pt'))
      .map((rule) => rule.nome)
      .filter((nome) => selectedRules.includes(nome))
    if (!escolhidas.length) {
      setMessageError(true)
      setMessage(MENSAGEM_SEM_REGRA)
      return
    }
    const todas = escolhidas.length === rules.length
    setBusy(true)
    setMessage('')
    setMessageError(false)
    try {
      await generateReportPdf(
        {
          teamName,
          packageName,
          version,
          ruleNames: todas ? undefined : escolhidas,
          year: year ? Number(year) : undefined,
        },
        { token },
      )
      setMessageError(false)
      setMessage('O relatório foi baixado.')
    } catch (error) {
      setMessageError(true)
      setMessage(explicacaoDoRelatorio(error))
    } finally {
      setBusy(false)
    }
  }

  function voltar() {
    const origem = origemRef.current ?? returnLocationFrom(location.state)
    if (origem) {
      navigate(
        { pathname: origem.pathname, search: origem.search },
        { replace: true, state: origem.state },
      )
      return
    }
    const indice = (window.history.state as { idx?: number } | null)?.idx
    if (typeof indice === 'number' && indice > 0) {
      navigate(-1)
      return
    }
    navigate(
      packageName && version
        ? paths.rules(teamName, packageName, version)
        : teamName
          ? paths.team(teamName)
          : paths.teams,
    )
  }

  return (
    <PageShell>
      <PageHeader
        title="Relatórios"
        subtitle="Selecione o pacote, a versão, as regras e, se quiser, o ano."
        onBack={voltar}
      />

      <form className="report-form" onSubmit={(event) => event.preventDefault()}>
        <label className="field">
          Equipe
          <select
            value={teamName}
            onChange={(event) =>
              update({
                team: event.target.value || undefined,
                package: undefined,
                version: undefined,
                rule: undefined,
              })
            }
          >
            <option value="">Selecione</option>
            {teams.map((team) => (
              <option key={team.nome} value={team.nome}>
                {team.nome}
              </option>
            ))}
          </select>
        </label>

        {teamName ? (
          <label className="field">
            Pacote
            <select
              value={packageName}
              onChange={(event) =>
                update({
                  package: event.target.value || undefined,
                  version: undefined,
                  rule: undefined,
                })
              }
            >
              <option value="">Selecione</option>
              {packages.map((pkg) => (
                <option key={pkg.nome} value={pkg.nome}>
                  {pkg.nome}
                </option>
              ))}
              {packageInactive && selectedPackage ? (
                <option value={selectedPackage.nome} disabled>
                  {selectedPackage.nome} (inativo)
                </option>
              ) : null}
            </select>
          </label>
        ) : null}

        {packageInactive ? (
          <p className="page-status">
            Este pacote está inativo. Relatórios só podem ser gerados depois
            que ele for reativado.
          </p>
        ) : null}

        {packageName && !packageInactive ? (
          <label className="field">
            Versão
            <select
              value={version}
              onChange={(event) =>
                update({
                  version: event.target.value || undefined,
                  rule: undefined,
                })
              }
            >
              <option value="">Selecione</option>
              {versions.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
        ) : null}

        {version && !packageInactive ? (
          <div className="field">
            Regras
            <RulePicker
              rules={rules}
              selected={selectedRules}
              onChange={setSelectedRules}
            />
          </div>
        ) : null}

        {version && !packageInactive ? (
          <label className="field">
            Ano
            <select
              value={year}
              onChange={(event) => setYear(event.target.value)}
            >
              <option value="">Todos</option>
              {anos.map((ano) => (
                <option key={ano} value={String(ano)}>
                  {ano}
                </option>
              ))}
            </select>
            <span className="field-hint">
              Todos mostra cada vigência. Um ano mostra só a regra daquele ano.
            </span>
          </label>
        ) : null}

        {packageName && version && !packageInactive ? (
          <button
            type="button"
            className="btn btn-primary"
            disabled={busy || !rulesLoaded}
            onClick={() => void handleGenerate()}
          >
            <IconReport size={16} />
            {busy ? 'Gerando…' : 'Gerar relatório (PDF)'}
          </button>
        ) : null}
      </form>
      {feedback ? (
        <p className={feedbackError ? 'page-status page-status-error' : 'page-status'}>
          {feedback}
        </p>
      ) : null}
    </PageShell>
  )
}
