import { useAuth } from '../contexts/AuthContext'

export function usePermissions(teamName?: string) {
  const { user } = useAuth()
  const isMember = Boolean(
    user && teamName && (user.admin || user.equipes.includes(teamName)),
  )

  return {
    canEdit: isMember,
    canDelete: isMember,
    canCreate: isMember,
    isAdmin: Boolean(user?.admin),
    isMember,
  }
}
