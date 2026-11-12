from __future__ import annotations

import copy
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

from load.access import (
    ACCESS_PATH,
    CATALOG_META_PATH,
    normalizar_acessos,
    read_access,
    sem_equipe,
)
from load.github_write import (
    commit_files,
    create_tag,
)
from load.helpers import (
    GitHubError,
    _version_key,
    bump_version,
    dumps_json,
    remember_tag,
    tree_item,
    tree_json,
)
from load.load_rules import basename_of
from models import Usuario

try:
    from zoneinfo import ZoneInfo

    _TZ = ZoneInfo('America/Sao_Paulo')
except Exception:
    _TZ = timezone(timedelta(hours=-3))

PACKAGE_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*$')
CATEGORY_NAME_RE = re.compile(r'^[\w][\w ._-]{0,39}$', re.UNICODE)
COLOR_RE = re.compile(r'^#[0-9A-Fa-f]{6}$')
FORBIDDEN_PACKAGE_NAMES = {'_meta', 'changelog'}
TYPE_NOVA_REGRA = 'Nova Regra'
TYPE_EXCLUSAO_REGRA = 'Exclusão de Regra'
TYPE_REGRA_MODIFICADA = 'Regra Modificada'
TYPE_REATIVACAO_REGRA = 'Reativação de Regra'
TYPE_CRIACAO_CATEGORIA = 'Criação de Categoria'
TYPE_ALTERACAO_CATEGORIA = 'Alteração de Categoria'
TYPE_EXCLUSAO_CATEGORIA = 'Exclusão de Categoria'
TYPE_ATRIBUICAO_CATEGORIA = 'Atribuição de Categoria'


class AppError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


@dataclass
class WriteOutcome:
    blobs: dict[str, str] = field(default_factory=dict)
    deletes: list[str] = field(default_factory=list)
    delete_prefixes: list[str] = field(default_factory=list)
    new_tag: str | None = None
    commit_sha: str = ''
    contents: dict[str, Any] = field(default_factory=dict)


def assert_package_active(
    tree: list[dict[str, Any]], team: str, package: str
) -> None:
    info = read_team_meta(tree, team).get(package)
    if not isinstance(info, dict) or info.get('status') != 'ativo':
        raise AppError(
            409,
            'O pacote está inativo. Reative-o para alterar regras, '
            'categorias ou gerar versões.',
        )


def assert_member(actor: Usuario, team_name: str) -> None:
    if actor.admin or team_name in actor.equipes:
        return
    raise AppError(403, 'Apenas membros da equipe podem alterar este pacote.')


def assert_admin(actor: Usuario) -> None:
    if actor.admin:
        return
    raise AppError(403, 'Apenas administradores podem alterar equipes.')


def read_catalog_meta(tree: list[dict[str, Any]]) -> dict[str, Any]:
    raw = tree_json(tree, CATALOG_META_PATH)
    if not isinstance(raw, dict):
        raise AppError(404, 'Arquivo rules/_meta.json não encontrado')
    return copy.deepcopy(raw)


def assert_team_active(tree: list[dict[str, Any]], team_name: str) -> None:
    info = read_catalog_meta(tree).get(team_name)
    if isinstance(info, dict) and info.get('status') == 'ativo':
        return
    raise AppError(
        409,
        'A equipe está inativa. Reative-a para alterar pacotes e regras.',
    )


def assert_editor(
    actor: Usuario, tree: list[dict[str, Any]], team_name: str
) -> None:
    assert_member(actor, team_name)
    assert_team_active(tree, team_name)


def _author(actor: Usuario) -> tuple[str, str]:
    nome = actor.nome.strip() or actor.email.strip() or 'Usuário'
    email = actor.email.strip() or f'{actor.id or "dev"}@noreply.local'
    return nome, email


def _today() -> str:
    return datetime.now(_TZ).date().isoformat()


