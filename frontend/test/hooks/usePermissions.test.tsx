import { renderHook } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import type { Usuario } from '../../src/types'
import { usePermissions } from '../../src/hooks/usePermissions'

const sessao = vi.hoisted(() => ({
  user: null as Usuario | null,
}))

vi.mock('../../src/contexts/AuthContext', () => ({
  useAuth: () => ({ user: sessao.user }),
}))

const membro: Usuario = {
  id: '2',
  nome: 'Bia',
  email: 'bia@example.com',
  login: 'bia',
  equipes: ['DCAF'],
  admin: false,
}

describe('usePermissions', () => {
  it('libera a edição para quem é da equipe e para o admin', () => {
    sessao.user = membro
    const daEquipe = renderHook(() => usePermissions('DCAF'))
    expect(daEquipe.result.current).toMatchObject({
      canEdit: true,
      canCreate: true,
      canDelete: true,
      isAdmin: false,
      isMember: true,
    })

    sessao.user = { ...membro, equipes: [], admin: true }
    const admin = renderHook(() => usePermissions('OUTRA'))
    expect(admin.result.current.isMember).toBe(true)
    expect(admin.result.current.isAdmin).toBe(true)
  })

  it('esconde a edição de quem não pertence à equipe', () => {
    sessao.user = { ...membro, equipes: ['OUTRA'] }
    const { result } = renderHook(() => usePermissions('DCAF'))
    expect(result.current.canCreate).toBe(false)
    expect(result.current.canEdit).toBe(false)
    expect(result.current.isMember).toBe(false)
  })
})
