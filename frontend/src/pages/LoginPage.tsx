import { Navigate, useSearchParams } from 'react-router'
import { Logo } from '../components/Logo'
import { useAuth } from '../contexts/AuthContext'
import { paths } from '../paths'
import './LoginPage.css'

const ERROS: Record<string, string> = {
  fora: 'Sua conta GitHub não faz parte da organização.',
  permissao:
    'O GitHub App precisa da permissão de organização Members: Read-only. Aceite a permissão na instalação do App e entre de novo.',
  falha: 'Não foi possível concluir o login.',
  cancelado: 'O login foi cancelado.',
  config:
    'O login GitHub ainda não está configurado. Defina GH_ORGANIZATION, GH_APP_CLIENT_ID e GH_APP_CLIENT_SECRET.',
}

export function LoginPage() {
  const { ready, user, login } = useAuth()
  const [params] = useSearchParams()
  const erro = ERROS[params.get('erro') ?? '']

  if (!ready) {
    return <p className="page-status page-shell">Carregando sessão…</p>
  }

  if (user) {
    return <Navigate to={paths.teams} replace />
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-brand">
          <Logo />
          Catálogo de regras
        </div>
        <h1>Entrar</h1>
        <p>Acesse o catálogo com a sua conta GitHub da organização.</p>
        <button type="button" className="btn btn-primary" onClick={login}>
          Entrar com o GitHub
        </button>
        {erro ? <p className="login-note">{erro}</p> : null}
      </div>
    </div>
  )
}
