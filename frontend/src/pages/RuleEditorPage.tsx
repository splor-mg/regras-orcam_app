import { useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { Navigate, useLocation, useNavigate, useParams } from 'react-router'
import {
  ApiError,
  createRule,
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
import { RuleNotes } from '../components/RuleNotes'
import { useAuth } from '../contexts/AuthContext'
import { useUI } from '../contexts/UIContext'
import { usePermissions } from '../hooks/usePermissions'
import {
  CURRENT_VERSION,
  filtersFromState,
  paths,
} from '../paths'
import { catalogKeys, invalidatePackageCatalog } from '../query/catalog'
import { sanitizarNotas } from '../notas'
import { RULE_NAME, ruleNameError } from '../ruleName'
import type { RuleMode } from '../types'

const JdmEditorAdapter = lazy(() =>
  import('../components/JdmEditorAdapter').then((module) => ({
    default: module.JdmEditorAdapter,
  })),
)

const EMPTY_JDM: Record<string, unknown> = { nodes: [], edges: [] }
const DESCRIPTION_MAX = 500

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
  } | null>(
    isNew
      ? {
          key: requestKey,
          jdm: EMPTY_JDM,
          error: false,
          message: '',
        }
      : null,
  )
  const [newName, setNewName] = useState('')
  const [ruleDescription, setRuleDescription] = useState('')
  const [ruleNotes, setRuleNotes] = useState('')
  const [packageRuleKeys, setPackageRuleKeys] = useState<string[]>([])
  const [saveMessage, setSaveMessage] = useState('')
  const [renaming, setRenaming] = useState(false)
  const [editingDescription, setEditingDescription] = useState(false)
  const descriptionInputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    setEditingDescription(false)
  }, [currentMode, requestKey])

  useEffect(() => {
    if (!editingDescription) return
    const input = descriptionInputRef.current
    if (!input) return
    input.focus()
    const end = input.value.length
    input.setSelectionRange(end, end)

    function handlePointerDown(event: MouseEvent) {
      const current = descriptionInputRef.current
      if (current && event.target instanceof Node && current.contains(event.target)) return
      setEditingDescription(false)
    }

    document.addEventListener('mousedown', handlePointerDown)
    return () => document.removeEventListener('mousedown', handlePointerDown)
  }, [editingDescription])

  useEffect(() => {
    if (isNew) {
      setRuleDescription('')
      setRuleNotes('')
      return
    }

    const controller = new AbortController()
    const key = requestKey
    setRuleDescription('')
    setRuleNotes('')
    getRuleJdm(teamName, packageName, version, ruleName, {
      signal: controller.signal,
      token,
    })
      .then((data) => {
        setRuleDescription(data.regra.descricao || '')
        setRuleNotes(data.notas || '')
        setSnapshot({
          key,
          jdm: data.jdm,
          error: false,
          message: '',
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
        })
      })

    return () => controller.abort()
  }, [isNew, packageName, requestKey, ruleName, teamName, token, version])

  useEffect(() => {
    const controller = new AbortController()
    getRulesByVersion(teamName, packageName, version, {
      signal: controller.signal,
      token,
    })
      .then((rules) => {
        setPackageRuleKeys(
          rules.map((rule) => rule.nome).sort((a, b) => a.localeCompare(b, 'pt')),
        )
      })
      .catch(() => {
        setPackageRuleKeys([])
      })
    return () => controller.abort()
  }, [packageName, teamName, token, version])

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
  const descricaoAtual =
    isNew || snapshot?.key === requestKey ? ruleDescription : ''
  const versionText =
    version === CURRENT_VERSION
      ? 'versão atual (aguardando release)'
      : `versão ${version}`
  const contextLine = `${pacoteAtual?.nome || 'Pacote'} · ${versionText} · edição`
  function updateDescription(value: string) {
    setRuleDescription(value.slice(0, DESCRIPTION_MAX))
  }

  const descriptionCreateField = (
    <label className="field rule-description-field">
      Descrição
      <textarea
        value={ruleDescription}
        onChange={(event) => updateDescription(event.target.value)}
        maxLength={DESCRIPTION_MAX}
        rows={3}
        placeholder="campo opcional"
      />
    </label>
  )
  const descriptionText = ruleDescription.trim()
  const descriptionEditor = editingDescription ? (
    <textarea
      ref={descriptionInputRef}
      className="rule-description-input"
      value={ruleDescription}
      onChange={(event) => updateDescription(event.target.value)}
      onBlur={() => setEditingDescription(false)}
      maxLength={DESCRIPTION_MAX}
      rows={3}
      aria-label="Descrição"
      placeholder="Regra sem descrição"
    />
  ) : (
    <div className="rule-description-line">
      {descriptionText ? (
        <span className="rule-description-text">{ruleDescription}</span>
      ) : (
        <span className="rule-description-placeholder">Regra sem descrição</span>
      )}
      <button
        type="button"
        className="rule-description-edit"
        aria-label="Editar descrição"
        onClick={() => setEditingDescription(true)}
      >
        <IconRename size={14} />
      </button>
    </div>
  )

  if (currentMode === 'edit' && packagesQuery.isPending) {
    return (
      <PageShell wide>
        <p className="page-status">Carregando editor…</p>
      </PageShell>
    )
  }

  if (
    currentMode === 'edit' &&
    (packageFrozen || !canEdit || !isHead)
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
    navigate(paths.rules(teamName, packageName, version), { state: filters })
  }

  async function handleSave() {
    if (!isNew && (status !== 'ready' || !jdm)) {
      setSaveMessage('Aguarde o carregamento da regra.')
      return
    }
    if (isNew) {
      const nomeInvalido = ruleNameError(newName, packageRuleKeys)
      if (nomeInvalido) {
        setSaveMessage(nomeInvalido)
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
      promptLabel: '',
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
              descricao: ruleDescription.trim(),
              notas: sanitizarNotas(ruleNotes),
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
              descricao: ruleDescription.trim(),
              notas: sanitizarNotas(ruleNotes),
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
        subtitle={
          currentMode === 'view' ? (
            descricaoAtual ? (
              <span className="package-description">{descricaoAtual}</span>
            ) : null
          ) : currentMode === 'edit' && !isNew ? (
            status === 'ready' ? (
              descriptionEditor
            ) : null
          ) : (
            <span>{contextLine}</span>
          )
        }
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
        <div className="rule-create-fields">
          <label className="field">
            Nome da regra
            <input
              value={newName}
              onChange={(event) => setNewName(event.target.value)}
              placeholder="ex: is_asps_rec"
            />
          </label>
          {descriptionCreateField}
        </div>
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
      {status === 'ready' && jdm ? (
        <RuleNotes
          value={ruleNotes}
          readOnly={currentMode !== 'edit'}
          onChange={setRuleNotes}
        />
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
