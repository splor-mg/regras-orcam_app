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

export const paths = {
  login: '/login',
  callback: '/callback',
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
