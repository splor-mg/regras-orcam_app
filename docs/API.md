# API

Todas as rotas estão em `backend/main.py`. Não há `APIRouter`: um único `FastAPI()` registra auth, catálogo, equipes, pacotes, regras, etiquetas, PDF e acessos.

Os modelos de entrada e saída estão em `backend/models.py`.

## Convenções

**Base URL**

- Processo local: `http://127.0.0.1:8000`
- Pelo Vite ou pelo nginx: o mesmo host da interface, com prefixo `/api` (o proxy remove esse prefixo antes de chegar no FastAPI)

Exemplos abaixo usam o path que o FastAPI registra, sem `/api`.

**Autenticação**

Quase toda rota exige sessão. O middleware `exige_login` lê os cookies `gh_session` e `gh_refresh`. Sem os dois, a resposta é 401:

```json
{ "detail": "Faça login para continuar." }
```

Rotas sem sessão: `GET /auth/login`, `GET /auth/callback`, `POST /auth/logout`. `OPTIONS` também passa direto.

O cliente manda `credentials: 'include'`. Não há header `Authorization` nas rotas do app. O Bearer do installation token é só entre a API e o GitHub.

**Formato**

Corpo JSON (`Content-Type: application/json`), exceto o PDF. Erros de negócio usam `{"detail": "mensagem"}`. Validação do Pydantic/FastAPI responde 422 com `detail` em lista de objetos, não em string.

Toda resposta da API recebe `Cache-Control: no-store`.

**Quem pode gravar**

| Ação | Regra no código |
|---|---|
| Ler catálogo, regra, changelog, PDF | sessão válida; leitura aberta a toda a organização (decisão intencional de produto). A edição exige permissão de equipe ou admin |
| Criar, renomear, ativar ou desativar equipe | administrador da organização |
| Criar ou alterar pacote, regra, etiqueta; publicar | membro da equipe ou administrador; equipe ativa |
| Pacote inativo | 409 ao alterar regras, etiquetas ou publicar |
| Versão diferente de `atual` | 400 em criação e edição de regra e etiqueta |
| `GET` e `PUT /settings/acessos` | administrador |

A leitura aberta para qualquer membro autenticado da organização é intencional. O mapa de equipes restringe só a gravação: membro da equipe ou administrador.

Falhas de gravação no GitHub viram 502 com `detail` em texto. `AppError` de `load/mutations.py` vira o status e o `detail` da exceção (400, 403, 404, 409, 500, 502).

**Versão na URL**

O segmento `{version}` é `atual` para a branch padrão (`HEAD_VERSION` em `load/helpers.py`) ou o nome da versão publicada.

## OpenAPI

`FastAPI()` não desliga a documentação automática:

- Swagger: `/docs`
- ReDoc: `/redoc`
- Esquema: `/openapi.json`

Pelo Vite ou pelo nginx isso fica em `/api/docs`, `/api/redoc` e `/api/openapi.json`. Dentro do container a API só escuta em `127.0.0.1:8000`.

Os fluxos que mais importam para quem integra: login (`/auth/*`), leitura do catálogo (`/teams/...`), gravação da regra (`PUT .../rule`) e PDF (`GET /reports/pdf`).

## Modelos usados em mais de uma rota

`Usuario`:

```json
{
  "id": "123",
  "nome": "Nome",
  "email": "123+login@users.noreply.github.com",
  "login": "login",
  "equipes": ["id-da-equipe"],
  "admin": false
}
```

`equipes` são os ids de equipes ativas ligadas aos times do GitHub da pessoa. `email` é montado em `load/access.py`, não é o e-mail da conta GitHub.

`Equipe`: `id`, `nome`, `descricao`, `ativa`.

`Pacote`: `id`, `nome`, `descricao`, `equipe` (`Equipe`), `ativa`, `latest_version`, `source_url` (string, default `""`).

`Regra`: `nome`, `pacote`, `ativa`, `sha`, `descricao`.

`MutationResult`: `version` (string) e `regra` (`Regra` ou `null`). Nas rotas que devolvem esse modelo, `version` é a tag nova ou `atual`.

`ChangelogEntry`: `version` (default `""`), `date`, `author`, `type`, `target`, `description`.

`Etiquetas`:

```json
{
  "etiqueta_cor": { "nome-da-etiqueta": "#336699" },
  "etiqueta_regra": { "nome-da-regra": "nome-da-etiqueta" }
}
```

## Auth

### `GET /auth/login`

Redireciona (302) para `https://github.com/login/oauth/authorize` e grava o cookie `gh_state`. Se faltar configuração de login, redireciona para `{FRONTEND_ORIGIN}/login?erro=config`.

### `GET /auth/callback`

Query: `code`, `state`, `error` (todas opcionais no signature; vazias por default).

