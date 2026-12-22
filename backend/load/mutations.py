from __future__ import annotations

import asyncio
import copy
import json
import re
import secrets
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
    BlobRef,
    commit_files,
    create_tag,
)
from load.helpers import (
    GitHubError,
    _version_key,
    baixar_json_blobs,
    bump_version,
    dumps_json,
    remember_tag,
    tree_item,
    tree_json,
)
from load.load_rules import basename_of
from load.notas import NOTAS_MAX, notas_do_mapa, sanitizar_notas
from models import Usuario

try:
    from zoneinfo import ZoneInfo

    _TZ = ZoneInfo('America/Sao_Paulo')
except Exception:
    _TZ = timezone(timedelta(hours=-3))

PACKAGE_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._-]*$')
RULE_NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]*$')
ETIQUETA_NAME_RE = re.compile(r'^[\w][\w ._-]{0,39}$', re.UNICODE)
COLOR_RE = re.compile(r'^#[0-9A-Fa-f]{6}$')
FORBIDDEN_PACKAGE_NAMES = {'_meta', 'changelog'}
_BARRAS_NO_CAMINHO_META = 2
DESCRIPTION_MAX = 500
TYPE_NOVA_REGRA = 'Nova Regra'
TYPE_EXCLUSAO_REGRA = 'Exclusão de Regra'
TYPE_REGRA_MODIFICADA = 'Regra Modificada'
TYPE_ALTERACAO_NOME = 'Alteração de Nome'
TYPE_CRIACAO_ETIQUETA = 'Criação de Etiqueta'
TYPE_ALTERACAO_ETIQUETA = 'Alteração de Etiqueta'
TYPE_EXCLUSAO_ETIQUETA = 'Exclusão de Etiqueta'
TYPE_ATRIBUICAO_ETIQUETA = 'Atribuição de Etiqueta'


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
    entity_id: str = ''


