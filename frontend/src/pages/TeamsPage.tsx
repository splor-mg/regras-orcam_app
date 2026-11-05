import { useCallback, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { activateTeam, deactivateTeam, getTeams } from '../api'
import { CreateTeamModal } from '../components/CreateTeamModal'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { StatusSwitch } from '../components/StatusSwitch'
import { IconEye, IconPlus, IconRestore, IconTrash } from '../components/icons'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { useFetch } from '../hooks/useFetch'
import { usePermissions } from '../hooks/usePermissions'
import { INACTIVE_PARAM, paths } from '../paths'

export function TeamsPage() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const { token } = useAuth()
  const { confirm } = useUI()
  const { isAdmin } = usePermissions()
  const showInactive = searchParams.get(INACTIVE_PARAM) === '1'
  const [creating, setCreating] = useState(false)
  const fetcher = useCallback(
    (signal: AbortSignal, requestToken: string | null) =>
      getTeams({ signal, token: requestToken }),
    [],
  )
  const state = useFetch('/teams', fetcher)
  const teams =
    state.status === 'ready'
      ? state.data.filter((team) => team.ativa === !showInactive)
      : []

  function setShowInactive(on: boolean) {
    setSearchParams(on ? { [INACTIVE_PARAM]: '1' } : {}, { replace: true })
  }

  async function handleDelete(teamName: string) {
    const ok = await confirm({
      title: 'Desativar equipe',
      message: `A equipe "${teamName}" será marcada como inativa. Se ela ainda não tiver pacotes, a pasta será apagada no repositório. Deseja continuar?`,
      confirmLabel: 'Desativar',
      tone: 'danger',
      action: async () => {
        await deactivateTeam(teamName, { token })
      },
    })
    if (!ok) return
    setShowInactive(false)
    state.refetch()
  }

  async function handleActivate(teamName: string) {
    const ok = await confirm({
      title: 'Reativar equipe',
      message: `A equipe "${teamName}" voltará a aparecer como ativa. O acesso de edição precisa ser marcado de novo em Configurações. Deseja continuar?`,
      confirmLabel: 'Reativar',
      action: async () => {
        await activateTeam(teamName, { token })
      },
    })
    if (!ok) return
    setShowInactive(false)
    state.refetch()
  }

  return (
    <PageShell>
      <PageHeader
        title="Equipes"
        subtitle="Selecione uma equipe para ver os pacotes de regras."
        extraControls={
          <>
            <StatusSwitch checked={showInactive} onChange={setShowInactive} />
            {isAdmin && !showInactive ? (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setCreating(true)}
              >
                <IconPlus size={16} />
                Criar nova equipe
              </button>
            ) : null}
          </>
        }
      />
      {state.status === 'loading' ? (
        <p className="page-status">Carregando equipes…</p>
      ) : null}
      {state.status === 'error' ? (
        <p className="page-status page-status-error">{state.message}</p>
      ) : null}
      {state.status === 'ready' ? (
        <ItemCollection
          emptyMessage={
            showInactive
              ? 'Nenhuma equipe inativa encontrada.'
              : 'Nenhuma equipe ativa encontrada.'
          }
        >
          {teams.map((team) => (
            <ItemCard
              key={team.nome}
              title={team.nome}
              description={team.descricao}
              status={team.ativa ? 'active' : 'inactive'}
              onClick={() => navigate(paths.team(team.nome))}
              actions={[
                {
                  label: 'Visualizar',
                  icon: <IconEye />,
                  show: true,
                  onClick: () => navigate(paths.team(team.nome)),
                },
                {
                  label: 'Desativar',
                  icon: <IconTrash />,
                  show: isAdmin && team.ativa,
                  tone: 'danger',
                  onClick: () => void handleDelete(team.nome),
                },
                {
                  label: 'Reativar',
                  icon: <IconRestore />,
                  show: isAdmin && !team.ativa,
                  onClick: () => void handleActivate(team.nome),
                },
              ]}
            />
          ))}
        </ItemCollection>
      ) : null}
      {creating && isAdmin ? (
        <CreateTeamModal
          onCancel={() => setCreating(false)}
          onCreated={(nome) => {
            setCreating(false)
            navigate(paths.team(nome))
          }}
        />
      ) : null}
    </PageShell>
  )
}
