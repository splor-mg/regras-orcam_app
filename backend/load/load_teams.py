from typing import Any

from load.helpers import blob_json
from models import Equipe


def load_teams(tree: list[dict[str, Any]]) -> list[Equipe]:
    """Monta as equipes a partir das chaves de rules/_meta.json.

    A chave é o id da pasta. O nome visível fica no campo nome.
    """
    meta_item = next(
        (item for item in tree if item['path'] == 'rules/_meta.json'),
        None,
    )
    if meta_item is None:
        raise ValueError('Arquivo rules/_meta.json não encontrado')
    meta_data = blob_json(meta_item['url'])
    if not isinstance(meta_data, dict):
        raise ValueError('Arquivo rules/_meta.json inválido')

    equipes: list[Equipe] = []
    for team_id, info in meta_data.items():
        if (
            not isinstance(team_id, str)
            or not team_id
            or not isinstance(info, dict)
        ):
            continue
        equipes.append(
            Equipe(
                id=team_id,
                nome=str(info.get('nome') or ''),
                descricao=str(info.get('descricao') or ''),
                ativa=info.get('status') == 'ativo',
            )
        )
    return equipes
