import asyncio
import binascii
import json
import os
import secrets
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from itertools import count
from threading import Lock, Thread
from time import monotonic
from typing import Any

import uvicorn
from cachetools import TTLCache
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse, Response

import auth
from config import get_settings
from load import (
    HEAD_VERSION,
    is_head_version,
    load_jdm_from_git,
    load_package_rules,
    load_packages,
    load_repo,
    load_rules,
    load_teams,
    versions_by_package,
)
from load.access import IdentidadeGithub, montar_usuario, read_access
from load.github_write import blob_url, branch_head_sha
from load.helpers import (
    GitHubError,
    baixar_json_blobs,
    cached_head,
    clear_tag_records,
    pasta_no_commit,
    refresh_new_tags,
    remember_blob,
    tag_da_versao,
    tree_at,
)
from load.mutations import (
    AppError,
    WriteOutcome,
    drop_grouped_changelog,
    grouped_changelog,
    pending_entries,
    read_package_meta,
    read_package_meta_at,
    validar_id_caminho,
    validar_nome_arquivo_regra,
)
from load.mutations import (
    activate_package as activate_package_op,
)
from load.mutations import (
    activate_team as activate_team_op,
)
from load.mutations import (
    assign_etiqueta as assign_etiqueta_op,
)
from load.mutations import (
    create_etiqueta as create_etiqueta_op,
)
from load.mutations import (
    create_package as create_package_op,
)
from load.mutations import (
    create_rule as create_rule_op,
)
from load.mutations import (
    create_team as create_team_op,
)
from load.mutations import (
    deactivate_package as deactivate_package_op,
)
from load.mutations import (
    deactivate_team as deactivate_team_op,
)
from load.mutations import (
    delete_etiqueta as delete_etiqueta_op,
)
from load.mutations import (
    delete_rule as delete_rule_op,
)
from load.mutations import (
    publish_version as publish_version_op,
)
from load.mutations import (
    rename_rule as rename_rule_op,
)
from load.mutations import (
    save_acessos as save_acessos_op,
)
from load.mutations import (
    save_rule as save_rule_op,
)
from load.mutations import (
    update_etiqueta as update_etiqueta_op,
)
from load.mutations import (
    update_package as update_package_op,
)
from load.mutations import (
    update_team as update_team_op,
)
from models import (
    AcessoLinha,
    AcessosResposta,
    AssignEtiquetaPayload,
    ChangelogEntry,
    ChangelogGroup,
    CreateEtiquetaPayload,
    CreatePackagePayload,
    CreateRulePayload,
    CreateTeamPayload,
    DeleteEtiquetaPayload,
    Equipe,
    EquipeOpcao,
    Etiquetas,
    MutationResult,
    NomePayload,
    Pacote,
    PublishVersionPayload,
    Regra,
    RegraJDM,
    RenameRulePayload,
    RevisaoCatalogo,
    SalvarAcessosPayload,
    SaveRulePayload,
    UpdateEtiquetaPayload,
    UpdatePackagePayload,
    UpdateTeamPayload,
    Usuario,
)
from reports.erros import detalhe_github, erro_de_leitura, regra_citada
from reports.pdf import PedidoPdf, gerar_pdf, nome_arquivo, validar_ano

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=['*'],
    allow_headers=['*'],
    expose_headers=['Content-Disposition'],
)

COOKIE_SESSAO = 'gh_session'
COOKIE_REFRESH = 'gh_refresh'
COOKIE_ESTADO = 'gh_state'
_SESSAO_HORAS = 8
_REFRESH_DIAS = 180
_MAX_REGRAS_PDF = 40
_MUTACOES = frozenset({'POST', 'PUT', 'PATCH', 'DELETE'})
_ROTAS_PUBLICAS = {'/auth/login', '/auth/callback', '/auth/logout'}
_ORIGEM_LIVRE = {'/auth/login', '/auth/callback'}
_usuario_ctx: ContextVar[Usuario | None] = ContextVar('usuario', default=None)
_token_ctx: ContextVar[str | None] = ContextVar('gh_token', default=None)
_org_ctx: ContextVar[str] = ContextVar('org_nome', default='')


@dataclass(frozen=True)
class SessaoPronta:
    token: str
    ident: IdentidadeGithub
    usuario: Usuario
    tokens: auth.TokensUsuario | None = None


def usuario_da_requisicao() -> Usuario:
    usuario = _usuario_ctx.get()
    if usuario is None:
        raise HTTPException(
            status_code=401, detail='Faça login para continuar.'
        )
    return usuario


def token_da_requisicao() -> str:
    token = _token_ctx.get()
    if not token:
        raise HTTPException(
            status_code=401, detail='Faça login para continuar.'
        )
    return token


def montar_usuario_atual(ident: IdentidadeGithub) -> Usuario:
    dados = catalogo()
    ativas = {equipe.id for equipe in dados.equipes if equipe.ativa}
    return montar_usuario(ident, read_access(dados.tree), ativas)


def _cookie_secure() -> bool:
    return auth.origem_frontend().startswith('https://')


def _opcoes_cookie() -> dict[str, Any]:
    return {
        'httponly': True,
        'secure': _cookie_secure(),
        'samesite': 'lax',
        'path': '/',
    }


