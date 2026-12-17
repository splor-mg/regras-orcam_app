import { describe, expect, it } from 'vitest'
import {
  filtersFromState,
  paths,
  returnLocationFrom,
  withInactive,
} from '../src/paths'

describe('paths', () => {
  it('codifica equipe, pacote, versão e cada parte do nome da regra', () => {
    expect(paths.rule('DCAF', 'relatórios', 'v1.0.00', 'fiscal/icms', 'edit')).toBe(
      '/teams/DCAF/relat%C3%B3rios/v1.0.00/r/edit/fiscal/icms',
    )
  })

  it('marca a lista de inativos sem duplicar o parâmetro quando a rota já tem busca', () => {
    expect(withInactive('/teams/DCAF', false)).toBe('/teams/DCAF')
    expect(withInactive('/teams/DCAF', true)).toBe('/teams/DCAF?inativos=1')
    expect(withInactive('/teams/DCAF?visao=pastas', true)).toBe(
      '/teams/DCAF?visao=pastas&inativos=1',
    )
  })

  it('lê o filtro de inativos só de um estado de navegação', () => {
    expect(filtersFromState(null)).toEqual({})
    expect(filtersFromState({ packagesInactive: 1 })).toEqual({
      packagesInactive: true,
    })
  })

  it('ignora um retorno que não é um caminho interno', () => {
    expect(returnLocationFrom({})).toBeNull()
    expect(returnLocationFrom({ returnTo: { pathname: '//evil.test' } })).toBeNull()
    expect(returnLocationFrom({ returnTo: { pathname: 'teams' } })).toBeNull()
    expect(
      returnLocationFrom({
        returnTo: { pathname: '/teams/DCAF', search: '?inativos=1', state: { a: 1 } },
      }),
    ).toEqual({
      pathname: '/teams/DCAF',
      search: '?inativos=1',
      state: { a: 1 },
    })
  })
})
