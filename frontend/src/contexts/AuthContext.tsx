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
import { endSession, getMe, setUnauthorizedHandler } from '../api'
import { queryClient } from '../query/catalog'
import type { Usuario } from '../types'

type AuthContextValue = {
  ready: boolean
  user: Usuario | null
  token: string | null
  login: () => void
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Usuario | null>(null)
  const [ready, setReady] = useState(false)

  useEffect(() => {
    setUnauthorizedHandler(() => setUser(null))
    const controller = new AbortController()
    getMe({ signal: controller.signal })
      .then((me) => setUser(me))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setUser(null)
      })
      .finally(() => setReady(true))
    return () => controller.abort()
  }, [])

  const login = useCallback(() => {
    window.location.assign('/api/auth/login')
  }, [])

  const logout = useCallback(async () => {
    try {
      await endSession()
    } catch {
      /* a sessão já pode ter expirado */
    }
    queryClient.clear()
    setUser(null)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      ready,
      user,
      token: user?.id ?? null,
      login,
      logout,
    }),
    [ready, user, login, logout],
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