def _gravar_sessao(
    response: Response,
    tokens: auth.TokensUsuario,
) -> None:
    opcoes = _opcoes_cookie()
    response.set_cookie(
        COOKIE_SESSAO,
        tokens.access_token,
        max_age=60 * 60 * _SESSAO_HORAS,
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


def _redirecionar_login(erro: str) -> RedirectResponse:
    destino = f'{auth.origem_frontend()}/login?erro={erro}'
    response = RedirectResponse(destino, status_code=302)
    _limpar_estado(response)
    return response


def _negar_sessao(detail: str, status: int, apagar: bool) -> JSONResponse:
    resposta = JSONResponse({'detail': detail}, status_code=status)
    if apagar:
        _apagar_sessao(resposta)
    return resposta


def _carregar_identidade(
    token: str,
) -> tuple[IdentidadeGithub, Usuario]:
    ident = auth.identidade(token)
    return ident, montar_usuario_atual(ident)


def _renovar_sessao(
    refresh: str,
) -> tuple[str, IdentidadeGithub, Usuario, auth.TokensUsuario]:
    tokens = auth.renovar_uma_vez(refresh)
    ident, usuario = _carregar_identidade(tokens.access_token)
    return tokens.access_token, ident, usuario, tokens


async def _preparar_sessao(
    request: Request,
) -> JSONResponse | SessaoPronta:
    token = request.cookies.get(COOKIE_SESSAO)
    refresh = request.cookies.get(COOKIE_REFRESH)
    if not token and not refresh:
        return _negar_sessao('Faça login para continuar.', 401, False)
    try:
        return await _abrir_sessao(token, refresh)
    except (
        auth.SessaoInvalida,
        auth.ForaDaOrganizacao,
        auth.PermissaoAppAusente,
        auth.ConfigAusente,
        GitHubError,
    ) as exc:
        return _negar_por_falha(exc)


def _negar_por_falha(exc: Exception) -> JSONResponse:
    if isinstance(exc, auth.SessaoInvalida):
        return _negar_sessao('Sessão expirada. Entre novamente.', 401, True)
    if isinstance(exc, auth.ForaDaOrganizacao):
        return _negar_sessao(
            'Sua conta não faz parte da organização.', 401, True
        )
    if isinstance(exc, auth.PermissaoAppAusente):
        return _negar_sessao(
            'O GitHub App precisa da permissão Members: Read-only.',
            403,
            True,
        )
    if isinstance(exc, auth.ConfigAusente):
        return _negar_sessao(str(exc), 500, False)
    return _negar_sessao('Falha ao consultar o GitHub.', 502, False)


async def _abrir_sessao(
    token: str | None,
    refresh: str | None,
) -> SessaoPronta:
    if token:
        try:
            ident, usuario = await run_in_threadpool(
                _carregar_identidade, token
            )
            return SessaoPronta(token, ident, usuario)
        except auth.SessaoInvalida:
            if not refresh:
                raise
    if not refresh:
        raise auth.SessaoInvalida()
    access, ident, usuario, tokens = await run_in_threadpool(
        _renovar_sessao, refresh
    )
    return SessaoPronta(access, ident, usuario, tokens)


@app.middleware('http')
async def exige_login(request: Request, call_next):
    if request.method == 'OPTIONS' or request.url.path in _ROTAS_PUBLICAS:
        return await call_next(request)
    preparada = await _preparar_sessao(request)
    if isinstance(preparada, JSONResponse):
        return preparada
    token_reset = _token_ctx.set(preparada.token)
    usuario_reset = _usuario_ctx.set(preparada.usuario)
    org_reset = _org_ctx.set(preparada.ident.org_nome)
    try:
        response = await call_next(request)
    finally:
        _token_ctx.reset(token_reset)
        _usuario_ctx.reset(usuario_reset)
        _org_ctx.reset(org_reset)
    if preparada.tokens is not None:
        _gravar_sessao(response, preparada.tokens)
    return response


@app.middleware('http')
async def sem_cache_na_api(request: Request, call_next):
    """GET da API não pode ficar no cache do navegador.

    Um 404 ou uma lista antiga guardados pelo browser fazem a tela
    mostrar a equipe e, ao mesmo tempo, "registro não encontrado".
    """
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    return response


def _mesma_origem(request: Request) -> bool:
    if request.method not in _MUTACOES:
        return True
    permitida = auth.origem_frontend()
    origem = request.headers.get('origin')
    if origem:
        return origem == permitida
    referer = request.headers.get('referer', '')
    return referer == permitida or referer.startswith(f'{permitida}/')


@app.middleware('http')
async def exige_origem(request: Request, call_next):
    if request.url.path in _ORIGEM_LIVRE:
        return await call_next(request)
    if not _mesma_origem(request):
        return JSONResponse({'detail': 'Origem recusada.'}, status_code=403)
    return await call_next(request)


@app.get('/auth/login')
def login_github():
    try:
        state = secrets.token_urlsafe(32)
        destino = auth.url_de_login(state)
    except auth.ConfigAusente:
        return _redirecionar_login('config')
    response = RedirectResponse(destino, status_code=302)
    response.set_cookie(
        COOKIE_ESTADO,
        state,
        max_age=600,
        **_opcoes_cookie(),
    )
    return response


@app.get('/auth/callback')
def callback_github(
    request: Request, code: str = '', state: str = '', error: str = ''
):
    if error:
        return _redirecionar_login(
            'cancelado' if error == 'access_denied' else 'falha'
        )
    esperado = request.cookies.get(COOKIE_ESTADO, '')
    if (
        not code
        or not state
        or not esperado
        or len(state) != len(esperado)
        or not secrets.compare_digest(state, esperado)
    ):
        return _redirecionar_login('falha')
    try:
        tokens = auth.trocar_codigo(code)
        auth.identidade(tokens.access_token)
    except auth.ForaDaOrganizacao:
        return _redirecionar_login('fora')
    except auth.PermissaoAppAusente:
        return _redirecionar_login('permissao')
    except (auth.SessaoInvalida, auth.ConfigAusente, GitHubError):
        return _redirecionar_login('falha')
    response = RedirectResponse(
        f'{auth.origem_frontend()}/teams', status_code=302
    )
    _limpar_estado(response)
    _gravar_sessao(response, tokens)
    return response


@app.post('/auth/logout', status_code=204)
def logout_github(request: Request):
    access = request.cookies.get(COOKIE_SESSAO, '')
    refresh = request.cookies.get(COOKIE_REFRESH, '')
    for token in (access, refresh):
        if not token:
            continue
        try:
            auth.revogar_token(token)
        except Exception:
            pass
    if access:
        with auth._lock:
            auth._cache.pop(access, None)
    response = Response(status_code=204)
    _apagar_sessao(response)
    return response


@app.get('/auth/me', response_model=Usuario)
def sessao_atual():
    return usuario_da_requisicao()


_catalogo: 'Catalogo | None' = None
_historico: TTLCache[tuple[str, str, str], list[Regra]] = TTLCache(
    maxsize=500, ttl=1800
)
_catalogo_jdm: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=500, ttl=1800)
_write_lock = Lock()
_cache_lock = Lock()
_pdf_lock = asyncio.Lock()
_tags_refresh_lock = Lock()
_tags_refresh_running = False
_revisao_seq = count(1)
_HEAD_POLL_SECONDS = 15


