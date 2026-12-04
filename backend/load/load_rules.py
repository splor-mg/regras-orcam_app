from typing import Any

from load.helpers import (
    GITHUB_API,
    blob_json,
    parse_tag,
    pasta_no_commit,
    tag_da_versao,
    tree_at,
    tree_item,
)
from load.load_tree import _owner_repo
from models import Pacote, Regra


def basename_of(nome: str) -> str:
    return nome.rsplit('/', 1)[-1]


def _rule_location(path: str) -> tuple[str, str, str] | None:
    if not path.endswith('.json'):
        return None
    if path.endswith('_meta.json') or path.endswith('/changelog.json'):
        return None
    prefix, _, rest = path.partition('/')
    equipe, _, rest = rest.partition('/')
    pacote, _, resto = rest.partition('/')
    if prefix != 'rules' or not equipe or not pacote or not resto:
        return None
    nome = resto.removesuffix('.json')
    partes = nome.split('/')
    if not all(partes):
        return None
    return equipe, pacote, nome


def _rules_from_tree(
    tree: list[dict[str, Any]],
    pacotes: list[Pacote],
    pacote_nome: str | None = None,
) -> list[Regra]:
    por_chave = {
        (pacote.equipe.id, pacote.id): pacote for pacote in pacotes
    }
    inativos: dict[str, set[str]] = {}
    regras: list[Regra] = []
    for item in tree:
        if item['type'] != 'blob':
            continue
        local = _rule_location(item['path'])
        if local is None:
            continue
        equipe_id, package_id, nome = local
        if pacote_nome is not None and package_id != pacote_nome:
            continue
        pacote = por_chave.get((equipe_id, package_id))
        if pacote is None:
            continue
        meta_path = f'rules/{equipe_id}/{package_id}/_meta.json'
        if meta_path not in inativos:
            meta_item = tree_item(tree, meta_path)
            if meta_item is None:
                inativos[meta_path] = set()
            else:
                dados = blob_json(meta_item['url'])
                inativos[meta_path] = set(dados.get('inativo', []))
        regras.append(
            Regra(
                nome=nome,
                pacote=pacote,
                ativa=nome not in inativos[meta_path],
                sha=item['sha'],
            )
        )
    return regras


def load_rules(
    tree: list[dict[str, Any]], pacotes: list[Pacote]
) -> list[Regra]:
    """Cria todas as regras da versão mais recente, ativas e inativas."""
    return _rules_from_tree(tree, pacotes)


def _rules_na_pasta(
    historico: list[dict[str, Any]], pacote: Pacote, pasta: str
) -> list[Regra]:
    """Regras de uma pasta histórica, presas ao pacote com o nome atual."""
    meta_item = tree_item(historico, f'{pasta}/_meta.json')
    inativos: set[str] = set()
    if meta_item is not None:
        dados = blob_json(meta_item['url'])
        if isinstance(dados, dict):
            inativos = {str(item) for item in dados.get('inativo', [])}
    prefixo = pasta + '/'
    regras: list[Regra] = []
    for item in historico:
        if item.get('type') != 'blob':
            continue
        path = str(item.get('path') or '')
        if not path.startswith(prefixo) or not path.endswith('.json'):
            continue
        if path.endswith('/_meta.json') or path.endswith('/changelog.json'):
            continue
        nome = path[len(prefixo) :].removesuffix('.json')
        regras.append(
            Regra(
                nome=nome,
                pacote=pacote,
                ativa=nome not in inativos,
                sha=item['sha'],
            )
        )
    return regras


def load_package_rules(
    tree: list[dict[str, Any]], pacote: Pacote, versao: str
) -> list[Regra]:
    """Carrega só as regras de um pacote na versão pedida.

    versao é o número da tag, no formato v1.2.3. Ao sair da tela e
    entrar de novo, a visualização volta para o resultado de load_rules.
    O nome da regra é o caminho relativo no pacote, incluindo subpastas.
    A tag e a pasta usam o id da equipe e o id do pacote.
    """
    tag = tag_da_versao(pacote.id, versao)
    parse_tag(tag)
    historico = tree_at(tree, tag)
    pasta = pasta_no_commit(historico, pacote.equipe.id, pacote.id)
    if pasta is None:
        raise ValueError(f'Pacote {pacote.nome} ausente em {versao}')
    return _rules_na_pasta(historico, pacote, pasta)


def load_jdm_from_git(repo_url: str, regra: Regra) -> dict[str, Any]:
    owner, repo = _owner_repo(repo_url)
    url = f'{GITHUB_API}/repos/{owner}/{repo}/git/blobs/{regra.sha}'
    return blob_json(url)
