# Auditoria de segurança — regras-orcam_app

Revisão estática do código em 18 de dezembro de 2026. Não houve teste de intrusão, varredura de rede nem exploração ativa.

Escopo: FastAPI (`backend/main.py`, `backend/auth.py`, `backend/load/`, `backend/reports/`), SPA React (`frontend/src`), Nginx (`nginx.conf`), imagem (`Dockerfile`, `entrypoint.sh`, `compose.yml`).

Contagem: **0 crítica**, **2 altas**, **7 médias**, **6 baixas**.

| # | Tema | Status |
| --- | --- | --- |
| 1 | Flag `Secure` nos cookies | Vulnerável |
| 2 | Rotas administrativas | Seguro |
| 3 | IDOR entre equipes | Atenção |
| 4 | CSRF e `state` do OAuth | Atenção |
| 5 | Path traversal e nomes reservados | Vulnerável |
| 6 | Mass assignment / Pydantic | Atenção |
| 7 | XSS e validação do JDM | Atenção |
| 8 | Segredos no repositório e na imagem | Seguro |
| 9 | CORS e OpenAPI | Atenção |
| 10 | Cabeçalhos do Nginx | Vulnerável |
| 11 | PDF e negação de serviço | Atenção |
| 12 | Vazamento em erros e logs | Atenção |
| 13 | Logout e refresh da sessão | Vulnerável |
| 14 | Container e dependências | Atenção |

---

## Resumo executivo

### Crítica

Nenhum achado. Não há bypass anônimo de autenticação, segredo versionado, nem escrita entre equipes.

### Alta

1. **Cookies de sessão sem `Secure`.** `gh_session` e `gh_refresh` carregam o access token e o refresh token do GitHub. Sem `Secure`, o navegador também os envia em HTTP. O refresh vale 180 dias.
2. **Logout não revoga o token.** Apagar o cookie no navegador não invalida uma cópia. Quem guardou `gh_refresh` continua renovando a sessão até o GitHub expirar o refresh.

### Média

3. **`_meta` e `changelog` passam em gravar e apagar regra.** Um editor do pacote substitui ou apaga `_meta.json` e `changelog.json`, fora do fluxo normal de etiquetas e de histórico.
4. **Leitura não usa o mapa de acessos.** Qualquer pessoa autenticada da organização lê regras, JDM, changelog e PDF de qualquer equipe. A escrita exige membro ou administrador.
5. **DoS de aplicação.** Corpo de até 20 MB, `jdm` sem teto de profundidade, PDF sem limite de regras, e um `_write_lock` global sem rate limit.
6. **Nginx sem cabeçalhos de segurança.** `server_tokens off` está presente. Faltam CSP, `nosniff`, anti-frame, `Referrer-Policy` e HSTS na borda TLS.
7. **Processo root.** Uvicorn e Nginx sobem como root no mesmo entrypoint.
8. **Corrida no refresh.** Duas abas com access token vencido renovam o mesmo refresh. A resposta que perde apaga os cookies, inclusive os que a outra aba acabou de gravar.
9. **Dependências com advisory.** `opentelemetry-api` (transitiva do FastAPI) e a cadeia do editor JDM / `react-router` no bundle. O alcance real está limitado; o detalhe está no item 14.

### Baixa

10. Cache de identidade de 60 s depois de sair do time ou da organização.
11. `code` e `state` do OAuth na linha de access log; exceções do GitHub guardam o corpo da resposta, sem devolvê-lo ao cliente nas rotas tratadas.
12. CORS de localhost fixo em qualquer ambiente; `/docs`, `/redoc` e `/openapi.json` abertos para quem já está logado.
13. Modelos Pydantic sem `extra='forbid'`. Campo de controle (`admin`, equipe inativa) não é injetável no fluxo atual.
14. CSRF de mutação depende só de `SameSite=Lax`, sem checagem de `Origin`.
15. `python-dotenv` 1.2.1 tem advisory em `set_key` / `unset_key`. O código só chama `load_dotenv()`.

---

## 1. Flag `Secure` nos cookies

**Status:** Vulnerável  
**Severidade:** Alta  
**Onde:** `backend/main.py` linhas 206–222 (`gh_session`, `gh_refresh`) e 362–369 (`gh_state`); apagamento em 225–227.

**Risco:** Os três `set_cookie` marcam `httponly=True` e `samesite='lax'`, e não passam `secure`. O valor de `gh_session` é o access token do usuário; `gh_refresh` é o refresh de longa duração. Em um host que também responde em HTTP, ou depois de um downgrade, o navegador envia esses cookies. O Nginx do container escuta só a porta 80 (`nginx.conf` linha 19). Se o TLS terminar na frente e existir qualquer listener HTTP no mesmo host, a flag ausente é o que permite o vazamento.

