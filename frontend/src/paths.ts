function enc(value: string) {
  return encodeURIComponent(value)
}

function encPath(value: string) {
  return value
    .split('/')
    .filter(Boolean)
    .map(encodeURIComponent)
    .join('/')
}

export const CURRENT_VERSION = 'atual'
export const INACTIVE_PARAM = 'inativos'

export type NavFilters = {
  packagesInactive?: boolean
  rulesInactive?: boolean
}

export function withInactive(path: string, inactive: boolean) {
  if (!inactive) return path
  const join = path.includes('?') ? '&' : '?'
  return `${path}${join}${INACTIVE_PARAM}=1`
}

export function filtersFromState(state: unknown): NavFilters {
  if (!state || typeof state !== 'object') return {}
  const value = state as NavFilters
  return {
    packagesInactive: Boolean(value.packagesInactive),
    rulesInactive: Boolean(value.rulesInactive),
  }
}

export type ReturnLocation = {
  pathname: string
  search: string
  state?: unknown
}

export function returnLocationFrom(state: unknown): ReturnLocation | null {
  if (!state || typeof state !== 'object' || !('returnTo' in state)) return null
  const value = (state as { returnTo?: unknown }).returnTo
  if (!value || typeof value !== 'object') return null
  const page = value as Partial<ReturnLocation>
  if (
    typeof page.pathname !== 'string' ||
    !page.pathname.startsWith('/') ||
    page.pathname.startsWith('//')
  ) {
    return null
  }
  return {
    pathname: page.pathname,
    search: typeof page.search === 'string' ? page.search : '',
    state: page.state,
  }
}

export const paths = {
  login: '/login',
  teams: '/teams',
  team: (teamName: string) => `/teams/${enc(teamName)}`,
  package: (teamName: string, packageName: string) =>
    `/teams/${enc(teamName)}/${enc(packageName)}`,
  rules: (teamName: string, packageName: string, version: string) =>
    `/teams/${enc(teamName)}/${enc(packageName)}/${enc(version)}`,
  history: (teamName: string, packageName: string, version: string) =>
    `${paths.rules(teamName, packageName, version)}/historico`,
  rule: (
    teamName: string,
    packageName: string,
    version: string,
    ruleName: string,
    mode: 'view' | 'edit',
  ) =>
    `${paths.rules(teamName, packageName, version)}/r/${mode}/${encPath(ruleName)}`,
  newRule: (teamName: string, packageName: string, version: string) =>
    `${paths.rules(teamName, packageName, version)}/new/edit`,
  reports: '/reports',
  settings: '/settings',
  help: '/ajuda',
  helpSection: (sectionId: string) => `/ajuda/${enc(sectionId)}`,
}
