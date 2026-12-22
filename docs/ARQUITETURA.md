# Arquitetura

A aplicação é um catálogo sobre um repositório Git. Equipes, pacotes, regras, etiquetas, changelog e o mapa de acessos vivem em arquivos desse repositório (`SOURCE_REPO`). Este projeto não tem banco relacional, fila nem cache externo.

## Estrutura de diretórios

```text
.
├── Dockerfile              # frontend (node:22) + API Python 3.13 + nginx
├── compose.yml             # serviço web para o EasyPanel
├── nginx.conf              # / entrega o build; /api/ vai para a API
├── entrypoint.sh           # uvicorn em 127.0.0.1:8000 e nginx na porta 8080
├── .env.example            # variáveis de homologação e produção
├── pyproject.toml          # Commitizen e pre-commit na raiz (não é a API)
├── .github/workflows/ci.yml
├── backend/
│   ├── main.py             # FastAPI, sessão, catálogo em memória e rotas
│   ├── auth.py             # OAuth do GitHub App e identidade do usuário
│   ├── github_app.py       # JWT do App e installation token
│   ├── config.py           # lê SOURCE_REPO
│   ├── models.py           # modelos Pydantic de request e response
│   ├── load/               # leitura da árvore Git e gravações
│   ├── reports/            # montagem do PDF a partir do JDM
│   └── tests/
├── frontend/
│   └── src/                # React; ver docs/FRONTEND.md
├── docs/                   # esta documentação e notas de features/fixes
└── INICIALIZACAO/          # exemplo e guias do repositório de regras
```

`INICIALIZACAO/` não é importada pelo backend nem pelo frontend.

### Backend `load/`

| Módulo | Papel |
|---|---|
| `load_tree.py` | Baixa a árvore recursiva do GitHub (`git/trees?recursive=1`) |
| `load_teams.py`, `load_packages.py`, `load_rules.py` | Montam equipes, pacotes e regras a partir da árvore |
| `helpers.py` | Cliente HTTP do GitHub, blobs, tags, versão `atual` |
| `github_write.py` | Envia commits (blobs, árvore, commit) com o token do App |
| `mutations.py` | Regras de negócio das gravações e mensagens de erro |
| `access.py` | Lê `rules/_acessos.json` e monta o `Usuario` |

O conteúdo das regras fica em `rules/{equipe}/{pacote}/`. Metadados do pacote em `_meta.json`, histórico em `changelog.json`, catálogo de equipes em `rules/_meta.json` e o mapa time do GitHub → equipes em `rules/_acessos.json`.

### Backend `reports/`

`documento.py` transforma o JDM em blocos. `texto.py` formata o texto. `pdf.py` gera o arquivo com `fpdf2`. `erros.py` monta as mensagens quando um blob ou um grafo não pode ser lido.

## Decisões

**Um processo, uma imagem.** `entrypoint.sh` sobe o Uvicorn em `127.0.0.1:8000` e o nginx na porta 8080. O nginx (`nginx.conf`) serve `frontend/dist` e faz proxy de `/api/` para a API, tirando o prefixo. O limite de corpo é 2 MB. O timeout de leitura do proxy é 120 s.

**Dois tokens do GitHub, com papéis diferentes.**

- Installation token (`github_app.py`): JWT RS256 assinado com `GH_APP_PRIVATE_KEY`, trocado em `/app/installations/{id}/access_tokens`. Serve para ler a árvore e gravar commits. Fica em memória e é renovado quando faltam menos de 5 minutos para expirar.
- Token do usuário (`auth.py`): o fluxo OAuth do próprio GitHub App (`GH_APP_CLIENT_ID` / `GH_APP_CLIENT_SECRET`), com `scope=offline_access`. Serve para saber quem está logado, se a conta pertence à organização e quais times ela integra. Não é o token que grava o repositório de regras.

**Sessão em cookie, não em header.** `gh_session` (8 horas, `_SESSAO_HORAS = 8`) e `gh_refresh` (180 dias) são `httponly`, `SameSite=Lax`, `path=/`. A flag `Secure` entra automaticamente quando `FRONTEND_ORIGIN` começa com `https://`; em `http://localhost` ela fica desligada. Um cookie `gh_state` (10 minutos) guarda o `state` do OAuth. Se o access token caduca e ainda há refresh, o middleware renova e regrava os cookies.

