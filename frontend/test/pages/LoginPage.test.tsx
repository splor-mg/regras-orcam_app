import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import type { Usuario } from '../../src/types'
import { LoginPage } from '../../src/pages/LoginPage'

const sessao = vi.hoisted(() => ({
  ready: true,
  user: null as Usuario | null,
  login: vi.fn(),
}))

vi.mock('../../src/contexts/AuthContext', () => ({
  useAuth: () => sessao,
}))

const membro: Usuario = {
  id: '2',
  nome: 'Bia',
  email: 'bia@example.com',
  login: 'bia',
  equipes: ['DCAF'],
  admin: false,
}

function renderLogin(search = '') {
  return render(
    <MemoryRouter initialEntries={[`/login${search}`]}>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/teams" element={<p>Equipes</p>} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('LoginPage', () => {
  it('mostra o motivo quando o GitHub recusa a entrada', () => {
    sessao.ready = true
    sessao.user = null
    renderLogin('?erro=fora')
    expect(
      screen.getByText('Sua conta GitHub não faz parte da organização.'),
    ).toBeInTheDocument()
  })

  it('começa o login pelo GitHub', async () => {
    sessao.ready = true
    sessao.user = null
    sessao.login.mockClear()
    const user = userEvent.setup()
    renderLogin()
    await user.click(screen.getByRole('button', { name: 'Entrar com o GitHub' }))
    expect(sessao.login).toHaveBeenCalledOnce()
  })

  it('segue para as equipes quando a sessão já existe', () => {
    sessao.ready = true
    sessao.user = membro
    renderLogin()
    expect(screen.getByText('Equipes')).toBeInTheDocument()
  })
})
