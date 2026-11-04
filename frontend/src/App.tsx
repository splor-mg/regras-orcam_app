import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import { AuthGuard } from './components/AuthGuard'
import { CallbackPage } from './pages/CallbackPage'
import { ChangelogPage } from './pages/ChangelogPage'
import { HelpPage } from './pages/HelpPage'
import { LoginPage } from './pages/LoginPage'
import { PackageRedirect } from './pages/PackageRedirect'
import { PackagesPage } from './pages/PackagesPage'
import { ReportsPage } from './pages/ReportsPage'
import { RulesPage } from './pages/RulesPage'
import { SettingsPage } from './pages/SettingsPage'
import { TeamsPage } from './pages/TeamsPage'

const RuleEditorPage = lazy(() =>
  import('./pages/RuleEditorPage').then((module) => ({
    default: module.RuleEditorPage,
  })),
)

function EditorFallback() {
  return <p className="page-status page-shell">Carregando editor…</p>
}

function EditorRoute() {
  return (
    <Suspense fallback={<EditorFallback />}>
      <RuleEditorPage />
    </Suspense>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/callback" element={<CallbackPage />} />
      <Route element={<AuthGuard />}>
        <Route path="/" element={<Navigate to="/teams" replace />} />
        <Route path="/teams" element={<TeamsPage />} />
        <Route path="/teams/:teamName" element={<PackagesPage />} />
        <Route path="/teams/:teamName/:packageName" element={<PackageRedirect />} />
        <Route
          path="/teams/:teamName/:packageName/:version"
          element={<RulesPage />}
        />
        <Route
          path="/teams/:teamName/:packageName/:version/historico"
          element={<ChangelogPage />}
        />
        <Route
          path="/teams/:teamName/:packageName/:version/new/:mode"
          element={<EditorRoute />}
        />
        <Route
          path="/teams/:teamName/:packageName/:version/r/:mode/*"
          element={<EditorRoute />}
        />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/ajuda" element={<HelpPage />} />
        <Route path="/ajuda/:sectionId" element={<HelpPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/teams" replace />} />
    </Routes>
  )
}