def package_dir(team: str, package: str) -> str:
    return f'rules/{team}/{package}'


def package_meta_path(team: str, package: str) -> str:
    return f'{package_dir(team, package)}/_meta.json'


def package_changelog_path(team: str, package: str) -> str:
    return f'{package_dir(team, package)}/changelog.json'


def team_meta_path(team: str) -> str:
    return f'rules/{team}/_meta.json'


def rule_file_path(team: str, package: str, nome: str) -> str:
    return f'{package_dir(team, package)}/{nome}.json'


CURRENT_CHANGELOG = 'versão atual'
_TAG_ATTEMPTS = 3


def _as_entry(item: dict[str, Any]) -> dict[str, str]:
    entry = {
        'date': str(item.get('date') or ''),
        'author': str(item.get('author') or ''),
        'type': str(item.get('type') or ''),
        'target': str(item.get('target') or ''),
        'description': str(item.get('description') or ''),
    }
    version = str(item.get('version') or '')
    if version:
        entry['version'] = version
    return entry


def _entry_version(item: dict[str, Any]) -> str:
    return str(item.get('version') or '').strip()


def _is_pending_item(item: dict[str, Any]) -> bool:
    return not _entry_version(item)


def _stamp_pending(
    entries: list[dict[str, Any]], version: str
) -> list[dict[str, Any]]:
    stamped: list[dict[str, Any]] = []
    for item in entries:
        if _is_pending_item(item):
            updated = dict(item)
            updated['version'] = version
            stamped.append(updated)
        else:
            stamped.append(item)
    return stamped


def _publish_tag(tag: str, sha: str) -> None:
    last_error: GitHubError | None = None
    for attempt in range(_TAG_ATTEMPTS):
        try:
            create_tag(tag, sha)
            remember_tag(tag, sha)
            return
        except GitHubError as exc:
            last_error = exc
            detail = str(exc).lower()
            if exc.status in {409, 422} and 'already exists' in detail:
                remember_tag(tag, sha)
                return
            if attempt + 1 < _TAG_ATTEMPTS:
                time.sleep(0.4 * (attempt + 1))
    assert last_error is not None
    raise last_error


def read_changelog(tree: list[dict[str, Any]], team: str, package: str) -> list[dict[str, Any]]:
    raw = tree_json(tree, package_changelog_path(team, package))
    if raw is None:
        return []
    if isinstance(raw, list):
        return [_as_entry(item) for item in raw if isinstance(item, dict)]
    return []


def _empty_package_meta() -> dict[str, Any]:
    return {'inativo': [], 'categoria_cor': {}, 'categoria_regra': {}}


def read_package_meta(tree: list[dict[str, Any]], team: str, package: str) -> dict[str, Any]:
    raw = tree_json(tree, package_meta_path(team, package))
    if not isinstance(raw, dict):
        raw = {}
    inativos = raw.get('inativo', [])
    cores = raw.get('categoria_cor', {})
    atribuicoes = raw.get('categoria_regra', {})
    if not isinstance(inativos, list):
        inativos = []
    if not isinstance(cores, dict):
        cores = {}
    if not isinstance(atribuicoes, dict):
        atribuicoes = {}
    return {
        'inativo': [str(item) for item in inativos],
        'categoria_cor': {str(nome): str(cor) for nome, cor in cores.items()},
        'categoria_regra': {
            str(regra): str(categoria) for regra, categoria in atribuicoes.items()
        },
    }


def _meta_document(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        'inativo': list(meta['inativo']),
        'categoria_cor': dict(meta['categoria_cor']),
        'categoria_regra': dict(meta['categoria_regra']),
    }


