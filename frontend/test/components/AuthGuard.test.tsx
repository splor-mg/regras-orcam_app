import { render, screen } from '@testing-library/react'
import type { ReactNode } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import type { Usuario } from '../../src/types'
import { AuthGuard } from '../../src/components/AuthGuard'

const sessao = vi.hoisted(() => ({
  ready: false,
  user: null as Usuario | null,
}))

vi.mock('../../src/contexts/AuthContext', () => ({
  useAuth: () => ({ ready: sessao.ready, user: sessao.user }),
}))

vi.mock('../../src/components/layout/AppLayout', () => ({
  AppLayout: ({ children }: { children: ReactNode }) => children,
}))

const membro: Usuario = {
  id: '2',
  nome: 'Bia',
  email: 'bia@example.com',
  login: 'bia',
  equipes: ['DCAF'],
  admin: false,
}

function renderGuard() {
  return render(
    <MemoryRouter initialEntries={['/teams']}>
      <Routes>
        <Route element={<AuthGuard />}>
          <Route path="/teams" element={<p>Equipes</p>} />
        </Route>
        <Route path="/login" element={<p>Login</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('AuthGuard', () => {
  it('espera a sessão antes de decidir a rota', () => {
    sessao.ready = false
    sessao.user = null
    renderGuard()
    expect(screen.getByText('Carregando sessão…')).toBeInTheDocument()
  })

  it('manda quem não entrou para o login', () => {
    sessao.ready = true
    sessao.user = null
    renderGuard()
    expect(screen.getByText('Login')).toBeInTheDocument()
  })

  it('mostra a página protegida para quem já entrou', () => {
    sessao.ready = true
    sessao.user = membro
    renderGuard()
    expect(screen.getByText('Equipes')).toBeInTheDocument()
  })
})
