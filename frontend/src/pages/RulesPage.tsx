import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import {
  activateRule,
  deactivateRule,
  getCategories,
  getInactiveRulesByVersion,
  getPackageVersions,
  getPackages,
  getRulesByVersion,
} from '../api'
import { CategoryModal } from '../components/CategoryModal'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { StatusSwitch } from '../components/StatusSwitch'
import { VersionSelect } from '../components/VersionSelect'
import {
  IconEye,
  IconFlag,
  IconFolder,
  IconHistory,
  IconPencil,
  IconPlus,
  IconReport,
  IconRestore,
  IconTrash,
} from '../components/icons'
import { hexAlpha, inkOn } from '../color'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { usePermissions } from '../hooks/usePermissions'
import { catalogKeys, invalidatePackageCatalog, rulesLoadMessage } from '../query/catalog'
import {
  CURRENT_VERSION,
  INACTIVE_PARAM,
  filtersFromState,
  paths,
  withInactive,
  type NavFilters,
  type ReturnLocation,
} from '../paths'
import type { Categorias, Regra } from '../types'

const VIEW_KEY = 'regras.visao'
const EMPTY_CATEGORIES: Categorias = { categoria_cor: {}, categoria_regra: {} }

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
  const { teamName = '', packageName = '', version = '' } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const { token, user } = useAuth()
  const { confirm } = useUI()
  const { canEdit, canDelete, canCreate } = usePermissions(teamName)
  const isHead = version === CURRENT_VERSION
  const showInactive = searchParams.get(INACTIVE_PARAM) === '1'
  const view = viewFromParams(searchParams)
  const openCategory = view === 'pastas' ? (searchParams.get('categoria') ?? '') : ''
  const filters = filtersFromState(location.state)
  const queryClient = useQueryClient()
  const [categoryTarget, setCategoryTarget] = useState<string | undefined>(undefined)
  const catalogReady = Boolean(teamName && packageName && version)

  function patchParams(mutate: (params: URLSearchParams) => void) {
    const next = new URLSearchParams(searchParams)
    mutate(next)
    setSearchParams(next, { replace: true })
  }

  function setShowInactive(on: boolean) {
    patchParams((params) => {
      if (on) params.set(INACTIVE_PARAM, '1')
      else params.delete(INACTIVE_PARAM)
    })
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
        params.delete('categoria')
      }
    })
  }

  function go(to: string, extra?: NavFilters) {
    navigate(to, { state: { ...filters, ...extra } })
  }

  const versionsQuery = useQuery({
    queryKey: catalogKeys.versions(token, teamName, packageName),
    queryFn: ({ signal }) =>
      getPackageVersions(teamName, packageName, { signal, token }),
    enabled: catalogReady,
  })
  const packagesQuery = useQuery({
    queryKey: catalogKeys.packages(token, teamName),
    queryFn: ({ signal }) => getPackages(teamName, { signal, token }),
    enabled: Boolean(teamName),
  })
  const categoriesQuery = useQuery({
    queryKey: catalogKeys.categories(token, teamName, packageName, version),
    queryFn: ({ signal }) =>
      getCategories(teamName, packageName, version, { signal, token }),
    enabled: catalogReady,
  })
  const activeRulesQuery = useQuery({
    queryKey: catalogKeys.rules(token, teamName, packageName, version, 'active'),
    queryFn: ({ signal }) =>
      getRulesByVersion(teamName, packageName, version, { signal, token }),
    enabled: catalogReady && !showInactive,
  })
  const inactiveRulesQuery = useQuery({
    queryKey: catalogKeys.rules(token, teamName, packageName, version, 'inactive'),
    queryFn: ({ signal }) =>
      getInactiveRulesByVersion(teamName, packageName, version, { signal, token }),
    enabled: catalogReady && showInactive,
  })

  const rulesQuery = showInactive ? inactiveRulesQuery : activeRulesQuery
  const status = rulesQuery.isError
    ? 'error'
    : rulesQuery.isLoading
      ? 'loading'
      : 'ready'
  const versions = versionsQuery.data ?? []
  const versionsLoading = versionsQuery.isFetching
  const pkg = packagesQuery.data?.find((item) => item.nome === packageName) ?? null
  const errorMessage = rulesQuery.isError ? rulesLoadMessage(rulesQuery.error) : ''
  const allRules = rulesQuery.data ?? []
  const categorias = categoriesQuery.data ?? EMPTY_CATEGORIES
  const categoryNames = useMemo(
    () =>
      Object.keys(categorias.categoria_cor).sort((a, b) =>
        a.localeCompare(b, 'pt'),
      ),
    [categorias],
  )
  const emptyPackage =
    status === 'ready' &&
    versionsQuery.isFetched &&
    !versionsQuery.isError &&
    categoriesQuery.isFetched &&
    !showInactive &&
    versions.length === 0 &&
    allRules.length === 0 &&
    categoryNames.length === 0

  useEffect(() => {
    if (status !== 'ready' || !openCategory) return
    if (!categorias.categoria_cor[openCategory]) {
      patchParams((params) => params.delete('categoria'))
    }
    // patchParams fecha sobre o searchParams atual; só corrige categoria inválida.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [categorias, openCategory, status])

  const visibleRules = useMemo(() => {
    const sorted = [...allRules].sort((a, b) => a.nome.localeCompare(b.nome, 'pt'))
    if (view !== 'pastas' || !openCategory) {
      if (view === 'pastas') {
        return sorted.filter((rule) => !categorias.categoria_regra[rule.nome])
      }
      return sorted
    }
    return sorted.filter((rule) => categorias.categoria_regra[rule.nome] === openCategory)
  }, [allRules, categorias, openCategory, view])

  function goBack() {
    if (openCategory) {
      patchParams((params) => params.delete('categoria'))
      return
    }
    navigate(withInactive(paths.team(teamName), Boolean(filters.packagesInactive)))
  }

  async function handleActivate(ruleName: string) {
    const ok = await confirm({
      title: 'Reativar regra',
      message: `A regra "${ruleName}" voltará a aparecer como ativa. Deseja continuar?`,
      confirmLabel: 'Reativar',
      action: async () => {
        await activateRule(teamName, packageName, version, ruleName, {
          token,
          user,
        })
      },
    })
    if (!ok) return
    setShowInactive(false)
    await invalidatePackageCatalog(queryClient, teamName, packageName)
  }

  async function handleDelete(ruleName: string) {
    const result = await confirm({
      title: 'Desativar regra',
      message: 'Descreva em poucas palavras o motivo de exclusão da regra',
      confirmLabel: 'Confirmar exclusão',
      tone: 'danger',
      promptLabel: 'Motivo',
      promptRequired: true,
      promptPlaceholder: 'Por que esta regra deixa de valer?',
      action: async (prompt) => {
        await deactivateRule(
          teamName,
          packageName,
          version,
          { nome: ruleName, description: prompt.value },
          { token, user },
        )
      },
    })
    if (!result) return
    setShowInactive(false)
    await invalidatePackageCatalog(queryClient, teamName, packageName)
  }

  const title = openCategory || packageName
  const versionLabel =
    version === CURRENT_VERSION
      ? 'versão atual (aguardando release)'
      : `versão ${version}`
  const canMutate =
    isHead && !showInactive && pkg?.ativa === true && pkg.equipe.ativa
  const showFolders = view === 'pastas' && !openCategory

  function ruleActions(rule: Regra) {
    const category = categorias.categoria_regra[rule.nome]
    const color = category ? categorias.categoria_cor[category] : ''
    return {
      category,
      color,
      actions: [
        {
          label: 'Visualizar',
          icon: <IconEye />,
          show: true,
          onClick: () =>
            go(paths.rule(teamName, packageName, version, rule.nome, 'view'), {
              rulesInactive: showInactive,
            }),
        },
        {
          label: 'Editar',
          icon: <IconPencil />,
          show: canEdit && canMutate,
          onClick: () =>
            go(paths.rule(teamName, packageName, version, rule.nome, 'edit')),
        },
        {
          label: 'Categoria',
          icon: <IconFlag />,
          show: canEdit && canMutate,
          onClick: () => setCategoryTarget(rule.nome),
        },
        {
          label: 'Desativar',
          icon: <IconTrash />,
          show: canDelete && canMutate,
          tone: 'danger' as const,
          onClick: () => void handleDelete(rule.nome),
        },
        {
          label: 'Reativar',
          icon: <IconRestore />,
          show: canEdit && isHead && showInactive && pkg?.ativa === true,
          onClick: () => void handleActivate(rule.nome),
        },
      ],
    }
  }

  return (
    <PageShell compact>
      <PageHeader
        title={title}
        subtitle={[pkg?.descricao, versionLabel].filter(Boolean).join(' · ')}
        onBack={goBack}
        singleLineControls
        titleAside={
          <div className="view-switch" role="group" aria-label="Visualização das regras">
            <button
              type="button"
              aria-label="Visualizar categorias como bandeiras"
              aria-pressed={view === 'bandeiras'}
              onClick={() => setView('bandeiras')}
            >
              <IconFlag size={18} />
            </button>
            <button
              type="button"
              aria-label="Visualizar categorias como pastas"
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
            onChange={(next) => go(paths.rules(teamName, packageName, next))}
          />
        }
        extraControls={
          <>
            <StatusSwitch checked={showInactive} onChange={setShowInactive} />
            {canCreate && canMutate ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => go(paths.newRule(teamName, packageName, version))}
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
                  go(paths.history(teamName, packageName, version), {
                    rulesInactive: showInactive,
                  })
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
                    `${paths.reports}?team=${encodeURIComponent(teamName)}&package=${encodeURIComponent(packageName)}&version=${encodeURIComponent(version)}`,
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
      {openCategory ? (
        <nav className="folder-trail" aria-label="Caminho da categoria">
          <button
            type="button"
            onClick={() => patchParams((params) => params.delete('categoria'))}
          >
            {packageName}
          </button>
          <span>
            {' / '}
            <strong>{openCategory}</strong>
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
                showInactive
                  ? openCategory
                    ? 'Nenhuma regra inativa nesta categoria.'
                    : 'Nenhuma regra inativa nesta versão.'
                  : openCategory
                    ? 'Nenhuma regra nesta categoria.'
                    : 'Nenhuma regra ativa nesta versão.'
              }
            >
              {[
                ...(showFolders
                  ? categoryNames.map((name) => (
                      <ItemCard
                        key={`categoria:${name}`}
                        variant="row"
                        kind="folder"
                        title={`${name}/`}
                        status="active"
                        surface={hexAlpha(categorias.categoria_cor[name], 0.2)}
                        onClick={() =>
                          patchParams((params) => {
                            params.set('visao', 'pastas')
                            params.set('categoria', name)
                          })
                        }
                        actions={[
                          {
                            label: 'Abrir categoria',
                            icon: <IconFolder />,
                            show: true,
                            onClick: () =>
                              patchParams((params) => {
                                params.set('visao', 'pastas')
                                params.set('categoria', name)
                              }),
                          },
                        ]}
                      />
                    ))
                  : []),
                ...visibleRules.map((rule) => {
                  const { category, color, actions } = ruleActions(rule)
                  const showFlag = view === 'bandeiras' && category && color
                  return (
                    <ItemCard
                      key={rule.nome}
                      variant="row"
                      title={rule.nome}
                      status={rule.ativa ? 'active' : 'inactive'}
                      badge={
                        showFlag ? (
                          <span
                            className="category-flag"
                            style={{ background: color, color: inkOn(color) }}
                          >
                            {category}
                          </span>
                        ) : null
                      }
                      onClick={() =>
                        go(
                          paths.rule(teamName, packageName, version, rule.nome, 'view'),
                          { rulesInactive: showInactive },
                        )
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
      {categoryTarget !== undefined ? (
        <CategoryModal
          teamName={teamName}
          packageName={packageName}
          version={version}
          categorias={categorias}
          ruleName={categoryTarget}
          token={token}
          user={user}
          onClose={() => setCategoryTarget(undefined)}
          onChanged={() => void invalidatePackageCatalog(queryClient, teamName, packageName)}
        />
      ) : null}
    </PageShell>
  )
}
