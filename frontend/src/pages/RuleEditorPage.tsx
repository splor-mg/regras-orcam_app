import { useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate, useParams } from 'react-router'
import {
  ApiError,
  createRule,
  getInactiveRulesByVersion,
  getPackages,
  getRuleJdm,
  getRulesByVersion,
  renameRule,
  saveRuleJdm,
} from '../api'
import { EditIdentityModal } from '../components/EditIdentityModal'
import type { JdmEditorHandle } from '../components/JdmEditorAdapter'
import { IconRename } from '../components/icons'
import { PageHeader, PageShell } from '../components/PageHeader'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { usePermissions } from '../hooks/usePermissions'
import {
  CURRENT_VERSION,
  filtersFromState,
  paths,
  withInactive,
} from '../paths'
import { catalogKeys, invalidatePackageCatalog } from '../query/catalog'
import type { RuleMode } from '../types'

const JdmEditorAdapter = lazy(() =>
  import('../components/JdmEditorAdapter').then((module) => ({
    default: module.JdmEditorAdapter,
  })),
)

const EMPTY_JDM: Record<string, unknown> = { nodes: [], edges: [] }
const RULE_NAME = /^[A-Za-z0-9][A-Za-z0-9_-]*$/

export function RuleEditorPage() {
  const {
    teamId: teamName = '',
    packageId: packageName = '',
    version = '',
    mode = 'view',
    '*': ruleSplat = '',
  } = useParams()
  const location = useLocation()
  const ruleName = ruleSplat.replace(/\/+$/, '')
  const isNew = /\/new\/(?:view|edit)\/?$/.test(location.pathname)
  const currentMode: RuleMode = mode === 'edit' ? 'edit' : 'view'
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const { token, user } = useAuth()
  const { confirm } = useUI()
  const filters = filtersFromState(location.state)
  const { canEdit } = usePermissions(teamName)
  const packagesQuery = useQuery({
    queryKey: catalogKeys.packages(token, teamName),
    queryFn: ({ signal }) => getPackages(teamName, { signal, token }),
    enabled: Boolean(teamName),
  })
  const pacoteAtual = packagesQuery.data?.find((item) => item.id === packageName)
  const packageFrozen =
    pacoteAtual?.ativa === false || pacoteAtual?.equipe.ativa === false
  const editorRef = useRef<JdmEditorHandle>(null)
  const isHead = version === CURRENT_VERSION
  const requestKey = `${teamName}/${packageName}/${version}/${ruleName}`
  const [snapshot, setSnapshot] = useState<{
    key: string
    jdm: Record<string, unknown> | null
    error: boolean
    message: string
    ativa: boolean
  } | null>(
    isNew
      ? {
          key: requestKey,
          jdm: EMPTY_JDM,
          error: false,
          message: '',
          ativa: true,
        }
      : null,
  )
  const [newName, setNewName] = useState('')
  const [packageRuleKeys, setPackageRuleKeys] = useState<string[]>([])
  const [saveMessage, setSaveMessage] = useState('')
  const [renaming, setRenaming] = useState(false)

  useEffect(() => {
    if (isNew) return

    const controller = new AbortController()
    const key = requestKey
    getRuleJdm(teamName, packageName, version, ruleName, {
      signal: controller.signal,
      token,
    })
      .then((data) => {
        setSnapshot({
          key,
          jdm: data.jdm,
          error: false,
          message: '',
          ativa: data.regra.ativa,
        })
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') return
        setSnapshot({
          key,
          jdm: null,
          error: true,
          message:
            error instanceof ApiError && error.status === 404
              ? 'Regra não encontrada nesta versão.'
              : 'Não foi possível carregar o JDM da regra.',
          ativa: true,
        })
      })

    return () => controller.abort()
  }, [isNew, packageName, requestKey, ruleName, teamName, token, version])

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      getRulesByVersion(teamName, packageName, version, {
        signal: controller.signal,
        token,
      }),
      getInactiveRulesByVersion(teamName, packageName, version, {
        signal: controller.signal,
        token,
      }).catch(() => []),
    ])
      .then(([rules, inactive]) => {
        const all = [...rules, ...inactive]
        setPackageRuleKeys(
          [...all.map((rule) => rule.nome)].sort((a, b) =>
            a.localeCompare(b, 'pt'),
          ),
        )
      })
      .catch(() => {
        setPackageRuleKeys([])
      })
    return () => controller.abort()
  }, [packageName, teamName, token, version])

  const fullNewKey = useMemo(() => {
    const nome = newName.trim()
    return RULE_NAME.test(nome) ? nome : ''
  }, [newName])

  const status =
    isNew || (snapshot && snapshot.key === requestKey)
      ? snapshot?.error
        ? 'error'
        : 'ready'
      : 'loading'
  const jdm = isNew
    ? EMPTY_JDM
    : snapshot?.key === requestKey
      ? snapshot.jdm
      : null
  const message = snapshot?.key === requestKey ? snapshot.message : ''

  const ruleIsInactive =
    !isNew && snapshot?.key === requestKey && snapshot.ativa === false

  if (currentMode === 'edit' && packagesQuery.isPending) {
    return (
      <PageShell wide>
        <p className="page-status">Carregando editor…</p>
      </PageShell>
    )
  }

  if (
    currentMode === 'edit' &&
    (packageFrozen || !canEdit || !isHead || ruleIsInactive)
  ) {
    return (
      <Navigate
        to={
          isNew
            ? paths.rules(teamName, packageName, version)
            : paths.rule(teamName, packageName, version, ruleName, 'view')
        }
        replace
        state={filters}
      />
    )
  }

  async function handleBack() {
    if (currentMode === 'edit') {
      const ok = await confirm({
        title: 'Descartar alterações',
        message: 'Todas as alterações serão perdidas. Deseja voltar mesmo assim?',
        confirmLabel: 'Descartar e voltar',
        tone: 'danger',
      })
      if (!ok) return
    }
    navigate(
      withInactive(paths.rules(teamName, packageName, version), Boolean(filters.rulesInactive)),
      { state: filters },
    )
  }

  async function handleSave() {
    if (isNew) {
      const nome = newName.trim()
      if (!RULE_NAME.test(nome)) {
        setSaveMessage(
          'Informe um nome de regra válido (letras, números, _ ou -).',
        )
        return
      }
      if (packageRuleKeys.some((key) => key.toLowerCase() === nome.toLowerCase())) {
        setSaveMessage(
          `O nome ${nome} já existe neste pacote. Um pacote não pode ter regras com o mesmo nome.`,
        )
        return
      }
    }
    const payload = editorRef.current?.exportJson() ?? jdm ?? EMPTY_JDM
    const result = await confirm({
      title: isNew ? 'Criar regra' : 'Salvar regra',
      message: isNew
        ? 'Descreva em poucas palavras o motivo de criação da regra'
        : 'Descreva em poucas palavras a edição realizada e sua motivação',
      confirmLabel: 'Confirmar salvamento',
      promptLabel: 'Descrição',
      promptRequired: true,
      checkboxLabel: isNew
        ? undefined
        : 'Esta alteração é importante e deve gerar uma nova versão (patch)',
      action: async (prompt) => {
        if (isNew) {
          const nome = newName.trim()
          await createRule(
            teamName,
            packageName,
            version,
            {
              nome,
              jdm: payload,
              description: prompt.value,
            },
            { token, user },
          )
        } else {
          await saveRuleJdm(
            teamName,
            packageName,
            version,
            ruleName,
            {
              jdm: payload,
              description: prompt.value,
              importante: prompt.checked,
            },
            { token, user },
          )
        }
      },
    })
    if (!result) return
    await invalidatePackageCatalog(queryClient, teamName, packageName)
    navigate(paths.rules(teamName, packageName, CURRENT_VERSION), { state: filters })
  }

  return (
    <PageShell wide>
      <PageHeader
        title={isNew ? 'Nova regra' : ruleName}
        subtitle={`${pacoteAtual?.nome || 'Pacote'} · ${version === CURRENT_VERSION ? 'versão atual (aguardando release)' : `versão ${version}`}${currentMode === 'view' ? ' · visualização' : ' · edição'}`}
        onBack={() => void handleBack()}
        titleAction={
          currentMode === 'edit' && !isNew && status !== 'error' ? (
            <button
              type="button"
              aria-label="Renomear regra"
              onClick={() => setRenaming(true)}
            >
              <IconRename size={16} />
            </button>
          ) : null
        }
        extraControls={
          currentMode === 'edit' ? (
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => void handleSave()}
            >
              Salvar
            </button>
          ) : null
        }
      />
      {isNew && currentMode === 'edit' ? (
        <>
          <label className="field">
            Nome da regra
            <input
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
              placeholder="ex: is_asps_rec"
            />
          </label>
        </>
      ) : null}
      {isNew && fullNewKey ? (
        <p className="rule-key-hint">
          Chave para decision node: <code>{fullNewKey}</code>
        </p>
      ) : null}
      {!isNew ? (
        <p className="rule-key-hint">
          Chave para decision node: <code>{ruleName}</code>
        </p>
      ) : null}
      {status === 'loading' ? <p className="page-status">Carregando editor…</p> : null}
      {status === 'error' ? (
        <p className="page-status page-status-error">{message}</p>
      ) : null}
      {saveMessage ? (
        <p className="page-status page-status-error">{saveMessage}</p>
      ) : null}
      {status === 'ready' && jdm ? (
        <Suspense fallback={<p className="page-status">Carregando editor…</p>}>
          <JdmEditorAdapter
            key={`${ruleName}-${version}-${currentMode}`}
            ref={editorRef}
            initialData={jdm}
            readOnly={currentMode !== 'edit'}
            ruleKeys={packageRuleKeys}
          />
        </Suspense>
      ) : null}
      {renaming && currentMode === 'edit' && !isNew ? (
        <EditIdentityModal
          title="Renomear regra"
          nameLabel="Nome da regra"
          namePlaceholder="ex: is_asps_rec"
          namePattern={RULE_NAME}
          nameError="Informe um nome de regra válido (letras, números, _ ou -)."
          initialName={ruleName}
          showDescription={false}
          onCancel={() => setRenaming(false)}
          onSubmit={async (nome) => {
            await renameRule(teamName, packageName, version, ruleName, nome, {
              token,
              user,
            })
            await invalidatePackageCatalog(queryClient, teamName, packageName)
            setRenaming(false)
            navigate(paths.rule(teamName, packageName, version, nome, 'edit'), {
              replace: true,
              state: filters,
            })
          }}
        />
      ) : null}
    </PageShell>
  )
}
