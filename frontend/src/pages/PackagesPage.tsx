import { useQuery } from '@tanstack/react-query'
import { useCallback, useState } from 'react'
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import { activatePackage, deactivatePackage, getPackages, getTeams } from '../api'
import { CreatePackageModal } from '../components/CreatePackageModal'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { StatusSwitch } from '../components/StatusSwitch'
import {
  IconEye,
  IconPlus,
  IconReport,
  IconRestore,
  IconTrash,
} from '../components/icons'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { useFetch } from '../hooks/useFetch'
import { usePermissions } from '../hooks/usePermissions'
import {
  CURRENT_VERSION,
  INACTIVE_PARAM,
  paths,
  type NavFilters,
  type ReturnLocation,
} from '../paths'
import { catalogKeys } from '../query/catalog'

export function PackagesPage() {
  const { teamName = '' } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const { token, user } = useAuth()
  const { confirm } = useUI()
  const { canCreate, canDelete } = usePermissions(teamName)
  const showInactive = searchParams.get(INACTIVE_PARAM) === '1'
  const [creating, setCreating] = useState(false)
  const teamsQuery = useQuery({
    queryKey: catalogKeys.teams(token),
    queryFn: ({ signal }) => getTeams({ signal, token }),
  })
  const teamFromList = teamsQuery.data?.find((item) => item.nome === teamName)

  const fetcher = useCallback(
    (signal: AbortSignal, requestToken: string | null) =>
      getPackages(teamName, { signal, token: requestToken }),
    [teamName],
  )
  const state = useFetch(teamName ? `/teams/${teamName}` : null, fetcher)

  const packages =
    state.status === 'ready'
      ? state.data.filter((item) => item.ativa === !showInactive)
      : []
  const teamFromPackage =
    state.status === 'ready' ? state.data[0]?.equipe : undefined
  const team = teamFromList ?? teamFromPackage
  const teamActive = team?.ativa === true

  function setShowInactive(on: boolean) {
    setSearchParams(on ? { [INACTIVE_PARAM]: '1' } : {}, { replace: true })
  }

  function openPackage(packageName: string) {
    const navState: NavFilters = { packagesInactive: showInactive }
    navigate(paths.rules(teamName, packageName, CURRENT_VERSION), {
      state: navState,
    })
  }

  async function handleDelete(packageName: string) {
    const ok = await confirm({
      title: 'Desativar pacote',
      message: `O pacote "${packageName}" será marcado como inativo. Se ele ainda não tiver regras, a pasta será apagada no repositório. Deseja continuar?`,
      confirmLabel: 'Desativar',
      tone: 'danger',
      action: async () => {
        await deactivatePackage(teamName, packageName, { token, user })
      },
    })
    if (!ok) return
    setShowInactive(false)
    state.refetch()
  }

  async function handleActivate(packageName: string) {
    const ok = await confirm({
      title: 'Reativar pacote',
      message: `O pacote "${packageName}" voltará a aparecer como ativo. Deseja continuar?`,
      confirmLabel: 'Reativar',
      action: async () => {
        await activatePackage(teamName, packageName, { token, user })
      },
    })
    if (!ok) return
    setShowInactive(false)
    state.refetch()
  }

  return (
    <PageShell>
      <PageHeader
        title={teamName}
        subtitle={team?.descricao || undefined}
        onBack={() => navigate(paths.teams)}
        extraControls={
          <>
            <StatusSwitch checked={showInactive} onChange={setShowInactive} />
            {canCreate && teamActive ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setCreating(true)}
              >
                <IconPlus size={16} />
                Criar novo pacote
              </button>
            ) : null}
            {teamActive ? (
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  const returnTo: ReturnLocation = {
                    pathname: location.pathname,
                    search: location.search,
                    state: location.state,
                  }
                  navigate(`${paths.reports}?team=${encodeURIComponent(teamName)}`, {
                    state: { returnTo },
                  })
                }}
              >
                <IconReport size={16} />
                Gerar relatório
              </button>
            ) : null}
          </>
        }
      />
      {state.status === 'loading' ? (
        <p className="page-status">Carregando pacotes…</p>
      ) : null}
      {state.status === 'error' ? (
        <p className="page-status page-status-error">{state.message}</p>
      ) : null}
      {state.status === 'ready' ? (
        <ItemCollection
          emptyMessage={
            showInactive
              ? 'Nenhum pacote inativo nesta equipe.'
              : 'Nenhum pacote ativo nesta equipe.'
          }
        >
          {packages.map((pkg) => (
            <ItemCard
              key={pkg.nome}
              title={pkg.nome}
              description={pkg.descricao}
              status={pkg.ativa ? 'active' : 'inactive'}
              onClick={() => openPackage(pkg.nome)}
              actions={[
                {
                  label: 'Visualizar',
                  icon: <IconEye />,
                  show: true,
                  onClick: () => openPackage(pkg.nome),
                },
                {
                  label: 'Desativar',
                  icon: <IconTrash />,
                  show: canDelete && pkg.ativa && teamActive,
                  tone: 'danger',
                  onClick: () => void handleDelete(pkg.nome),
                },
                {
                  label: 'Reativar',
                  icon: <IconRestore />,
                  show: canCreate && !pkg.ativa && teamActive,
                  onClick: () => void handleActivate(pkg.nome),
                },
              ]}
            />
          ))}
        </ItemCollection>
      ) : null}
      {creating && canCreate && teamActive ? (
        <CreatePackageModal
          teamName={teamName}
          onCancel={() => setCreating(false)}
          onCreated={(nome) => {
            setCreating(false)
            navigate(paths.rules(teamName, nome, CURRENT_VERSION))
          }}
        />
      ) : null}
    </PageShell>
  )
}