Confere `state` com o cookie. Troca o `code` e chama a identidade no GitHub. Sucesso: 302 para `{FRONTEND_ORIGIN}/teams` com cookies de sessão. Falha: 302 para `{FRONTEND_ORIGIN}/login?erro=` (`cancelado`, `falha`, `fora` ou `permissao`).

### `POST /auth/logout`

Status 204. Apaga `gh_session` e `gh_refresh`. Sem corpo.

### `GET /auth/me`

Resposta: `Usuario`.

## Catálogo

### `GET /catalog/revision`

Não chama o GitHub. Resposta:

```json
{ "revision": 3 }
```

`revision` é `null` enquanto o catálogo ainda não foi carregado.

## Equipes

### `GET /teams`

Resposta: `Equipe[]` (ativas e inativas).

### `POST /teams`

Corpo `CreateTeamPayload`:

```json
{ "nome": "Nova equipe", "descricao": "" }
```

`descricao` é opcional, no máximo 500 caracteres. Resposta: `Equipe`. Exige administrador.

### `PUT /teams/{team_name}`

Corpo `UpdateTeamPayload`: `nome`, `descricao` (mesmos limites). Resposta: `Equipe`. O `team_name` da URL é o id atual. Exige administrador.

### `POST /teams/{team_name}/deactivate`

### `POST /teams/{team_name}/activate`

Sem corpo. Resposta: `{"ok": true}`. Exige administrador.

## Pacotes

`{team_name}` e `{package_name}` são os **ids**, não o nome de exibição.

### `GET /teams/{team_name}`

Resposta: `Pacote[]` da equipe. 404 `Equipe não encontrada`.

### `POST /teams/{team_name}/packages`

Corpo `CreatePackagePayload`:

```json
{ "nome": "Novo pacote", "descricao": "" }
```

`descricao` no máximo 500 caracteres. Resposta: `Pacote`.

### `PUT /teams/{team_name}/{package_name}`

Corpo `UpdatePackagePayload`: `nome`, `descricao`. Resposta: `Pacote`.

### `POST /teams/{team_name}/{package_name}/deactivate`

### `POST /teams/{team_name}/{package_name}/activate`

Sem corpo. Resposta: `{"ok": true}`.

### `GET /teams/{team_name}/{package_name}/versions`

Resposta: `string[]`, versões já conhecidas pela árvore em memória (a mais recente primeiro). Dispara, em thread, uma atualização de tags no GitHub; essa atualização não entra na resposta corrente.

### `GET /teams/{team_name}/{package_name}/changelog`

Resposta: `ChangelogGroup[]`:

```json
[
  {
    "version": "1.0.0",
    "entries": [
      {
        "version": "1.0.0",
        "date": "2026-01-15",
        "author": "Nome",
        "type": "regra",
        "target": "nome_da_regra",
        "description": "texto do changelog"
      }
    ]
  }
]
```

502 se a leitura no GitHub falhar: `Falha ao ler o histórico no GitHub.`

### `GET /teams/{team_name}/{package_name}/pending-changes`

Resposta: `ChangelogEntry[]` ainda não publicadas. Mesmo 502 do changelog.

### `POST /teams/{team_name}/{package_name}/publish`

Corpo `PublishVersionPayload`:

```json
{ "bump": "patch" }
```

`bump` é `major` ou `patch`. Se o campo faltar, o modelo usa `patch`. Resposta: `MutationResult` (`regra` nula). Pacote inativo: 409.

## Regras

`GET` da lista devolve só regras ativas. `GET` de uma regra (`/rule`) inclui inativas.

### `GET /teams/{team_name}/{package_name}/{version}`

Resposta: `Regra[]` ativas daquela versão. Versão desconhecida: 404 com o texto da `ValueError`.

### `GET /teams/{team_name}/{package_name}/{version}/rule?name=`

Query `name` obrigatória (mínimo 1 caractere). Resposta `RegraJDM`:

```json
{
  "regra": {
    "nome": "nome_da_regra",
    "pacote": {},
    "ativa": true,
    "sha": "abc123",
    "descricao": ""
  },
  "jdm": {},
  "notas": ""
}
```

`jdm` é o objeto JSON do grafo guardado no Git. `notas` é o HTML das anotações da regra naquela versão, lido de `notas_regra` no `_meta.json` do pacote. 404 `Regra não encontrada`.

### `POST /teams/{team_name}/{package_name}/{version}/rules`

Só `version=atual`. Corpo `CreateRulePayload`:

```json
{
  "nome": "nome_da_regra",
  "jdm": { "nodes": [], "edges": [] },
  "description": "texto do changelog",
  "descricao": "",
  "notas": ""
}
```

