import { useCallback, useMemo, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router'
import {
  getPackageChangelog,
  getPackages,
  getPendingChanges,
  publishPackageVersion,
} from '../api'
import { PageHeader, PageShell } from '../components/PageHeader'
import { IconChevron, IconSearch, IconTag } from '../components/icons'
import '../components/EtiquetaModal.css'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { formatDateBR } from '../dates'
import { useFetch } from '../hooks/useFetch'
import { usePermissions } from '../hooks/usePermissions'
import {
  CURRENT_VERSION,
  filtersFromState,
  paths,
  withInactive,
} from '../paths'
import type { ChangelogEntry, ChangelogGroup } from '../types'
import { bumpVersion } from '../version'

const PAGE_SIZE = 4
const PENDING_VERSION = 'versão atual'
const PENDING_LABEL = 'Aguardando release'

function versionLabel(version: string) {
  return version === PENDING_VERSION ? PENDING_LABEL : version
}

function entryBlob(entry: ChangelogEntry, version: string) {
  return [
    entry.date,
    formatDateBR(entry.date),
    entry.author,
    entry.type,
    entry.target,
    entry.description,
    version,
  ]
    .join(' ')
    .toLowerCase()
}

export function ChangelogPage() {
  const {
    teamId: teamName = '',
    packageId: packageName = '',
    version = CURRENT_VERSION,
  } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  const filters = filtersFromState(location.state)
  const { token, user } = useAuth()
  const { confirm } = useUI()
  const { canCreate } = usePermissions(teamName)
  const [query, setQuery] = useState('')
  const [versionFilter, setVersionFilter] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [page, setPage] = useState(0)
  const fetcher = useCallback(
    (signal: AbortSignal, token: string | null) =>
      getPackageChangelog(teamName, packageName, { signal, token }),
    [packageName, teamName],
  )
  const state = useFetch(
    teamName && packageName
      ? `/teams/${teamName}/${packageName}/changelog`
      : null,
    fetcher,
  )
  const packagesFetcher = useCallback(
    (signal: AbortSignal, authToken: string | null) =>
      getPackages(teamName, { signal, token: authToken }),
    [teamName],
  )
  const packages = useFetch(
    teamName ? `/teams/${teamName}` : null,
    packagesFetcher,
  )
  const pkg =
    packages.status === 'ready'
      ? packages.data.find((item) => item.id === packageName)
      : undefined
  const canPublish =
    canCreate &&
    pkg?.ativa === true &&
    pkg.equipe.ativa &&
    packages.status === 'ready'
  const groups = state.status === 'ready' ? state.data : []
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return groups.flatMap((group) => {
      if (versionFilter && group.version !== versionFilter) return []
      if (!needle) return [group]
      const label = versionLabel(group.version)
      const versionHit = label.toLowerCase().includes(needle)
      const entries = group.entries.filter((entry) =>
        entryBlob(entry, label).includes(needle),
      )
      if (versionHit && entries.length === 0) return [group]
      if (entries.length === 0) return []
      return [{ ...group, entries: versionHit ? group.entries : entries }]
    })
  }, [groups, query, versionFilter])
  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE))
  const safePage = Math.min(page, pageCount - 1)
  const visible = filtered.slice(safePage * PAGE_SIZE, safePage * PAGE_SIZE + PAGE_SIZE)

  function changeQuery(value: string) {
    setQuery(value)
    setPage(0)
  }

  function changeVersion(value: string) {
    setVersionFilter(value)
    setMenuOpen(false)
    setPage(0)
  }

  async function handlePublish() {
    let pending
    try {
      pending = await getPendingChanges(teamName, packageName, { token })
    } catch (error) {
      await confirm({
        title: 'Falha ao gerar versão',
        message:
          error instanceof Error
            ? error.message
            : 'Não foi possível gerar a nova versão.',
        confirmLabel: 'Ok',
      })
      return
    }
    const latest = pkg?.latest_version || 'v0.0.00'
    const nextMajor = bumpVersion(latest, 'major')
    const nextPatch = bumpVersion(latest, 'patch')

    if (pending.length === 0) {
      const ok = await confirm({
        title: 'Gerar Nova Versão',
        message:
          `Não há alterações desde a última versão. Deseja marcar uma mudança significativa (subir versão para ${nextMajor})?`,
        confirmLabel: 'Subir versão',
        cancelLabel: 'Cancelar',
        action: async () => {
          await publishPackageVersion(teamName, packageName, 'major', {
            token,
            user,
          })
        },
      })
      if (!ok) return
      state.refetch()
      packages.refetch()
      return
    }

    const ok = await confirm({
      title: 'Gerar Nova Versão',
      message: 'Selecione o tipo de versão para as alterações abaixo:',
      confirmLabel: 'Subir versão',
      cancelLabel: 'Cancelar',
      table: {
        columns: ['Data', 'Autor', 'Tipo', 'Alvo', 'Descrição'],
        rows: pending.map((item) => [
          formatDateBR(item.date),
          item.author,
          item.type,
          item.target,
          item.description,
        ]),
      },
      choices: [
        {
          id: 'major',
          label: `breaking change: subir versão para ${nextMajor}`,
        },
        {
          id: 'patch',
          label: `subir versão para ${nextPatch}`,
        },
      ],
      action: async (result) => {
        const bump = result.choice === 'major' ? 'major' : 'patch'
        await publishPackageVersion(teamName, packageName, bump, {
          token,
          user,
        })
      },
    })
    if (!ok) return
    state.refetch()
    packages.refetch()
  }

  return (
    <PageShell>
      <PageHeader
        title="Histórico de versões"
        subtitle={pkg?.nome || 'Pacote'}
        onBack={() =>
          navigate(
            withInactive(
              paths.rules(teamName, packageName, version),
              Boolean(filters.rulesInactive),
            ),
            { state: filters },
          )
        }
        extraControls={
          canPublish ? (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => void handlePublish()}
            >
              <IconTag size={16} />
              Gerar Nova Versão
            </button>
          ) : null
        }
      />
      <div className="history-tools">
        <div className="history-filter">
          <button
            type="button"
            className="btn btn-secondary"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            {versionFilter ? versionLabel(versionFilter) : 'Filtrar versão'}
          </button>
          {menuOpen ? (
            <ul className="history-version-menu">
              <li>
                <button
                  type="button"
                  aria-current={versionFilter === '' ? 'true' : undefined}
                  onClick={() => changeVersion('')}
                >
                  Todas as versões
                </button>
              </li>
              {groups.map((group) => (
                <li key={group.version}>
                  <button
                    type="button"
                    aria-current={versionFilter === group.version ? 'true' : undefined}
                    onClick={() => changeVersion(group.version)}
                  >
                    {versionLabel(group.version)}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <label className="history-search">
          <IconSearch size={16} />
          <input
            value={query}
            onChange={(event) => changeQuery(event.target.value)}
            placeholder="Pesquisar por data, autor, descrição ou versão"
            aria-label="Pesquisar no histórico"
          />
        </label>
      </div>
      {state.status === 'loading' ? (
        <p className="page-status">Carregando histórico…</p>
      ) : null}
      {state.status === 'error' ? (
        <p className="page-status page-status-error">{state.message}</p>
      ) : null}
      {state.status === 'ready' && groups.length === 0 ? (
        <p className="page-status">
          Ainda não há mudanças registradas neste pacote.
        </p>
      ) : null}
      {state.status === 'ready' && groups.length > 0 && filtered.length === 0 ? (
        <p className="page-status">Nenhum resultado para essa pesquisa.</p>
      ) : null}
      {visible.map((group: ChangelogGroup) => (
        <section key={group.version} className="changelog-group">
          <h2>
            {versionLabel(group.version)}
          </h2>
          {group.entries.length === 0 ? (
            <p className="page-status">Nenhuma alteração nesta versão.</p>
          ) : (
            <ChangelogTable entries={group.entries} />
          )}
        </section>
      ))}
      {state.status === 'ready' && filtered.length > 0 ? (
        <nav className="history-pager" aria-label="Páginas do histórico">
          <button
            type="button"
            aria-label="Página anterior"
            disabled={safePage === 0}
            onClick={() => setPage(safePage - 1)}
          >
            <span style={{ display: 'grid', transform: 'rotate(180deg)' }}>
              <IconChevron size={18} />
            </span>
          </button>
          <span>
            {safePage + 1} / {pageCount}
          </span>
          <button
            type="button"
            aria-label="Próxima página"
            disabled={safePage >= pageCount - 1}
            onClick={() => setPage(safePage + 1)}
          >
            <IconChevron size={18} />
          </button>
        </nav>
      ) : null}
    </PageShell>
  )
}

function ChangelogTable({ entries }: { entries: ChangelogEntry[] }) {
  return (
    <div className="modal-table-wrap">
      <table className="changelog-table">
        <thead>
          <tr>
            <th>Data</th>
            <th>Autor</th>
            <th>Tipo</th>
            <th>Alvo</th>
            <th>Descrição</th>
          </tr>
        </thead>
        <tbody>
          {entries.map((entry, index) => (
            <tr key={`${entry.date}-${entry.target}-${index}`}>
              <td>{formatDateBR(entry.date)}</td>
              <td>{entry.author}</td>
              <td>{entry.type}</td>
              <td>{entry.target}</td>
              <td>{entry.description}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
