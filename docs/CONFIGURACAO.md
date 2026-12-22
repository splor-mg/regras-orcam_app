# Configuração

A API lê o ambiente com `python-dotenv` (`load_dotenv()` em `backend/config.py`, importado na subida). Não há arquivo de ambiente do frontend: nenhuma variável `VITE_` é lida em `frontend/src`.

Onde colocar os valores:

- Desenvolvimento manual: `backend/.env`, porque o processo sobe com o diretório de trabalho em `backend/`.
- Docker e EasyPanel: `.env` na raiz. O `compose.yml` aponta `env_file: .env`. O modelo versionado é [.env.example](../.env.example).

Não commite `.env`, chaves PEM nem segredos. O `.dockerignore` e o `.gitignore` já excluem `.env`.

## Variáveis da aplicação

| Nome | Obrigatória | Padrão | Exemplo | Onde é lida | Função |
|---|---|---|---|---|---|
| `SOURCE_REPO` | sim | nenhum (`KeyError` se faltar) | `https://github.com/org/repositorio-das-regras` | `backend/config.py` | URL do repositório das regras. `load_tree._owner_repo` separa dono e nome pelo path da URL. |
| `FRONTEND_ORIGIN` | não | `http://localhost:5173` | `https://regras.example.com` | `backend/auth.py` | Origem pública da interface, sem barra no final. Entra no redirect do OAuth e nos redirects pós-login. |
| `APP_ENV` | não | ausente (modo desenvolvimento) | `production` | `backend/main.py` | Com `APP_ENV=production`, a API desativa `/docs`, `/redoc` e `/openapi.json` e remove `localhost` das origens do CORS. Qualquer outro valor, ou a variável ausente, mantém o modo de desenvolvimento. |
| `GH_ORGANIZATION` | sim para login | nenhum | `splor-mg` | `backend/auth.py` | Login da organização. Só membros entram. Aceita o login puro; se o valor contiver `github.com/`, o código usa o trecho depois disso. Não pode ter outra `/`. |
| `GH_APP_ID` | sim para ler e gravar o repositório | nenhum | `123456` | `backend/github_app.py` | ID numérico do GitHub App. Vira o claim `iss` do JWT. |
| `GH_APP_INSTALLATION_ID` | sim para ler e gravar | nenhum | `12345678` | `backend/github_app.py` | ID da instalação usada em `POST /app/installations/{id}/access_tokens`. |
| `GH_APP_PRIVATE_KEY` | sim para ler e gravar | nenhum | caminho `.pem` ou PEM inline | `backend/github_app.py` | Chave privada do App. Ver formatos abaixo. |
| `GH_APP_CLIENT_ID` | sim para login | nenhum | `Iv1.exemplo` | `backend/auth.py` | Client ID do mesmo App, no fluxo OAuth do usuário. |
| `GH_APP_CLIENT_SECRET` | sim para login | nenhum | `um-segredo` | `backend/auth.py` | Client Secret do App. |

`SOURCE_REPO` ausente derruba a primeira leitura do catálogo. Credenciais do App ausentes na leitura/gravação sobem `CredencialAusente`. Credenciais de login ausentes respondem 500 no middleware (`ConfigAusente`) ou redirecionam `/login?erro=config` em `GET /auth/login`.

### `GH_APP_PRIVATE_KEY`

`github_app._ler_chave_privada` aceita:

1. Caminho de um arquivo `.pem`. Caminho relativo é resolvido a partir de `backend/`.
2. O PEM inteiro. Se a string contiver a sequência `\n` (barra + n), ela vira quebra de linha. É o formato do EasyPanel, descrito em [azure.md](azure.md).

Não cole a chave real na documentação nem no Git.

### `SOURCE_REPO`

O código que funciona é uma URL:

```text
https://github.com/org/repositorio-das-regras
```

O sufixo `.git` é removido. Dono e repositório são os dois segmentos do path.

> **Atenção:** `dono/repositorio` sem esquema não passa por esse parser. `urllib.parse.urlparse("org/repo")` trata `org` como esquema e `repo` como path, e `_owner_repo` levanta `ValueError`.

Homologação e produção usam `SOURCE_REPO` e `FRONTEND_ORIGIN` diferentes. O comentário de [.env.example](../.env.example) também prevê GitHub Apps distintos, se cada ambiente tiver o seu.

## Variável só de teste

| Nome | Obrigatória | Padrão | Função |
|---|---|---|---|
| `RUN_LIVE_LOADS` | não | ausente | Em `backend/tests/test.py`, testes que chamam o GitHub ficam de fora salvo se o valor for `1`. A API em execução não lê essa variável. |

## GitHub App

O callback cadastrado no App tem de ser exatamente o que `auth.redirect_uri()` monta:

```text
{FRONTEND_ORIGIN}/api/auth/callback
```

Exemplo local: `http://localhost:5173/api/auth/callback`.

No código do login (`auth.url_de_login`):

- autorização em `https://github.com/login/oauth/authorize`
- `scope` fixo `offline_access` (access token com expiração e refresh token)
- `allow_signup=false`
- `state` aleatório, conferido no callback com o cookie `gh_state`

Permissões que o código exige, pelos erros que ele devolve:

- **Members: Read-only** na organização. Sem isso, login e leitura de times falham com a mensagem de `PermissaoAppAusente` (redirect `erro=permissao` ou HTTP 403).
- **Contents** no repositório de regras, para a instalação ler a árvore e criar commits. O installation token é o que `load/helpers.py` envia em `Authorization: Bearer`.

A identificação de usuários precisa estar ativa no App: o fluxo usa `GH_APP_CLIENT_ID` e `GH_APP_CLIENT_SECRET` para trocar o `code` em `https://github.com/login/oauth/access_token`.

Quem não é membro da organização recebe redirect `erro=fora` (`ForaDaOrganizacao`). Administrador, para o app, é quem tem `role == "admin"` na filiação da organização (`auth.identidade`). Isso libera criar equipes e abrir Configurações. Membro de equipe, para editar pacote e regra, é quem está num time do GitHub mapeado para aquela equipe em `rules/_acessos.json`, ou quem é administrador.

## CORS

A origem principal é `FRONTEND_ORIGIN`, com credenciais. Fora de `APP_ENV=production`, `backend/main.py` também aceita:

- `http://localhost:3000`
- `http://127.0.0.1:3000`
- `http://localhost:5173`
- `http://127.0.0.1:5173`

Com `APP_ENV=production`, essas origens de `localhost` saem da lista e `/docs`, `/redoc` e `/openapi.json` deixam de existir. Em deploy, navegador e API compartilham a mesma origem (o nginx), então o browser não faz CORS contra outro host. Chamar a API direto de outra origem pública não está habilitado.

## Portas

| Modo | Interface | API |
|---|---|---|
| Manual | Vite `5173`, proxy `/api` → `127.0.0.1:8000` | `python main.py` escuta `0.0.0.0:8000` |
| Container | nginx porta 8080 | Uvicorn só em `127.0.0.1:8000` |

O healthcheck do `compose.yml` exige HTTP ok em `http://127.0.0.1:8080/` e trata `GET http://127.0.0.1:8000/auth/me` como saudável mesmo com 401 (falha só se o status for ≥ 500).
