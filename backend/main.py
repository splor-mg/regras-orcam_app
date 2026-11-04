from dataclasses import dataclass
from threading import Lock, Thread
from time import monotonic
from typing import Any

import uvicorn
from cachetools import TTLCache
from fastapi import FastAPI, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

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
from load.github_write import blob_url
from load.helpers import (
    GitHubError,
    baixar_json_blobs,
    refresh_new_tags,
    remember_blob,
    tree_at,
)
from load.mutations import (
    AppError,
    WriteOutcome,
    activate_package as activate_package_op,
    activate_rule as activate_rule_op,
    assign_category as assign_category_op,
    create_category as create_category_op,
    create_package as create_package_op,
    create_rule as create_rule_op,
    deactivate_package as deactivate_package_op,
    deactivate_rule as deactivate_rule_op,
    delete_category as delete_category_op,
    drop_grouped_changelog,
    grouped_changelog,
    pending_entries,
    publish_version as publish_version_op,
    read_package_meta,
    save_rule as save_rule_op,
    update_category as update_category_op,
)
from models import (
    ActivatePackagePayload,
    ActivateRulePayload,
    AssignCategoriaPayload,
    Categorias,
    ChangelogEntry,
    ChangelogGroup,
    CreateCategoriaPayload,
    CreatePackagePayload,
    CreateRulePayload,
    DeactivatePackagePayload,
    DeleteCategoriaPayload,
    Equipe,
    MutationResult,
    NomePayload,
    Pacote,
    PublishVersionPayload,
    UpdateCategoriaPayload,
    Regra,
    RegraJDM,
    SaveRulePayload,
)
from reports.pdf import PedidoPdf, gerar_pdf, nome_arquivo

app = FastAPI()

origins = [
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

_catalogo: 'Catalogo | None' = None
_historico: TTLCache[tuple[str, str, str], list[Regra]] = TTLCache(
    maxsize=500, ttl=1800
)
_catalogo_jdm: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=500, ttl=1800)
_write_lock = Lock()
_cache_lock = Lock()
_tags_refresh_lock = Lock()
_tags_refresh_running = False


@dataclass
class Catalogo:
    tree: list[dict[str, Any]]
    equipes: list[Equipe]
    pacotes: list[Pacote]
    regras: list[Regra]
    versoes: dict[str, list[str]]
    carregado_em: float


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
    _catalogo = Catalogo(tree, equipes, pacotes, regras, versoes, monotonic())
    return _catalogo


def _reload_from_github() -> Catalogo:
    drop_grouped_changelog()
    settings = get_settings()
    tree = load_repo(settings.source_repo)['tree']
    versoes = versions_by_package(tree)
    return _rebuild(tree, versoes)


def catalogo() -> Catalogo:
    global _catalogo
    if _catalogo is not None:
        return _catalogo
    return _reload_from_github()


def _pacote(dados: Catalogo, team_name: str, package_name: str) -> Pacote:
    if not any(equipe.nome == team_name for equipe in dados.equipes):
        raise HTTPException(status_code=404, detail='Equipe não encontrada')
    for pacote in dados.pacotes:
        if pacote.nome == package_name and pacote.equipe.nome == team_name:
            return pacote
    raise HTTPException(status_code=404, detail='Pacote não encontrado')


def _regras_do_pacote(regras: list[Regra], pacote: Pacote) -> list[Regra]:
    return [
        regra
        for regra in regras
        if regra.pacote.nome == pacote.nome
        and regra.pacote.equipe.nome == pacote.equipe.nome
    ]


def regras_da_versao(
    dados: Catalogo, pacote: Pacote, versao: str, ativas_apenas: bool = True
) -> list[Regra]:
    if is_head_version(versao):
        regras = _regras_do_pacote(dados.regras, pacote)
    else:
        chave = (pacote.equipe.nome, pacote.nome, versao)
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
        if catalogo() is not dados:
            return
        dados.versoes.clear()
        dados.versoes.update(versoes)
        for item in dados.pacotes:
            atuais = versoes.get(item.nome) or []
            item.latest_version = atuais[0] if atuais else ''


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
    """Atualiza tags no GitHub sem segurar a resposta que já está em memória."""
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
    dados = catalogo()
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


