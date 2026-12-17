import { describe, expect, it } from 'vitest'
import { formatDateBR } from '../src/dates'

describe('formatDateBR', () => {
  it('troca ano-mês-dia por dia/mês/ano', () => {
    expect(formatDateBR('2026-12-17')).toBe('17/12/2026')
  })

  it('devolve o texto original quando a data não tem as três partes', () => {
    expect(formatDateBR('17/12/2026')).toBe('17/12/2026')
  })
})
