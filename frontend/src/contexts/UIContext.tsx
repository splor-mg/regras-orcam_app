/* eslint-disable react-refresh/only-export-components */
import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { ApiError } from '../api'
import {
  ConfirmModal,
  type ConfirmChoice,
  type ConfirmTable,
} from '../components/ConfirmModal'

export type ConfirmResult = {
  value: string
  checked: boolean
  choice: string
}

export type ConfirmOptions = {
  title: string
  message: string
  confirmLabel?: string
  cancelLabel?: string
  tone?: 'default' | 'danger'
  promptLabel?: string
  promptRequired?: boolean
  promptPlaceholder?: string
  checkboxLabel?: string
  choices?: ConfirmChoice[]
  table?: ConfirmTable
  action?: (result: ConfirmResult) => Promise<void>
}

type UIContextValue = {
  isSidebarOpen: boolean
  openSidebar: () => void
  closeSidebar: () => void
  toggleSidebar: () => void
  confirm: (options: ConfirmOptions) => Promise<ConfirmResult | null>
}

const UIContext = createContext<UIContextValue | null>(null)

function errorMessage(error: unknown) {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error && error.message) return error.message
  return 'Não foi possível concluir a operação.'
}

export function UIProvider({ children }: { children: ReactNode }) {
  const [isSidebarOpen, setSidebarOpen] = useState(true)
  const [dialog, setDialog] = useState<ConfirmOptions | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const resolverRef = useRef<((value: ConfirmResult | null) => void) | null>(
    null,
  )

  const openSidebar = useCallback(() => setSidebarOpen(true), [])
  const closeSidebar = useCallback(() => setSidebarOpen(false), [])
  const toggleSidebar = useCallback(() => setSidebarOpen((open) => !open), [])

  const confirm = useCallback((options: ConfirmOptions) => {
    setDialog(options)
    setBusy(false)
    setError('')
    return new Promise<ConfirmResult | null>((resolve) => {
      resolverRef.current = resolve
    })
  }, [])

  const settle = useCallback((value: ConfirmResult | null) => {
    resolverRef.current?.(value)
    resolverRef.current = null
    setDialog(null)
    setBusy(false)
    setError('')
  }, [])

  async function handleConfirm(result: ConfirmResult) {
    if (!dialog) return
    if (!dialog.action) {
      settle(result)
      return
    }
    setBusy(true)
    setError('')
    try {
      await dialog.action(result)
      settle(result)
    } catch (caught) {
      setBusy(false)
      setError(errorMessage(caught))
    }
  }

  const value = useMemo(
    () => ({
      isSidebarOpen,
      openSidebar,
      closeSidebar,
      toggleSidebar,
      confirm,
    }),
    [isSidebarOpen, openSidebar, closeSidebar, toggleSidebar, confirm],
  )

  return (
    <UIContext.Provider value={value}>
      {children}
      {dialog ? (
        <ConfirmModal
          title={dialog.title}
          message={dialog.message}
          confirmLabel={dialog.confirmLabel}
          cancelLabel={dialog.cancelLabel}
          tone={dialog.tone}
          promptLabel={dialog.promptLabel}
          promptRequired={dialog.promptRequired}
          promptPlaceholder={dialog.promptPlaceholder}
          checkboxLabel={dialog.checkboxLabel}
          choices={dialog.choices}
          table={dialog.table}
          busy={busy}
          error={error}
          onCancel={() => {
            if (!busy) settle(null)
          }}
          onConfirm={(result) => void handleConfirm(result)}
        />
      ) : null}
    </UIContext.Provider>
  )
}

export function useUI() {
  const context = useContext(UIContext)
  if (!context) {
    throw new Error('useUI deve ser usado dentro de UIProvider')
  }
  return context
}
