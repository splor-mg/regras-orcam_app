import { describe, expect, it } from 'vitest'
import { hexAlpha, hexToRgb, inkOn, normalizeHex, rgbToHex, rgbToHsv } from '../src/color'

describe('cores', () => {
  it('normaliza um hex de seis dígitos e rejeita o resto', () => {
    expect(normalizeHex(' e45a8c ')).toBe('#E45A8C')
    expect(normalizeHex('#fff')).toBeNull()
    expect(normalizeHex('vermelho')).toBeNull()
  })

  it('converte hex e rgb nos dois sentidos', () => {
    expect(hexToRgb('#E45A8C')).toEqual({ r: 228, g: 90, b: 140 })
    expect(rgbToHex(228.2, -4, 300)).toBe('#E400FF')
  })

  it('escolhe tinta escura no fundo claro e clara no fundo escuro', () => {
    expect(inkOn('#ffffff')).toBe('#1c1917')
    expect(inkOn('#111111')).toBe('#ffffff')
  })

  it('aplica o alfa sem alterar o hex', () => {
    expect(hexAlpha('#000000', 0.4)).toBe('rgba(0, 0, 0, 0.4)')
  })

  it('calcula o matiz do vermelho puro', () => {
    expect(rgbToHsv(255, 0, 0)).toEqual({ h: 0, s: 1, v: 1 })
  })
})
