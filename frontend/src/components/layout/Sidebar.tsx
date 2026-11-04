import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { NavLink } from 'react-router'
import { getPackages, getRulesByVersion, getTeams } from '../../api'
import { useAuth } from '../../contexts/AuthContext'
import { useUI } from '../../contexts/UIContext'
import { CURRENT_VERSION, paths } from '../../paths'
import { catalogKeys } from '../../query/catalog'
import type { Equipe, Pacote } from '../../types'
import { IconChevron, IconClose } from '../icons'
import './Sidebar.css'

export function Sidebar() {
  const { closeSidebar } = useUI()
  const { token } = useAuth()
  const [openTeams, setOpenTeams] = useState<Record<string, boolean>>({})
  const [openPackages, setOpenPackages] = useState<Record<string, boolean>>({})
  const teamsQuery = useQuery({
    queryKey: catalogKeys.teams(token),
    queryFn: ({ signal }) => getTeams({ signal, token }),
  })
  const teams = (teamsQuery.data ?? []).filter((team) => team.ativa)
  const status = teamsQuery.isLoading ? 'loading' : teamsQuery.isError ? 'error' : 'ready'

  return (
    <aside className="sidebar">
      <div className="sidebar-header">
        <strong>Navegação</strong>
        <button
          type="button"
          className="icon-btn"
          aria-label="Fechar menu lateral"
          onClick={closeSidebar}
        >
          <IconClose size={16} />
        </button>
      </div>
      <nav className="sidebar-tree">
        {status === 'loading' ? <p className="sidebar-status">Carregando…</p> : null}
        {status === 'error' ? (
          <p className="sidebar-status">Não foi possível carregar o menu.</p>
        ) : null}
        {status === 'ready' && teams.length === 0 ? (
          <p className="sidebar-empty">Nenhuma equipe ativa.</p>
        ) : null}
        {status === 'ready' ? (
          <ul className="sidebar-children">
            {teams.map((team) => (
              <TeamBranch
                key={team.nome}
                team={team}
                token={token}
                expanded={Boolean(openTeams[team.nome])}
                openPackages={openPackages}
                onToggleTeam={() =>
                  setOpenTeams((current) => ({
                    ...current,
                    [team.nome]: !current[team.nome],
                  }))
                }
                onTogglePackage={(packageName) => {
                  const key = `${team.nome}/${packageName}`
                  setOpenPackages((current) => ({
                    ...current,
                    [key]: !current[key],
                  }))
                }}
              />
            ))}
          </ul>
        ) : null}
      </nav>
    </aside>
  )
}

function TeamBranch({
  team,
  token,
  expanded,
  openPackages,
  onToggleTeam,
  onTogglePackage,
}: {
  team: Equipe
  token: string | null
  expanded: boolean
  openPackages: Record<string, boolean>
  onToggleTeam: () => void
  onTogglePackage: (packageName: string) => void
}) {
  const packagesQuery = useQuery({
    queryKey: catalogKeys.packages(token, team.nome),
    queryFn: ({ signal }) => getPackages(team.nome, { signal, token }),
    enabled: expanded,
  })
  const packages = (packagesQuery.data ?? []).filter((item) => item.ativa)

  return (
    <li>
      <div className="sidebar-node">
        <button
          type="button"
          className={expanded ? 'sidebar-toggle sidebar-toggle-open' : 'sidebar-toggle'}
          aria-label={`Expandir ${team.nome}`}
          onClick={onToggleTeam}
        >
          <IconChevron size={14} />
        </button>
        <NavLink
          to={paths.team(team.nome)}
          className={({ isActive }) =>
            isActive ? 'sidebar-link sidebar-link-current' : 'sidebar-link'
          }
        >
          {team.nome}
        </NavLink>
      </div>
      {expanded ? (
        <ul className="sidebar-children">
          {packagesQuery.isLoading ? (
            <li className="sidebar-empty-hint">Carregando…</li>
          ) : null}
          {packagesQuery.isError ? (
            <li className="sidebar-empty-hint">Não foi possível carregar.</li>
          ) : null}
          {packagesQuery.isSuccess && packages.length === 0 ? (
            <li className="sidebar-empty-hint">Equipe vazia</li>
          ) : null}
          {packages.map((pkg) => {
            const key = `${team.nome}/${pkg.nome}`
            return (
              <PackageBranch
                key={pkg.nome}
                teamName={team.nome}
                pkg={pkg}
                token={token}
                expanded={Boolean(openPackages[key])}
                onToggle={() => onTogglePackage(pkg.nome)}
              />
            )
          })}
        </ul>
      ) : null}
    </li>
  )
}

function PackageBranch({
  teamName,
  pkg,
  token,
  expanded,
  onToggle,
}: {
  teamName: string
  pkg: Pacote
  token: string | null
  expanded: boolean
  onToggle: () => void
}) {
  const rulesQuery = useQuery({
    queryKey: catalogKeys.rules(token, teamName, pkg.nome, CURRENT_VERSION, 'active'),
    queryFn: ({ signal }) =>
      getRulesByVersion(teamName, pkg.nome, CURRENT_VERSION, { signal, token }),
    enabled: expanded,
  })
  const rules = [...(rulesQuery.data ?? [])].sort((a, b) =>
    a.nome.localeCompare(b.nome, 'pt'),
  )

  return (
    <li>
      <div className="sidebar-node">
        <button
          type="button"
          className={expanded ? 'sidebar-toggle sidebar-toggle-open' : 'sidebar-toggle'}
          aria-label={`Expandir ${pkg.nome}`}
          onClick={onToggle}
        >
          <IconChevron size={14} />
        </button>
        <NavLink
          to={paths.rules(teamName, pkg.nome, CURRENT_VERSION)}
          className={({ isActive }) =>
            isActive ? 'sidebar-link sidebar-link-current' : 'sidebar-link'
          }
        >
          {pkg.nome}
        </NavLink>
      </div>
      {expanded ? (
        <ul className="sidebar-children">
          {rulesQuery.isLoading ? <li className="sidebar-empty-hint">Carregando…</li> : null}
          {rulesQuery.isError ? (
            <li className="sidebar-empty-hint">Não foi possível carregar.</li>
          ) : null}
          {rulesQuery.isSuccess && rules.length === 0 ? (
            <li className="sidebar-empty-hint">Pacote vazio</li>
          ) : null}
          {rules.map((rule) => (
            <li key={rule.nome} className="sidebar-node">
              <span className="sidebar-toggle-placeholder" />
              <NavLink
                to={paths.rule(teamName, pkg.nome, CURRENT_VERSION, rule.nome, 'view')}
                className={({ isActive }) =>
                  isActive ? 'sidebar-link sidebar-link-current' : 'sidebar-link'
                }
              >
                {rule.nome}
              </NavLink>
            </li>
          ))}
        </ul>
      ) : null}
    </li>
  )
}
