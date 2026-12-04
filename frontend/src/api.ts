import type {
  AcessoLinha,
  Acessos,
  Etiquetas,
  ChangelogEntry,
  ChangelogGroup,
  Equipe,
  Pacote,
  Regra,
  RegraJDM,
  Usuario,
} from './types'

const API_BASE = '/api'

let unauthorized: (() => void) | null = null

export function setUnauthorizedHandler(handler: () => void) {
  unauthorized = handler
}

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

type RequestOptions = {
  signal?: AbortSignal
  token?: string | null
  body?: unknown
  user?: Usuario | null
}

async function request<T>(
  method: string,
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const headers: HeadersInit = {}
  const body = options.body
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    credentials: 'include',
    signal: options.signal,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (response.status === 401) {
    unauthorized?.()
  }

  if (!response.ok) {
    let message = `Falha ao chamar ${path} (${response.status})`
    try {
      const payload = (await response.json()) as { detail?: unknown }
      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        message = payload.detail
      }
    } catch {
      /* keep fallback */
    }
    throw new ApiError(message, response.status)
  }

  if (response.status === 204) {
    return undefined as T
  }

  const contentType = response.headers.get('content-type') ?? ''
  if (!contentType.includes('application/json')) {
    return undefined as T
  }

  return response.json() as Promise<T>
}

function getJson<T>(path: string, options?: RequestOptions) {
  return request<T>('GET', path, options)
}

function sendJson<T>(
  method: 'POST' | 'PUT',
  path: string,
  options?: RequestOptions,
) {
  return request<T>(method, path, options)
}

export function getTeams(options?: RequestOptions) {
  return getJson<Equipe[]>('/teams', options)
}

export function getPackages(teamName: string, options?: RequestOptions) {
  return getJson<Pacote[]>(
    `/teams/${encodeURIComponent(teamName)}`,
    options,
  )
}

export function createPackage(
  teamName: string,
  payload: { nome: string; descricao: string },
  options?: RequestOptions,
) {
  return sendJson<Pacote>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/packages`,
    { ...options, body: payload },
  )
}

export function updatePackage(
  teamName: string,
  packageName: string,
  payload: { nome: string; descricao: string },
  options?: RequestOptions,
) {
  return sendJson<Pacote>(
    'PUT',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}`,
    { ...options, body: payload },
  )
}

export function getPackageVersions(
  teamName: string,
  packageName: string,
  options?: RequestOptions,
) {
  return getJson<string[]>(
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/versions`,
    options,
  )
}

export function getPackageChangelog(
  teamName: string,
  packageName: string,
  options?: RequestOptions,
) {
  return getJson<ChangelogGroup[]>(
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/changelog`,
    options,
  )
}

export function getPendingChanges(
  teamName: string,
  packageName: string,
  options?: RequestOptions,
) {
  return getJson<ChangelogEntry[]>(
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/pending-changes`,
    options,
  )
}

export function publishPackageVersion(
  teamName: string,
  packageName: string,
  bump: 'major' | 'patch',
  options?: RequestOptions,
) {
  return sendJson<{ version: string }>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/publish`,
    { ...options, body: { bump } },
  )
}

export function getRulesByVersion(
  teamName: string,
  packageName: string,
  version: string,
  options?: RequestOptions,
) {
  return getJson<Regra[]>(
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}`,
    options,
  )
}

export function getInactiveRulesByVersion(
  teamName: string,
  packageName: string,
  version: string,
  options?: RequestOptions,
) {
  return getJson<Regra[]>(
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/status/inactive`,
    options,
  )
}

export function getRuleJdm(
  teamName: string,
  packageName: string,
  version: string,
  ruleName: string,
  options?: RequestOptions,
) {
  const query = new URLSearchParams({ name: ruleName })
  return getJson<RegraJDM>(
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/rule?${query.toString()}`,
    options,
  )
}

export function deactivatePackage(
  teamName: string,
  packageName: string,
  options?: RequestOptions,
) {
  return sendJson<void>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/deactivate`,
    { ...options, body: {} },
  )
}

export function activatePackage(
  teamName: string,
  packageName: string,
  options?: RequestOptions,
) {
  return sendJson<void>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/activate`,
    { ...options, body: {} },
  )
}

export function deactivateRule(
  teamName: string,
  packageName: string,
  version: string,
  payload: { nome: string; description: string },
  options?: RequestOptions,
) {
  return sendJson<{ version: string }>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/rule/deactivate`,
    { ...options, body: payload },
  )
}

