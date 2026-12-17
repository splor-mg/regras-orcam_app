import { afterEach, describe, expect, it, vi } from 'vitest'
import { endSession, generateReportPdf, getPackages, getTeams, setUnauthorizedHandler } from '../src/api'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  setUnauthorizedHandler(() => {})
})

describe('api', () => {
  it('envia a sessão e codifica o nome da equipe', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Response.json([])))
    await getPackages('DCAF/MG')
    const [url, init] = vi.mocked(fetch).mock.calls[0]
    expect(url).toBe('/api/teams/DCAF%2FMG')
    expect(init).toMatchObject({ credentials: 'include', method: 'GET' })
  })

  it('encerra a sessão quando o servidor responde sem corpo', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response(null, { status: 204 })),
    )
    await expect(endSession()).resolves.toBeUndefined()
  })

  it('avisa a sessão expirada e usa o detalhe devolvido pela API', async () => {
    const aviso = vi.fn()
    setUnauthorizedHandler(aviso)
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Response.json({ detail: 'Sessão expirada' }, { status: 401 })),
    )
    await expect(getTeams()).rejects.toMatchObject({
      name: 'ApiError',
      message: 'Sessão expirada',
      status: 401,
    })
    expect(aviso).toHaveBeenCalledOnce()
  })

  it('mantém a mensagem genérica quando a resposta não é JSON', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => new Response('nope', { status: 500 })),
    )
    await expect(getTeams()).rejects.toThrow('Falha ao chamar /teams (500)')
  })

  it('baixa o PDF com o nome enviado pelo servidor', async () => {
    const blob = new Blob(['%PDF'], { type: 'application/pdf' })
    vi.stubGlobal(
      'fetch',
      vi.fn(
        async () =>
          new Response(blob, {
            status: 200,
            headers: {
              'Content-Disposition': 'attachment; filename="DCAF-relatorio.pdf"',
            },
          }),
      ),
    )
    const nomes: string[] = []
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:pdf')
    vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => {})
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      nomes.push(this.download)
    })

    await generateReportPdf({
      teamName: 'DCAF',
      packageName: 'relatórios',
      version: 'atual',
      ruleNames: ['icms', 'ipi'],
      year: 2026,
    })

    const [url] = vi.mocked(fetch).mock.calls[0]
    expect(String(url)).toContain('/api/reports/pdf?')
    expect(String(url)).toContain('team=DCAF')
    expect(String(url)).toContain('package=relat%C3%B3rios')
    expect(String(url)).toContain('rule=icms')
    expect(String(url)).toContain('rule=ipi')
    expect(String(url)).toContain('year=2026')
    expect(nomes).toEqual(['DCAF-relatorio.pdf'])
  })
})