def _validar_nome_categoria(
    nome: str, cores: dict[str, str], ignore: str | None = None
) -> str:
    valor = nome.strip()
    if valor != nome or not CATEGORY_NAME_RE.fullmatch(valor):
        raise AppError(
            400,
            'O nome da categoria só pode conter letras, números, espaço, '
            'hífen e sublinhado, com até 40 caracteres.',
        )
    alvo = valor.casefold()
    for existente in cores:
        if ignore and existente == ignore:
            continue
        if existente.casefold() == alvo:
            raise AppError(409, f'A categoria {valor} já existe.')
    return valor


def _validar_cor(cor: str) -> str:
    valor = cor.strip().upper()
    if not COLOR_RE.fullmatch(valor):
        raise AppError(400, 'Informe uma cor no formato #RRGGBB.')
    return valor


def _descricao_alteracao(
    nome: str, novo_nome: str, cor: str, nova_cor: str
) -> str:
    mudou_nome = novo_nome != nome
    mudou_cor = nova_cor != cor
    if mudou_nome and mudou_cor:
        return (
            f'Altera categoria {nome}: nome {nome} --> {novo_nome}; '
            f'cor {cor} --> {nova_cor}'
        )
    if mudou_cor:
        return f'Altera cor da categoria {nome}: {cor} --> {nova_cor}'
    return f'Altera nome da categoria {nome}: {nome} --> {novo_nome}'


def read_team_meta(tree: list[dict[str, Any]], team: str) -> dict[str, Any]:
    raw = tree_json(tree, team_meta_path(team))
    if not isinstance(raw, dict):
        raise AppError(404, f'Metadados da equipe {team} não encontrados')
    return raw


def _rule_paths(tree: list[dict[str, Any]], team: str, package: str) -> list[str]:
    prefix = package_dir(team, package) + '/'
    nomes: list[str] = []
    for item in tree:
        path = item.get('path', '')
        if item.get('type') != 'blob' or not path.startswith(prefix):
            continue
        if path.endswith('/_meta.json') or path.endswith('/changelog.json'):
            continue
        if not path.endswith('.json'):
            continue
        nomes.append(path[len(prefix) :].removesuffix('.json'))
    return nomes


def package_has_rules(tree: list[dict[str, Any]], team: str, package: str) -> bool:
    return bool(_rule_paths(tree, team, package))


def validate_package_name(nome: str) -> str:
    valor = nome.strip()
    if not valor:
        raise AppError(400, 'Informe o nome do pacote.')
    if '/' in valor or not PACKAGE_NAME_RE.fullmatch(valor):
        raise AppError(
            400,
            'O nome do pacote só pode conter letras, números, ponto, '
            'hífen e sublinhado, e não pode ter barra.',
        )
    if valor in FORBIDDEN_PACKAGE_NAMES or valor.startswith('.'):
        raise AppError(400, f'O nome {valor} não pode ser usado para um pacote.')
    return valor


def assert_package_name_unique(
    tree: list[dict[str, Any]], nome: str
) -> None:
    prefix = 'rules/'
    for item in tree:
        if item.get('type') != 'tree':
            continue
        path = item.get('path', '')
        if not path.startswith(prefix) or path.count('/') != 2:
            continue
        _, equipe, pacote = path.split('/', 2)
        if pacote == nome:
            raise AppError(
                409,
                f'O nome {nome} já existe em {equipe}/{nome}. '
                'Nomes de pacotes devem ser únicos.',
            )


def assert_rule_basename_free(
    tree: list[dict[str, Any]],
    team: str,
    package: str,
    basename: str,
    ignore: str | None = None,
) -> None:
    for nome in _rule_paths(tree, team, package):
        if ignore and nome == ignore:
            continue
        if basename_of(nome) == basename:
            raise AppError(
                409,
                f'O nome {basename} já existe neste pacote. '
                'Um pacote não pode ter regras com o mesmo nome.',
            )