`delete_cookie` também precisa receber `secure` igual ao `set_cookie`. Sem isso, o logout não remove o cookie que foi gravado com `Secure`.

**Correção:** derivar `Secure` de `FRONTEND_ORIGIN`, que já é a origem canônica em `backend/auth.py` linhas 51–53. `http://localhost:5173` continua sem a flag.

```python
def _cookie_secure() -> bool:
    return auth.origem_frontend().startswith('https://')


def _opcoes_cookie() -> dict:
    return {
        'httponly': True,
        'secure': _cookie_secure(),
        'samesite': 'lax',
        'path': '/',
    }


def _gravar_sessao(response: Response, tokens: auth.TokensUsuario) -> None:
    opcoes = _opcoes_cookie()
    response.set_cookie(
        COOKIE_SESSAO,
        tokens.access_token,
        max_age=60 * 60 * 24 * _SESSAO_DIAS,
        **opcoes,
    )
    if tokens.refresh_token:
        response.set_cookie(
            COOKIE_REFRESH,
            tokens.refresh_token,
            max_age=60 * 60 * 24 * _REFRESH_DIAS,
            **opcoes,
        )


def _apagar_sessao(response: Response) -> None:
    opcoes = _opcoes_cookie()
    response.delete_cookie(COOKIE_SESSAO, **opcoes)
    response.delete_cookie(COOKIE_REFRESH, **opcoes)


def _limpar_estado(response: Response) -> None:
    response.delete_cookie(COOKIE_ESTADO, **_opcoes_cookie())
```

No login, o `set_cookie` de `gh_state` (linhas 362–369) usa `**_opcoes_cookie()` e `max_age=600`.

Não use `X-Forwarded-Proto` do Nginx atual para decidir a flag: `nginx.conf` linha 28 grava `$scheme`, que dentro do container é sempre `http`.

---

## 2. Rotas administrativas

**Status:** Seguro  
**Onde:** `backend/load/mutations.py` linhas 92–125; `backend/main.py` linhas 1334–1341 e 1443–1462; `frontend/src/hooks/usePermissions.ts` linhas 3–15.

`assert_member` libera administrador da organização ou quem tem o id da equipe em `usuario.equipes`. `assert_editor` soma a exigência de equipe ativa. `assert_admin` exige `actor.admin`, vindo de `role == 'admin'` no GitHub (`backend/auth.py` linha 166), não de um campo enviado pelo cliente.

Todas as mutações passam por uma dessas funções:

| Operação | Guarda |
| --- | --- |
| Pacote, regra, etiqueta, publicar versão | `assert_editor` |
| Criar, renomear, ativar e desativar equipe | `assert_admin` |
| `GET` e `PUT /settings/acessos` | `_exigir_admin` e, na gravação, `assert_admin` de novo |

`PUT /settings/acessos` ainda filtra o payload em `normalizar_acessos` (`backend/load/access.py` linhas 64–77): só entram ids de times que o servidor acabou de ler na organização, e só equipes ativas do catálogo.

O frontend esconde botões e redireciona `/settings` (`frontend/src/pages/SettingsPage.tsx` linhas 33–34). A API recusa a mesma ação com 403. A barreira de verdade é o backend.

---

## 3. Autorização por equipe (IDOR) e cache de 60 s

**Status:** Atenção  
**Severidade:** Média na leitura; Baixa no cache. Escrita entre equipes: segura.

### Leitura

**Onde:** `GET /teams` em `backend/main.py` linhas 714–716; pacotes 719–726; regra e JDM 849–863; PDF 1242–1256. Nenhuma dessas rotas chama `assert_member`.

**Risco:** Qualquer sessão válida da organização lê o catálogo inteiro, o JSON do grafo e o PDF. A sidebar faz o mesmo de propósito (`frontend/src/components/layout/Sidebar.tsx` busca todas as equipes). Isso é coerente com a interface e incoerente com o mapa `rules/_acessos.json`, que só restringe escrita.

Se a regra de negócio for “a organização inteira pode ler”, registre a decisão e mantenha. Se equipes forem compartimentos, filtre também a leitura e responda 404 para não confirmar a existência do id.

```python
def _exigir_leitura(team_id: str) -> None:
    usuario = usuario_da_requisicao()
    if usuario.admin or team_id in usuario.equipes:
        return
    raise HTTPException(status_code=404, detail='Equipe não encontrada')
```

Chame `_exigir_leitura` em todo handler com `{team_name}` e filtre `GET /teams` para `usuario.admin` ou `equipe.id in usuario.equipes`.

A escrita já está fechada: `assert_member` (`mutations.py` linhas 92–95) recusa a equipe B. Há teste em `backend/tests/test_acessos.py`.

