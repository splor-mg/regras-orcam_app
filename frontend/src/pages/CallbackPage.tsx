import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { useAuth } from '../contexts/AuthContext'
import { paths } from '../paths'

export function CallbackPage() {
  const { completeZitadelCallback } = useAuth()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    completeZitadelCallback()
      .then(() => navigate(paths.teams, { replace: true }))
      .catch(() => setError('Não foi possível concluir o login.'))
  }, [completeZitadelCallback, navigate])

  if (error) {
    return (
      <main className="page-shell">
        <p className="page-status page-status-error">{error}</p>
      </main>
    )
  }

  return (
    <main className="page-shell">
      <p className="page-status">Concluindo login…</p>
    </main>
  )
}