def _run_write(team: str, package: str, builder) -> WriteOutcome:
    with _write_lock:
        dados = catalogo()
        try:
            outcome = builder(dados)
        except AppError as exc:
            raise HTTPException(
                status_code=exc.status, detail=exc.detail
            ) from exc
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


def _exigir_atual(version: str) -> None:
    if not is_head_version(version):
        raise HTTPException(
            status_code=400,
            detail='Alterações só podem ser feitas na versão atual do pacote.',
        )


@app.get('/teams', response_model=list[Equipe])
def get_teams():
    return catalogo().equipes


@app.get('/teams/{team_name}', response_model=list[Pacote])
def get_packages(team_name: str):
    dados = catalogo()
    if not any(equipe.nome == team_name for equipe in dados.equipes):
        raise HTTPException(status_code=404, detail='Equipe não encontrada')
    return [
        pacote for pacote in dados.pacotes if pacote.equipe.nome == team_name
    ]


@app.post('/teams/{team_name}/packages', response_model=Pacote)
def post_package(team_name: str, payload: CreatePackagePayload):
    nome = payload.nome.strip()
    _run_write(
        team_name,
        nome,
        lambda dados: create_package_op(
            dados.tree,
            payload.actor,
            team_name,
            payload.nome,
            payload.descricao,
        ),
    )
    return _pacote(catalogo(), team_name, nome)


@app.get(
    '/teams/{team_name}/{package_name}/versions',
    response_model=list[str],
)
def get_package_versions(team_name: str, package_name: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    em_cache = list(dados.versoes.get(pacote.nome, []))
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
        groups = grouped_changelog(dados.tree, team_name, pacote.nome)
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
        entries = pending_entries(dados.tree, team_name, pacote.nome)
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
    pacote = _pacote(dados, team_name, package_name)
    outcome = _run_write(
        team_name,
        package_name,
        lambda atual: publish_version_op(
            atual.tree,
            payload.actor,
            team_name,
            package_name,
            _latest(atual, package_name),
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
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    regras = regras_da_versao(dados, pacote, version, ativas_apenas=False)
    regra = _regra(regras, name)
    return RegraJDM(regra=regra, jdm=_catalogo_jdm_by_sha(regra))


@app.get(
    '/teams/{team_name}/{package_name}/{version}/status/{status}',
    response_model=list[Regra],
)
def get_rules_by_status(
    team_name: str,
    package_name: str,
    version: str,
    status: str,
):
    if status not in {'active', 'inactive'}:
        raise HTTPException(status_code=400, detail='Status inválido')
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    regras = regras_da_versao(dados, pacote, version, ativas_apenas=False)
    quer_ativa = status == 'active'
    return [regra for regra in regras if regra.ativa is quer_ativa]


@app.post('/teams/{team_name}/{package_name}/deactivate')
def deactivate_package(
    team_name: str, package_name: str, payload: DeactivatePackagePayload
):
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: deactivate_package_op(
            dados.tree, payload.actor, team_name, package_name
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/{package_name}/activate')
def activate_package(
    team_name: str, package_name: str, payload: ActivatePackagePayload
):
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: activate_package_op(
            dados.tree, payload.actor, team_name, package_name
        ),
    )
    return {'ok': True}


@app.post(
    '/teams/{team_name}/{package_name}/{version}/rule/deactivate',
)
def deactivate_rule(
    team_name: str,
    package_name: str,
    version: str,
    payload: NomePayload,
):
    _exigir_atual(version)
    if not payload.nome.strip() or payload.nome.strip() != payload.nome:
        raise HTTPException(status_code=400, detail='Nome da regra inválido')
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: deactivate_rule_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
            payload.description,
            _latest(dados, package_name),
        ),
    )
    return MutationResult(version=outcome.new_tag or HEAD_VERSION)


@app.post(
    '/teams/{team_name}/{package_name}/{version}/rule/activate',
)
def activate_rule(
    team_name: str,
    package_name: str,
    version: str,
    payload: ActivateRulePayload,
):
    _exigir_atual(version)
    if not payload.nome.strip() or payload.nome.strip() != payload.nome:
        raise HTTPException(status_code=400, detail='Nome da regra inválido')
    _run_write(
        team_name,
        package_name,
        lambda dados: activate_rule_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
        ),
    )
    return {'ok': True}


