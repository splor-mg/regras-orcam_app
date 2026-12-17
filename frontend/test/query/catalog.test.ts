import { describe, expect, it } from 'vitest'
import { ApiError } from '../../src/api'
import { catalogKeys, queryClient, rulesLoadMessage } from '../../src/query/catalog'

describe('consultas do catálogo', () => {
  it('não repete erro de permissão e limita as outras tentativas', () => {
    const retry = queryClient.getDefaultOptions().queries?.retry
    if (typeof retry !== 'function') {
      throw new Error('A política de repetição do catálogo não está configurada.')
    }
    expect(retry(1, new ApiError('proibido', 403))).toBe(false)
    expect(retry(1, new ApiError('sessão', 401))).toBe(false)
    expect(retry(1, new ApiError('pedido', 400))).toBe(false)
    expect(retry(3, new ApiError('falha', 500))).toBe(true)
    expect(retry(4, new Error('rede'))).toBe(false)
  })

  it('explica regra ou pacote ausente e preserva a mensagem da API', () => {
    expect(rulesLoadMessage(new ApiError('sumiu', 404))).toBe(
      'Pacote ou versão não encontrados.',
    )
    expect(rulesLoadMessage(new ApiError('pacote inativo', 409))).toBe(
      'pacote inativo',
    )
    expect(rulesLoadMessage(new Error('x'))).toBe(
      'Não foi possível carregar as regras.',
    )
  })

  it('separa as chaves por sessão, pacote e versão', () => {
    expect(catalogKeys.rules('tok', 'DCAF', 'relatorios', 'atual', 'active')).toEqual([
      'catalog',
      'package',
      'DCAF',
      'relatorios',
      'rules',
      'atual',
      'active',
      'tok',
    ])
  })
})
