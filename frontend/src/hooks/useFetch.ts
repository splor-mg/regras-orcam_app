import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../api'
import { useAuth } from '../contexts/AuthContext'
import { useCatalogRevision } from '../contexts/CatalogRevision'

type FetchState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error'; message: string; httpStatus?: number }
  | { status: 'ready'; data: T }

type FetchResult<T> =
  | { path: string; status: 'error'; message: string; httpStatus?: number }
  | { path: string; status: 'ready'; data: T }

export function useFetch<T>(
  path: string | null,
  fetcher: (signal: AbortSignal, token: string | null) => Promise<T>,
) {
  const { token } = useAuth()
  const revision = useCatalogRevision()
  const seenRevision = useRef(revision)
  const [result, setResult] = useState<FetchResult<T> | null>(null)
  const [tick, setTick] = useState(0)

  const refetch = useCallback(() => setTick((value) => value + 1), [])

  useEffect(() => {
    const previous = seenRevision.current
    if (previous === revision) return
    seenRevision.current = revision
    if (previous == null) return
    refetch()
  }, [revision, refetch])

  useEffect(() => {
    if (!path) return

    const controller = new AbortController()
    const requestedPath = path

    fetcher(controller.signal, token)
      .then((data) => {
        setResult({ path: requestedPath, status: 'ready', data })
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') {
          return
        }
        const httpStatus = error instanceof ApiError ? error.status : undefined
        setResult({
          path: requestedPath,
          status: 'error',
          httpStatus,
          message:
            httpStatus === 404
              ? 'Registro não encontrado.'
              : 'Não foi possível carregar os dados. Verifique se a API está em execução.',
        })
      })

    return () => controller.abort()
  }, [path, token, tick, fetcher])

  let state: FetchState<T>
  if (!path) {
    state = { status: 'idle' }
  } else if (!result || result.path !== path) {
    state = { status: 'loading' }
  } else if (result.status === 'ready') {
    state = { status: 'ready', data: result.data }
  } else {
    state = {
      status: 'error',
      message: result.message,
      httpStatus: result.httpStatus,
    }
  }

  return { ...state, refetch }
}