def _meta_da_versao(
    dados: Catalogo, pacote: Pacote, version: str
) -> dict[str, Any]:
    if is_head_version(version):
        tree = dados.tree
    else:
        try:
            tree = tree_at(dados.tree, f'{pacote.nome}/{version}')
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except GitHubError as exc:
            raise HTTPException(
                status_code=502,
                detail='Falha ao ler as categorias no GitHub.',
            ) from exc
    return read_package_meta(tree, pacote.equipe.nome, pacote.nome)


@app.get(
    '/teams/{team_name}/{package_name}/{version}/categories',
    response_model=Categorias,
)
def get_categories(team_name: str, package_name: str, version: str):
    dados = catalogo()
    pacote = _pacote(dados, team_name, package_name)
    meta = _meta_da_versao(dados, pacote, version)
    cores = meta['categoria_cor']
    return Categorias(
        categoria_cor=cores,
        categoria_regra={
            regra: categoria
            for regra, categoria in meta['categoria_regra'].items()
            if categoria in cores
        },
    )


@app.post('/teams/{team_name}/{package_name}/{version}/categories')
def post_category(
    team_name: str,
    package_name: str,
    version: str,
    payload: CreateCategoriaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: create_category_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
            payload.cor,
        ),
    )
    return {'ok': True}


@app.put('/teams/{team_name}/{package_name}/{version}/categories')
def put_category(
    team_name: str,
    package_name: str,
    version: str,
    payload: UpdateCategoriaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: update_category_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
            payload.novo_nome,
            payload.cor,
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/{package_name}/{version}/categories/delete')
def post_delete_category(
    team_name: str,
    package_name: str,
    version: str,
    payload: DeleteCategoriaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: delete_category_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
        ),
    )
    return {'ok': True}


@app.post('/teams/{team_name}/{package_name}/{version}/categories/assign')
def post_assign_category(
    team_name: str,
    package_name: str,
    version: str,
    payload: AssignCategoriaPayload,
):
    _exigir_atual(version)
    _pacote(catalogo(), team_name, package_name)
    _run_write(
        team_name,
        package_name,
        lambda dados: assign_category_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
            payload.categoria,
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
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: save_rule_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            name,
            payload.jdm,
            payload.description,
            payload.importante,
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
    if (
        not payload.nome.strip()
        or payload.nome.strip() != payload.nome
        or '/' in payload.nome
    ):
        raise HTTPException(status_code=400, detail='Nome da regra inválido')
    outcome = _run_write(
        team_name,
        package_name,
        lambda dados: create_rule_op(
            dados.tree,
            payload.actor,
            team_name,
            package_name,
            payload.nome,
            payload.jdm,
            payload.description,
            _latest(dados, package_name),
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
):
    alvo = await run_in_threadpool(_alvo_do_pdf, team, package, version, rule)
    try:
        documentos = await _documentos_pdf(alvo.regras)
    except GitHubError as exc:
        raise HTTPException(
            status_code=502,
            detail='Falha ao ler as regras no GitHub.',
        ) from exc
    pedido = PedidoPdf(
        equipe=alvo.equipe,
        pacote=alvo.pacote,
        versao=alvo.versao,
        descricao=alvo.descricao,
        regras=documentos,
        capa=alvo.capa,
    )
    conteudo = await run_in_threadpool(gerar_pdf, pedido)
    nome = nome_arquivo(alvo.pacote, alvo.versao, alvo.nome_regra)
    return Response(
        content=conteudo,
        media_type='application/pdf',
        headers={'Content-Disposition': f'attachment; filename="{nome}"'},
    )


if __name__ == '__main__':
    uvicorn.run(app, host='0.0.0.0', port=8000)