@dataclass
class Catalogo:
    tree: list[dict[str, Any]]
    equipes: list[Equipe]
    pacotes: list[Pacote]
    regras: list[Regra]
    versoes: dict[str, list[str]]
    carregado_em: float
    revisao: int


def _rebuild(
    tree: list[dict[str, Any]], versoes: dict[str, list[str]]
) -> Catalogo:
    global _catalogo
    equipes = load_teams(tree)
    mais_recentes = {
        nome: itens[0] for nome, itens in versoes.items() if itens
    }
    pacotes = load_packages(tree, equipes, mais_recentes)
    regras = load_rules(tree, pacotes)
    _catalogo = Catalogo(
        tree,
        equipes,
        pacotes,
        regras,
        versoes,
        monotonic(),
        next(_revisao_seq),
    )
    return _catalogo


def _reload_from_github() -> Catalogo:
    drop_grouped_changelog()
    clear_tag_records()
    settings = get_settings()
    tree = load_repo(settings.source_repo)['tree']
    versoes = versions_by_package(tree)
    return _rebuild(tree, versoes)


def _catalogo_atual() -> Catalogo:
    """Devolve o catálogo em memória. Recarrega se ainda não houver.

    Não adquire `_write_lock`. Quem já segura o lock chama esta função;
    quem não segura usa `catalogo()`.
    """
    if _catalogo is None:
        return _reload_from_github()
    return _catalogo


def catalogo() -> Catalogo:
    if _catalogo is not None:
        return _catalogo
    with _write_lock:
        return _catalogo_atual()


@app.get('/catalog/revision', response_model=RevisaoCatalogo)
def revisao_do_catalogo():
    """Revisão do catálogo em memória. Não consulta o GitHub."""
    dados = _catalogo
    if dados is None:
        return RevisaoCatalogo(revision=None)
    return RevisaoCatalogo(revision=dados.revisao)


def _pacote(dados: Catalogo, team_id: str, package_id: str) -> Pacote:
    if not any(equipe.id == team_id for equipe in dados.equipes):
        raise HTTPException(status_code=404, detail='Equipe não encontrada')
    for pacote in dados.pacotes:
        if pacote.id == package_id and pacote.equipe.id == team_id:
            return pacote
    raise HTTPException(status_code=404, detail='Pacote não encontrado')


def _regras_do_pacote(regras: list[Regra], pacote: Pacote) -> list[Regra]:
    return [
        regra
        for regra in regras
        if regra.pacote.id == pacote.id
        and regra.pacote.equipe.id == pacote.equipe.id
    ]


