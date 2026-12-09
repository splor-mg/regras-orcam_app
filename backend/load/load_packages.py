import urllib.parse
from typing import Any

from config import get_settings
from load.helpers import (
    blob_json,
    cached_default_branch,
    latest_versions,
    tree_item,
)
from load.load_tree import _owner_repo
from models import Equipe, Pacote


def link_zendt(team_id: str, package_id: str) -> str:
    """URL da pasta do pacote, no formato de source do zendt."""
    branch = cached_default_branch()
    if not branch:
        return ''
    try:
        owner, repo = _owner_repo(get_settings().source_repo)
    except (KeyError, ValueError):
        return ''
    ref = urllib.parse.quote(branch, safe='')
    equipe = urllib.parse.quote(team_id, safe='')
    pacote = urllib.parse.quote(package_id, safe='')
    return (
        f'https://github.com/{owner}/{repo}/tree/{ref}/rules/{equipe}/{pacote}'
    )


def load_packages(
    tree: list[dict[str, Any]],
    equipes: list[Equipe],
    versoes: dict[str, str] | None = None,
) -> list[Pacote]:
    """Cria os pacotes a partir do _meta.json de cada equipe.

    A chave é o id da pasta do pacote. O nome visível fica no campo nome.
    Uma pasta sem chave nesse arquivo não entra no catálogo.
    """
    if versoes is None:
        versoes = latest_versions(tree)
    pacotes: list[Pacote] = []
    for equipe in equipes:
        meta_path = f'rules/{equipe.id}/_meta.json'
        meta_item = tree_item(tree, meta_path)
        if meta_item is None:
            continue
        meta = blob_json(meta_item['url'])
        if not isinstance(meta, dict):
            continue
        for package_id, info in meta.items():
            if (
                not isinstance(package_id, str)
                or not package_id
                or not isinstance(info, dict)
            ):
                continue
            pacotes.append(
                Pacote(
                    id=package_id,
                    nome=str(info.get('nome') or ''),
                    descricao=str(info.get('descricao') or ''),
                    equipe=equipe,
                    ativa=info.get('status') == 'ativo',
                    latest_version=versoes.get(package_id, ''),
                    source_url=link_zendt(equipe.id, package_id),
                )
            )
    return pacotes