def _commit_and_log(
    tree: list[dict[str, Any]],
    team: str,
    package: str,
    file_changes: dict[str, str | None],
    entry: dict[str, str],
    message: str,
    actor: Usuario,
    bump: Literal['major', 'minor', 'patch'] | None,
    latest: str | None,
) -> WriteOutcome:
    assert_package_active(tree, team, package)
    changelog_path = package_changelog_path(team, package)
    entries = read_changelog(tree, team, package)
    version = bump_version(latest, bump) if bump else ''
    if version:
        entries = _stamp_pending(entries, version)
    new_entry = _as_entry({**entry, 'version': version})
    payload = [new_entry, *entries]
    files = {
        **file_changes,
        changelog_path: dumps_json(payload),
    }
    nome, email = _author(actor)
    result = commit_files(files, message, nome, email)
    contents: dict[str, Any] = {changelog_path: payload}
    for path, content in file_changes.items():
        if content is None:
            continue
        if path.endswith('.json'):
            try:
                contents[path] = json.loads(content)
            except Exception:
                pass
    deletes = [
        path for path, content in file_changes.items() if content is None
    ]
    outcome = WriteOutcome(
        blobs=result['blobs'],
        deletes=deletes,
        commit_sha=result['commit']['sha'],
        contents=contents,
    )
    if version:
        _publish_tag(f'{package}/{version}', outcome.commit_sha)
        outcome.new_tag = version
    return outcome


def create_package(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    nome: str,
    descricao: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    nome = validate_package_name(nome)
    assert_package_name_unique(tree, nome)
    if tree_item(tree, team_meta_path(team)) is None:
        raise AppError(404, 'Equipe não encontrada')
    team_meta = read_team_meta(tree, team)
    team_meta[nome] = {'descricao': descricao.strip(), 'status': 'ativo'}
    package_meta = _empty_package_meta()
    changelog: list[Any] = []
    files = {
        team_meta_path(team): dumps_json(team_meta),
        package_meta_path(team, nome): dumps_json(package_meta),
        package_changelog_path(team, nome): dumps_json(changelog),
    }
    author_name, author_email = _author(actor)
    result = commit_files(
        files,
        f'Criar pacote {team}/{nome}',
        author_name,
        author_email,
    )
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=result['commit']['sha'],
        contents={
            team_meta_path(team): team_meta,
            package_meta_path(team, nome): package_meta,
            package_changelog_path(team, nome): changelog,
        },
    )


def deactivate_package(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    team_meta = read_team_meta(tree, team)
    if package not in team_meta:
        raise AppError(404, 'Pacote não encontrado')
    author_name, author_email = _author(actor)
    if not package_has_rules(tree, team, package):
        del team_meta[package]
        prefix = package_dir(team, package)
        deletes = [
            item['path']
            for item in tree
            if item.get('type') == 'blob'
            and (
                item['path'] == prefix
                or item['path'].startswith(prefix + '/')
            )
        ]
        files: dict[str, str | None] = {path: None for path in deletes}
        files[team_meta_path(team)] = dumps_json(team_meta)
        result = commit_files(
            files,
            f'Excluir pacote vazio {team}/{package}',
            author_name,
            author_email,
        )
        return WriteOutcome(
            blobs=result['blobs'],
            deletes=deletes,
            delete_prefixes=[prefix],
            commit_sha=result['commit']['sha'],
            contents={team_meta_path(team): team_meta},
        )
    info = team_meta[package]
    if not isinstance(info, dict):
        info = {'descricao': '', 'status': 'inativo'}
    info['status'] = 'inativo'
    team_meta[package] = info
    result = commit_files(
        {team_meta_path(team): dumps_json(team_meta)},
        f'Inativar pacote {team}/{package}',
        author_name,
        author_email,
    )
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=result['commit']['sha'],
        contents={team_meta_path(team): team_meta},
    )