def regras_da_versao(
    dados: Catalogo, pacote: Pacote, versao: str, ativas_apenas: bool = True
) -> list[Regra]:
    if is_head_version(versao):
        regras = _regras_do_pacote(dados.regras, pacote)
    else:
        chave = (pacote.equipe.id, pacote.id, versao)
        with _cache_lock:
            regras = _historico.get(chave)
        if regras is None:
            try:
                regras = load_package_rules(dados.tree, pacote, versao)
            except ValueError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            with _cache_lock:
                _historico.setdefault(chave, regras)
                regras = _historico[chave]
    if ativas_apenas:
        return [regra for regra in regras if regra.ativa]
    return regras


def _regra(regras: list[Regra], rule_name: str) -> Regra:
    for regra in regras:
        if regra.nome == rule_name:
            return regra
    raise HTTPException(status_code=404, detail='Regra não encontrada')


def _catalogo_jdm_by_sha(regra: Regra) -> dict[str, Any]:
    with _cache_lock:
        guardado = _catalogo_jdm.get(regra.sha)
    if guardado is not None:
        return guardado
    jdm = load_jdm_from_git(get_settings().source_repo, regra)
    with _cache_lock:
        _catalogo_jdm[regra.sha] = jdm
    return jdm


def _latest(dados: Catalogo, package_name: str) -> str | None:
    versoes = dados.versoes.get(package_name) or []
    return versoes[0] if versoes else None


def _apply_cached_versions(dados: Catalogo) -> None:
    versoes = versions_by_package(dados.tree)
    with _write_lock:
        if _catalogo_atual() is not dados:
            return
        if dados.versoes == versoes:
            return
        dados.versoes.clear()
        dados.versoes.update(versoes)
        for item in dados.pacotes:
            atuais = versoes.get(item.id) or []
            item.latest_version = atuais[0] if atuais else ''
        dados.revisao = next(_revisao_seq)


def _refresh_tags_worker(dados: Catalogo) -> None:
    global _tags_refresh_running
    try:
        refresh_new_tags(dados.tree)
        if catalogo() is dados:
            _apply_cached_versions(dados)
    except Exception:
        return
    finally:
        with _tags_refresh_lock:
            _tags_refresh_running = False


def _schedule_tag_refresh(dados: Catalogo) -> None:
    """Atualiza tags no GitHub sem segurar a resposta em memória."""
    global _tags_refresh_running
    with _tags_refresh_lock:
        if _tags_refresh_running:
            return
        _tags_refresh_running = True
    Thread(
        target=_refresh_tags_worker,
        args=(dados,),
        name='tags-refresh',
        daemon=True,
    ).start()


def _drop_historico(team: str, package: str) -> None:
    with _cache_lock:
        chaves = [
            item
            for item in list(_historico)
            if item[0] == team and item[1] == package
        ]
        for chave in chaves:
            _historico.pop(chave, None)


def _patch_tree(
    tree: list[dict[str, Any]], outcome: WriteOutcome
) -> list[dict[str, Any]]:
    by_path = {item['path']: dict(item) for item in tree}
    for prefix in outcome.delete_prefixes:
        by_path = {
            path: item
            for path, item in by_path.items()
            if path != prefix and not path.startswith(prefix + '/')
        }
    for path in outcome.deletes:
        by_path.pop(path, None)
    for path, sha in outcome.blobs.items():
        by_path[path] = {
            'path': path,
            'type': 'blob',
            'sha': sha,
            'url': blob_url(sha),
        }
        acc: list[str] = []
        for part in path.split('/')[:-1]:
            acc.append(part)
            folder = '/'.join(acc)
            if folder not in by_path:
                by_path[folder] = {
                    'path': folder,
                    'type': 'tree',
                    'sha': '',
                }
    return list(by_path.values())


def _apply_outcome(team: str, package: str, outcome: WriteOutcome) -> Catalogo:
    dados = _catalogo_atual()
    tree = _patch_tree(dados.tree, outcome)
    for path, content in outcome.contents.items():
        sha = outcome.blobs.get(path)
        if not sha:
            continue
        remember_blob(sha, content)
        if (
            path.endswith('.json')
            and not path.endswith('_meta.json')
            and not path.endswith('changelog.json')
            and isinstance(content, dict)
        ):
            with _cache_lock:
                _catalogo_jdm[sha] = content
    versoes = dict(dados.versoes)
    if outcome.new_tag:
        atuais = [
            item
            for item in versoes.get(package, [])
            if item != outcome.new_tag
        ]
        versoes[package] = [outcome.new_tag, *atuais]
    _drop_historico(team, package)
    drop_grouped_changelog(team, package)
    return _rebuild(tree, versoes)


def _recusar_app(exc: AppError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=exc.detail)


def _ids_da_url(*valores: str) -> None:
    try:
        for valor in valores:
            if valor:
                validar_id_caminho(valor)
    except AppError as exc:
        raise _recusar_app(exc) from exc


def _nome_de_regra(nome: str) -> str:
    try:
        return validar_nome_arquivo_regra(nome)
    except AppError as exc:
        raise _recusar_app(exc) from exc