`description`: 1 a 500 caracteres. `descricao`: até 500, default `""`. `notas`: até 20000, default `""`. O nome não pode ter espaço nas pontas nem `/` (400 `Nome da regra inválido`). Resposta: `MutationResult` com `regra` preenchida quando o catálogo já enxerga o arquivo.

### `PUT /teams/{team_name}/{package_name}/{version}/rule?name=`

Só `version=atual`. Query `name`: nome atual. Corpo `SaveRulePayload`:

```json
{
  "jdm": { "nodes": [], "edges": [] },
  "description": "texto do changelog",
  "importante": false,
  "descricao": null,
  "notas": null
}
```

`importante` default `false`. `descricao` e `notas` omitidas ou `null` não são string vazia: o modelo aceita `null` e, nesse caso, o `_meta.json` não é alterado por aquele campo. Resposta: `MutationResult`.

### `PUT /teams/{team_name}/{package_name}/{version}/rule/name?name=`

Só `version=atual`. Query `name`: nome atual. Corpo `RenameRulePayload`:

```json
{ "nome": "novo_nome" }
```

Resposta: `MutationResult`.

### `POST /teams/{team_name}/{package_name}/{version}/rule/delete`

Só `version=atual`. Corpo `NomePayload`:

```json
{
  "nome": "nome_da_regra",
  "description": "texto do changelog"
}
```

`description`: 1 a 500 caracteres. Nome vazio ou com espaço nas pontas: 400. Se outra regra ainda referencia esta, `mutations.py` responde 409. Resposta: `MutationResult`.

## Etiquetas

Todas as gravações exigem `version=atual` e devolvem `{"ok": true}`.

### `GET /teams/{team_name}/{package_name}/{version}/etiquetas`

Resposta: `Etiquetas`. Atribuições cuja etiqueta não está em `etiqueta_cor` são omitidas. 502: `Falha ao ler as etiquetas no GitHub.`

### `POST .../etiquetas`

Corpo `CreateEtiquetaPayload`:

```json
{ "nome": "Revisão", "cor": "#336699" }
```

Cor fora de `#RRGGBB`: 400 `Informe uma cor no formato #RRGGBB.` Nome repetido: 409.

### `PUT .../etiquetas`

Corpo `UpdateEtiquetaPayload`:

```json
{ "nome": "Revisão", "novo_nome": "Revisado", "cor": "#336699" }
```

`novo_nome` e `cor` default `""`.

### `POST .../etiquetas/delete`

Corpo `DeleteEtiquetaPayload`: `{"nome": "Revisão"}`.

### `POST .../etiquetas/assign`

Corpo `AssignEtiquetaPayload`:

```json
{ "nome": "nome_da_regra", "etiqueta": "Revisão" }
```

`etiqueta` vazia (default) tira a atribuição. 404 se a regra ou a etiqueta não existir. 400 se a regra já estiver nessa etiqueta.

## Relatório

### `GET /reports/pdf`

Query:

| Parâmetro | Obrigatório | Função |
|---|---|---|
| `team` | sim | id da equipe |
| `package` | sim | id do pacote |
| `version` | sim | `atual` ou versão publicada |
| `rule` | não | nome da regra; repetir o parâmetro para várias |
| `year` | não | inteiro entre 2002 e o ano corrente (`reports/pdf.py`, `ANO_INICIAL`) |

Sem `rule`, o PDF inclui as regras ativas e a capa. Com a lista completa de ativas, a capa também entra. Com uma única regra que não é o pacote inteiro, o nome do arquivo usa essa regra.

Resposta: `application/pdf` e header `Content-Disposition: attachment; filename="..."`.

Erros: 409 para equipe ou pacote inativo; 422 para ano inválido ou grafo fora do formato; 502 quando o GitHub ou o JSON do blob falha; 500 se a montagem do PDF estourar outra exceção. O `detail` desses casos é texto.

## Acessos

Só administrador. Caso contrário: 403 `Apenas administradores podem abrir as configurações.`

### `GET /settings/acessos`

Resposta `AcessosResposta`:

```json
{
  "organizacao": "Nome da organização",
  "linhas": [
    { "id": 1, "rotulo": "time-pai/time", "equipes": ["id-da-equipe"] }
  ],
  "equipes_ativas": [
    { "id": "id-da-equipe", "nome": "Nome visível" }
  ]
}
```

`linhas` vêm dos times da organização no GitHub. `id` é o id numérico do time. `rotulo` é o slug, com o slug do time pai quando existe (`load/access.py`).

### `PUT /settings/acessos`

Corpo `SalvarAcessosPayload`:

```json
{
  "linhas": [
    { "id": 1, "rotulo": "", "equipes": ["id-da-equipe"] }
  ]
}
```

A API relê os times no GitHub e grava só ids de equipes ativas. Resposta: o mesmo `AcessosResposta` já atualizado.