### Cache de identidade

**Onde:** `backend/auth.py` linhas 18 e 153–172.

**Risco:** `identidade()` devolve admin e ids de times do GitHub por até 60 segundos sem consultar a API. Nesse intervalo, quem foi removido da organização, perdeu `role=admin` ou saiu de um time ainda passa no middleware. O mapa `rules/_acessos.json` é lido de novo a cada request em `montar_usuario_atual` (`main.py` linhas 196–199); o que fica velho é só a resposta do GitHub.

**Correção:** não usar o cache no caminho de escrita.

```python
def identidade(token: str, *, usar_cache: bool = True) -> IdentidadeGithub:
    if usar_cache:
        with _lock:
            guardada = _cache.get(token)
        if guardada is not None:
            return guardada
    # ... consulta o GitHub e grava o cache como hoje ...
```

`_run_write` deve chamar `identidade(token, usar_cache=False)` antes da mutação. O TTL de leitura pode ficar em 60 s.

---

## 4. CSRF e `state` do OAuth

**Status:** Atenção na mutação; o `state` está seguro.  
**Severidade:** Baixa para CSRF de POST, dado `SameSite=Lax`.

**Onde:** cookies em `backend/main.py` linhas 206–222; comparação em 381–388; limpeza em 402 e em `_redirecionar_login` (234–237). Não há leitura de `Origin` nem de `Referer`.

**O que está sólido:**

- `POST` e `PUT` cross-site não levam cookie `SameSite=Lax`.
- O callback compara `state` com `secrets.compare_digest` (linha 387) e exige o mesmo tamanho (linha 386).
- O cookie `gh_state` é apagado na resposta de sucesso e na de erro. O `code` do GitHub é de uso único.

**O que falta:** um site no mesmo registrable domain, ou um navegador antigo que ignore `SameSite`, ainda consegue mutação com o cookie. Logout (`POST /auth/logout`, linhas 407–411) pode ser disparado por um formulário cross-site: a resposta manda `Set-Cookie` de apagamento mesmo sem o cookie ter ido na requisição. Efeito prático: deslogar a pessoa, não agir no lugar dela.

**Correção:** recusar mutação cuja origem não seja `FRONTEND_ORIGIN`.

```python
_MUTACOES = {'POST', 'PUT', 'PATCH', 'DELETE'}


def _mesma_origem(request: Request) -> bool:
    if request.method not in _MUTACOES:
        return True
    permitida = auth.origem_frontend()
    origem = request.headers.get('origin')
    if origem:
        return origem == permitida
    referer = request.headers.get('referer', '')
    return referer == permitida or referer.startswith(permitida + '/')


@app.middleware('http')
async def exige_origem(request: Request, call_next):
    if request.url.path in {'/auth/login', '/auth/callback'}:
        return await call_next(request)
    if not _mesma_origem(request):
        return JSONResponse({'detail': 'Origem recusada.'}, status_code=403)
    return await call_next(request)
```

O `fetch` do SPA já é same-origin (`frontend/src/api.ts` linhas 14 e 50–54), então o header `Origin` casa com `FRONTEND_ORIGIN`.

---

## 5. Path traversal e nomes que viram caminho

**Status:** Vulnerável para nomes reservados de regra. Travessia com `..` até `rules/_acessos.json` não se confirma no desenho atual.  
**Severidade:** Média.

**O que segura o caminho de equipe e pacote**

- `{team_name}` e `{package_name}` são um segmento só. O FastAPI não aceita `/` dentro deles.
- O id gravado no Git é `secrets.token_hex(8)` (`mutations.py` linhas 413–418).
- Nome visível de equipe, pacote e regra passa por regex e por lista de reservados (`mutations.py` linhas 45–49, 379–394, 1219–1248).
- Gravação de pacote e de equipe só segue se o id já existe no catálogo. Um segmento `..` não encontra `rules/../_meta.json` na árvore e cai em 404.
- `_blobs_da_equipe` (`mutations.py` linhas 1364–1374) exige o prefixo com barra. Ids de 16 hex do mesmo tamanho não engolem a pasta vizinha.

**O furo**

`validate_rule_name` recusa `_meta` e `changelog`, mas só o renomear a chama (`mutations.py` linha 861).

- Criar regra (`mutations.py` linhas 720–726 e `main.py` linhas 1122–1127) só recusa vazio e `/`. O arquivo `_meta.json` já existe, então o criar devolve 409. O nome `..` passa e vira o arquivo `....json`.
- Gravar regra (`mutations.py` linhas 772–776) monta `rules/{equipe}/{pacote}/{nome}.json` e, se o blob existe, substitui o conteúdo pelo `jdm`. `_meta.json` e `changelog.json` existem. `name=_meta` ou `name=changelog` na query cai neles.
- Apagar regra (`mutations.py` linhas 812–820) apaga esse mesmo caminho. Some o histórico ou o mapa de etiquetas e descrições.