def _identidade_sem_cache() -> IdentidadeGithub:
    try:
        return auth.identidade(token_da_requisicao(), usar_cache=False)
    except (
        auth.SessaoInvalida,
        auth.ForaDaOrganizacao,
        auth.PermissaoAppAusente,
        auth.ConfigAusente,
        GitHubError,
    ) as exc:
        negada = _negar_por_falha(exc)
        corpo = json.loads(bytes(negada.body))
        raise HTTPException(
            status_code=negada.status_code,
            detail=corpo.get('detail', ''),
        ) from exc


def _run_write(team: str, package: str, builder) -> WriteOutcome:
    # Ids vazios: criar equipe e gravar acessos, que não vêm da URL.
    _ids_da_url(team, package)
    ident = _identidade_sem_cache()
    with _write_lock:
        dados = _catalogo_atual()
        reset = _usuario_ctx.set(montar_usuario_atual(ident))
        try:
            try:
                outcome = builder(dados)
            except AppError as exc:
                raise _recusar_app(exc) from exc
            except GitHubError as exc:
                try:
                    _reload_from_github()
                except Exception:
                    pass
                raise HTTPException(
                    status_code=502,
                    detail='Falha ao gravar no repositório GitHub.',
                ) from exc
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
            try:
                _apply_outcome(team, package, outcome)
            except Exception:
                _reload_from_github()
            return outcome
        finally:
            _usuario_ctx.reset(reset)


def _exigir_atual(version: str) -> None:
    if not is_head_version(version):
        raise HTTPException(
            status_code=400,
            detail='Alterações só podem ser feitas na versão atual do pacote.',
        )


@app.get('/teams', response_model=list[Equipe])
def get_teams():
    # Leitura compartilhada entre membros autenticados da organização:
    # decisão intencional de produto. Só a escrita é restrita por equipe.
    return catalogo().equipes


@app.get('/teams/{team_name}', response_model=list[Pacote])
def get_packages(team_name: str):
    dados = catalogo()
    if not any(equipe.id == team_name for equipe in dados.equipes):
        raise HTTPException(status_code=404, detail='Equipe não encontrada')
    return [
        pacote for pacote in dados.pacotes if pacote.equipe.id == team_name
    ]


@app.post('/teams/{team_name}/packages', response_model=Pacote)
def post_package(team_name: str, payload: CreatePackagePayload):
    outcome = _run_write(
        team_name,
        '',
        lambda dados: create_package_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            payload.nome,
            payload.descricao,
        ),
    )
    return _pacote(catalogo(), team_name, outcome.entity_id)


@app.put('/teams/{team_name}/{package_name}', response_model=Pacote)
def put_package(
    team_name: str,
    package_name: str,
    payload: UpdatePackagePayload,
):
    _run_write(
        team_name,
        package_name,
        lambda dados: update_package_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
            payload.descricao,
        ),
    )
    return _pacote(catalogo(), team_name, package_name)


