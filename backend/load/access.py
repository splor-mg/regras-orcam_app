from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from load.helpers import tree_json
from models import Usuario

CATALOG_META_PATH = 'rules/_meta.json'
ACCESS_PATH = 'rules/_acessos.json'
_NOREPLY = 'users.noreply.github.com'


@dataclass(frozen=True)
class IdentidadeGithub:
    id: str
    login: str
    nome: str
    admin: bool
    team_ids: tuple[int, ...]
    org_nome: str


@dataclass(frozen=True)
class TimeGithub:
    id: int
    rotulo: str


def rotulo_do_time(time: dict[str, Any]) -> str:
    slug = str(time.get('slug') or time.get('name') or time.get('id') or '')
    parent = time.get('parent')
    parent_slug = ''
    if isinstance(parent, dict):
        parent_slug = str(parent.get('slug') or '')
    if parent_slug:
        return f'{parent_slug}/{slug}'
    return slug


def read_access(tree: list[dict[str, Any]]) -> dict[str, list[str]]:
    raw = tree_json(tree, ACCESS_PATH)
    if not isinstance(raw, dict):
        return {}
    mapa: dict[str, list[str]] = {}
    for chave, valor in raw.items():
        if not isinstance(valor, list):
            continue
        mapa[str(chave)] = [
            str(nome) for nome in valor if isinstance(nome, str) and nome
        ]
    return mapa


def sem_equipe(
    acessos: dict[str, list[str]], nome: str
) -> dict[str, list[str]]:
    return {
        chave: [item for item in equipes if item != nome]
        for chave, equipes in acessos.items()
    }


def normalizar_acessos(
    ids: list[int],
    escolhas: dict[str, list[str]],
    ativas: set[str],
) -> dict[str, list[str]]:
    mapa: dict[str, list[str]] = {}
    for team_id in ids:
        chave = str(team_id)
        vistas: list[str] = []
        for nome in escolhas.get(chave, []):
            if nome in ativas and nome not in vistas:
                vistas.append(nome)
        mapa[chave] = vistas
    return dict(sorted(mapa.items(), key=lambda item: int(item[0])))


def montar_usuario(
    ident: IdentidadeGithub,
    acessos: dict[str, list[str]],
    ativas: set[str],
) -> Usuario:
    equipes: list[str] = []
    for team_id in ident.team_ids:
        for nome in acessos.get(str(team_id), []):
            if nome in ativas and nome not in equipes:
                equipes.append(nome)
    nome = ident.nome.strip() or ident.login or 'Usuário'
    return Usuario(
        id=ident.id,
        nome=nome,
        email=f'{ident.id}+{ident.login}@{_NOREPLY}',
        login=ident.login,
        equipes=equipes,
        admin=ident.admin,
    )