def assert_package_active(
    tree: list[dict[str, Any]], team: str, package: str
) -> None:
    info = read_team_meta(tree, team).get(package)
    if not isinstance(info, dict) or info.get('status') != 'ativo':
        raise AppError(
            409,
            'O pacote está inativo. Reative-o para alterar regras, '
            'etiquetas ou gerar versões.',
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


def read_changelog(
    tree: list[dict[str, Any]], team: str, package: str
) -> list[dict[str, Any]]:
    raw = tree_json(tree, package_changelog_path(team, package))
    if raw is None:
        return []
    if isinstance(raw, list):
        return [_as_entry(item) for item in raw if isinstance(item, dict)]
    return []


def _empty_package_meta() -> dict[str, Any]:
    return {
        'etiqueta_cor': {},
        'etiqueta_regra': {},
        'descricao_regra': {},
        'notas_regra': {},
    }


def _descricoes_regra(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    saida: dict[str, str] = {}
    for nome, texto in raw.items():
        if not isinstance(nome, str) or not nome:
            continue
        descricao = str(texto or '').strip()
        if descricao:
            saida[nome] = descricao
    return saida


def read_package_meta_at(
    tree: list[dict[str, Any]], path: str
) -> dict[str, Any]:
    raw = tree_json(tree, path)
    if not isinstance(raw, dict):
        raw = {}
    cores = raw.get('etiqueta_cor', {})
    atribuicoes = raw.get('etiqueta_regra', {})
    if not isinstance(cores, dict):
        cores = {}
    if not isinstance(atribuicoes, dict):
        atribuicoes = {}
    return {
        'etiqueta_cor': {str(nome): str(cor) for nome, cor in cores.items()},
        'etiqueta_regra': {
            str(regra): str(etiqueta)
            for regra, etiqueta in atribuicoes.items()
        },
        'descricao_regra': _descricoes_regra(raw.get('descricao_regra')),
        'notas_regra': notas_do_mapa(raw.get('notas_regra')),
    }


def read_package_meta(
    tree: list[dict[str, Any]], team: str, package: str
) -> dict[str, Any]:
    return read_package_meta_at(tree, package_meta_path(team, package))


def _meta_document(meta: dict[str, Any]) -> dict[str, Any]:
    return {
        'etiqueta_cor': dict(meta['etiqueta_cor']),
        'etiqueta_regra': dict(meta['etiqueta_regra']),
        'descricao_regra': dict(meta['descricao_regra']),
        'notas_regra': dict(meta['notas_regra']),
    }


def _validar_descricao_regra(texto: str) -> str:
    descricao = texto.strip()
    if len(descricao) > DESCRIPTION_MAX:
        raise AppError(
            400,
            f'A descrição pode ter no máximo {DESCRIPTION_MAX} caracteres.',
        )
    return descricao


def _aplicar_descricao(
    meta: dict[str, Any], nome: str, descricao: str
) -> bool:
    descricoes: dict[str, str] = meta['descricao_regra']
    atual = descricoes.get(nome, '')
    if descricao == atual:
        return False
    if descricao:
        descricoes[nome] = descricao
    else:
        descricoes.pop(nome, None)
    return True


def _validar_notas_regra(texto: str) -> str:
    notas = sanitizar_notas(texto)
    if len(notas) > NOTAS_MAX:
        raise AppError(
            400, 'As anotações podem ter no máximo 20000 caracteres.'
        )
    return notas


def _aplicar_notas(meta: dict[str, Any], nome: str, notas: str) -> bool:
    mapa: dict[str, str] = meta['notas_regra']
    atual = mapa.get(nome, '')
    if notas == atual:
        return False
    if notas:
        mapa[nome] = notas
    else:
        mapa.pop(nome, None)
    return True


def _validar_nome_etiqueta(
    nome: str, cores: dict[str, str], ignore: str | None = None
) -> str:
    valor = nome.strip()
    if valor != nome or not ETIQUETA_NAME_RE.fullmatch(valor):
        raise AppError(
            400,
            'O nome da etiqueta só pode conter letras, números, espaço, '
            'hífen e sublinhado, com até 40 caracteres.',
        )
    alvo = valor.casefold()
    for existente in cores:
        if ignore and existente == ignore:
            continue
        if existente.casefold() == alvo:
            raise AppError(409, f'A etiqueta {valor} já existe.')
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
            f'Altera etiqueta {nome}: nome {nome} --> {novo_nome}; '
            f'cor {cor} --> {nova_cor}'
        )
    if mudou_cor:
        return f'Altera cor da etiqueta {nome}: {cor} --> {nova_cor}'
    return f'Altera nome da etiqueta {nome}: {nome} --> {novo_nome}'


def read_team_meta(tree: list[dict[str, Any]], team: str) -> dict[str, Any]:
    raw = tree_json(tree, team_meta_path(team))
    if not isinstance(raw, dict):
        raise AppError(404, f'Metadados da equipe {team} não encontrados')
    return raw


def _rule_paths(
    tree: list[dict[str, Any]], team: str, package: str
) -> list[str]:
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


def package_has_rules(
    tree: list[dict[str, Any]], team: str, package: str
) -> bool:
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
        raise AppError(
            400,
            f'O nome {valor} não pode ser usado para um pacote.',
        )
    return valor


def assert_package_name_unique(
    tree: list[dict[str, Any]],
    team: str,
    nome: str,
    ignore: str | None = None,
) -> None:
    meta = read_team_meta(tree, team)
    for atual, info in meta.items():
        if ignore and atual == ignore:
            continue
        if isinstance(info, dict) and str(info.get('nome') or '') == nome:
            raise AppError(409, f'O pacote {nome} já existe nesta equipe.')


def novo_id(ocupados: set[str]) -> str:
    for _ in range(8):
        candidato = secrets.token_hex(8)
        if candidato not in ocupados:
            return candidato
    raise AppError(500, 'Não foi possível gerar um identificador.')


def ids_de_pacote(tree: list[dict[str, Any]]) -> set[str]:
    """Ids já usados como pasta de pacote, em qualquer equipe.

    A tag é {id}/vX.Y.ZZ, então o id do pacote é único no repositório.
    """
    ids: set[str] = set()
    for item in tree:
        if item.get('type') != 'blob':
            continue
        path = str(item.get('path') or '')
        if (
            path.count('/') != _BARRAS_NO_CAMINHO_META
            or not path.startswith('rules/')
            or not path.endswith('/_meta.json')
        ):
            continue
        raw = tree_json(tree, path)
        if isinstance(raw, dict):
            ids.update(str(chave) for chave in raw if chave)
    return ids


def _rotulo(info: Any, fallback: str) -> str:
    if isinstance(info, dict):
        nome = str(info.get('nome') or '').strip()
        if nome:
            return nome
    return fallback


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
    file_changes: dict[str, str | BlobRef | None],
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
        if not isinstance(content, str) or not path.endswith('.json'):
            continue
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
    if tree_item(tree, team_meta_path(team)) is None:
        raise AppError(404, 'Equipe não encontrada')
    assert_package_name_unique(tree, team, nome)
    team_meta = read_team_meta(tree, team)
    package_id = novo_id(ids_de_pacote(tree))
    team_meta[package_id] = {
        'nome': nome,
        'descricao': descricao.strip(),
        'status': 'ativo',
    }
    package_meta = _empty_package_meta()
    changelog: list[Any] = []
    files = {
        team_meta_path(team): dumps_json(team_meta),
        package_meta_path(team, package_id): dumps_json(package_meta),
        package_changelog_path(team, package_id): dumps_json(changelog),
    }
    equipe = _rotulo(read_catalog_meta(tree).get(team), team)
    author_name, author_email = _author(actor)
    result = commit_files(
        files,
        f'Criar pacote {equipe}/{nome}',
        author_name,
        author_email,
    )
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=result['commit']['sha'],
        entity_id=package_id,
        contents={
            team_meta_path(team): team_meta,
            package_meta_path(team, package_id): package_meta,
            package_changelog_path(team, package_id): changelog,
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
    rotulo = _rotulo(team_meta.get(package), package)
    equipe = _rotulo(read_catalog_meta(tree).get(team), team)
    author_name, author_email = _author(actor)
    if not package_has_rules(tree, team, package):
        del team_meta[package]
        prefix = package_dir(team, package)
        deletes = [
            item['path']
            for item in tree
            if item.get('type') == 'blob'
            and (
                item['path'] == prefix or item['path'].startswith(prefix + '/')
            )
        ]
        files: dict[str, str | None] = {path: None for path in deletes}
        files[team_meta_path(team)] = dumps_json(team_meta)
        result = commit_files(
            files,
            f'Excluir pacote vazio {equipe}/{rotulo}',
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
        f'Inativar pacote {equipe}/{rotulo}',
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
    rotulo = _rotulo(info, package)
    equipe = _rotulo(read_catalog_meta(tree).get(team), team)
    author_name, author_email = _author(actor)
    result = commit_files(
        {team_meta_path(team): dumps_json(team_meta)},
        f'Reativar pacote {equipe}/{rotulo}',
        author_name,
        author_email,
    )
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=result['commit']['sha'],
        contents={team_meta_path(team): team_meta},
    )


def update_package(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    novo_nome: str,
    descricao: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    novo = validate_package_name(novo_nome)
    team_meta = copy.deepcopy(read_team_meta(tree, team))
    info = team_meta.get(package)
    if not isinstance(info, dict):
        raise AppError(404, 'Pacote não encontrado')
    if info.get('status') != 'ativo':
        raise AppError(
            409,
            'O pacote está inativo. Reative-o para editar o nome '
            'ou a descrição.',
        )
    descricao = descricao.strip()
    if len(descricao) > DESCRIPTION_MAX:
        raise AppError(
            400,
            f'A descrição pode ter no máximo {DESCRIPTION_MAX} caracteres.',
        )
    atual_nome = str(info.get('nome') or '')
    atual = str(info.get('descricao') or '')
    if novo == atual_nome and descricao == atual:
        raise AppError(400, 'Nada para alterar neste pacote.')
    if novo != atual_nome:
        assert_package_name_unique(tree, team, novo, ignore=package)
    info['nome'] = novo
    info['descricao'] = descricao
    equipe = _rotulo(read_catalog_meta(tree).get(team), team)
    mensagem = (
        f'Renomear pacote {equipe}/{atual_nome} para {novo}'
        if novo != atual_nome
        else f'Atualizar descrição do pacote {equipe}/{novo}'
    )
    author_name, author_email = _author(actor)
    result = commit_files(
        {team_meta_path(team): dumps_json(team_meta)},
        mensagem,
        author_name,
        author_email,
    )
    return WriteOutcome(
        blobs=result['blobs'],
        commit_sha=result['commit']['sha'],
        entity_id=package,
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
    descricao: str = '',
    notas: str = '',
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    nome = validar_nome_arquivo_regra(nome)
    jdm = validar_jdm(jdm)
    assert_rule_basename_free(tree, team, package, nome)
    path = rule_file_path(team, package, nome)
    if tree_item(tree, path) is not None:
        raise AppError(
            409,
            f'O nome {nome} já existe neste pacote. '
            'Um pacote não pode ter regras com o mesmo nome.',
        )
    files: dict[str, str | BlobRef | None] = {path: dumps_json(jdm)}
    texto = _validar_descricao_regra(descricao)
    texto_notas = _validar_notas_regra(notas)
    if texto or texto_notas:
        meta = read_package_meta(tree, team, package)
        if texto:
            meta['descricao_regra'][nome] = texto
        if texto_notas:
            meta['notas_regra'][nome] = texto_notas
        files[package_meta_path(team, package)] = dumps_json(
            _meta_document(meta)
        )
    return _commit_and_log(
        tree,
        team,
        package,
        files,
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
    descricao: str | None = None,
    notas: str | None = None,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    nome = validar_nome_arquivo_regra(nome)
    jdm = validar_jdm(jdm)
    path = rule_file_path(team, package, nome)
    if tree_item(tree, path) is None:
        raise AppError(404, 'Regra não encontrada')
    files: dict[str, str | BlobRef | None] = {path: dumps_json(jdm)}
    if descricao is not None or notas is not None:
        meta = read_package_meta(tree, team, package)
        alterou_meta = False
        if descricao is not None:
            texto = _validar_descricao_regra(descricao)
            alterou_meta = _aplicar_descricao(meta, nome, texto)
        if notas is not None:
            texto_notas = _validar_notas_regra(notas)
            alterou_meta = (
                _aplicar_notas(meta, nome, texto_notas) or alterou_meta
            )
        if alterou_meta:
            files[package_meta_path(team, package)] = dumps_json(
                _meta_document(meta)
            )
    return _commit_and_log(
        tree,
        team,
        package,
        files,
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


def delete_rule(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    description: str,
    latest: str | None,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    nome = validar_nome_arquivo_regra(nome)
    src = rule_file_path(team, package, nome)
    if tree_item(tree, src) is None:
        raise AppError(404, 'Regra não encontrada')
    chamadas = _regras_que_chamam(tree, team, package, nome)
    if chamadas:
        raise AppError(409, _mensagem_exclusao_bloqueada(nome, chamadas))
    meta = read_package_meta(tree, team, package)
    files: dict[str, str | BlobRef | None] = {src: None}
    alterou_meta = False
    if nome in meta['etiqueta_regra']:
        del meta['etiqueta_regra'][nome]
        alterou_meta = True
    if nome in meta['descricao_regra']:
        del meta['descricao_regra'][nome]
        alterou_meta = True
    if nome in meta['notas_regra']:
        del meta['notas_regra'][nome]
        alterou_meta = True
    if alterou_meta:
        files[package_meta_path(team, package)] = dumps_json(
            _meta_document(meta)
        )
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
        f'Excluir regra {team}/{package}/{nome}',
        actor,
        'minor',
        latest,
    )


def rename_rule(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    novo_nome: str,
    latest: str | None,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    nome = validar_nome_arquivo_regra(nome)
    novo = validar_nome_arquivo_regra(novo_nome)
    if novo == nome:
        raise AppError(400, 'Nada para alterar nesta regra.')
    src = rule_file_path(team, package, nome)
    item_src = tree_item(tree, src)
    if item_src is None:
        raise AppError(404, 'Regra não encontrada')
    meta = read_package_meta(tree, team, package)
    assert_rule_basename_free(tree, team, package, novo, ignore=nome)
    itens = _itens_de_regra(tree, team, package)
    por_sha = _json_por_sha(itens)
    mudancas: dict[str, str | BlobRef | None] = {}
    for item in itens:
        path = str(item['path'])
        bruto = por_sha.get(str(item.get('sha') or ''))
        if not isinstance(bruto, dict):
            continue
        jdm = copy.deepcopy(bruto)
        if not _trocar_chave_regra(jdm, nome, novo):
            continue
        mudancas[path] = dumps_json(jdm)
    sha_src = str(item_src.get('sha') or '')
    if not sha_src:
        raise AppError(502, 'Árvore sem SHA ao renomear a regra.')
    dst = rule_file_path(team, package, novo)
    if src in mudancas:
        mudancas[dst] = mudancas.pop(src)
    else:
        mudancas[dst] = BlobRef(sha_src)
    mudancas[src] = None
    alterou_meta = False
    if nome in meta['etiqueta_regra']:
        meta['etiqueta_regra'][novo] = meta['etiqueta_regra'].pop(nome)
        alterou_meta = True
    if nome in meta['descricao_regra']:
        meta['descricao_regra'][novo] = meta['descricao_regra'].pop(nome)
        alterou_meta = True
    if nome in meta['notas_regra']:
        meta['notas_regra'][novo] = meta['notas_regra'].pop(nome)
        alterou_meta = True
    if alterou_meta:
        mudancas[package_meta_path(team, package)] = dumps_json(
            _meta_document(meta)
        )
    return _commit_and_log(
        tree,
        team,
        package,
        mudancas,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_ALTERACAO_NOME,
            'target': novo,
            'description': (f'Alteração nome da regra de {nome} para {novo}'),
        },
        f'Renomear regra {team}/{package}/{nome} para {novo}',
        actor,
        'patch',
        latest,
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


def create_etiqueta(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    cor: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = dict(meta['etiqueta_cor'])
    nome = _validar_nome_etiqueta(nome, cores)
    cor = _validar_cor(cor)
    cores[nome] = cor
    meta['etiqueta_cor'] = cores
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_CRIACAO_ETIQUETA,
            'target': nome,
            'description': f'Cria etiqueta {nome} - cor {cor}',
        },
        f'Cria etiqueta {nome}',
    )


def update_etiqueta(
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
    cores: dict[str, str] = dict(meta['etiqueta_cor'])
    if nome not in cores:
        raise AppError(404, 'Etiqueta não encontrada')
    cor_atual = (
        _validar_cor(str(cores[nome]))
        if COLOR_RE.fullmatch(str(cores[nome]).strip())
        else str(cores[nome])
    )
    destino = nome
    if novo_nome.strip():
        destino = _validar_nome_etiqueta(novo_nome, cores, ignore=nome)
    nova_cor = _validar_cor(cor) if cor.strip() else cor_atual
    if destino == nome and nova_cor == cor_atual:
        raise AppError(400, 'Nada para alterar nesta etiqueta.')
    atribuicoes = {
        regra: (destino if etiqueta == nome else etiqueta)
        for regra, etiqueta in meta['etiqueta_regra'].items()
    }
    novas_cores = {}
    for chave, valor in cores.items():
        if chave == nome:
            novas_cores[destino] = nova_cor
        else:
            novas_cores[chave] = valor
    meta['etiqueta_cor'] = novas_cores
    meta['etiqueta_regra'] = atribuicoes
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_ALTERACAO_ETIQUETA,
            'target': destino,
            'description': _descricao_alteracao(
                nome, destino, cor_atual, nova_cor
            ),
        },
        f'Altera etiqueta {nome}',
    )


def delete_etiqueta(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = dict(meta['etiqueta_cor'])
    if nome not in cores:
        raise AppError(404, 'Etiqueta não encontrada')
    del cores[nome]
    meta['etiqueta_cor'] = cores
    meta['etiqueta_regra'] = {
        regra: etiqueta
        for regra, etiqueta in meta['etiqueta_regra'].items()
        if etiqueta != nome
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
            'type': TYPE_EXCLUSAO_ETIQUETA,
            'target': nome,
            'description': f'Exclui etiqueta {nome}',
        },
        f'Exclui etiqueta {nome}',
    )


def assign_etiqueta(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    package: str,
    nome: str,
    etiqueta: str,
) -> WriteOutcome:
    assert_editor(actor, tree, team)
    nome = validar_nome_arquivo_regra(nome)
    if tree_item(tree, rule_file_path(team, package, nome)) is None:
        raise AppError(404, 'Regra não encontrada')
    meta = read_package_meta(tree, team, package)
    cores: dict[str, str] = meta['etiqueta_cor']
    atribuicoes: dict[str, str] = dict(meta['etiqueta_regra'])
    atual = atribuicoes.get(nome, '')
    if atual not in cores:
        atual = ''
    if etiqueta.strip():
        if etiqueta not in cores:
            raise AppError(404, 'Etiqueta não encontrada')
        if atual == etiqueta:
            raise AppError(400, 'A regra já está nesta etiqueta.')
        atribuicoes[nome] = etiqueta
        description = f'Atribui etiqueta {etiqueta} à regra {nome}'
        message = f'Atribui etiqueta {etiqueta} a regra {nome}'
    else:
        if not atual:
            raise AppError(400, 'A regra não tem etiqueta.')
        atribuicoes.pop(nome, None)
        description = f'Remove etiqueta {atual} da regra {nome}'
        message = f'Remove etiqueta {atual} da regra {nome}'
    meta['etiqueta_regra'] = atribuicoes
    return _commit_meta(
        tree,
        actor,
        team,
        package,
        meta,
        {
            'date': _today(),
            'author': actor.nome,
            'type': TYPE_ATRIBUICAO_ETIQUETA,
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
    if bump not in {'major', 'patch'}:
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


def validate_rule_name(nome: str) -> str:
    valor = nome.strip()
    if not valor or not RULE_NAME_RE.fullmatch(valor):
        raise AppError(
            400,
            'O nome da regra só pode conter letras, números, '
            'hífen e sublinhado, e não pode ter barra.',
        )
    if valor in {'_meta', 'changelog'}:
        raise AppError(
            400, f'O nome {valor} não pode ser usado para uma regra.'
        )
    return valor


_ID_RE = re.compile(r'^[0-9a-f]{16}$')
_RESERVADOS_REGRA = {'_meta', '_acessos', 'changelog'}
_JDM_MAX_BYTES = 1_000_000
_JDM_MAX_DEPTH = 32
_JDM_MAX_NOS = 2_000


def validar_id_caminho(valor: str) -> str:
    """Id de equipe ou pacote vindo da URL: 16 hex, como `novo_id`."""
    if not _ID_RE.fullmatch(valor):
        raise AppError(400, 'Identificador inválido.')
    return valor


def validar_nome_arquivo_regra(nome: str) -> str:
    valor = validate_rule_name(nome)
    if (
        valor in _RESERVADOS_REGRA
        or '/' in valor
        or '\\' in valor
        or '..' in valor
    ):
        raise AppError(
            400, f'O nome {valor} não pode ser usado para uma regra.'
        )
    if '\x00' in valor:
        raise AppError(400, 'Nome da regra inválido.')
    return valor


def validar_jdm(jdm: dict[str, Any]) -> dict[str, Any]:
    bruto = json.dumps(jdm, ensure_ascii=False).encode()
    if len(bruto) > _JDM_MAX_BYTES:
        raise AppError(413, 'O grafo excede o tamanho permitido.')

    def caminhar(item: Any, nivel: int) -> None:
        if nivel > _JDM_MAX_DEPTH:
            raise AppError(400, 'O grafo está profundo demais.')
        if isinstance(item, dict):
            for filho in item.values():
                caminhar(filho, nivel + 1)
        elif isinstance(item, list):
            for filho in item:
                caminhar(filho, nivel + 1)

    caminhar(jdm, 0)
    nos = jdm.get('nodes')
    nos_demais = nos is not None and (
        not isinstance(nos, list) or len(nos) > _JDM_MAX_NOS
    )
    if nos_demais:
        raise AppError(400, 'O grafo tem nós demais.')
    return jdm


def assert_team_name_free(
    tree: list[dict[str, Any]], nome: str, ignore: str | None = None
) -> None:
    catalog = read_catalog_meta(tree)
    for atual, info in catalog.items():
        if ignore and atual == ignore:
            continue
        if isinstance(info, dict) and str(info.get('nome') or '') == nome:
            raise AppError(409, f'A equipe {nome} já existe.')


def _itens_de_regra(
    tree: list[dict[str, Any]], team: str, package: str
) -> list[dict[str, Any]]:
    prefix = package_dir(team, package) + '/'
    itens: list[dict[str, Any]] = []
    for item in tree:
        path = str(item.get('path') or '')
        if item.get('type') != 'blob' or not path.startswith(prefix):
            continue
        if not path.endswith('.json'):
            continue
        if path.endswith('/_meta.json') or path.endswith('/changelog.json'):
            continue
        itens.append(item)
    return itens


def _json_por_sha(itens: list[dict[str, Any]]) -> dict[str, Any]:
    urls: dict[str, str] = {}
    for item in itens:
        sha = str(item.get('sha') or '')
        url = str(item.get('url') or '')
        if not sha or not url:
            raise AppError(502, 'Árvore sem SHA ao ler as regras do pacote.')
        urls[sha] = url
    if not urls:
        return {}
    return asyncio.run(baixar_json_blobs(urls))


def _conteudos_de_decisao(jdm: dict[str, Any]) -> list[dict[str, Any]]:
    nos = jdm.get('nodes')
    if not isinstance(nos, list):
        return []
    conteudos: list[dict[str, Any]] = []
    for no in nos:
        if not isinstance(no, dict) or no.get('type') != 'decisionNode':
            continue
        conteudo = no.get('content')
        if isinstance(conteudo, dict):
            conteudos.append(conteudo)
    return conteudos


def _trocar_chave_regra(jdm: dict[str, Any], antigo: str, novo: str) -> bool:
    mudou = False
    for conteudo in _conteudos_de_decisao(jdm):
        if conteudo.get('key') != antigo:
            continue
        conteudo['key'] = novo
        mudou = True
    return mudou


def _nome_no_caminho(path: str) -> str:
    base = path.rsplit('/', 1)[-1]
    if base.endswith('.json'):
        return base[: -len('.json')]
    return base


def _regras_que_chamam(
    tree: list[dict[str, Any]], team: str, package: str, nome: str
) -> list[str]:
    itens = _itens_de_regra(tree, team, package)
    por_sha = _json_por_sha(itens)
    chamadas: list[str] = []
    for item in itens:
        path = str(item['path'])
        regra = _nome_no_caminho(path)
        if regra == nome:
            continue
        bruto = por_sha.get(str(item.get('sha') or ''))
        if not isinstance(bruto, dict):
            continue
        if any(
            conteudo.get('key') == nome
            for conteudo in _conteudos_de_decisao(bruto)
        ):
            chamadas.append(regra)
    chamadas.sort()
    return chamadas


def _mensagem_exclusao_bloqueada(nome: str, chamadas: list[str]) -> str:
    lista = ', '.join(chamadas)
    return (
        'AÇÃO NÃO PERMITIDA: '
        f'Não é possível excluir a regra {nome}. Essa regra é '
        'referenciada por outras regras (via decision nodes) e '
        'excluí-la pode causar inconsistências.\n'
        'Para excluir esta regra, altere ou exclua as demais regras '
        f'que a chamam: {lista}'
    )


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
    files: dict[str, str | BlobRef | None],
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


def update_team(
    tree: list[dict[str, Any]],
    actor: Usuario,
    team: str,
    novo_nome: str,
    descricao: str,
) -> WriteOutcome:
    assert_admin(actor)
    novo = validate_team_name(novo_nome)
    catalog = read_catalog_meta(tree)
    info = catalog.get(team)
    if not isinstance(info, dict):
        raise AppError(404, 'Equipe não encontrada')
    if info.get('status') != 'ativo':
        raise AppError(
            409,
            'A equipe está inativa. Reative-a para editar o nome '
            'ou a descrição.',
        )
    descricao = descricao.strip()
    if len(descricao) > DESCRIPTION_MAX:
        raise AppError(
            400,
            f'A descrição pode ter no máximo {DESCRIPTION_MAX} caracteres.',
        )
    atual_nome = str(info.get('nome') or '')
    atual = str(info.get('descricao') or '')
    if novo == atual_nome and descricao == atual:
        raise AppError(400, 'Nada para alterar nesta equipe.')
    if novo != atual_nome:
        assert_team_name_free(tree, novo, ignore=team)
    info['nome'] = novo
    info['descricao'] = descricao
    mensagem = (
        f'Renomear equipe {atual_nome} para {novo}'
        if novo != atual_nome
        else f'Atualizar descrição da equipe {novo}'
    )
    outcome = _commit_team(
        {CATALOG_META_PATH: dumps_json(catalog)},
        mensagem,
        actor,
        contents={CATALOG_META_PATH: catalog},
    )
    outcome.entity_id = team
    return outcome


def create_team(
    tree: list[dict[str, Any]],
    actor: Usuario,
    nome: str,
    descricao: str,
) -> WriteOutcome:
    assert_admin(actor)
    nome = validate_team_name(nome)
    assert_team_name_free(tree, nome)
    catalog = read_catalog_meta(tree)
    team_id = novo_id(set(catalog))
    catalog[team_id] = {
        'nome': nome,
        'descricao': descricao.strip(),
        'status': 'ativo',
    }
    pacotes: dict[str, Any] = {}
    paths = {
        CATALOG_META_PATH: catalog,
        team_meta_path(team_id): pacotes,
    }
    outcome = _commit_team(
        {path: dumps_json(conteudo) for path, conteudo in paths.items()},
        f'Criar equipe {nome}',
        actor,
        contents=paths,
    )
    outcome.entity_id = team_id
    return outcome


def deactivate_team(
    tree: list[dict[str, Any]], actor: Usuario, nome: str
) -> WriteOutcome:
    assert_admin(actor)
    catalog = read_catalog_meta(tree)
    info = catalog.get(nome)
    if not isinstance(info, dict):
        raise AppError(404, 'Equipe não encontrada')
    acessos = sem_equipe(read_access(tree), nome)
    rotulo = _rotulo(info, nome)
    if team_has_packages(tree, nome):
        info['status'] = 'inativo'
        paths = {CATALOG_META_PATH: catalog, ACCESS_PATH: acessos}
        return _commit_team(
            {path: dumps_json(conteudo) for path, conteudo in paths.items()},
            f'Inativar equipe {rotulo}',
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
        f'Excluir equipe vazia {rotulo}',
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
        f'Reativar equipe {_rotulo(info, nome)}',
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
