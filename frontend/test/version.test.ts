import { describe, expect, it } from 'vitest'
import { bumpVersion, formatVersion } from '../src/version'

describe('versão', () => {
  it('formata o patch com dois dígitos', () => {
    expect(formatVersion(1, 2, 3)).toBe('v1.2.03')
  })

  it('parte de v0.0.00 quando ainda não há versão', () => {
    expect(bumpVersion(null, 'patch')).toBe('v0.0.01')
    expect(bumpVersion(undefined, 'minor')).toBe('v0.1.00')
  })

  it('zera os números menores ao subir major ou minor', () => {
    expect(bumpVersion('v1.4.09', 'major')).toBe('v2.0.00')
    expect(bumpVersion('v1.4.09', 'minor')).toBe('v1.5.00')
    expect(bumpVersion('v1.4.09', 'patch')).toBe('v1.4.10')
  })
})
