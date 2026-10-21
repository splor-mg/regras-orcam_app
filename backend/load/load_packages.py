from typing import Any

from load.helpers import blob_json, latest_versions, tree_item
from models import Equipe, Pacote


def _package_location(path: str) -> tuple[str, str] | None:
    prefix, _, rest = path.partition('/')
    equipe, _, pacote = rest.partition('/')
    if prefix != 'rules' or not equipe or not pacote or '/' in pacote:
        return None
    return equipe, pacote


def _meta_dos_pacotes(
    tree: list[dict[str, Any]],
    meta_path: str,
    cache: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if meta_path not in cache:
        meta_item = tree_item(tree, meta_path)
        if meta_item is None:
            raise ValueError(f'Arquivo {meta_path} não encontrado')
        cache[meta_path] = blob_json(meta_item['url'])
    return cache[meta_path]


def load_packages(
    tree: list[dict[str, Any]],
    equipes: list[Equipe],
    versoes: dict[str, str] | None = None,
) -> list[Pacote]:
    """Cria todos os pacotes da versão mais recente, ativos e inativos."""
    por_nome = {equipe.nome: equipe for equipe in equipes}
    if versoes is None:
        versoes = latest_versions(tree)
    metas: dict[str, dict[str, Any]] = {}
    pacotes: list[Pacote] = []
    for item in tree:
        if item['type'] != 'tree':
            continue
        local = _package_location(item['path'])
        if local is None:
            continue
        equipe_nome, nome = local
        try:
            equipe = por_nome[equipe_nome]
        except KeyError as exc:
            raise ValueError(
                f'Equipe {equipe_nome} ausente ao carregar pacotes'
            ) from exc
        meta_path = f'rules/{equipe_nome}/_meta.json'
        meta = _meta_dos_pacotes(tree, meta_path, metas)
        try:
            info = meta[nome]
        except KeyError as exc:
            raise ValueError(f'Pacote {nome} ausente em {meta_path}') from exc
        pacotes.append(
            Pacote(
                nome=nome,
                descricao=info['descricao'],
                equipe=equipe,
                ativa=info['status'] == 'ativo',
                latest_version=versoes.get(nome, ''),
            )
        )
    return pacotes
