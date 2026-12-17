import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router'
import type { Pacote, Usuario } from '../../src/types'
import { RulesPage } from '../../src/pages/RulesPage'

function pacoteAtivo(): Pacote {
  return {
    id: 'relatorios',
    nome: 'Relatórios',
    descricao: 'Contas',
    equipe: {
      id: 'DCAF',
      nome: 'DCAF',
      descricao: '',
      ativa: true,
    },
    ativa: true,
    latest_version: 'v1.0.00',
    source_url: '',
  }
}

const dados = vi.hoisted(() => ({
  pacote: null as Pacote | null,
}))

const sessao = vi.hoisted(() => ({
  user: null as Usuario | null,
  token: 'tok' as string | null,
}))

vi.mock('../../src/api', () => ({
  getPackageVersions: vi.fn(async () => ['v1.0.00']),
  getPackages: vi.fn(async () => (dados.pacote ? [dados.pacote] : [])),
  getEtiquetas: vi.fn(async () => ({ etiqueta_cor: {}, etiqueta_regra: {} })),
  getRulesByVersion: vi.fn(async () => []),
  deleteRule: vi.fn(),
}))

vi.mock('../../src/contexts/AuthContext', () => ({
  useAuth: () => ({
    user: sessao.user,
    token: sessao.token,
    ready: true,
    login: vi.fn(),
    logout: vi.fn(),
  }),
}))

vi.mock('../../src/contexts/UIContext', () => ({
  useUI: () => ({ confirm: vi.fn() }),
}))

const membro: Usuario = {
  id: '2',
  nome: 'Bia',
  email: 'bia@example.com',
  login: 'bia',
  equipes: ['DCAF'],
  admin: false,
}

function renderRules(version = 'atual') {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/teams/DCAF/relatorios/${version}`]}>
        <Routes>
          <Route
            path="/teams/:teamId/:packageId/:version"
            element={<RulesPage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

async function titulo() {
  return screen.findByRole('heading', { name: 'Relatórios' })
}

describe('RulesPage', () => {
  beforeEach(() => {
    localStorage.clear()
    dados.pacote = pacoteAtivo()
    sessao.user = membro
  })

  it('oferece nova regra a quem é da equipe na versão atual', async () => {
    renderRules()
    await titulo()
    expect(screen.getByRole('button', { name: 'Nova regra' })).toBeInTheDocument()
  })

  it('esconde nova regra de quem não é da equipe', async () => {
    sessao.user = { ...membro, equipes: ['OUTRA'] }
    renderRules()
    await titulo()
    expect(screen.queryByRole('button', { name: 'Nova regra' })).not.toBeInTheDocument()
  })

  it('esconde nova regra em versão antiga e em pacote inativo', async () => {
    renderRules('v1.0.00')
    await titulo()
    expect(screen.queryByRole('button', { name: 'Nova regra' })).not.toBeInTheDocument()

    cleanup()
    dados.pacote = { ...pacoteAtivo(), ativa: false }
    renderRules()
    await titulo()
    expect(screen.queryByRole('button', { name: 'Nova regra' })).not.toBeInTheDocument()
  })
})
