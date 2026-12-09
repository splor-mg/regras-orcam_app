import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import {
  deleteRule,
  getEtiquetas,
  getPackageVersions,
  getPackages,
  getRulesByVersion,
} from '../api'
import { EtiquetaModal } from '../components/EtiquetaModal'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { VersionSelect } from '../components/VersionSelect'
import {
  IconEye,
  IconFlag,
  IconFolder,
  IconHistory,
  IconLink,
  IconPencil,
  IconPlus,
  IconReport,
  IconTrash,
} from '../components/icons'
import { hexAlpha, inkOn } from '../color'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { usePermissions } from '../hooks/usePermissions'
import { catalogKeys, invalidatePackageCatalog, rulesLoadMessage } from '../query/catalog'
import {
  CURRENT_VERSION,
  filtersFromState,
  paths,
  withInactive,
  type NavFilters,
  type ReturnLocation,
} from '../paths'
import type { Etiquetas, Regra } from '../types'

const VIEW_KEY = 'regras.visao'
const EMPTY_ETIQUETAS: Etiquetas = { etiqueta_cor: {}, etiqueta_regra: {} }

type RulesView = 'bandeiras' | 'pastas'

function storedView(): RulesView {
  try {
    return localStorage.getItem(VIEW_KEY) === 'pastas' ? 'pastas' : 'bandeiras'
  } catch {
    return 'bandeiras'
  }
}

function viewFromParams(params: URLSearchParams): RulesView {
  const explicit = params.get('visao')
  if (explicit === 'pastas' || explicit === 'bandeiras') return explicit
  return storedView()
}