Quem explora isso já é editor daquele pacote. Não vira administrador e não escreve `rules/_acessos.json`. O dano é apagar a trilha de auditoria e os metadados do pacote.

**Correção:** uma função só, usada em criar, gravar, apagar e renomear, antes de montar o caminho.

```python
_ID_RE = re.compile(r'^[0-9a-f]{16}$')
_RESERVADOS = {'_meta', '_acessos', 'changelog'}


def validar_id_caminho(valor: str) -> str:
    if not _ID_RE.fullmatch(valor):
        raise AppError(400, 'Identificador inválido.')
    return valor


def validar_nome_arquivo_regra(nome: str) -> str:
    valor = validate_rule_name(nome)
    if valor in _RESERVADOS or '/' in valor or '\\' in valor or '..' in valor:
        raise AppError(400, f'O nome {valor} não pode ser usado para uma regra.')
    if '\x00' in valor:
        raise AppError(400, 'Nome da regra inválido.')
    return valor
```

Chame `validar_id_caminho` no início de cada mutação que recebe equipe ou pacote pela URL, e `validar_nome_arquivo_regra` em `create_rule`, `save_rule` e `delete_rule`. No `GET` da regra, rejeite o nome reservado antes de procurar o blob, para a leitura não tratar metadado como regra.

No `create_rule` de `main.py`, troque o teste manual da barra pela chamada a `validar_nome_arquivo_regra`.

---

## 6. Mass assignment e Pydantic

**Status:** Atenção  
**Severidade:** Baixa para mass assignment; o `jdm` sem limite entra no item 7.

**Onde:** `backend/models.py` linhas 45–135. Nenhum modelo define `extra`.

No Pydantic v2 o padrão é ignorar campo extra, não gravá-lo. Os handlers não fazem `model_dump()` cego no Git: passam campo a campo. `SalvarAcessosPayload` não tem `admin`. Equipe inativa é descartada em `normalizar_acessos`. `PublishVersionPayload.bump` é `Literal['major', 'patch']`.

**Risco residual:** `nome` em equipe, pacote e regra não tem `max_length`. Um JSON enorme em `nome` só é recusado depois, pela regex, mas já foi aceito pelo parser até o limite de 20 MB do Nginx.

**Correção:**

```python
from pydantic import BaseModel, ConfigDict, Field

class _Entrada(BaseModel):
    model_config = ConfigDict(extra='forbid')

class CreateTeamPayload(_Entrada):
    nome: str = Field(min_length=1, max_length=80)
    descricao: str = Field(default='', max_length=300)
```

O mesmo `_Entrada` para `CreatePackagePayload`, `UpdateTeamPayload`, `UpdatePackagePayload`, `SaveRulePayload`, `CreateRulePayload`, `SalvarAcessosPayload`, `PublishVersionPayload` e os payloads de etiqueta. `AcessoLinha.rotulo` pode continuar, porque o servidor não grava o rótulo que o cliente manda.

---

## 7. XSS e o objeto `jdm`

**Status:** Atenção  
**Severidade:** Média no tamanho do grafo. XSS no código da aplicação: não encontrado.

Busca em `frontend/src` por `dangerouslySetInnerHTML`, `innerHTML`, `eval` e `document.write`: nenhuma ocorrência. `JdmEditorAdapter.tsx` e `decisionNodeSpec.tsx` entregam texto ao React e ao `@gorules/jdm-editor`. Changelog e ajuda renderizam texto, não HTML. O PDF escreve com `multi_cell` / `cell` do fpdf2, sem HTML.

**Risco:** `jdm: dict[str, Any]` (`models.py` linhas 42, 52 e 58) aceita qualquer objeto. O teto prático é `client_max_body_size 20m` (`nginx.conf` linha 14). Não há limite de profundidade nem de número de nós antes de gravar no Git ou de percorrer o grafo no PDF. JSON profundamente aninhado estoura pilha ou segura o processo no `gerar_pdf`.

**Correção**, chamada em `create_rule` e `save_rule`:

