import { useCallback, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { activateTeam, deactivateTeam, getTeams, updateTeam } from '../api'
import { CreateTeamModal } from '../components/CreateTeamModal'
import { EditIdentityModal } from '../components/EditIdentityModal'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { StatusSwitch } from '../components/StatusSwitch'
import { IconEye, IconPencil, IconPlus, IconRestore, IconTrash } from '../components/icons'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { useFetch } from '../hooks/useFetch'
import { usePermissions } from '../hooks/usePermissions'
import { INACTIVE_PARAM, paths } from '../paths'
import { queryClient } from '../query/catalog'
import type { Equipe } from '../types'

const TEAM_NAME_RE = /^[A-Za-z0-9][A-Za-z0-9._-]*$/

export function TeamsPage() {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const { token } = useAuth()
  const { confirm } = useUI()
  const { isAdmin } = usePermissions()
  const showInactive = searchParams.get(INACTIVE_PARAM) === '1'
  const [creating, setCreating] = useState(false)
  const [editing, setEditing] = useState<Equipe | null>(null)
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

  async function handleDelete(team: Equipe) {
    const ok = await confirm({
      title: 'Desativar equipe',
      message: `A equipe "${team.nome}" será marcada como inativa. Se ela ainda não tiver pacotes, a pasta será apagada no repositório. Deseja continuar?`,
      confirmLabel: 'Desativar',
      tone: 'danger',
      action: async () => {
        await deactivateTeam(team.id, { token })
      },
    })
    if (!ok) return
    setShowInactive(false)
    state.refetch()
  }

  async function handleActivate(team: Equipe) {
    const ok = await confirm({
      title: 'Reativar equipe',
      message: `A equipe "${team.nome}" voltará a aparecer como ativa. O acesso de edição precisa ser marcado de novo em Configurações. Deseja continuar?`,
      confirmLabel: 'Reativar',
      action: async () => {
        await activateTeam(team.id, { token })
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
              key={team.id}
              title={team.nome}
              description={team.descricao}
              status={team.ativa ? 'active' : 'inactive'}
              onClick={() => navigate(paths.team(team.id))}
              actions={[
                {
                  label: 'Visualizar',
                  icon: <IconEye />,
                  show: true,
                  onClick: () => navigate(paths.team(team.id)),
                },
                {
                  label: 'Editar',
                  icon: <IconPencil />,
                  show: isAdmin && team.ativa,
                  onClick: () => setEditing(team),
                },
                {
                  label: 'Desativar',
                  icon: <IconTrash />,
                  show: isAdmin && team.ativa,
                  tone: 'danger',
                  onClick: () => void handleDelete(team),
                },
                {
                  label: 'Reativar',
                  icon: <IconRestore />,
                  show: isAdmin && !team.ativa,
                  onClick: () => void handleActivate(team),
                },
              ]}
            />
          ))}
        </ItemCollection>
      ) : null}
      {creating && isAdmin ? (
        <CreateTeamModal
          onCancel={() => setCreating(false)}
          onCreated={(id) => {
            setCreating(false)
            navigate(paths.team(id))
          }}
        />
      ) : null}
      {editing && isAdmin ? (
        <EditIdentityModal
          title="Editar equipe"
          nameLabel="Nome da equipe"
          namePlaceholder="ex: DCAF"
          namePattern={TEAM_NAME_RE}
          nameError="O nome só pode conter letras, números, ponto, hífen e sublinhado, e não pode ter barra."
          initialName={editing.nome}
          initialDescription={editing.descricao}
          descriptionLabel="Descrição da equipe"
          hint="Renomear só altera o nome exibido. A pasta, os acessos e as versões continuam no mesmo identificador."
          onCancel={() => setEditing(null)}
          onSubmit={async (nome, descricao) => {
            await updateTeam(editing.id, { nome, descricao }, { token })
            void queryClient.invalidateQueries({ queryKey: ['catalog', 'teams'] })
            setEditing(null)
            state.refetch()
          }}
        />
      ) : null}
    </PageShell>
  )
}
