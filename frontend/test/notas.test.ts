import { describe, expect, it } from 'vitest'
import { sanitizarNotas, textoVisivelNotas } from '../src/notas'

describe('notas', () => {
  it('mantém negrito, itálico, sublinhado e destaque', () => {
    const html = sanitizarNotas(
      '<p>Base <strong>legal</strong> e <em>contexto</em> <u>citado</u> <mark class="hl-azul">ASPS</mark>.</p>',
    )
    expect(html).toContain('<strong>legal</strong>')
    expect(html).toContain('<em>contexto</em>')
    expect(html).toContain('<u>citado</u>')
    expect(html).toContain('<mark class="hl-azul">ASPS</mark>')
  })

  it('converte o estilo gerado pelo editor', () => {
    expect(
      sanitizarNotas(
        '<span style="font-weight: bold">lei</span> <span style="background-color: rgb(255, 224, 138)">mínimo</span>',
      ),
    ).toBe('<strong>lei</strong> <mark class="hl-amarelo">mínimo</mark>')
  })

  it('remove script, links e atributos perigosos', () => {
    const html = sanitizarNotas(
      '<p onclick="alert(1)">ok</p><script>alert(1)</script><a href="javascript:alert(1)">link</a><img src=x onerror=alert(1)>',
    )
    expect(html).toBe('<p>ok</p>link')
    expect(html).not.toContain('script')
    expect(html).not.toContain('onclick')
    expect(html).not.toContain('javascript')
  })

  it('trata anotação só com espaço como vazia', () => {
    expect(sanitizarNotas('<p><br></p>')).toBe('')
    expect(textoVisivelNotas('<p>Art. 198</p>')).toBe('Art. 198')
  })
})
