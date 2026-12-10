import asyncio
import base64
import http.client
import json
import threading
import urllib.parse
from typing import Any

import aiohttp
from cachetools import TTLCache

from github_app import get_github_token

_TAGS_PAGE = 100
GITHUB_API = 'https://api.github.com'
GITHUB_HOST = 'api.github.com'
HEAD_VERSION = 'atual'
_HTTP_TIMEOUT = 30
_BLOB_PARALELO = 8

_blob_cache: TTLCache[str, Any] = TTLCache(maxsize=500, ttl=1800)
_blob_lock = threading.Lock()
_AUSENTE = object()
_tag_records: list[dict[str, Any]] | None = None
_http_local = threading.local()
_head_cache: dict[str, Any] = {'commit': None, 'branch': None}
_HTTP_ERROR = 400


class GitHubError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def remember_default_branch(name: str) -> None:
    _head_cache['branch'] = name


def cached_default_branch() -> str | None:
    return _head_cache['branch']


def remember_head(commit_sha: str, tree_sha: str) -> None:
    _head_cache['commit'] = {'sha': commit_sha, 'tree': {'sha': tree_sha}}


def cached_head() -> dict[str, Any] | None:
    return _head_cache['commit']


def clear_cached_head() -> None:
    _head_cache['commit'] = None


def _github_headers() -> dict[str, str]:
    token = get_github_token()
    return {
        'Accept': 'application/vnd.github+json',
        'Authorization': f'Bearer {token}',
        'User-Agent': 'regras-orcam-app',
        'X-GitHub-Api-Version': '2022-11-28',
        'Connection': 'keep-alive',
    }


def _http_connection(host: str) -> http.client.HTTPSConnection:
    conn = getattr(_http_local, 'conn', None)
    conn_host = getattr(_http_local, 'host', None)
    if conn is None or conn_host != host:
        _drop_http_connection()
        conn = http.client.HTTPSConnection(host, timeout=_HTTP_TIMEOUT)
        _http_local.conn = conn
        _http_local.host = host
    return conn


def _drop_http_connection() -> None:
    conn = getattr(_http_local, 'conn', None)
    _http_local.conn = None
    _http_local.host = None
    if conn is None:
        return
    try:
        conn.close()
    except Exception:
        pass


def _http_once(
    host: str,
    method: str,
    path: str,
    data: bytes | None,
    headers: dict[str, str],
) -> tuple[int, bytes]:
    conn = _http_connection(host)
    conn.request(method, path, body=data, headers=headers)
    response = conn.getresponse()
    return response.status, response.read()


def github_request(
    url: str,
    method: str = 'GET',
    body: Any | None = None,
) -> Any:
    parsed = urllib.parse.urlparse(url)
    host = parsed.hostname or GITHUB_HOST
    path = parsed.path or '/'
    if parsed.query:
        path = f'{path}?{parsed.query}'
    headers = _github_headers()
    data = None
    if body is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(body).encode()
    try:
        status, raw = _http_once(host, method, path, data, headers)
    except (http.client.HTTPException, OSError):
        _drop_http_connection()
        try:
            status, raw = _http_once(host, method, path, data, headers)
        except (http.client.HTTPException, OSError) as retry_exc:
            _drop_http_connection()
            raise GitHubError(
                504, f'Falha de rede ao chamar {method} {url}: {retry_exc}'
            ) from retry_exc
    if status >= _HTTP_ERROR:
        detail = raw.decode(errors='replace')
        raise GitHubError(
            status,
            f'Falha ao chamar {method} {url}: {status} {detail}',
        )
    if not raw:
        return None
    return json.loads(raw)


def github_json(url: str) -> Any:
    return github_request(url)


def _sha_from_blob_url(url: str) -> str:
    return url.rstrip('/').rsplit('/', 1)[-1]


def _ler_blob(sha: str) -> Any:
    with _blob_lock:
        return _blob_cache.get(sha, _AUSENTE)