@app.get(
    '/teams/{team_name}/{package_name}/versions',
    response_model=list[str],
)
def get_package_versions(team_name: str, package_name: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    em_cache = list(dados.versoes.get(pacote.id, []))
    _schedule_tag_refresh(dados)
    return em_cache


@app.get(
    '/teams/{team_name}/{package_name}/changelog',
    response_model=list[ChangelogGroup],
)
def get_changelog(team_name: str, package_name: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    try:
        groups = grouped_changelog(dados.tree, team_name, pacote.id)
    except GitHubError as exc:
        raise HTTPException(
            status_code=502, detail='Falha ao ler o histórico no GitHub.'
        ) from exc
    return [
        ChangelogGroup(
            version=version,
            entries=[ChangelogEntry(**item) for item in entries],
        )
        for version, entries in groups
    ]


@app.get(
    '/teams/{team_name}/{package_name}/pending-changes',
    response_model=list[ChangelogEntry],
)
def get_pending_changes(team_name: str, package_name: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    try:
        entries = pending_entries(dados.tree, team_name, pacote.id)
    except GitHubError as exc:
        raise HTTPException(
            status_code=502, detail='Falha ao ler o histórico no GitHub.'
        ) from exc
    return [ChangelogEntry(**item) for item in entries]


@app.post(
    '/teams/{team_name}/{package_name}/publish', response_model=MutationResult
)
def publish_package_version(
    team_name: str, package_name: str, payload: PublishVersionPayload
):
    dados = catalogo()
    _pacote(dados, team_name, package_name)
    outcome = _run_write(
        team_name,
        package_name,
        lambda atual: publish_version_op(
            atual.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            _latest(atual, package_name),
            payload.bump,
        ),
    )
    return MutationResult(version=outcome.new_tag or HEAD_VERSION)


@app.get(
    '/teams/{team_name}/{package_name}/{version}',
    response_model=list[Regra],
)
def get_rules_by_version(team_name: str, package_name: str, version: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    return regras_da_versao(dados, pacote, version)


@app.get(
    '/teams/{team_name}/{package_name}/{version}/rule',
    response_model=RegraJDM,
)
def get_rule_page(
    team_name: str,
    package_name: str,
    version: str,
    name: str = Query(..., min_length=1),
):
    nome = _nome_de_regra(name)
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    regras = regras_da_versao(dados, pacote, version, ativas_apenas=False)
    regra = _regra(regras, nome)
    meta = _meta_da_versao(dados, pacote, version)
    notas = str(meta.get('notas_regra', {}).get(regra.nome, '') or '')
    return RegraJDM(regra=regra, jdm=_catalogo_jdm_by_sha(regra), notas=notas)


@app.post('/teams/{team_name}/{package_name}/deactivate')
def deactivate_package(team_name: str, package_name: str):
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: deactivate_package_op(
            dados.tree, usuario_da_requisicao(), team_name, package_name
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/{package_name}/activate')
def activate_package(team_name: str, package_name: str):
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: activate_package_op(
            dados.tree, usuario_da_requisicao(), team_name, package_name
        ),
    )
    return {'ok': True}


@app.post(
    '/teams/{team_name}/{package_name}/{version}/rule/delete',
)
def delete_rule(
    team_name: str,
    package_name: str,
    version: str,
    payload: NomePayload,
):
    _exigir_atual(version)
    _nome_de_regra(payload.nome)
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: delete_rule_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
            payload.description,
            _latest(dados, package_name),
        ),
    )
    return MutationResult(version=outcome.new_tag or HEAD_VERSION)


def _meta_da_versao(
    dados: Catalogo, pacote: Pacote, version: str
) -> dict[str, Any]:
    if is_head_version(version):
        return read_package_meta(dados.tree, pacote.equipe.id, pacote.id)
    try:
        tag = tag_da_versao(pacote.id, version)
        historico = tree_at(dados.tree, tag)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except GitHubError as exc:
        raise HTTPException(
            status_code=502,
            detail='Falha ao ler as etiquetas no GitHub.',
        ) from exc
    pasta = pasta_no_commit(historico, pacote.equipe.id, pacote.id)
    if pasta is None:
        raise HTTPException(
            status_code=404,
            detail=f'Pacote {pacote.nome} ausente em {version}',
        )
    return read_package_meta_at(historico, f'{pasta}/_meta.json')


@app.get(
    '/teams/{team_name}/{package_name}/{version}/etiquetas',
    response_model=Etiquetas,
)
def get_etiquetas(team_name: str, package_name: str, version: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    meta = _meta_da_versao(dados, pacote, version)
    cores = meta['etiqueta_cor']
    return Etiquetas(
        etiqueta_cor=cores,
        etiqueta_regra={
            regra: etiqueta
            for regra, etiqueta in meta['etiqueta_regra'].items()
            if etiqueta in cores
        },
    )


@app.post('/teams/{team_name}/{package_name}/{version}/etiquetas')
def post_etiqueta(
    team_name: str,
    package_name: str,
    version: str,
    payload: CreateEtiquetaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: create_etiqueta_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
            payload.cor,
        ),
    )
    return {'ok': True}


@app.put('/teams/{team_name}/{package_name}/{version}/etiquetas')
def put_etiqueta(
    team_name: str,
    package_name: str,
    version: str,
    payload: UpdateEtiquetaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: update_etiqueta_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
            payload.novo_nome,
            payload.cor,
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/{package_name}/{version}/etiquetas/delete')
def post_delete_etiqueta(
    team_name: str,
    package_name: str,
    version: str,
    payload: DeleteEtiquetaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: delete_etiqueta_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/{package_name}/{version}/etiquetas/assign')
def post_assign_etiqueta(
    team_name: str,
    package_name: str,
    version: str,
    payload: AssignEtiquetaPayload,
):
    _exigir_atual(version)
    _nome_de_regra(payload.nome)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: assign_etiqueta_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
            payload.etiqueta,
        ),
    )
    return {'ok': True}


@app.put('/teams/{team_name}/{package_name}/{version}/rule')
def save_rule(
    team_name: str,
    package_name: str,
    version: str,
    payload: SaveRulePayload,
    name: str = Query(..., min_length=1),
):
    _exigir_atual(version)
    _nome_de_regra(name)
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: save_rule_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            name,
            payload.jdm,
            payload.description,
            payload.importante,
            _latest(dados, package_name),
            payload.descricao,
            payload.notas,
        ),
    )
    return MutationResult(version=outcome.new_tag or HEAD_VERSION)


@app.put('/teams/{team_name}/{package_name}/{version}/rule/name')
def rename_rule(
    team_name: str,
    package_name: str,
    version: str,
    payload: RenameRulePayload,
    name: str = Query(..., min_length=1),
):
    _exigir_atual(version)
    _nome_de_regra(name)
    _nome_de_regra(payload.nome)
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: rename_rule_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            name,
            payload.nome,
            _latest(dados, package_name),
        ),
    )
    return MutationResult(version=outcome.new_tag or HEAD_VERSION)


@app.post('/teams/{team_name}/{package_name}/{version}/rules')
def create_rule(
    team_name: str,
    package_name: str,
    version: str,
    payload: CreateRulePayload,
):
    _exigir_atual(version)
    _nome_de_regra(payload.nome)
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: create_rule_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            package_name,
            payload.nome,
            payload.jdm,
            payload.description,
            _latest(dados, package_name),
            payload.descricao,
            payload.notas,
        ),
    )
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    chave = payload.nome
    regra = next(
        (
            item
            for item in _regras_do_pacote(dados.regras, pacote)
            if item.nome == chave
        ),
        None,
    )
    return MutationResult(version=outcome.new_tag or HEAD_VERSION, regra=regra)


