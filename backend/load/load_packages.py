from typing import Any

from load.helpers import blob_json, latest_versions, tree_item
from models import Equipe, Pacote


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
                )
            )
    return pacotes