def _gravar_blob(sha: str, payload: Any) -> None:
    with _blob_lock:
        _blob_cache[sha] = payload


def blob_json(url: str) -> Any:
    sha = _sha_from_blob_url(url)
    guardado = _ler_blob(sha)
    if guardado is not _AUSENTE:
        return guardado
    parsed = _json_do_blob(github_json(url))
    _gravar_blob(sha, parsed)
    return parsed


def remember_blob(sha: str, payload: Any) -> None:
    _gravar_blob(sha, payload)


def descartar_blob(sha: str) -> None:
    with _blob_lock:
        _blob_cache.pop(sha, None)


def _json_do_blob(blob: dict[str, Any]) -> Any:
    bruto = base64.b64decode(blob['content']).decode()
    return json.loads(bruto)


async def _baixar_blob_uma_vez(
    session: aiohttp.ClientSession, url: str
) -> Any:
    async with session.get(url) as response:
        raw = await response.read()
        if response.status >= _HTTP_ERROR:
            detail = raw.decode(errors='replace')
            raise GitHubError(
                response.status,
                f'Falha ao chamar GET {url}: {response.status} {detail}',
            )
        blob = json.loads(raw)
    if not isinstance(blob, dict) or 'content' not in blob:
        raise GitHubError(502, f'Resposta sem conteúdo ao chamar GET {url}')
    return _json_do_blob(blob)


async def _baixar_blob(
    session: aiohttp.ClientSession,
    sem: asyncio.Semaphore,
    sha: str,
    url: str,
) -> tuple[str, Any]:
    async with sem:
        erro: Exception | None = None
        for _ in range(2):
            try:
                return sha, await _baixar_blob_uma_vez(session, url)
            except GitHubError:
                raise
            except (aiohttp.ClientError, TimeoutError, OSError) as exc:
                erro = exc
        raise GitHubError(
            504, f'Falha de rede ao chamar GET {url}: {erro}'
        ) from erro


async def baixar_json_blobs(urls_por_sha: dict[str, str]) -> dict[str, Any]:
    """Busca vários blobs ao mesmo tempo. Cache não volta à rede."""
    prontos: dict[str, Any] = {}
    pendentes: dict[str, str] = {}
    with _blob_lock:
        for sha, url in urls_por_sha.items():
            guardado = _blob_cache.get(sha, _AUSENTE)
            if guardado is _AUSENTE:
                pendentes[sha] = url
            else:
                prontos[sha] = guardado
    if not pendentes:
        return prontos
    sem = asyncio.Semaphore(_BLOB_PARALELO)
    timeout = aiohttp.ClientTimeout(total=_HTTP_TIMEOUT)
    async with aiohttp.ClientSession(
        headers=_github_headers(),
        timeout=timeout,
        trust_env=False,
    ) as session:
        pares = await asyncio.gather(
            *(
                _baixar_blob(session, sem, sha, url)
                for sha, url in pendentes.items()
            )
        )
    with _blob_lock:
        for sha, payload in pares:
            _blob_cache[sha] = payload
            prontos[sha] = payload
    return prontos


def tree_item(tree: list[dict[str, Any]], path: str) -> dict[str, Any] | None:
    return next((item for item in tree if item['path'] == path), None)


def tree_json(tree: list[dict[str, Any]], path: str) -> Any | None:
    item = tree_item(tree, path)
    if item is None:
        return None
    return blob_json(item['url'])


def dumps_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2) + '\n'


def _version_key(versao: str) -> tuple[int, ...] | None:
    if not versao.startswith('v'):
        return None
    partes = versao.removeprefix('v').split('.')
    if not partes or not all(parte.isdigit() for parte in partes):
        return None
    return tuple(int(parte) for parte in partes)


def format_version(major: int, minor: int, patch: int) -> str:
    """Formato canônico: vX.Y.ZZ (patch com dois dígitos)."""
    return f'v{major}.{minor}.{patch:02d}'


