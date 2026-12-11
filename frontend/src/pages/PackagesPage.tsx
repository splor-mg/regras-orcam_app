import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useLocation, useNavigate, useParams, useSearchParams } from 'react-router'
import {
  ApiError,
  activatePackage,
  deactivatePackage,
  getPackages,
  getTeams,
  updatePackage,
} from '../api'
import { CreatePackageModal } from '../components/CreatePackageModal'
import { EditIdentityModal } from '../components/EditIdentityModal'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { StatusSwitch } from '../components/StatusSwitch'
import {
  IconEye,
  IconPencil,
  IconPlus,
  IconReport,
  IconRestore,
  IconTrash,
} from '../components/icons'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { usePermissions } from '../hooks/usePermissions'
import {
  CURRENT_VERSION,
  INACTIVE_PARAM,
  paths,
  type NavFilters,
  type ReturnLocation,
} from '../paths'
import { catalogKeys } from '../query/catalog'
import type { Pacote } from '../types'

const PACKAGE_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/

export function PackagesPage() {
  const { teamId = '' } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const { token, user } = useAuth()
  const { confirm } = useUI()
  const { canCreate, canDelete } = usePermissions(teamId)
  const showInactive = searchParams.get(INACTIVE_PARAM) === '1'
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<Pacote | null>(null)
  const queryClient = useQueryClient()
  const teamsQuery = useQuery({
    queryKey: catalogKeys.teams(token),
    queryFn: ({ signal }) => getTeams({ signal, token }),
  })
  const teamFromList = teamsQuery.data?.find((item) => item.id === teamId)
  const packagesQuery = useQuery({
    queryKey: catalogKeys.packages(token, teamId),
    queryFn: ({ signal }) => getPackages(teamId, { signal, token }),
    enabled: Boolean(teamId),
  })

  const packages =
    packagesQuery.isSuccess
      ? packagesQuery.data.filter((item) => item.ativa === !showInactive)
      : []
  const teamFromPackage = packagesQuery.data?.[0]?.equipe
  const team = teamFromList ?? teamFromPackage
  const teamActive = team?.ativa === true

  function setShowInactive(on: boolean) {
    setSearchParams(on ? { [INACTIVE_PARAM]: '1' } : {}, { replace: true })
  }

  function openPackage(packageId: string) {
    const navState: NavFilters = { packagesInactive: showInactive }
    navigate(paths.rules(teamId, packageId, CURRENT_VERSION), {
      state: navState,
    })
  }

  async function handleDelete(pkg: Pacote) {
    const ok = await confirm({
      title: 'Desativar pacote',
      message: `O pacote "${pkg.nome}" será marcado como inativo. Se ele ainda não tiver regras, a pasta será apagada no repositório. Deseja continuar?`,
      confirmLabel: 'Desativar',
      tone: 'danger',
      action: async () => {
        await deactivatePackage(teamId, pkg.id, { token, user })
      },
    })
    if (!ok) return
    setShowInactive(false)
    void packagesQuery.refetch()
  }

  async function handleActivate(pkg: Pacote) {
    const ok = await confirm({
      title: 'Reativar pacote',
      message: `O pacote "${pkg.nome}" voltará a aparecer como ativo. Deseja continuar?`,
      confirmLabel: 'Reativar',
      action: async () => {
        await activatePackage(teamId, pkg.id, { token, user })
      },
    })
    if (!ok) return
    setShowInactive(false)
    void packagesQuery.refetch()
  }

  const packagesStatus =
    packagesQuery.isPending || (packagesQuery.isFetching && packagesQuery.isError)
      ? 'loading'
      : packagesQuery.isError
        ? 'error'
        : 'ready'
  const packagesError =
    packagesQuery.error instanceof ApiError && packagesQuery.error.status === 404
      ? 'Registro não encontrado.'
      : packagesQuery.error instanceof ApiError
        ? packagesQuery.error.message
        : 'Não foi possível carregar os dados. Verifique se a API está em execução.'

  return (
    <PageShell>
      <PageHeader
        title={team?.nome || 'Equipe'}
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
                  navigate(`${paths.reports}?team=${encodeURIComponent(teamId)}`, {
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
      {packagesStatus === 'loading' ? (
        <p className="page-status">Carregando pacotes…</p>
      ) : null}
      {packagesStatus === 'error' ? (
        <p className="page-status page-status-error">{packagesError}</p>
      ) : null}
      {packagesStatus === 'ready' ? (
        <ItemCollection
          emptyMessage={
            showInactive
              ? 'Nenhum pacote inativo nesta equipe.'
              : 'Nenhum pacote ativo nesta equipe.'
          }
        >
          {packages.map((pkg) => (
            <ItemCard
              key={pkg.id}
              title={pkg.nome}
              description={pkg.descricao}
              status={pkg.ativa ? 'active' : 'inactive'}
              onClick={() => openPackage(pkg.id)}
              actions={[
                {
                  label: 'Visualizar',
                  icon: <IconEye />,
                  show: true,
                  onClick: () => openPackage(pkg.id),
                },
                {
                  label: 'Editar',
                  icon: <IconPencil />,
                  show: canCreate && teamActive && pkg.ativa,
                  onClick: () => setEditing(pkg),
                },
                {
                  label: 'Desativar',
                  icon: <IconTrash />,
                  show: canDelete && pkg.ativa && teamActive,
                  tone: 'danger',
                  onClick: () => void handleDelete(pkg),
                },
                {
                  label: 'Reativar',
                  icon: <IconRestore />,
                  show: canCreate && !pkg.ativa && teamActive,
                  onClick: () => void handleActivate(pkg),
                },
              ]}
            />
          ))}
        </ItemCollection>
      ) : null}
      {creating && canCreate && teamActive ? (
        <CreatePackageModal
          teamName={teamId}
          onCancel={() => setCreating(false)}
          onCreated={(id) => {
            setCreating(false)
            navigate(paths.rules(teamId, id, CURRENT_VERSION))
          }}
        />
      ) : null}
      {editing && canCreate && teamActive && editing.ativa ? (
        <EditIdentityModal
          title="Editar pacote"
          nameLabel="Nome do pacote"
          namePlaceholder="ex: relatorios"
          namePattern={PACKAGE_NAME_RE}
          nameError="O nome só pode conter letras, números, ponto, hífen e sublinhado, e não pode ter barra."
          initialName={editing.nome}
          initialDescription={editing.descricao}
          descriptionLabel="Descrição do pacote"
          descriptionHint="Descreva em poucas palavras o objetivo do pacote e que tipo de regras irá conter."
          hint="Renomear só altera o nome exibido. A pasta e as versões continuam no mesmo identificador."
          onCancel={() => setEditing(null)}
          onSubmit={async (nome, descricao) => {
            await updatePackage(
              teamId,
              editing.id,
              { nome, descricao },
              { token, user },
            )
            await queryClient.invalidateQueries({
              queryKey: catalogKeys.packages(token, teamId),
            })
            setEditing(null)
          }}
        />
      ) : null}
    </PageShell>
  )
}