```python
_JDM_MAX_BYTES = 1_000_000
_JDM_MAX_DEPTH = 32
_JDM_MAX_NOS = 2_000


def validar_jdm(jdm: dict[str, Any]) -> dict[str, Any]:
    bruto = json.dumps(jdm, ensure_ascii=False).encode()
    if len(bruto) > _JDM_MAX_BYTES:
        raise AppError(413, 'O grafo excede o tamanho permitido.')

    def caminhar(valor: Any, nivel: int) -> None:
        if nivel > _JDM_MAX_DEPTH:
            raise AppError(400, 'O grafo está profundo demais.')
        if isinstance(valor, dict):
            for item in valor.values():
                caminhar(item, nivel + 1)
        elif isinstance(valor, list):
            for item in valor:
                caminhar(item, nivel + 1)

    caminhar(jdm, 0)
    nos = jdm.get('nodes')
    if nos is not None and (not isinstance(nos, list) or len(nos) > _JDM_MAX_NOS):
        raise AppError(400, 'O grafo tem nós demais.')
    return jdm
```

O editor de terceiros pode renderizar rótulo de nó com HTML próprio. Isso não aparece neste repositório. Vale um teste manual com um nome de nó contendo marcação, depois de subir o app.

---

## 8. Segredos no repositório, no Git e na imagem

**Status:** Seguro, com ressalva de log no item 12.

- `.gitignore` linhas 240–242 ignoram `.env`, `.github-app.pem` e `*.pem`. `git check-ignore` confirma `backend/.env`.
- `git ls-files` e `git log --all` não mostram `.env` nem `.pem`.
- A única ocorrência de `BEGIN RSA PRIVATE KEY` no Git é o placeholder de `.env.example` linha 13.
- `.dockerignore` linhas 3–4 excluem `.env`. O `Dockerfile` linhas 32–34 copiam arquivos nomeados, não o diretório `backend/` inteiro.
- `frontend/src` não tem `VITE_` nem credencial. `API_BASE` é `'/api'` (`frontend/src/api.ts` linha 14). O `token` do contexto é o id do usuário, usado só na query key.

`GH_APP_PRIVATE_KEY` fica em variável de ambiente e em memória dentro de `github_app.py`. Não volta nas respostas HTTP das rotas tratadas.

`backend/.env` existe no disco local e está ignorado. Não foi lido nesta auditoria. Confirme no remoto (GitHub e pipeline) que esse arquivo nunca foi enviado por outro canal.

---

## 9. CORS e OpenAPI

**Status:** Atenção  
**Severidade:** Baixa.

**Onde:** `backend/main.py` linhas 141–157.

Não há `allow_origins=['*']` junto de `allow_credentials=True`. A lista é explícita: localhost nas portas 3000 e 5173. `allow_methods=['*']` no Starlette ecoa o método pedido; não envia `Access-Control-Allow-Origin: *` com credencial.

**Risco:** essas origens de localhost valem também em produção. Um site malicioso em `http://localhost:5173` na máquina de quem está logado não recebe o cookie em XHR cross-site, porque `SameSite=Lax` segura o cookie. O endurecimento ainda vale: produção não precisa autorizar localhost.

`FastAPI()` sem argumentos publica `/docs`, `/redoc` e `/openapi.json`. O middleware `exige_login` (linhas 321–324) exige sessão nesses caminhos. Anônimo não vê o schema. Qualquer membro da organização vê.

**Correção:**

```python
import os

_dev = os.environ.get('APP_ENV') != 'production'
app = FastAPI(
    docs_url='/docs' if _dev else None,
    redoc_url='/redoc' if _dev else None,
    openapi_url='/openapi.json' if _dev else None,
)

origins = [auth.origem_frontend()]
if _dev:
    origins += [
        'http://localhost:3000',
        'http://127.0.0.1:3000',
        'http://localhost:5173',
        'http://127.0.0.1:5173',
    ]
```

`auth.origem_frontend()` precisa estar disponível na montagem do app. Se a importação circular incomodar, leia `FRONTEND_ORIGIN` direto nesse trecho, com o mesmo `rstrip('/')`.

---

## 10. Cabeçalhos no Nginx

**Status:** Vulnerável  
**Severidade:** Média.  
**Onde:** `nginx.conf` linhas 9–36.

`server_tokens off` está na linha 13. Não há `add_header` para CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` ou HSTS.

**Risco:** a SPA pode ser emoldurada (clickjacking). O navegador pode farejar MIME. Sem HSTS na borda que termina TLS, a primeira visita aceita HTTP. CSP apertada demais quebra o editor JDM se a biblioteca usar `eval`; por isso o primeiro passo é `Content-Security-Policy-Report-Only`.

**Correção** dentro de `server { ... }`:

```nginx
server_tokens off;

