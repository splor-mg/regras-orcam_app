import { QueryClient } from '@tanstack/react-query'
import { ApiError } from '../api'

/** Listas do catálogo. A revisão do servidor invalida estas chaves; a gravação local também. */
export const CATALOG_STALE_TIME = 5 * 60 * 1000

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: CATALOG_STALE_TIME,
      gcTime: 10 * 60 * 1000,
      retry: (failureCount, error) => {
        if (
          error instanceof ApiError &&
          (error.status === 400 || error.status === 401 || error.status === 403)
        ) {
          return false
        }
        return failureCount < 4
      },
      retryDelay: (attempt) => Math.min(300 * 2 ** attempt, 3000),
      refetchOnWindowFocus: false,
    },
  },
})

export const catalogKeys = {
  teams: (token: string | null) => ['catalog', 'teams', token] as const,
  packages: (token: string | null, teamName: string) =>
    ['catalog', 'packages', teamName, token] as const,
  versions: (token: string | null, teamName: string, packageName: string) =>
    ['catalog', 'package', teamName, packageName, 'versions', token] as const,
  etiquetas: (
    token: string | null,
    teamName: string,
    packageName: string,
    version: string,
  ) =>
    ['catalog', 'package', teamName, packageName, 'etiquetas', version, token] as const,
  rules: (
    token: string | null,
    teamName: string,
    packageName: string,
    version: string,
    status: 'active' | 'inactive',
  ) =>
    ['catalog', 'package', teamName, packageName, 'rules', version, status, token] as const,
}

export function invalidateCatalogQueries(client: QueryClient) {
  return client.invalidateQueries({ queryKey: ['catalog'] })
}

export function invalidatePackageCatalog(
  client: QueryClient,
  teamName: string,
  packageName: string,
) {
  return Promise.all([
    client.invalidateQueries({
      queryKey: ['catalog', 'package', teamName, packageName],
    }),
    client.invalidateQueries({
      queryKey: ['catalog', 'packages', teamName],
    }),
  ])
}

export function rulesLoadMessage(error: unknown) {
  if (error instanceof ApiError && error.status === 404) {
    return 'Pacote ou versão não encontrados.'
  }
  if (error instanceof ApiError) return error.message
  return 'Não foi possível carregar as regras.'
}
