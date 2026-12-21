# Frontend

SPA em React 19 + TypeScript, empacotada pelo Vite. Em desenvolvimento o Vite publica a porta 5173 e proxia `/api` para `http://127.0.0.1:8000`. Em produção o nginx serve `frontend/dist` e faz o mesmo proxy.

Não há variáveis `import.meta.env` no código de `frontend/src`. A base da API é a constante `API_BASE = '/api'` em `src/api.ts`.

## Pastas

```text
frontend/
├── package.json
├── vite.config.ts          # porta 5173 e proxy /api
├── vitest.config.ts
├── src/
│   ├── main.tsx            # QueryClient, BrowserRouter, Auth, UI
│   ├── App.tsx             # rotas
│   ├── api.ts              # fetch com cookie e ApiError
│   ├── paths.ts            # montagem das URLs internas
│   ├── types/index.ts      # tipos espelhados nos modelos da API
│   ├── query/catalog.ts    # QueryClient, chaves e invalidação
│   ├── pages/              # uma pasta lógica por tela
│   ├── components/         # UI reutilizável e layout/
│   ├── contexts/           # Auth, revisão do catálogo, UI
│   ├── hooks/              # useFetch, usePermissions, useDebounce
│   └── patches/            # shim do rc-util usado pelo editor
└── test/                   # Vitest, espelha páginas, api e hooks
```

O editor JDM entra só na rota do editor, via `lazy()` em `App.tsx`, para não ir no bundle inicial.

## Rotas

Definidas em `src/App.tsx`. Tudo abaixo de `/login` passa por `AuthGuard`: sem sessão pronta mostra “Carregando sessão…”; sem usuário manda para `/login` e, com usuário, renderiza `AppLayout`.

| Path | Página | Função |
|---|---|---|
| `/login` | `LoginPage` | Botão que navega para `/api/auth/login`. Lê `?erro=` |
| `/` | redirect | vai para `/teams` |
| `/teams` | `TeamsPage` | equipes |
| `/teams/:teamId` | `PackagesPage` | pacotes da equipe |
| `/teams/:teamId/:packageId` | `PackageRedirect` | manda para a versão `atual` |
| `/teams/:teamId/:packageId/:version` | `RulesPage` | regras da versão |
| `.../historico` | `ChangelogPage` | changelog e pendências |
| `.../new/:mode` | `RuleEditorPage` | regra nova |
| `.../r/:mode/*` | `RuleEditorPage` | regra existente; `mode` é `view` ou `edit` |
| `/reports` | `ReportsPage` | geração do PDF |
| `/settings` | `SettingsPage` | mapa de acessos (admin) |
| `/ajuda` e `/ajuda/:sectionId` | `HelpPage` | textos de ajuda embutidos na página |
| qualquer outra | redirect | vai para `/teams` |

Os hrefs são montados em `src/paths.ts`. A versão corrente da interface é a constante `CURRENT_VERSION = 'atual'`. O filtro de inativos é a query `inativos=1` (`INACTIVE_PARAM`), não uma rota separada.

`:teamId` e `:packageId` são os ids da API. O nome da regra vai no restante do path (`encPath` codifica cada segmento).

## Estado e requisições

`src/main.tsx` envolve a árvore com `QueryClientProvider`, `BrowserRouter`, `AuthProvider` e `UIProvider`. `CatalogRevisionProvider` fica dentro de `AppLayout`, então só existe depois do login.

**Sessão.** `AuthContext` chama `getMe()` no mount. `login()` faz `window.location.assign('/api/auth/login')`. `logout()` chama `POST /auth/logout`, limpa o `queryClient` e zera o usuário. Resposta 401 em qualquer `fetch` de `api.ts` dispara `setUnauthorizedHandler` e o contexto tira o usuário.

O valor `token` do contexto é `user.id`. Ele entra na query key para separar cache entre pessoas. O `fetch` não envia esse id: usa `credentials: 'include'`.

**Catálogo.** `query/catalog.ts` configura `staleTime` de 5 minutos, `gcTime` de 10 minutos, sem refetch ao focar a janela. Não há retry em 400, 401 e 403. As chaves ficam em `catalogKeys` (equipes, pacotes, versões, etiquetas, regras).