add_header X-Content-Type-Options nosniff always;
add_header X-Frame-Options DENY always;
add_header Referrer-Policy no-referrer always;
add_header Content-Security-Policy-Report-Only "default-src 'self'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'" always;
```

HSTS não deve sair deste Nginx na porta 80. Coloque no proxy que fala HTTPS com o navegador:

```nginx
add_header Strict-Transport-Security "max-age=15552000; includeSubDomains" always;
```

`always` é obrigatório. Sem ele, o Nginx omite `add_header` em respostas de erro e em algumas respostas do `proxy_pass`.

Depois de observar o report-only no editor e no PDF, troque para `Content-Security-Policy`. Se o editor exigir, acrescente `'unsafe-eval'` só em `script-src` e registre o motivo.

---

## 11. PDF e negação de serviço

**Status:** Atenção  
**Severidade:** Média no abuso de recurso. O nome do arquivo está seguro.

**O que está seguro**

- `validar_ano` (`backend/reports/pdf.py` linhas 111–117) limita o ano a 2002..ano atual.
- `nome_arquivo` (linhas 142–152) reduz o nome a `[A-Za-z0-9._-]`. Quebra de linha e aspas não entram no `Content-Disposition` (`main.py` linhas 1326–1330).

**Risco**

- `rule: list[str]` (`main.py` linhas 1247–1248) não tem teto. Cada item puxa um blob e entra no fpdf2, com `proxy_read_timeout 120s`.
- Não há rate limit em lugar nenhum.
- `_write_lock` (`main.py` linha 424) serializa toda gravação no processo. Várias gravações lentas no GitHub seguram o resto.
- O corpo de 20 MB vale para qualquer rota.

**Correção no handler do PDF:**

```python
_MAX_REGRAS_PDF = 40

if len(rule) > _MAX_REGRAS_PDF:
    raise HTTPException(
        status_code=422,
        detail=f'O relatório aceita no máximo {_MAX_REGRAS_PDF} regras.',
    )
```

No Nginx, uma zona separada para o PDF e outra para a API:

```nginx
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
limit_req_zone $binary_remote_addr zone=pdf:10m rate=2r/m;

location /api/reports/pdf {
    limit_req zone=pdf burst=2 nodelay;
    proxy_pass http://127.0.0.1:8000/reports/pdf;
    proxy_read_timeout 120s;
}
```

A location mais específica precisa repetir os `proxy_set_header` do bloco `/api/`.

---

## 12. Erros, logs e dados pessoais

**Status:** Atenção  
**Severidade:** Baixa no estado atual do código. O cliente das rotas tratadas não recebe stack, chave privada nem corpo cru do GitHub.

**O que o cliente recebe**

- Falha de gravação: texto fixo (`main.py` linhas 688–696).
- Falha de sessão GitHub: texto fixo (`main.py` linhas 282–297). `ConfigAusente` devolve a frase de configuração, sem o valor do segredo.
- PDF: `detalhe_github` traduz só o status (`backend/reports/erros.py` linhas 14–16).
- FastAPI, sem `debug`, não manda traceback no 500.

**O que fica perigoso se alguém logar a exceção**

- `GitHubError` em `backend/load/helpers.py` linhas 129–134 guarda o corpo inteiro da resposta do GitHub na mensagem.
- `TokenAppErro` em `backend/github_app.py` linhas 90–94 guarda os primeiros 300 caracteres. Essa exceção não é capturada no middleware. O Uvicorn registra o traceback. O trecho pode trazer detalhe da API do GitHub; a chave PEM não entra nessa mensagem.
- `ValueError` vira `detail=str(exc)` em `main.py` linhas 532, 698 e 931. As mensagens atuais são de versão inválida ou pacote ausente, não de token.

**Access log do OAuth**

`entrypoint.sh` linha 6 sobe o Uvicorn com access log padrão. `nginx.conf` linha 16 também loga. Os dois registram a query string. `GET /auth/callback?code=...&state=...` fica no stdout do container. O `code` é de curta duração e de uso único; ainda assim não deve ir para o agregador de log. Cookie não entra no formato combinado do Nginx.

**Correção:**

```python
# helpers.py — não anexar o corpo
raise GitHubError(status, f'Falha ao chamar {method} {path_sem_query}: {status}')
```

```python
# github_app.py — sem o corpo da resposta
raise TokenAppErro(
    f'GitHub App recusou o installation token ({exc.code}).'
) from exc
```

```nginx
log_format sem_query '$remote_addr - [$time_local] '
                     '"$request_method $uri" $status $body_bytes_sent';