export function RulesPage() {
  const { teamId = '', packageId = '', version = '' } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const { token, user } = useAuth()
  const { confirm } = useUI()
  const { canEdit, canDelete, canCreate } = usePermissions(teamId)
  const isHead = version === CURRENT_VERSION
  const view = viewFromParams(searchParams)
  const openEtiqueta = view === 'pastas' ? (searchParams.get('etiqueta') ?? '') : ''
  const filters = filtersFromState(location.state)
  const queryClient = useQueryClient()
  const [etiquetaTarget, setEtiquetaTarget] = useState<string | undefined>(undefined)
  const [showSource, setShowSource] = useState(false)
  const catalogReady = Boolean(teamId && packageId && version)

  function patchParams(mutate: (params: URLSearchParams) => void) {
    const next = new URLSearchParams(searchParams)
    mutate(next)
    setSearchParams(next, { replace: true })
  }

  function setView(next: RulesView) {
    try {
      localStorage.setItem(VIEW_KEY, next)
    } catch {
      /* preferência local é opcional */
    }
    patchParams((params) => {
      if (next === 'pastas') params.set('visao', 'pastas')
      else {
        params.delete('visao')
        params.delete('etiqueta')
      }
    })
  }

  function go(to: string, extra?: NavFilters) {
    navigate(to, { state: { ...filters, ...extra } })
  }

  const versionsQuery = useQuery({
    queryKey: catalogKeys.versions(token, teamId, packageId),
    queryFn: ({ signal }) =>
      getPackageVersions(teamId, packageId, { signal, token }),
    enabled: catalogReady,
  })
  const packagesQuery = useQuery({
    queryKey: catalogKeys.packages(token, teamId),
    queryFn: ({ signal }) => getPackages(teamId, { signal, token }),
    enabled: Boolean(teamId),
  })
  const etiquetasQuery = useQuery({
    queryKey: catalogKeys.etiquetas(token, teamId, packageId, version),
    queryFn: ({ signal }) =>
      getEtiquetas(teamId, packageId, version, { signal, token }),
    enabled: catalogReady,
  })
  const rulesQuery = useQuery({
    queryKey: catalogKeys.rules(token, teamId, packageId, version, 'active'),
    queryFn: ({ signal }) =>
      getRulesByVersion(teamId, packageId, version, { signal, token }),
    enabled: catalogReady,
  })
  const status = rulesQuery.isError
    ? 'error'
    : rulesQuery.isLoading
      ? 'loading'
      : 'ready'
  const versions = versionsQuery.data ?? []
  const versionsLoading = versionsQuery.isFetching
  const pkg = packagesQuery.data?.find((item) => item.id === packageId) ?? null
  const errorMessage = rulesQuery.isError ? rulesLoadMessage(rulesQuery.error) : ''
  const allRules = rulesQuery.data ?? []
  const etiquetas = etiquetasQuery.data ?? EMPTY_ETIQUETAS
  const etiquetaNames = useMemo(
    () =>
      Object.keys(etiquetas.etiqueta_cor).sort((a, b) =>
        a.localeCompare(b, 'pt'),
      ),
    [etiquetas],
  )
  const emptyPackage =
    status === 'ready' &&
    versionsQuery.isFetched &&
    !versionsQuery.isError &&
    etiquetasQuery.isFetched &&
    versions.length === 0 &&
    allRules.length === 0 &&
    etiquetaNames.length === 0

  useEffect(() => {
    setShowSource(false)
  }, [packageId])

  useEffect(() => {
    if (status !== 'ready' || !openEtiqueta) return
    if (!etiquetas.etiqueta_cor[openEtiqueta]) {
      patchParams((params) => params.delete('etiqueta'))
    }
    // patchParams fecha sobre o searchParams atual; só corrige etiqueta inválida.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [etiquetas, openEtiqueta, status])

  const visibleRules = useMemo(() => {
    const sorted = [...allRules].sort((a, b) => a.nome.localeCompare(b.nome, 'pt'))
    if (view !== 'pastas' || !openEtiqueta) {
      if (view === 'pastas') {
        return sorted.filter((rule) => !etiquetas.etiqueta_regra[rule.nome])
      }
      return sorted
    }
    return sorted.filter((rule) => etiquetas.etiqueta_regra[rule.nome] === openEtiqueta)
  }, [allRules, etiquetas, openEtiqueta, view])

  function goBack() {
    if (openEtiqueta) {
      patchParams((params) => params.delete('etiqueta'))
      return
    }
    navigate(withInactive(paths.team(teamId), Boolean(filters.packagesInactive)))
  }

  async function handleDelete(ruleName: string) {
    const result = await confirm({
      title: 'Excluir regra',
      message: 'Descreva em poucas palavras o motivo de exclusão da regra',
      confirmLabel: 'Confirmar exclusão',
      tone: 'danger',
      promptLabel: 'Motivo',
      promptRequired: true,
      promptPlaceholder: 'Por que esta regra deixa de valer?',
      action: async (prompt) => {
        await deleteRule(
          teamId,
          packageId,
          version,
          { nome: ruleName, description: prompt.value },
          { token, user },
        )
      },
    })
    if (!result) return
    await invalidatePackageCatalog(queryClient, teamId, packageId)
  }

  const title = openEtiqueta || pkg?.nome || 'Pacote'
  const sourceVisible = showSource && !openEtiqueta && Boolean(pkg?.source_url)
  const packageSubtitle = pkg?.descricao || sourceVisible ? (
    <>
      {pkg?.descricao ? (
        <span className="package-description">{pkg.descricao}</span>
      ) : null}
      {sourceVisible && pkg?.source_url ? (
        <span className="package-source">
          Link para aplicação das regras:{' '}
          <a href={pkg.source_url} target="_blank" rel="noreferrer">
            <code>{pkg.source_url}</code>
          </a>
        </span>
      ) : null}
    </>
  ) : undefined
  const canMutate = isHead && pkg?.ativa === true && pkg.equipe.ativa
  const showFolders = view === 'pastas' && !openEtiqueta

  function ruleActions(rule: Regra) {
    const etiqueta = etiquetas.etiqueta_regra[rule.nome]
    const color = etiqueta ? etiquetas.etiqueta_cor[etiqueta] : ''
    return {
      etiqueta,
      color,
      actions: [
        {
          label: 'Visualizar',
          icon: <IconEye />,
          show: true,
          onClick: () =>
            go(paths.rule(teamId, packageId, version, rule.nome, 'view')),
        },
        {
          label: 'Editar',
          icon: <IconPencil />,
          show: canEdit && canMutate,
          onClick: () =>
            go(paths.rule(teamId, packageId, version, rule.nome, 'edit')),
        },
        {
          label: 'Etiqueta',
          icon: <IconFlag />,
          show: canEdit && canMutate,
          onClick: () => setEtiquetaTarget(rule.nome),
        },
        {
          label: 'Excluir',
          icon: <IconTrash />,
          show: canDelete && canMutate,
          tone: 'danger' as const,
          onClick: () => void handleDelete(rule.nome),
        },
      ],
    }
  }

  return (
    <PageShell compact>
      <PageHeader
        title={title}
        subtitle={packageSubtitle}
        onBack={goBack}
        titleAction={
          pkg?.source_url && !openEtiqueta ? (
            <button
              type="button"
              aria-label="ver link"
              title="ver link"
              aria-expanded={showSource}
              onClick={() => setShowSource((open) => !open)}
            >
              <IconLink size={16} />
            </button>
          ) : null
        }
        singleLineControls
        titleAside={
          <div className="view-switch" role="group" aria-label="Visualização das regras">
            <button
              type="button"
              aria-label="Visualizar etiquetas como bandeiras"
              aria-pressed={view === 'bandeiras'}
              onClick={() => setView('bandeiras')}
            >
              <IconFlag size={18} />
            </button>
            <button
              type="button"
              aria-label="Visualizar etiquetas como pastas"
              aria-pressed={view === 'pastas'}
              onClick={() => setView('pastas')}
            >
              <IconFolder size={18} />
            </button>
          </div>
        }
        leftControls={
          <VersionSelect
            versions={versions}
            value={version}
            loading={versionsLoading}
            onChange={(next) => go(paths.rules(teamId, packageId, next))}
          />
        }
        extraControls={
          <>
            {canCreate && canMutate ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => go(paths.newRule(teamId, packageId, version))}
              >
                <IconPlus size={16} />
                Nova regra
              </button>
            ) : null}
            {!emptyPackage ? (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() =>
                  go(paths.history(teamId, packageId, version))
                }
              >
                <IconHistory size={16} />
                Visualizar Histórico
              </button>
            ) : null}
            {pkg?.ativa === true && pkg.equipe.ativa ? (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  const returnTo: ReturnLocation = {
                    pathname: location.pathname,
                    search: location.search,
                    state: location.state,
                  }
                  navigate(
                    `${paths.reports}?team=${encodeURIComponent(teamId)}&package=${encodeURIComponent(packageId)}&version=${encodeURIComponent(version)}`,
                    { state: { returnTo } },
                  )
                }}
              >
                <IconReport size={16} />
                Gerar Relatórios
              </button>
            ) : null}
          </>
        }
      />
      {openEtiqueta ? (
        <nav className="folder-trail" aria-label="Caminho da etiqueta">
          <button
            type="button"
            onClick={() => patchParams((params) => params.delete('etiqueta'))}
          >
            {pkg?.nome || 'Pacote'}
          </button>
          <span>
            {' / '}
            <strong>{openEtiqueta}</strong>
          </span>
        </nav>
      ) : null}
      {status === 'loading' ? <p className="page-status">Carregando regras…</p> : null}
      {status === 'error' ? (
        <p className="page-status page-status-error">{errorMessage}</p>
      ) : null}
      {status === 'ready' ? (
        <>
          {emptyPackage ? (
            <p className="page-status">
              {pkg?.ativa === false
                ? 'Pacote sem regras cadastradas'
                : 'Não há movimentações nesse pacote ainda. Crie a sua primeira regra em "Nova regra"'}
            </p>
          ) : (
            <ItemCollection
              variant="row"
              emptyMessage={
                openEtiqueta
                  ? 'Nenhuma regra nesta etiqueta.'
                  : 'Nenhuma regra nesta versão.'
              }
            >
              {[
                ...(showFolders
                  ? etiquetaNames.map((name) => (
                      <ItemCard
                        key={`etiqueta:${name}`}
                        variant="row"
                        kind="folder"
                        title={`${name}/`}
                        status="active"
                        surface={hexAlpha(etiquetas.etiqueta_cor[name], 0.2)}
                        onClick={() =>
                          patchParams((params) => {
                            params.set('visao', 'pastas')
                            params.set('etiqueta', name)
                          })
                        }
                        actions={[
                          {
                            label: 'Abrir etiqueta',
                            icon: <IconFolder />,
                            show: true,
                            onClick: () =>
                              patchParams((params) => {
                                params.set('visao', 'pastas')
                                params.set('etiqueta', name)
                              }),
                          },
                        ]}
                      />
                    ))
                  : []),
                ...visibleRules.map((rule) => {
                  const { etiqueta, color, actions } = ruleActions(rule)
                  const showFlag = view === 'bandeiras' && etiqueta && color
                  return (
                    <ItemCard
                      key={rule.nome}
                      variant="row"
                      title={rule.nome}
                      status="active"
                      badge={
                        showFlag ? (
                          <span
                            className="etiqueta-flag"
                            style={{ background: color, color: inkOn(color) }}
                          >
                            {etiqueta}
                          </span>
                        ) : null
                      }
                      onClick={() =>
                        go(paths.rule(teamId, packageId, version, rule.nome, 'view'))
                      }
                      actions={actions}
                    />
                  )
                }),
              ]}
            </ItemCollection>
          )}
        </>
      ) : null}
      {etiquetaTarget !== undefined ? (
        <EtiquetaModal
          teamName={teamId}
          packageName={packageId}
          version={version}
          etiquetas={etiquetas}
          ruleName={etiquetaTarget}
          token={token}
          user={user}
          onClose={() => setEtiquetaTarget(undefined)}
          onChanged={() => void invalidatePackageCatalog(queryClient, teamId, packageId)}
        />
      ) : null}
    </PageShell>
  )
}
