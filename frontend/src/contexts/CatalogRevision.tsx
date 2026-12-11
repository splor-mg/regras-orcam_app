/* eslint-disable react-refresh/only-export-components */
import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useContext,
  useEffect,
  useRef,
  type ReactNode,
} from 'react'
import { getCatalogRevision } from '../api'
import { invalidateCatalogQueries } from '../query/catalog'
import { useAuth } from './AuthContext'

const REVISION_INTERVAL = 3_000

const CatalogRevisionContext = createContext<number | null>(null)

export function CatalogRevisionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const { token } = useAuth()
  const previous = useRef<number | null>(null)
  const revisionQuery = useQuery({
    queryKey: ['catalog-revision', token],
    queryFn: ({ signal }) => getCatalogRevision({ signal, token }),
    enabled: Boolean(token),
    retry: false,
    staleTime: 0,
    refetchInterval: REVISION_INTERVAL,
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: true,
  })
  const revision = revisionQuery.data?.revision ?? null

  useEffect(() => {
    if (revision == null) return
    const prior = previous.current
    if (prior === revision) return
    previous.current = revision
    if (prior == null) {
      void queryClient.invalidateQueries({
        queryKey: ['catalog'],
        predicate: (query) => query.state.status === 'error',
      })
      return
    }
    void invalidateCatalogQueries(queryClient)
  }, [revision, queryClient])

  return (
    <CatalogRevisionContext.Provider value={revision}>
      {children}
    </CatalogRevisionContext.Provider>
  )
}

export function useCatalogRevision() {
  return useContext(CatalogRevisionContext)
}