location = /api/auth/callback {
    access_log /dev/stdout sem_query;
    proxy_pass http://127.0.0.1:8000/auth/callback;
}
```

E no entrypoint: `uvicorn main:app --host 127.0.0.1 --port 8000 --no-access-log`.

Não foi encontrado `print` de cookie, `code` ou token no código de produção. `backend/tests/test.py` imprime nomes de equipe em uso local.

---

## 13. Sessão e logout

**Status:** Vulnerável  
**Severidade:** Alta na revogação; Média na corrida do refresh.

**Onde:** `POST /auth/logout` em `backend/main.py` linhas 407–411; refresh em 255–318; TTL em `backend/auth.py` linha 18; duração dos cookies em `main.py` linhas 162–163.

### Cópia do cookie

Não existe sessão no servidor. O cookie é o token do GitHub. Logout só manda `delete_cookie`. Uma cópia de `gh_refresh` (180 dias) chama `renovar_tokens` e recebe um access token novo. O cache de identidade ainda honra o access token antigo por até 60 s, mesmo que o GitHub já o tenha invalidado, porque o cache é consultado antes da API (`auth.py` linhas 154–157).

**Correção:** revogar no GitHub e só então apagar os cookies. Falha de rede não impede o apagamento local.

```python
def revogar_token(access_token: str) -> None:
    client_id, client_secret, _ = _credenciais()
    url = f'https://api.github.com/applications/{client_id}/token'
    corpo = json.dumps({'access_token': access_token}).encode()
    credencial = f'{client_id}:{client_secret}'.encode()
    basico = 'Basic ' + __import__('base64').b64encode(credencial).decode()
    _abrir(
        None,
        url,
        data=corpo,
        headers={
            'Authorization': basico,
            'Content-Type': 'application/json',
        },
    )
```

O endpoint é `DELETE` na documentação atual do GitHub para revogar token de OAuth. Ajuste o método em `_abrir` (hoje o `Request` não recebe `method`; um `DELETE` com corpo precisa de `method='DELETE'`). Revogue access e, em seguida, refresh. Ignore status 404. No logout:

```python
@app.post('/auth/logout', status_code=204)
def logout_github(request: Request):
    access = request.cookies.get(COOKIE_SESSAO, '')
    if access:
        try:
            auth.revogar_token(access)
        except Exception:
            pass
        with auth._lock:
            auth._cache.pop(access, None)
    response = Response(status_code=204)
    _apagar_sessao(response)
    return response
```

Encurte `max_age` de `gh_session` para a vida real do access token do App (cerca de 8 horas). O refresh continua sendo o cookie longo, agora revogável.

### Duas abas

`_abrir_sessao` (linhas 300–318), se o access falha, chama `renovar_tokens`. O GitHub gira o refresh: o segundo pedido com o mesmo valor falha. `_pedir_tokens` transforma `error` em `SessaoInvalida` (`auth.py` linhas 142–143). `_negar_por_falha` então apaga os dois cookies (`main.py` linhas 283–284). A aba que perdeu a corrida desfaz a sessão que a outra aba acabou de gravar.

**Correção:** um refresh em voo por valor de refresh, e não apagar cookie quando o erro for “refresh já usado” se outra tarefa acabou de gravar tokens novos.

```python
_refresh_guard = threading.Lock()
_refresh_em_voo: dict[str, TokensUsuario] = {}


def renovar_uma_vez(refresh_token: str) -> TokensUsuario:
    with _refresh_guard:
        pronto = _refresh_em_voo.get(refresh_token)
        if pronto is not None:
            return pronto
        tokens = renovar_tokens(refresh_token)
        _refresh_em_voo[refresh_token] = tokens
        return tokens
```

Limpe a entrada depois de gravar os cookies na resposta. Se `renovar_tokens` levantar `SessaoInvalida` e já existir entrada em `_refresh_em_voo`, use essa entrada em vez de apagar a sessão.

Falhas de rede já caem em `GitHubError` e em 502 sem apagar cookie (`main.py` linha 297). Esse ramo está correto.

---

## 14. Container e dependências

**Status:** Atenção  
**Severidade:** Média no root e nos advisories do bundle; o restante é baixa ou fora da imagem.

### Root

**Onde:** `Dockerfile` não tem `USER`. `entrypoint.sh` linhas 6–9 sobem Uvicorn e Nginx como o usuário do processo, que é root. `compose.yml` não define `user`.

**Risco:** um comprometimento do processo tem privilégio de root no container. A imagem já é um único processo com a chave do App na memória; root aumenta o impacto de um escape.

Nginx na porta 80 exige privilégio. O caminho simples é escutar 8080 e trocar o usuário.

```dockerfile
RUN useradd --system --uid 10001 --home /app --shell /usr/sbin/nologin app \
    && mkdir -p /var/cache/nginx /var/log/nginx /run \
    && chown -R app:app /app /usr/share/nginx/html /var/cache/nginx /var/log/nginx /run