def activate_package(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    team_meta = read_team_meta(tree, team)
    if package not in team_meta:
        raise AppError(404, 'Pacote não encontrado')
    info = team_meta[package]
    if not isinstance(info, dict):
        info = {'descricao': '', 'status': 'ativo'}
    if info.get('status') == 'ativo':
        raise AppError(409, 'O pacote já está ativo.')
    info['status'] = 'ativo'
    team_meta[package] = info
    author_name, author_email = _author(actor)
    result = commit_files(
        {team_meta_path(team): dumps_json(team_meta)},
        f'Reativar pacote {team}/{package}',
        author_name,
        author_email,
    )
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=result['commit']['sha'],
        contents={team_meta_path(team): team_meta},
    )


def create_rule(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    jdm: dict[str, Any],
    description: str,
    latest: str | None,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    if not nome or nome != nome.strip() or '/' in nome:
        raise AppError(400, 'Nome da regra não pode conter barra nem ficar vazio')
    assert_rule_basename_free(tree, team, package, nome)
    path = rule_file_path(team, package, nome)
    if tree_item(tree, path) is not None:
        raise AppError(
            409,
            f'O nome {nome} já existe neste pacote. '
            'Um pacote não pode ter regras com o mesmo nome.',
        )
    content = dumps_json(jdm)
    return _commit_and_log(
        tree,
        team,
        package,
        {path: content},
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_NOVA_REGRA,
            'target': nome,
            'description': description.strip(),
        },
        f'Nova regra {team}/{package}/{nome}',
        actor,
        'minor',
        latest,
    )


def save_rule(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    jdm: dict[str, Any],
    description: str,
    importante: bool,
    latest: str | None,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    path = rule_file_path(team, package, nome)
    if tree_item(tree, path) is None:
        raise AppError(404, 'Regra não encontrada')
    return _commit_and_log(
        tree,
        team,
        package,
        {path: dumps_json(jdm)},
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_REGRA_MODIFICADA,
            'target': nome,
            'description': description.strip(),
        },
        f'Editar regra {team}/{package}/{nome}',
        actor,
        'patch' if importante else None,
        latest,
    )


def deactivate_rule(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    description: str,
    latest: str | None,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    src = rule_file_path(team, package, nome)
    item = tree_item(tree, src)
    if item is None:
        raise AppError(404, 'Regra não encontrada')
    meta = read_package_meta(tree, team, package)
    inativos: list[str] = list(meta['inativo'])
    if nome not in inativos:
        inativos.append(nome)
    meta['inativo'] = inativos
    files: dict[str, str | None] = {
        package_meta_path(team, package): dumps_json(_meta_document(meta)),
    }
    return _commit_and_log(
        tree,
        team,
        package,
        files,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_EXCLUSAO_REGRA,
            'target': nome,
            'description': description.strip(),
        },
        f'Inativar regra {team}/{package}/{nome}',
        actor,
        'minor',
        latest,
    )


def activate_rule(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    src = rule_file_path(team, package, nome)
    if tree_item(tree, src) is None:
        raise AppError(404, 'Regra não encontrada')
    meta = read_package_meta(tree, team, package)
    inativos: list[str] = list(meta['inativo'])
    if nome not in inativos:
        raise AppError(409, 'A regra já está ativa.')
    inativos.remove(nome)
    meta['inativo'] = inativos
    return _commit_and_log(
        tree,
        team,
        package,
        {package_meta_path(team, package): dumps_json(_meta_document(meta))},
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_REATIVACAO_REGRA,
            'target': nome,
            'description': 'Regra reativada.',
        },
        f'Reativar regra {team}/{package}/{nome}',
        actor,
        None,
        None,
    )


def _commit_meta(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    meta: dict[str, Any],
    entry: dict[str, str],
    message: str,
) -> WriteOutcome:
    return _commit_and_log(
        tree,
        team,
        package,
        {package_meta_path(team, package): dumps_json(_meta_document(meta))},
        entry,
        message,
        actor,
        None,
        None,
    )