**Catálogo em memória.** Na primeira leitura, `catalogo()` baixa a árvore e monta equipes, pacotes, regras e a lista de versões. Cada reconstrução incrementa `revisao`. Um laço no lifespan (`_HEAD_POLL_SECONDS = 15`) compara o SHA da branch padrão; se mudou fora do app, recarrega tudo. O frontend consulta `GET /catalog/revision` a cada 3 s e invalida as queries do TanStack Query quando o número muda.

Caches adicionais, todos no processo:

- identidade do usuário: TTL 60 s (`auth.py`)
- regras de uma versão antiga e o JSON do grafo por SHA: TTL 30 min
- tags novas: atualização em thread de fundo ao listar versões, sem segurar a resposta

Gravações passam por um `Lock` (`_write_lock`). O resultado do commit é aplicado na árvore em memória (`_apply_outcome`). Se o GitHub falha, a API tenta recarregar a árvore e responde 502.

**Autorização no momento da gravação.** Ler o catálogo exige só sessão válida: qualquer membro autenticado da organização vê todas as equipes, pacotes, regras e PDFs. Essa leitura compartilhada é decisão intencional de produto. A edição é que fica restrita. Criar ou alterar equipe exige administrador da organização (`assert_admin`). Alterar pacote, regra, etiqueta ou publicar versão exige membro da equipe ou administrador, e equipe ativa (`assert_editor` em `mutations.py`). Pacote inativo bloqueia edição de regras, etiquetas e publicação (409). A tela de configurações (`/settings/acessos`) exige administrador também na leitura.

O vínculo “pessoa → equipes” não é uma lista solta: `access.py` cruza os times do GitHub da pessoa com `rules/_acessos.json`. O e-mail em `Usuario` não vem do perfil; é `{id}+{login}@users.noreply.github.com`.

**Versão `atual`.** `HEAD_VERSION` em `load/helpers.py` é a string `atual`. Ela representa a branch padrão. Publicar cria uma tag e devolve o novo identificador em `MutationResult.version`. `PUT`/`POST` de regra e etiqueta recusam qualquer versão que não seja `atual` (400).

## Fluxo de uma gravação

```mermaid
sequenceDiagram
  participant UI as Frontend
  participant API as FastAPI
  participant GH as GitHub

  UI->>API: PUT /api/.../rule (cookie de sessão)
  API->>API: middleware exige_login
  API->>GH: identidade do usuário, se não estiver em cache
  API->>API: mutations.*_op sobre a árvore em memória
  API->>GH: blobs, árvore e commit (installation token)
  API->>API: _apply_outcome e nova revisão
  API-->>UI: MutationResult
  UI->>API: GET /catalog/revision
  API-->>UI: revision
  UI->>UI: invalida as queries do catálogo
```

## Fluxo de login

```mermaid
sequenceDiagram
  participant UI as Frontend
  participant API as FastAPI
  participant GH as GitHub

  UI->>API: GET /api/auth/login
  API->>UI: redirect para github.com/login/oauth/authorize
  GH->>API: GET /api/auth/callback?code&state
  API->>GH: troca o code por access e refresh token
  API->>GH: /user e filiação na organização
  API->>UI: redirect para /teams e cookies de sessão
```

O callback esperado pelo GitHub é `{FRONTEND_ORIGIN}/api/auth/callback` (`auth.redirect_uri`). Erros voltam para `/login?erro=` com um destes valores: `config`, `cancelado`, `falha`, `fora`, `permissao`.

## O que o frontend guarda

Não há estado global além de três contextos e do TanStack Query:

- `AuthContext`: usuário vindo de `GET /auth/me`. O campo `token` do contexto é o `id` do usuário, usado só como parte da query key. A autenticação real é o cookie (`credentials: 'include'`).
- `CatalogRevision`: poll da revisão.
- `UIContext`: sidebar aberta ou fechada.

Listas de equipes, pacotes, versões, regras e etiquetas usam `catalogKeys` em `frontend/src/query/catalog.ts` (`staleTime` de 5 minutos). O editor e algumas telas usam `useFetch` (`frontend/src/hooks/useFetch.ts`), que também observa a revisão do catálogo.