USER app
```

```nginx
pid /tmp/nginx.pid;
server {
    listen 8080;
}
```

Atualize `expose`, o healthcheck do `compose.yml` e qualquer probe que use a porta 80.

`poetry install --only main` (Dockerfile linha 30) não leva pytest nem ipykernel. `taskipy` está em `dependencies` de produção (`backend/pyproject.toml` linhas 9–18) e entra na imagem sem necessidade. Mova para o grupo `dev`.

`python main.py` escuta em `0.0.0.0` (`main.py` linhas 1520–1521). O entrypoint de produção usa `127.0.0.1`. Não use `python main.py` como comando do container.

### Python (`poetry run pip-audit` em 18 dez 2026)

O ambiente completo (incluindo dev) acusou 13 avisos em 6 pacotes. Na árvore `--only main`:

| Pacote | Versão | Advisory | Na imagem | Alcance neste código |
| --- | --- | --- | --- | --- |
| python-dotenv | 1.2.1 | PYSEC-2026-2270 | sim | `set_key` / `unset_key` seguem symlink. O app só chama `load_dotenv()` em `config.py` linha 6. |
| opentelemetry-api | 1.45.1 | CVE-2026-126360 | sim, via FastAPI 0.143.3 | ReDoS em `traceparent`. O app não extrai esse header. |
| pip | 26.1.2 | PYSEC-2026-3721 | sim, no build | Instalação a partir de índice malicioso. O runtime não instala pacote. |

Fora da imagem (dev): pytest 9.0.2, pygments 2.19.2, tornado 6.5.10. Tornado vem do ipykernel, não do Uvicorn.

FastAPI 0.143.3, Starlette 1.0.8, Uvicorn 0.54.0, PyJWT 2.15.1, fpdf2 2.9.0, aiohttp 3.14.5 e cryptography 50.0.2 não apareceram nesse `pip-audit`.

```bash
cd backend
poetry add 'python-dotenv>=1.2.2,<2'
poetry update opentelemetry-api
poetry run pip-audit
```

No Dockerfile, antes do Poetry: `pip install --upgrade 'pip>=26.2'`.

### Frontend (`npm audit --omit=dev` em 18 dez 2026)

11 avisos (6 moderate, 5 high), todos na árvore de produção:

| Pacote | Advisory | Observação |
| --- | --- | --- |
| react-router 8.5.0 | GHSA-2rq8-3rm6-2w8f, GHSA-qhgm-jj2j-75wj | DoS de SSR e prototype pollution no desserializador turbo-stream. Este app é SPA Vite, sem SSR do React Router. `npm audit fix` indica correção sem `--force`. |
| unzipper, via exceljs e `@gorules/jdm-editor` 1.52.0 | GHSA-2756-j7rr-9464 (Zip Slip) | Roda no navegador, na importação Excel do editor. Não há sistema de arquivos do servidor nesse caminho. |
| zod, glob, uuid | advisories high/moderate na mesma cadeia | `npm audit fix --force` quer rebaixar o editor para 1.10.0. Não faça isso. |

```bash
cd frontend
npm audit --omit=dev
npm audit fix
```

Suba `@gorules/jdm-editor` quando houver release com unzipper, zod, glob e uuid corrigidos. Até lá, não rode `npm audit fix --force`.

O workflow `.github/workflows/ci.yml` não chama `pip-audit` nem `npm audit`. Inclua os dois como passo que falha em advisory alta aplicável à imagem ou ao bundle.

---

## Plano de ação antes do próximo deploy

1. Gravar `Secure` a partir de `FRONTEND_ORIGIN` nos três cookies e no `delete_cookie`.
2. Passar criar, gravar e apagar regra por `validar_nome_arquivo_regra`, recusando `_meta`, `changelog`, `..`, barra e barra invertida. Validar id de equipe e de pacote com `^[0-9a-f]{16}$`.
3. Revogar o token no GitHub no logout e serializar o refresh entre abas.
4. Publicar `nosniff`, `X-Frame-Options`, `Referrer-Policy` e CSP em report-only no Nginx. HSTS fica no proxy TLS.
5. Limitar `jdm` (1 MB, profundidade, quantidade de nós) e o PDF (40 regras). `limit_req` no Nginx para `/api/` e `/api/reports/pdf`.
6. Subir o container como usuário não root, na porta 8080.
7. Tirar `code` e `state` do access log. Parar de embutir o corpo do GitHub em `GitHubError` e `TokenAppErro`.
8. Decidir se leitura entre equipes é requisito. Se for compartimento, aplicar `_exigir_leitura` e filtrar `GET /teams`.
9. `APP_ENV=production` desliga `/docs` e tira localhost do CORS.
10. `poetry add python-dotenv>=1.2.2`, atualizar `opentelemetry-api`, `npm audit fix` só no `react-router`, e colocar os dois audits no CI.

Itens 8 e 9 podem esperar o deploy se o produto assumir leitura aberta dentro da organização e o schema autenticado for aceitável por uma sprint. Os itens 1 a 7 não.