def create_category(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    cor: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = dict(meta['categoria_cor'])
    nome = _validar_nome_categoria(nome, cores)
    cor = _validar_cor(cor)
    cores[nome] = cor
    meta['categoria_cor'] = cores
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_CRIACAO_CATEGORIA,
            'target': nome,
            'description': f'Cria categoria {nome} - cor {cor}',
        },
        f'Cria categoria {nome}',
    )


def update_category(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    novo_nome: str,
    cor: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = dict(meta['categoria_cor'])
    if nome not in cores:
        raise AppError(404, 'Categoria não encontrada')
    cor_atual = _validar_cor(str(cores[nome])) if COLOR_RE.fullmatch(str(cores[nome]).strip()) else str(cores[nome])
    destino = nome
    if novo_nome.strip():
        destino = _validar_nome_categoria(novo_nome, cores, ignore=nome)
    nova_cor = _validar_cor(cor) if cor.strip() else cor_atual
    if destino == nome and nova_cor == cor_atual:
        raise AppError(400, 'Nada para alterar nesta categoria.')
    atribuicoes = {
        regra: (destino if categoria == nome else categoria)
        for regra, categoria in meta['categoria_regra'].items()
    }
    novas_cores = {}
    for chave, valor in cores.items():
        if chave == nome:
            novas_cores[destino] = nova_cor
        else:
            novas_cores[chave] = valor
    meta['categoria_cor'] = novas_cores
    meta['categoria_regra'] = atribuicoes
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_ALTERACAO_CATEGORIA,
            'target': destino,
            'description': _descricao_alteracao(nome, destino, cor_atual, nova_cor),
        },
        f'Altera categoria {nome}',
    )


def delete_category(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = dict(meta['categoria_cor'])
    if nome not in cores:
        raise AppError(404, 'Categoria não encontrada')
    del cores[nome]
    meta['categoria_cor'] = cores
    meta['categoria_regra'] = {
        regra: categoria
        for regra, categoria in meta['categoria_regra'].items()
        if categoria != nome
    }
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_EXCLUSAO_CATEGORIA,
            'target': nome,
            'description': f'Exclui categoria {nome}',
        },
        f'Exclui categoria {nome}',
    )


def assign_category(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    categoria: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    if not nome or nome != nome.strip() or '/' in nome:
        raise AppError(400, 'Nome da regra inválido')
    if tree_item(tree, rule_file_path(team, package, nome)) is None:
        raise AppError(404, 'Regra não encontrada')
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = meta['categoria_cor']
    atribuicoes: dict[str, str] = dict(meta['categoria_regra'])
    atual = atribuicoes.get(nome, '')
    if atual not in cores:
        atual = ''
    if categoria.strip():
        if categoria not in cores:
            raise AppError(404, 'Categoria não encontrada')
        if atual == categoria:
            raise AppError(400, 'A regra já está nesta categoria.')
        atribuicoes[nome] = categoria
        description = f'Atribui categoria {categoria} à regra {nome}'
        message = f'Atribui categoria {categoria} a regra {nome}'
    else:
        if not atual:
            raise AppError(400, 'A regra não tem categoria.')
        atribuicoes.pop(nome, None)
        description = f'Remove categoria {atual} da regra {nome}'
        message = f'Remove categoria {atual} da regra {nome}'
    meta['categoria_regra'] = atribuicoes
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_ATRIBUICAO_CATEGORIA,
            'target': nome,
            'description': description,
        },
        message,
    )


def pending_entries(
    tree: list[dict[str, Any]], team: str, package: str
) -> list[dict[str, Any]]:
    return [
        item
        for item in read_changelog(tree, team, package)
        if _is_pending_item(item)
    ]


