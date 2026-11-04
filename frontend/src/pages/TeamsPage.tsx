import { useCallback } from 'react'
import { useNavigate } from 'react-router'
import { getTeams } from '../api'
import { ItemCard, ItemCollection } from '../components/ItemCard'
import { PageHeader, PageShell } from '../components/PageHeader'
import { useFetch } from '../hooks/useFetch'
import { paths } from '../paths'

export function TeamsPage() {
  const navigate = useNavigate()
  const fetcher = useCallback(
    (signal: AbortSignal, token: string | null) => getTeams({ signal, token }),
    [],
  )
  const state = useFetch('/teams', fetcher)
  const teams =
    state.status === 'ready' ? state.data.filter((team) => team.ativa) : []

  return (
    <PageShell>
      <PageHeader
        title="Equipes"
        subtitle="Selecione uma equipe para ver os pacotes de regras."
      />
      {state.status === 'loading' ? (
        <p className="page-status">Carregando equipes…</p>
      ) : null}
      {state.status === 'error' ? (
        <p className="page-status page-status-error">{state.message}</p>
      ) : null}
      {state.status === 'ready' ? (
        <ItemCollection emptyMessage="Nenhuma equipe ativa encontrada.">
          {teams.map((team) => (
            <ItemCard
              key={team.nome}
              title={team.nome}
              description={team.descricao}
              status={team.ativa ? 'active' : 'inactive'}
              onClick={() => navigate(paths.team(team.nome))}
            />
          ))}
        </ItemCollection>
      ) : null}
    </PageShell>
  )
}
