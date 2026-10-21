import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from config import get_settings

_TAGS_PAGE = 100
GITHUB_API = 'https://api.github.com'


def _github_headers() -> dict[str, str]:
    token = get_settings().github_token
    return {
        'Accept': 'application/vnd.github+json',
        'Authorization': f'Bearer {token}',
        'User-Agent': 'regras-orcam-app',
        'X-GitHub-Api-Version': '2022-11-28',
    }


def github_json(url: str) -> Any:
    request = urllib.request.Request(url, headers=_github_headers())
    try:
        with urllib.request.urlopen(request) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode()
        raise RuntimeError(f'Falha ao ler {url}: {exc.code} {detail}') from exc


def blob_json(url: str) -> Any:
    blob = github_json(url)
    raw = base64.b64decode(blob['content']).decode()
    return json.loads(raw)


def tree_item(tree: list[dict[str, Any]], path: str) -> dict[str, Any] | None:
    return next((item for item in tree if item['path'] == path), None)


def _version_key(versao: str) -> tuple[int, ...] | None:
    if not versao.startswith('v'):
        return None
    partes = versao.removeprefix('v').split('.')
    if not partes or not all(parte.isdigit() for parte in partes):
        return None
    return tuple(int(parte) for parte in partes)


def _repo_api(tree: list[dict[str, Any]]) -> str:
    url = next(item['url'] for item in tree)
    _, _, resto = url.partition('/repos/')
    partes = resto.split('/')
    return f'{GITHUB_API}/repos/{partes[0]}/{partes[1]}'


def _iter_tags(tree: list[dict[str, Any]]):
    if not tree:
        return
    api = _repo_api(tree)
    page = 1
    while True:
        tags = github_json(f'{api}/tags?per_page={_TAGS_PAGE}&page={page}')
        yield from tags
        if len(tags) < _TAGS_PAGE:
            break
        page += 1


def versions_by_package(tree: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Versões de cada pacote, da mais nova para a mais antiga.

    A tag no Git é pacote/v1.2.3. Aqui a chave é o pacote e o valor é
    só o número, v1.2.3.
    """
    grupos: dict[str, list[tuple[tuple[int, ...], str]]] = {}
    for tag in _iter_tags(tree):
        nome, _, versao = tag['name'].partition('/')
        chave = _version_key(versao)
        if chave is None or not nome or not versao:
            continue
        grupos.setdefault(nome, []).append((chave, versao))
    return {
        nome: [versao for _, versao in sorted(itens, reverse=True)]
        for nome, itens in grupos.items()
    }


def latest_versions(tree: list[dict[str, Any]]) -> dict[str, str]:
    return {
        nome: versoes[0]
        for nome, versoes in versions_by_package(tree).items()
        if versoes
    }


def parse_tag(versao: str) -> tuple[str, str]:
    nome, _, numero = versao.partition('/')
    if not nome or _version_key(numero) is None:
        raise ValueError(
            f'Versão inválida: {versao}. Formato esperado: pacote/v1.2.3'
        )
    return nome, numero


def _commit_da_tag(api: str, tag: str) -> str:
    """Resolve pacote/v1.2.3 para o SHA do commit.

    A API de árvores não aceita tag com barra: relatorios/v1.2.3 vira
    dois segmentos e o GitHub responde 404.
    """
    refs = github_json(f'{api}/git/matching-refs/tags/{tag}')
    alvo = f'refs/tags/{tag}'
    ref = next((item for item in refs if item['ref'] == alvo), None)
    if ref is None:
        raise ValueError(f'Versão não encontrada: {tag}')
    objeto = ref['object']
    if objeto['type'] == 'commit':
        return objeto['sha']
    anotada = github_json(objeto['url'])
    return anotada['object']['sha']


def tree_at(tree: list[dict[str, Any]], ref: str) -> list[dict[str, Any]]:
    api = _repo_api(tree)
    sha = _commit_da_tag(api, ref) if '/' in ref else ref
    quoted = urllib.parse.quote(sha, safe='')
    url = f'{api}/git/trees/{quoted}?recursive=1'
    payload = github_json(url)
    if payload.get('truncated'):
        raise RuntimeError(f'Árvore de {ref} veio truncada.')
    return payload['tree']