def bump_version(latest: str | None, kind: str) -> str:
    """kind: major | minor | patch. Sem tag, major vira v1.0.00."""
    if latest:
        chave = _version_key(latest)
        if chave is None:
            raise ValueError(f'Versão inválida para incrementar: {latest}')
        partes = list(chave) + [0] * (3 - len(chave))
        x, y, z = partes[0], partes[1], partes[2]
    else:
        x, y, z = 0, 0, 0
    if kind == 'major':
        return format_version(x + 1, 0, 0)
    if kind == 'minor':
        return format_version(x, y + 1, 0)
    if kind == 'patch':
        return format_version(x, y, z + 1)
    raise ValueError(f'Tipo de versão inválido: {kind}')


def _repo_api(tree: list[dict[str, Any]]) -> str:
    url = next(item['url'] for item in tree)
    _, _, resto = url.partition('/repos/')
    partes = resto.split('/')
    return f'{GITHUB_API}/repos/{partes[0]}/{partes[1]}'


def _parse_package_tag(name: str) -> tuple[str, str] | None:
    nome, _, versao = name.partition('/')
    if _version_key(versao) is None or not nome or not versao:
        return None
    return nome, versao


def _iter_all_tags(tree: list[dict[str, Any]]):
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


def _ensure_tags(tree: list[dict[str, Any]]) -> list[dict[str, Any]]:
    global _tag_records
    if _tag_records is None:
        _tag_records = list(_iter_all_tags(tree))
    return _tag_records


def refresh_new_tags(tree: list[dict[str, Any]]) -> None:
    """Relê só a primeira página e incorpora tags que ainda não existiam."""
    global _tag_records
    if not tree:
        return
    records = _ensure_tags(tree)
    known = {item['name'] for item in records}
    api = _repo_api(tree)
    page = github_json(f'{api}/tags?per_page={_TAGS_PAGE}&page=1')
    novos = [item for item in page if item['name'] not in known]
    if novos:
        _tag_records = novos + records


def clear_tag_records() -> None:
    global _tag_records
    _tag_records = None


def remember_tag(name: str, sha: str) -> None:
    global _tag_records
    if _tag_records is None:
        _tag_records = []
    if any(item['name'] == name for item in _tag_records):
        return
    _tag_records.insert(
        0,
        {'name': name, 'commit': {'sha': sha}},
    )


def tag_da_versao(package: str, version: str) -> str:
    """A tag é o id do pacote mais a versão: {id}/vX.Y.ZZ."""
    return f'{package}/{version}'


def pasta_no_commit(
    historico: list[dict[str, Any]], team: str, package: str
) -> str | None:
    """Pasta rules/{equipe}/{pacote} naquele commit.

    Os dois segmentos são ids e não mudam quando o nome visível muda.
    """
    pasta = f'rules/{team}/{package}'
    caminhos = {str(item.get('path') or '') for item in historico}
    if pasta in caminhos:
        return pasta
    prefixo = pasta + '/'
    if any(caminho.startswith(prefixo) for caminho in caminhos):
        return pasta
    return None


def versions_by_package(tree: list[dict[str, Any]]) -> dict[str, list[str]]:
    """Versões de cada pacote, da mais nova para a mais antiga.

    A tag no Git é {id}/vX.Y.ZZ. A chave é o id do pacote e o valor é
    só o número, v1.2.3.
    """
    grupos: dict[str, dict[str, tuple[int, ...]]] = {}
    for tag in _ensure_tags(tree):
        parsed = _parse_package_tag(tag['name'])
        if parsed is None:
            continue
        nome, versao = parsed
        chave = _version_key(versao)
        if chave is None:
            continue
        grupos.setdefault(nome, {}).setdefault(versao, chave)
    return {
        nome: [
            versao
            for versao, _chave in sorted(
                destino.items(),
                key=lambda item: item[1],
                reverse=True,
            )
        ]
        for nome, destino in grupos.items()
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


def is_head_version(versao: str) -> bool:
    return versao == HEAD_VERSION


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