export function activateRule(
  teamName: string,
  packageName: string,
  version: string,
  ruleName: string,
  options?: RequestOptions,
) {
  return sendJson<void>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/rule/activate`,
    { ...options, body: { nome: ruleName } },
  )
}

function etiquetasPath(teamName: string, packageName: string, version: string) {
  return `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/etiquetas`
}

export function getEtiquetas(
  teamName: string,
  packageName: string,
  version: string,
  options?: RequestOptions,
) {
  return getJson<Etiquetas>(etiquetasPath(teamName, packageName, version), options)
}

export function createEtiqueta(
  teamName: string,
  packageName: string,
  version: string,
  payload: { nome: string; cor: string },
  options?: RequestOptions,
) {
  return sendJson<void>('POST', etiquetasPath(teamName, packageName, version), {
    ...options,
    body: payload,
  })
}

export function updateEtiqueta(
  teamName: string,
  packageName: string,
  version: string,
  payload: { nome: string; novo_nome?: string; cor?: string },
  options?: RequestOptions,
) {
  return sendJson<void>('PUT', etiquetasPath(teamName, packageName, version), {
    ...options,
    body: payload,
  })
}

export function deleteEtiqueta(
  teamName: string,
  packageName: string,
  version: string,
  nome: string,
  options?: RequestOptions,
) {
  return sendJson<void>(
    'POST',
    `${etiquetasPath(teamName, packageName, version)}/delete`,
    { ...options, body: { nome } },
  )
}

export function assignEtiqueta(
  teamName: string,
  packageName: string,
  version: string,
  payload: { nome: string; etiqueta: string },
  options?: RequestOptions,
) {
  return sendJson<void>(
    'POST',
    `${etiquetasPath(teamName, packageName, version)}/assign`,
    { ...options, body: payload },
  )
}

export function saveRuleJdm(
  teamName: string,
  packageName: string,
  version: string,
  ruleName: string,
  payload: {
    jdm: Record<string, unknown>
    description: string
    importante: boolean
  },
  options?: RequestOptions,
) {
  const query = new URLSearchParams({ name: ruleName })
  return sendJson<{ version: string }>(
    'PUT',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/rule?${query.toString()}`,
    { ...options, body: payload },
  )
}

export function createRule(
  teamName: string,
  packageName: string,
  version: string,
  payload: {
    nome: string
    jdm: Record<string, unknown>
    description: string
  },
  options?: RequestOptions,
) {
  return sendJson<{ version: string; regra: Regra }>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/rules`,
    { ...options, body: payload },
  )
}

export function renameRule(
  teamName: string,
  packageName: string,
  version: string,
  ruleName: string,
  nome: string,
  options?: RequestOptions,
) {
  const query = new URLSearchParams({ name: ruleName })
  return sendJson<{ version: string }>(
    'PUT',
    `/teams/${encodeURIComponent(teamName)}/${encodeURIComponent(packageName)}/${encodeURIComponent(version)}/rule/name?${query.toString()}`,
    { ...options, body: { nome } },
  )
}

function nomeDoPdf(cabecalho: string | null): string | null {
  if (!cabecalho) return null
  const encontrado = /filename="([^"]+)"/.exec(cabecalho)
  return encontrado?.[1] ?? null
}

function baixarArquivo(blob: Blob, nome: string) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = nome
  link.click()
  URL.revokeObjectURL(url)
}

export async function generateReportPdf(
  params: {
    teamName: string
    packageName: string
    version: string
    ruleNames?: string[]
    year?: number
  },
  options?: RequestOptions,
) {
  const query = new URLSearchParams({
    team: params.teamName,
    package: params.packageName,
    version: params.version,
  })
  for (const ruleName of params.ruleNames ?? []) {
    query.append('rule', ruleName)
  }
  if (params.year != null) {
    query.set('year', String(params.year))
  }
  const response = await fetch(`${API_BASE}/reports/pdf?${query.toString()}`, {
    method: 'GET',
    credentials: 'include',
    signal: options?.signal,
  })
  if (response.status === 401) {
    unauthorized?.()
  }
  if (!response.ok) {
    let message =
      'Não foi possível gerar o relatório: o servidor respondeu sem explicar o erro.'
    try {
      const payload = (await response.json()) as { detail?: unknown }
      if (typeof payload.detail === 'string' && payload.detail.trim()) {
        message = payload.detail
      }
    } catch {
      /* keep fallback */
    }
    throw new ApiError(message, response.status)
  }
  const blob = await response.blob()
  const nome = nomeDoPdf(response.headers.get('Content-Disposition')) ?? 'relatorio.pdf'
  baixarArquivo(blob, nome)
}

export function getMe(options?: RequestOptions) {
  return getJson<Usuario>('/auth/me', options)
}

export function endSession() {
  return request<void>('POST', '/auth/logout')
}

export function getAcessos(options?: RequestOptions) {
  return getJson<Acessos>('/settings/acessos', options)
}

export function saveAcessos(linhas: AcessoLinha[], options?: RequestOptions) {
  return sendJson<Acessos>('PUT', '/settings/acessos', {
    ...options,
    body: { linhas },
  })
}

export function createTeam(
  payload: { nome: string; descricao: string },
  options?: RequestOptions,
) {
  return sendJson<Equipe>('POST', '/teams', { ...options, body: payload })
}

export function updateTeam(
  teamName: string,
  payload: { nome: string; descricao: string },
  options?: RequestOptions,
) {
  return sendJson<Equipe>('PUT', `/teams/${encodeURIComponent(teamName)}`, {
    ...options,
    body: payload,
  })
}

export function deactivateTeam(teamName: string, options?: RequestOptions) {
  return sendJson<void>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/deactivate`,
    { ...options, body: {} },
  )
}

export function activateTeam(teamName: string, options?: RequestOptions) {
  return sendJson<void>(
    'POST',
    `/teams/${encodeURIComponent(teamName)}/activate`,
    { ...options, body: {} },
  )
}