`CatalogRevision` refaz `GET /catalog/revision` a cada 3 segundos enquanto a aba está visível. Se o número mudar, `invalidateCatalogQueries` marca as chaves `['catalog']` como obsoletas.

**`useFetch`.** Hook em `src/hooks/useFetch.ts` para chamadas que não passam pelo `useQuery` (o editor é o caso principal). Também reage à revisão do catálogo e repete falhas transitórias até 4 tentativas, exceto 400, 401 e 403.

**Permissão na UI.** `usePermissions(teamName)` em `src/hooks/usePermissions.ts`: `canEdit`, `canDelete` e `canCreate` são verdadeiros se `user.admin` ou se `teamName` está em `user.equipes`. A API repete essa checagem na gravação; a interface só esconde a ação.

**Erros.** `ApiError` carrega `status` e a mensagem. Se o JSON tiver `detail` string, essa string vira a mensagem. `detail` em lista (422 de validação) cai no texto genérico `Falha ao chamar {path} ({status})`.

## Componentes reutilizáveis

| Componente | Uso |
|---|---|
| `components/layout/AppLayout.tsx` | moldura: header, sidebar, área da página |
| `components/layout/AppHeader.tsx` | barra superior |
| `components/layout/Sidebar.tsx` | árvore equipe → pacote → regras ativas |
| `components/AuthGuard.tsx` | sessão obrigatória |
| `components/PageHeader.tsx` | título e ações da página |
| `components/ItemCard.tsx` | cartão de equipe, pacote ou regra |
| `components/StatusSwitch.tsx` | interruptor de inativos |
| `components/ConfirmModal.tsx` | confirmação antes de desativar ou excluir |
| `components/CreateTeamModal.tsx`, `CreatePackageModal.tsx` | criação |
| `components/EditIdentityModal.tsx` | renomear equipe, pacote ou regra |
| `components/EtiquetaModal.tsx` | etiquetas |
| `components/VersionSelect.tsx` | escolha da versão publicada |
| `components/JdmEditorAdapter.tsx` | editor GoRules |
| `components/decisionNodeSpec.tsx` | nó de decisão customizado do grafo |
| `components/EditorErrorBoundary.tsx` | erro de render do editor |
| `components/RgbMap.tsx`, `components/Logo.tsx`, `components/icons.tsx` | visuais |

Ajuda não vem da API: os parágrafos estão em `src/pages/HelpPage.tsx`.

## Nova tela

1. Criar `src/pages/NomePage.tsx` e o CSS ao lado, no mesmo estilo das páginas existentes (`page-shell`, `PageHeader`).
2. Registrar a rota em `src/App.tsx` dentro do `Route` do `AuthGuard`, se a tela exigir login.
3. Acrescentar o path em `src/paths.ts` e um link no `AppHeader` ou na `Sidebar`, se a navegação precisar dele.
4. Buscar dados com `useQuery` e uma função nova de `src/api.ts`, com query key ao lado de `catalogKeys` quando o dado fizer parte do catálogo. Chamar `invalidateCatalogQueries` (ou a invalidação mais estreita já usada na página) depois de um `POST`/`PUT` que grave no GitHub.

## Novo endpoint no cliente

`src/api.ts` já concentra o `fetch`. O padrão das funções exportadas:

```ts
export function getExemplo(id: string, options?: RequestOptions) {
  return getJson<Tipo>(`/caminho/${encodeURIComponent(id)}`, options)
}
```

- Path sem `/api` e sem barra inicial duplicada: `getJson` e `sendJson` prefixam `API_BASE`.
- Ids e nomes passam por `encodeURIComponent`. Nome de regra com `/` usa o helper que a tela do editor já aplica no path do browser; na query `name` da API o valor vai inteiro num parâmetro.
- Corpo JSON vai em `options.body`. `sendJson` aceita `POST` e `PUT`.
- O tipo de resposta entra em `src/types/index.ts`, alinhado ao modelo Pydantic. O TypeScript não valida o JSON em runtime.
- PDF é o único caso especial: `generateReportPdf` lê o blob e o `Content-Disposition`, e dispara o download no browser.

Testes de cliente ficam em `frontend/test/` (Vitest). `npm test` roda a suíte; `npm run build` gera `dist/`.
