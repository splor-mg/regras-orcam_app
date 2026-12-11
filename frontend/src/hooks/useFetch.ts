import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../api'
import { useAuth } from '../contexts/AuthContext'
import { useCatalogRevision } from '../contexts/CatalogRevision'

const MAX_ATTEMPTS = 4

type FetchState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'error'; message: string; httpStatus?: number }
  | { status: 'ready'; data: T }

type FetchResult<T> =
  | { path: string; status: 'error'; message: string; httpStatus?: number }
  | { path: string; status: 'ready'; data: T }

function isAbort(error: unknown) {
  return error instanceof Error && error.name === 'AbortError'
}

function canRetry(error: unknown, attempt: number) {
  if (attempt + 1 >= MAX_ATTEMPTS) return false
  if (isAbort(error)) return false
  if (!(error instanceof ApiError)) return true
  return error.status !== 400 && error.status !== 401 && error.status !== 403
}

function wait(ms: number, signal: AbortSignal) {
  return new Promise<void>((resolve, reject) => {
    const timer = window.setTimeout(resolve, ms)
    const abort = () => {
      window.clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    }
    if (signal.aborted) {
      abort()
      return
    }
    signal.addEventListener('abort', abort, { once: true })
  })
}

export function useFetch<T>(
  path: string | null,
  fetcher: (signal: AbortSignal, token: string | null) => Promise<T>,
) {
  const { token } = useAuth()
  const revision = useCatalogRevision()
  const seenRevision = useRef(revision)
  const generation = useRef(0)
  const [result, setResult] = useState<FetchResult<T> | null>(null)
  const [tick, setTick] = useState(0)
  const [attempting, setAttempting] = useState(false)

  const refetch = useCallback(() => {
    setAttempting(true)
    setTick((value) => value + 1)
  }, [])

  useEffect(() => {
    const previous = seenRevision.current
    if (previous === revision) return
    seenRevision.current = revision
    if (previous == null && result?.status !== 'error') return
    refetch()
  }, [revision, refetch, result?.status])

  useEffect(() => {
    if (!path) return

    const controller = new AbortController()
    const requestedPath = path
    const requestId = ++generation.current

    const finish = (next: FetchResult<T>) => {
      if (requestId !== generation.current) return
      setAttempting(false)
      setResult(next)
    }

    const run = (attempt: number) => {
      fetcher(controller.signal, token)
        .then((data) => {
          finish({ path: requestedPath, status: 'ready', data })
        })
        .catch((error: unknown) => {
          if (requestId !== generation.current || isAbort(error)) return
          if (canRetry(error, attempt)) {
            wait(Math.min(300 * 2 ** attempt, 3000), controller.signal)
              .then(() => {
                if (requestId !== generation.current) return
                run(attempt + 1)
              })
              .catch(() => {
                /* abort durante a espera */
              })
            return
          }
          const httpStatus = error instanceof ApiError ? error.status : undefined
          finish({
            path: requestedPath,
            status: 'error',
            httpStatus,
            message:
              httpStatus === 404
                ? 'Registro não encontrado.'
                : 'Não foi possível carregar os dados. Verifique se a API está em execução.',
          })
        })
    }

    run(0)
    return () => controller.abort()
  }, [path, token, tick, fetcher])

  let state: FetchState<T>
  if (!path) {
    state = { status: 'idle' }
  } else if (attempting && result?.path === path && result.status === 'error') {
    state = { status: 'loading' }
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