@dataclass
class _PdfAlvo:
    equipe: str
    pacote: str
    versao: str
    descricao: str
    regras: list[Regra]
    capa: bool
    nome_regra: str | None


def _alvo_do_pdf(
    team: str, package: str, version: str, rule: list[str]
) -> _PdfAlvo:
    dados = catalogo()
    pacote = _pacote(dados, team, package)
    if not pacote.equipe.ativa:
        raise HTTPException(
            status_code=409,
            detail='Não é possível gerar relatório de uma equipe inativa.',
        )
    if not pacote.ativa:
        raise HTTPException(
            status_code=409,
            detail='Não é possível gerar relatório de um pacote inativo.',
        )
    ativas = sorted(
        regras_da_versao(dados, pacote, version),
        key=lambda item: item.nome,
    )
    if not rule:
        return _PdfAlvo(
            equipe=pacote.equipe.nome,
            pacote=pacote.nome,
            versao=version,
            descricao=pacote.descricao,
            regras=ativas,
            capa=True,
            nome_regra=None,
        )
    vistas: set[str] = set()
    regras: list[Regra] = []
    for nome in rule:
        if nome in vistas:
            continue
        vistas.add(nome)
        regras.append(_regra(ativas, nome))
    nomes_ativos = {item.nome for item in ativas}
    capa = bool(nomes_ativos) and nomes_ativos <= vistas
    nome_regra = regras[0].nome if len(regras) == 1 and not capa else None
    return _PdfAlvo(
        equipe=pacote.equipe.nome,
        pacote=pacote.nome,
        versao=version,
        descricao=pacote.descricao,
        regras=regras,
        capa=capa,
        nome_regra=nome_regra,
    )


async def _documentos_pdf(
    regras: list[Regra],
) -> list[tuple[str, dict[str, Any]]]:
    with _cache_lock:
        faltam = {
            regra.sha: blob_url(regra.sha)
            for regra in regras
            if regra.sha not in _catalogo_jdm
        }
    baixados: dict[str, Any] = {}
    if faltam:
        baixados = await baixar_json_blobs(faltam)
        with _cache_lock:
            _catalogo_jdm.update(baixados)
    documentos: list[tuple[str, dict[str, Any]]] = []
    with _cache_lock:
        for regra in regras:
            jdm = _catalogo_jdm.get(regra.sha)
            if jdm is None:
                jdm = baixados[regra.sha]
            documentos.append((regra.nome, jdm))
    return documentos


@app.get('/reports/pdf')
async def get_report_pdf(
    team: str,
    package: str,
    version: str,
    rule: list[str] = Query(default_factory=list),
    year: int | None = None,
):
    if len(rule) > _MAX_REGRAS_PDF:
        raise HTTPException(
            status_code=422,
            detail=(f'O relatório aceita no máximo {_MAX_REGRAS_PDF} regras.'),
        )
    try:
        ano = validar_ano(year)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    await _pdf_lock.acquire()
    try:
        try:
            alvo = await run_in_threadpool(
                _alvo_do_pdf, team, package, version, rule
            )
        except GitHubError as exc:
            raise HTTPException(
                status_code=502,
                detail=detalhe_github(exc, 'consultar a versão'),
            ) from exc
        try:
            documentos = await _documentos_pdf(alvo.regras)
        except GitHubError as exc:
            nome = regra_citada(alvo.regras, exc)
            acao = f'baixar a regra {nome}' if nome else 'baixar as regras'
            raise HTTPException(
                status_code=502,
                detail=detalhe_github(exc, acao),
            ) from exc
        except (
            json.JSONDecodeError,
            UnicodeDecodeError,
            binascii.Error,
        ) as exc:
            raise HTTPException(
                status_code=502,
                detail=erro_de_leitura(
                    alvo.regras,
                    'A regra {nome} não pôde ser lida: '
                    'o arquivo no GitHub não é um JSON válido.',
                    'Uma das regras não pôde ser lida: '
                    'o arquivo no GitHub não é um JSON válido.',
                ),
            ) from exc
        except KeyError as exc:
            raise HTTPException(
                status_code=502,
                detail='Não foi possível recuperar o conteúdo da regra.',
            ) from exc
        for nome_regra, jdm in documentos:
            if not isinstance(jdm, dict):
                raise HTTPException(
                    status_code=422,
                    detail=(
                        f'A regra {nome_regra} não está no formato '
                        'esperado de um grafo.'
                    ),
                )
        pedido = PedidoPdf(
            equipe=alvo.equipe,
            pacote=alvo.pacote,
            versao=alvo.versao,
            descricao=alvo.descricao,
            regras=documentos,
            capa=alvo.capa,
            ano=ano,
        )
        try:
            conteudo = await run_in_threadpool(gerar_pdf, pedido)
        except (AttributeError, TypeError, KeyError, ValueError) as exc:
            raise HTTPException(
                status_code=422,
                detail=erro_de_leitura(
                    alvo.regras,
                    'A regra {nome} não está no formato esperado de um grafo.',
                    'Uma das regras não está no formato esperado de um grafo.',
                ),
            ) from exc
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=erro_de_leitura(
                    alvo.regras,
                    'Não foi possível montar o PDF da regra {nome}.',
                    'Não foi possível montar o PDF destas regras.',
                ),
            ) from exc
        nome = nome_arquivo(alvo.pacote, alvo.versao, alvo.nome_regra, ano)
        return Response(
            content=conteudo,
            media_type='application/pdf',
            headers={'Content-Disposition': f'attachment; filename="{nome}"'},
        )
    finally:
        _pdf_lock.release()


