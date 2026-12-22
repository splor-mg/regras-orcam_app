import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AuthProvider, useAuth } from '../../src/contexts/AuthContext'
import type { Usuario } from '../../src/types'

const api = vi.hoisted(() => ({
  getMe: vi.fn(),
  endSession: vi.fn(),
  unauthorized: null as null | (() => void),
}))

vi.mock('../../src/api', async () => {
  const actual = await vi.importActual<typeof import('../../src/api')>(
    '../../src/api',
  )
  return {
    ...actual,
    getMe: (...args: unknown[]) => api.getMe(...args),
    endSession: (...args: unknown[]) => api.endSession(...args),
    setUnauthorizedHandler: (handler: () => void) => {
      api.unauthorized = handler
    },
  }
})

const membro: Usuario = {
  id: '2',
  nome: 'Bia',
  email: 'bia@example.com',
  login: 'bia',
  equipes: ['DCAF'],
  admin: false,
}

function Sessao() {
  const { ready, user, logout } = useAuth()
  return (
    <div>
      <p>{ready ? 'pronta' : 'carregando'}</p>
      <p>{user?.nome ?? 'anonimo'}</p>
      <button type="button" onClick={() => void logout()}>
        sair
      </button>
    </div>
  )
}

describe('AuthProvider', () => {
  beforeEach(() => {
    api.getMe.mockReset()
    api.endSession.mockReset()
    api.unauthorized = null
  })

  it('publica a pessoa quando a sessão existe', async () => {
    api.getMe.mockResolvedValue(membro)
    render(
      <AuthProvider>
        <Sessao />
      </AuthProvider>,
    )
    expect(await screen.findByText('Bia')).toBeInTheDocument()
    expect(screen.getByText('pronta')).toBeInTheDocument()
  })

  it('segue sem pessoa quando a consulta da sessão falha', async () => {
    api.getMe.mockRejectedValue(new Error('sem sessão'))
    render(
      <AuthProvider>
        <Sessao />
      </AuthProvider>,
    )
    expect(await screen.findByText('pronta')).toBeInTheDocument()
    expect(screen.getByText('anonimo')).toBeInTheDocument()
  })

  it('esquece a pessoa quando a API recusa o acesso', async () => {
    api.getMe.mockResolvedValue(membro)
    render(
      <AuthProvider>
        <Sessao />
      </AuthProvider>,
    )
    expect(await screen.findByText('Bia')).toBeInTheDocument()
    expect(api.unauthorized).toEqual(expect.any(Function))
    act(() => {
      api.unauthorized?.()
    })
    expect(screen.getByText('anonimo')).toBeInTheDocument()
  })

  it('encerra a sessão no logout', async () => {
    api.getMe.mockResolvedValue(membro)
    api.endSession.mockResolvedValue(undefined)
    const user = userEvent.setup()
    render(
      <AuthProvider>
        <Sessao />
      </AuthProvider>,
    )
    expect(await screen.findByText('Bia')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'sair' }))
    expect(await screen.findByText('anonimo')).toBeInTheDocument()
    expect(api.endSession).toHaveBeenCalledOnce()
  })
})
