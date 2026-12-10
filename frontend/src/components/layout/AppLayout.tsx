import type { ReactNode } from 'react'
import { CatalogRevisionProvider } from '../../contexts/CatalogRevision'
import { useUI } from '../../contexts/UIContext'
import { AppHeader } from './AppHeader'
import { Sidebar } from './Sidebar'
import './AppLayout.css'

export function AppLayout({ children }: { children: ReactNode }) {
  const { isSidebarOpen } = useUI()

  return (
    <CatalogRevisionProvider>
      <div className="app-shell">
        <AppHeader />
        <div className="app-body">
          {isSidebarOpen ? <Sidebar /> : null}
          <div className="app-content">{children}</div>
        </div>
      </div>
    </CatalogRevisionProvider>
  )
}
