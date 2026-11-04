import { type FormEvent, useState } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { Logo } from '../components/Logo'
import { useAuth } from '../contexts/AuthContext'
import { paths } from '../paths'
import './LoginPage.css'

export function LoginPage() {
  const { ready, user, zitadelEnabled, loginWithZitadel, loginDev } = useAuth()
  const navigate = useNavigate()
  const [nome, setNome] = useState('')
  const [email, setEmail] = useState('')
  const [equipe, setEquipe] = useState('')
  const [admin, setAdmin] = useState(false)

  if (ready && user) {
    return <Navigate to={paths.teams} replace />
  }

  function handleDevLogin(event: FormEvent) {
    event.preventDefault()
    loginDev({
      id: email || 'dev-user',
      nome: nome || 'Usuário de desenvolvimento',
      email,
      equipe,
      admin,
    })
    navigate(paths.teams, { replace: true })
  }

  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-brand">
          <Logo />
          Catálogo de regras
        </div>
        <h1>Entrar</h1>
        <p>Acesse o catálogo de equipes, pacotes e regras.</p>

        {zitadelEnabled ? (
          <button type="button" className="btn btn-primary" onClick={loginWithZitadel}>
            Entrar com a conta institucional
          </button>
        ) : (
          <form className="login-form" onSubmit={handleDevLogin}>
            <label>
              Nome
              <input
                value={nome}
                onChange={(event) => setNome(event.target.value)}
                autoComplete="name"
              />
            </label>
            <label>
              E-mail
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                autoComplete="email"
              />
            </label>
            <label>
              Equipe
              <input
                value={equipe}
                onChange={(event) => setEquipe(event.target.value)}
                placeholder="Nome da equipe para testar permissões"
              />
            </label>
            <label className="login-check">
              <input
                type="checkbox"
                checked={admin}
                onChange={(event) => setAdmin(event.target.checked)}
              />
              Administrador do sistema
            </label>
            <button type="submit" className="btn btn-primary">
              Entrar
            </button>
            <p className="login-note">
              Login provisório para desenvolvimento. Quando o Zitadel estiver
              configurado (`VITE_ZITADEL_AUTHORITY` e `VITE_ZITADEL_CLIENT_ID`),
              esta tela passará a redirecionar ao provedor.
            </p>
          </form>
        )}
      </div>
    </div>
  )
}