def publish_version(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    latest: str | None,
    bump: Literal['major', 'patch'] = 'patch',
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    assert_package_active(tree, team, package)
    if bump not in ('major', 'patch'):
        raise AppError(400, f'Tipo de versão inválido: {bump}')
    changelog_path = package_changelog_path(team, package)
    entries = read_changelog(tree, team, package)
    pending = [item for item in entries if _is_pending_item(item)]
    if not pending and bump != 'major':
        raise AppError(
            409,
            'Não há alterações desde a última versão. '
            'Só é possível marcar uma mudança significativa (major).',
        )
    version = bump_version(latest, bump)
    stamped = _stamp_pending(entries, version)
    nome, email = _author(actor)
    result = commit_files(
        {changelog_path: dumps_json(stamped)},
        f'Publicar {package}/{version}',
        nome,
        email,
    )
    sha = result['commit']['sha']
    _publish_tag(f'{package}/{version}', sha)
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=sha,
        contents={changelog_path: stamped},
        new_tag=version,
    )


def _version_sort_key(versao: str) -> tuple[int, tuple[int, ...], str]:
    chave = _version_key(versao)
    if chave is None:
        return (1, (), versao)
    return (0, tuple(-parte for parte in chave), '')


def group_changelog(
    tree: list[dict[str, Any]], team: str, package: str
) -> list[tuple[str, list[dict[str, Any]]]]:
    """Agrupa pelo campo version. Sem version, a entrada é a versão atual."""
    entries = read_changelog(tree, team, package)
    pending: list[dict[str, Any]] = []
    by_version: dict[str, list[dict[str, Any]]] = {}
    for item in entries:
        versao = _entry_version(item)
        if not versao:
            pending.append(item)
            continue
        by_version.setdefault(versao, []).append(item)

    groups: list[tuple[str, list[dict[str, Any]]]] = []
    if pending:
        groups.append((CURRENT_CHANGELOG, pending))
    for versao in sorted(by_version, key=_version_sort_key):
        groups.append((versao, by_version[versao]))
    return groups


_grouped_changelog: dict[
    tuple[str, str, str], list[tuple[str, list[dict[str, Any]]]]
] = {}


def grouped_changelog(
    tree: list[dict[str, Any]], team: str, package: str
) -> list[tuple[str, list[dict[str, Any]]]]:
    """Histórico já agrupado. A chave inclui o SHA do changelog.json."""
    item = tree_item(tree, package_changelog_path(team, package))
    sha = str(item.get('sha') or '') if item else ''
    chave = (team, package, sha)
    cached = _grouped_changelog.get(chave)
    if cached is not None:
        return cached
    groups = group_changelog(tree, team, package)
    _grouped_changelog[chave] = groups
    return groups


def validate_team_name(nome: str) -> str:
    valor = nome.strip()
    if not valor:
        raise AppError(400, 'Informe o nome da equipe.')
    if '/' in valor or not PACKAGE_NAME_RE.fullmatch(valor):
        raise AppError(
            400,
            'O nome da equipe só pode conter letras, números, ponto, '
            'hífen e sublinhado, e não pode ter barra.',
        )
    if valor in {'_meta', '_acessos', 'changelog'} or valor.startswith('.'):
        raise AppError(
            400, f'O nome {valor} não pode ser usado para uma equipe.'
        )
    return valor


def team_has_packages(tree: list[dict[str, Any]], team: str) -> bool:
    if tree_item(tree, team_meta_path(team)) is None:
        return False
    return bool(read_team_meta(tree, team))


def _blobs_da_equipe(tree: list[dict[str, Any]], nome: str) -> list[str]:
    prefix = f'rules/{nome}'
    return [
        item['path']
        for item in tree
        if item.get('type') == 'blob'
        and (
            item.get('path') == prefix
            or str(item.get('path', '')).startswith(prefix + '/')
        )
    ]


def _commit_team(
    files: dict[str, str | None],
    message: str,
    actor: Usuario,
    **extra: Any,
) -> WriteOutcome:
    author_name, author_email = _author(actor)
    result = commit_files(files, message, author_name, author_email)
    return WriteOutcome(
        blobs=result['blobs'],
        deletes=list(extra.get('deletes') or []),
        delete_prefixes=list(extra.get('prefixes') or []),
        commit_sha=result['commit']['sha'],
        contents=dict(extra.get('contents') or {}),
    )


