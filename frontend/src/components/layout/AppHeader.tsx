import { useQuery } from '@tanstack/react-query'
import { Link, NavLink, useNavigate } from 'react-router'
import { getTeams } from '../../api'
import { useAuth } from '../../contexts/AuthContext'
import { useUI } from '../../contexts/UIContext'
import { paths } from '../../paths'
import { catalogKeys } from '../../query/catalog'
import { Logo } from '../Logo'
import { IconHelp, IconLogout, IconMenu, IconSettings } from '../icons'
import './AppHeader.css'

const SYSTEM_TITLE = 'Catálogo de regras'

export function AppHeader() {
  const { user, logout, token } = useAuth()
  const { toggleSidebar, confirm } = useUI()
  const navigate = useNavigate()
  const teamsQuery = useQuery({
    queryKey: catalogKeys.teams(token),
    queryFn: ({ signal }) => getTeams({ signal, token }),
    enabled: Boolean(user && !user.admin && user.equipes.length),
  })
  const equipes = (user?.equipes ?? [])
    .map((id) => teamsQuery.data?.find((team) => team.id === id)?.nome)
    .filter((nome): nome is string => Boolean(nome))

  async function handleLogout() {
    const ok = await confirm({
      title: 'Sair do sistema',
      message: 'Deseja encerrar a sessão?',
      confirmLabel: 'Sair',
    })
    if (!ok) return
    await logout()
    navigate(paths.login, { replace: true })
  }

  return (
    <header className="app-header">
      <button
        type="button"
        className="icon-btn"
        aria-label="Abrir ou fechar menu lateral"
        onClick={toggleSidebar}
      >
        <IconMenu />
      </button>
      <NavLink
        to={paths.help}
        className={({ isActive }) =>
          isActive ? 'icon-btn icon-btn-current' : 'icon-btn'
        }
        aria-label="Ajuda"
        title="Ajuda"
      >
        <IconHelp />
      </NavLink>
      <Link to={paths.teams} className="app-header-brand">
        <Logo />
        {SYSTEM_TITLE}
      </Link>
      <div className="app-header-user">
        {user ? (
          <div className="app-header-user-copy">
            <strong>{user.nome.trim() || user.login}</strong>
            <span>
              {user.admin
                ? 'system admin'
                : equipes.length
                  ? equipes.join(', ')
                  : ''}
            </span>
          </div>
        ) : null}
        {user?.admin ? (
          <Link
            to={paths.settings}
            className="icon-btn"
            aria-label="Configurações"
            title="Configurações"
          >
            <IconSettings />
          </Link>
        ) : null}
        <button
          type="button"
          className="icon-btn"
          aria-label="Sair"
          title="Sair"
          onClick={() => void handleLogout()}
        >
          <IconLogout />
        </button>
      </div>
    </header>
  )
}
