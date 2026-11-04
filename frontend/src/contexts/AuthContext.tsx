/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { createZitadelAuth } from '@zitadel/react'
import type { Usuario } from '../types'

const SESSION_KEY = 'regras.auth.session'

type Session = {
  user: Usuario
  token: string | null
  source: 'zitadel' | 'dev'
}

type AuthContextValue = {
  ready: boolean
  user: Usuario | null
  token: string | null
  zitadelEnabled: boolean
  loginWithZitadel: () => void
  loginDev: (user: Usuario) => void
  completeZitadelCallback: () => Promise<void>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

function readStoredSession(): Session | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY)
    if (!raw) return null
    return JSON.parse(raw) as Session
  } catch {
    return null
  }
}

function storeSession(session: Session | null) {
  if (!session) {
    sessionStorage.removeItem(SESSION_KEY)
    return
  }
  sessionStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

function usuarioFromProfile(profile: Record<string, unknown>): Usuario {
  const roles = profile.roles
  const adminFromRoles =
    Array.isArray(roles) &&
    roles.some((role) => String(role).toLowerCase() === 'admin')

  return {
    id: String(profile.sub ?? ''),
    nome: String(profile.name ?? profile.preferred_username ?? profile.email ?? 'Usuário'),
    email: String(profile.email ?? ''),
    equipe: String(profile.equipe ?? profile.team ?? ''),
    admin: Boolean(profile.admin) || adminFromRoles,
  }
}

function createZitadelClient() {
  const authority = import.meta.env.VITE_ZITADEL_AUTHORITY
  const clientId = import.meta.env.VITE_ZITADEL_CLIENT_ID
  if (!authority || !clientId) return null

  return createZitadelAuth({
    authority,
    client_id: clientId,
    redirect_uri: `${window.location.origin}/callback`,
    post_logout_redirect_uri: `${window.location.origin}/login`,
    scope: 'openid profile email',
  })
}

const zitadel = createZitadelClient()

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(readStoredSession)
  const [ready, setReady] = useState(() => Boolean(readStoredSession()) || !zitadel)

  useEffect(() => {
    if (session || !zitadel) return

    void zitadel.userManager.getUser().then((oidcUser) => {
      if (oidcUser) {
        const next: Session = {
          user: usuarioFromProfile(oidcUser.profile as Record<string, unknown>),
          token: oidcUser.access_token ?? oidcUser.id_token ?? null,
          source: 'zitadel',
        }
        storeSession(next)
        setSession(next)
      }
      setReady(true)
    })
  }, [session])

  const loginWithZitadel = useCallback(() => {
    if (!zitadel) return
    void zitadel.authorize()
  }, [])

  const loginDev = useCallback((user: Usuario) => {
    const next: Session = { user, token: null, source: 'dev' }
    storeSession(next)
    setSession(next)
  }, [])

  const completeZitadelCallback = useCallback(async () => {
    if (!zitadel) {
      throw new Error('Zitadel não configurado')
    }
    const oidcUser = await zitadel.userManager.signinRedirectCallback()
    const next: Session = {
      user: usuarioFromProfile(oidcUser.profile as Record<string, unknown>),
      token: oidcUser.access_token ?? oidcUser.id_token ?? null,
      source: 'zitadel',
    }
    storeSession(next)
    setSession(next)
  }, [])

  const logout = useCallback(async () => {
    const source = session?.source
    storeSession(null)
    setSession(null)
    if (source === 'zitadel' && zitadel) {
      await zitadel.signout()
    }
  }, [session?.source])

  const value = useMemo<AuthContextValue>(
    () => ({
      ready,
      user: session?.user ?? null,
      token: session?.token ?? null,
      zitadelEnabled: Boolean(zitadel),
      loginWithZitadel,
      loginDev,
      completeZitadelCallback,
      logout,
    }),
    [
      ready,
      session,
      loginWithZitadel,
      loginDev,
      completeZitadelCallback,
      logout,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth deve ser usado dentro de AuthProvider')
  }
  return context
}
