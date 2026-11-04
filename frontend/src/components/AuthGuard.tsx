import { Navigate, Outlet } from 'react-router'
import { useAuth } from '../contexts/AuthContext'
import { paths } from '../paths'
import { AppLayout } from './layout/AppLayout'

export function AuthGuard() {
  const { ready, user } = useAuth()

  if (!ready) {
    return <p className="page-status page-shell">Carregando sessão…</p>
  }

  if (!user) {
    return <Navigate to={paths.login} replace />
  }

  return (
    <AppLayout>
      <Outlet />
    </AppLayout>
  )
}
