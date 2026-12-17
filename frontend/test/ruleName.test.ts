import { describe, expect, it } from 'vitest'
import { ruleNameError } from '../src/ruleName'

describe('ruleNameError', () => {
  it('recusa nome vazio, com barra ou com espaço', () => {
    const mensagem = 'Informe um nome de regra válido (letras, números, _ ou -).'
    expect(ruleNameError('  ', [])).toBe(mensagem)
    expect(ruleNameError('pasta/regra', [])).toBe(mensagem)
    expect(ruleNameError('nome inválido', [])).toBe(mensagem)
  })

  it('recusa o mesmo nome no pacote, sem distinguir maiúsculas', () => {
    expect(ruleNameError(' ICMS ', ['icms'])).toBe(
      'O nome ICMS já existe neste pacote. Um pacote não pode ter regras com o mesmo nome.',
    )
  })

  it('aceita o mesmo texto quando ele só aparece em outro pacote', () => {
    expect(ruleNameError('icms', [])).toBeNull()
  })
})
