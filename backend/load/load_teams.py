from typing import Any

from load.helpers import blob_json
from models import Equipe


def _team_name(path: str) -> str | None:
    prefix, _, nome = path.partition('/')
    if prefix != 'rules' or not nome or '/' in nome:
        return None
    return nome


def load_teams(tree: list[dict[str, Any]]) -> list[Equipe]:
    """Separa da tree o que é equipe e cria os objetos Equipe."""
    meta_item = next(
        (item for item in tree if item['path'] == 'rules/_meta.json'),
        None,
    )
    if meta_item is None:
        raise ValueError('Arquivo rules/_meta.json não encontrado')
    meta_data = blob_json(meta_item['url'])

    equipes: list[Equipe] = []
    for item in tree:
        if item['type'] != 'tree':
            continue
        nome = _team_name(item['path'])
        if nome is None:
            continue
        try:
            info = meta_data[nome]
        except KeyError as exc:
            raise ValueError(
                f'Equipe {nome} ausente em rules/_meta.json'
            ) from exc
        equipes.append(
            Equipe(nome=nome, descricao=info['descricao'], ativa=info['status'] == 'ativo',)
        )
    return equipes