def create_team(
    tree: list[dict[str, Any]],
    actor: Usuario,
    nome: str,
    descricao: str,
) -> WriteOutcome:
    assert_admin(actor)
    nome = validate_team_name(nome)
    catalog = read_catalog_meta(tree)
    if nome in catalog or tree_item(tree, team_meta_path(nome)) is not None:
        raise AppError(409, f'A equipe {nome} já existe.')
    catalog[nome] = {'descricao': descricao.strip(), 'status': 'ativo'}
    pacotes: dict[str, Any] = {}
    paths = {
        CATALOG_META_PATH: catalog,
        team_meta_path(nome): pacotes,
    }
    return _commit_team(
        {path: dumps_json(conteudo) for path, conteudo in paths.items()},
        f'Criar equipe {nome}',
        actor,
        contents=paths,
    )


def deactivate_team(
    tree: list[dict[str, Any]], actor: Usuario, nome: str
) -> WriteOutcome:
    assert_admin(actor)
    catalog = read_catalog_meta(tree)
    info = catalog.get(nome)
    if not isinstance(info, dict):
        raise AppError(404, 'Equipe não encontrada')
    acessos = sem_equipe(read_access(tree), nome)
    if team_has_packages(tree, nome):
        info['status'] = 'inativo'
        paths = {CATALOG_META_PATH: catalog, ACCESS_PATH: acessos}
        return _commit_team(
            {path: dumps_json(conteudo) for path, conteudo in paths.items()},
            f'Inativar equipe {nome}',
            actor,
            contents=paths,
        )
    del catalog[nome]
    deletes = _blobs_da_equipe(tree, nome)
    files: dict[str, str | None] = {path: None for path in deletes}
    files[CATALOG_META_PATH] = dumps_json(catalog)
    files[ACCESS_PATH] = dumps_json(acessos)
    return _commit_team(
        files,
        f'Excluir equipe vazia {nome}',
        actor,
        deletes=deletes,
        prefixes=[f'rules/{nome}'],
        contents={CATALOG_META_PATH: catalog, ACCESS_PATH: acessos},
    )


def activate_team(
    tree: list[dict[str, Any]], actor: Usuario, nome: str
) -> WriteOutcome:
    assert_admin(actor)
    catalog = read_catalog_meta(tree)
    info = catalog.get(nome)
    if not isinstance(info, dict):
        raise AppError(404, 'Equipe não encontrada')
    info['status'] = 'ativo'
    return _commit_team(
        {CATALOG_META_PATH: dumps_json(catalog)},
        f'Reativar equipe {nome}',
        actor,
        contents={CATALOG_META_PATH: catalog},
    )


def save_acessos(
    tree: list[dict[str, Any]],
    actor: Usuario,
    ids: list[int],
    escolhas: dict[str, list[str]],
) -> WriteOutcome:
    assert_admin(actor)
    catalog = read_catalog_meta(tree)
    ativas = {
        nome
        for nome, info in catalog.items()
        if isinstance(info, dict) and info.get('status') == 'ativo'
    }
    mapa = normalizar_acessos(ids, escolhas, ativas)
    return _commit_team(
        {ACCESS_PATH: dumps_json(mapa)},
        'Atualizar acessos das equipes',
        actor,
        contents={ACCESS_PATH: mapa},
    )


def drop_grouped_changelog(
    team: str | None = None, package: str | None = None
) -> None:
    """Esquece o histórico agrupado de um pacote, ou de todos."""
    if not team or not package:
        _grouped_changelog.clear()
        return
    for chave in [
        item
        for item in _grouped_changelog
        if item[0] == team and item[1] == package
    ]:
        del _grouped_changelog[chave]
