import { Navigate } from 'react-router'
import { PageHeader, PageShell } from '../components/PageHeader'
import { usePermissions } from '../hooks/usePermissions'
import { paths } from '../paths'

export function SettingsPage() {
  const { isAdmin } = usePermissions()

  if (!isAdmin) {
    return <Navigate to={paths.teams} replace />
  }

  return (
    <PageShell>
      <PageHeader
        title="Configurações"
        subtitle="Gestão de equipes e usuários. Esta área será ligada às etapas de administração."
      />
      <p className="page-status">
        Ainda não há ações administrativas nesta versão do frontend.
      </p>
    </PageShell>
  )
}