def _exigir_admin() -> Usuario:
    usuario = usuario_da_requisicao()
    if usuario.admin:
        return usuario
    raise HTTPException(
        status_code=403,
        detail='Apenas administradores podem abrir as configurações.',
    )


def _resposta_acessos() -> AcessosResposta:
    times = auth.times_da_organizacao(token_da_requisicao())
    dados = catalogo()
    ativas = {
        equipe.id: equipe.nome for equipe in dados.equipes if equipe.ativa
    }
    acessos = read_access(dados.tree)
    linhas = [
        AcessoLinha(
            id=item.id,
            rotulo=item.rotulo,
            equipes=[
                equipe_id
                for equipe_id in acessos.get(str(item.id), [])
                if equipe_id in ativas
            ],
        )
        for item in times
    ]
    opcoes = [
        EquipeOpcao(id=equipe_id, nome=nome)
        for equipe_id, nome in sorted(
            ativas.items(), key=lambda item: item[1].casefold()
        )
    ]
    return AcessosResposta(
        organizacao=_org_ctx.get() or auth.login_da_organizacao(),
        linhas=linhas,
        equipes_ativas=opcoes,
    )


@app.post('/teams', response_model=Equipe)
def post_team(payload: CreateTeamPayload):
    outcome = _run_write(
        '',
        '',
        lambda dados: create_team_op(
            dados.tree,
            usuario_da_requisicao(),
            payload.nome,
            payload.descricao,
        ),
    )
    equipe = next(
        (item for item in catalogo().equipes if item.id == outcome.entity_id),
        None,
    )
    if equipe is None:
        raise HTTPException(status_code=404, detail='Equipe não encontrada')
    return equipe


@app.put('/teams/{team_name}', response_model=Equipe)
def put_team(team_name: str, payload: UpdateTeamPayload):
    _run_write(
        team_name,
        '',
        lambda dados: update_team_op(
            dados.tree,
            usuario_da_requisicao(),
            team_name,
            payload.nome,
            payload.descricao,
        ),
    )
    equipe = next(
        (item for item in catalogo().equipes if item.id == team_name),
        None,
    )
    if equipe is None:
        raise HTTPException(status_code=404, detail='Equipe não encontrada')
    return equipe


@app.post('/teams/{team_name}/deactivate')
def post_deactivate_team(team_name: str):
    _run_write(
        team_name,
        '',
        lambda dados: deactivate_team_op(
            dados.tree, usuario_da_requisicao(), team_name
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/activate')
def post_activate_team(team_name: str):
    _run_write(
        team_name,
        '',
        lambda dados: activate_team_op(
            dados.tree, usuario_da_requisicao(), team_name
        ),
    )
    return {'ok': True}


@app.get('/settings/acessos', response_model=AcessosResposta)
def get_acessos():
    _exigir_admin()
    return _resposta_acessos()


@app.put('/settings/acessos', response_model=AcessosResposta)
def put_acessos(payload: SalvarAcessosPayload):
    _exigir_admin()
    times = auth.times_da_organizacao(token_da_requisicao())
    escolhas = {str(linha.id): list(linha.equipes) for linha in payload.linhas}
    ids = [item.id for item in times]
    _run_write(
        '',
        '',
        lambda dados: save_acessos_op(
            dados.tree, usuario_da_requisicao(), ids, escolhas
        ),
    )
    return _resposta_acessos()


def _sha_guardado() -> str | None:
    head = cached_head()
    if not head:
        return None
    sha = head.get('sha')
    if isinstance(sha, str) and sha:
        return sha
    return None


def _sincronizar_head_externo() -> None:
    """Recarrega o catálogo se a branch padrão andou fora do app."""
    sha = branch_head_sha()
    if sha == _sha_guardado():
        return
    with _write_lock:
        if sha == _sha_guardado():
            return
        _reload_from_github()


async def _vigiar_head(parar: asyncio.Event) -> None:
    while not parar.is_set():
        try:
            await asyncio.wait_for(parar.wait(), _HEAD_POLL_SECONDS)
        except TimeoutError:
            pass
        else:
            return
        if parar.is_set():
            return
        try:
            await asyncio.to_thread(_sincronizar_head_externo)
        except Exception:
            continue


@asynccontextmanager
async def _lifespan(_app: FastAPI):
    parar = asyncio.Event()
    tarefa = asyncio.create_task(_vigiar_head(parar))
    try:
        yield
    finally:
        parar.set()
        tarefa.cancel()
        try:
            await tarefa
        except asyncio.CancelledError:
            pass


app.router.lifespan_context = _lifespan


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=8000)
