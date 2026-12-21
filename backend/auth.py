from __future__ import annotations

import base64
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from cachetools import TTLCache

from load.access import IdentidadeGithub, TimeGithub, rotulo_do_time
from load.helpers import GitHubError

API = 'https://api.github.com'
_CACHE_TTL = 60
_PAGINAS = 20
_HTTP_ERRO = 400
_HTTP_SESSAO = 401
_HTTP_PROIBIDO = 403
_HTTP_AUSENTE = 404
_cache: TTLCache[str, IdentidadeGithub] = TTLCache(maxsize=200, ttl=_CACHE_TTL)
_lock = threading.Lock()
_REFRESH_REUSO_S = 60.0
_refresh_guard = threading.Lock()
_refresh_travas: dict[str, threading.Lock] = {}
_refresh_pronto: dict[str, tuple['TokensUsuario', float]] = {}
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class SessaoInvalida(Exception):
    pass


class ForaDaOrganizacao(Exception):
    pass


class ConfigAusente(Exception):
    pass


class PermissaoAppAusente(Exception):
    """O GitHub App não tem permissão de organização para ler membros."""


@dataclass(frozen=True)
class TokensUsuario:
    access_token: str
    refresh_token: str | None = None


def origem_frontend() -> str:
    bruto = os.environ.get('FRONTEND_ORIGIN', 'http://localhost:5173')
    return bruto.rstrip('/')


def redirect_uri() -> str:
    return f'{origem_frontend()}/api/auth/callback'


def login_da_organizacao() -> str:
    try:
        bruto = os.environ['GH_ORGANIZATION'].strip()
    except KeyError as exc:
        raise ConfigAusente(
            'Configure GH_ORGANIZATION, GH_APP_CLIENT_ID e '
            'GH_APP_CLIENT_SECRET.'
        ) from exc
    if 'github.com/' in bruto:
        bruto = bruto.split('github.com/', 1)[1]
    login = bruto.strip('/')
    if not login or '/' in login:
        raise ConfigAusente('GH_ORGANIZATION deve ser o login da organização.')
    return login


def _credenciais() -> tuple[str, str, str]:
    org = login_da_organizacao()
    try:
        client_id = os.environ['GH_APP_CLIENT_ID'].strip()
        client_secret = os.environ['GH_APP_CLIENT_SECRET'].strip()
    except KeyError as exc:
        raise ConfigAusente(
            'Configure GH_ORGANIZATION, GH_APP_CLIENT_ID e '
            'GH_APP_CLIENT_SECRET.'
        ) from exc
    if not client_id or not client_secret:
        raise ConfigAusente(
            'Configure GH_ORGANIZATION, GH_APP_CLIENT_ID e '
            'GH_APP_CLIENT_SECRET.'
        )
    return client_id, client_secret, org


def url_de_login(state: str) -> str:
    """URL de autorização do GitHub App (fluxo web do próprio App).

    As permissões vêm do cadastro do App. ``offline_access`` pede access
    token com expiração e refresh token.
    """
    client_id, _, _ = _credenciais()
    query = urllib.parse.urlencode({
        'client_id': client_id,
        'redirect_uri': redirect_uri(),
        'scope': 'offline_access',
        'state': state,
        'allow_signup': 'false',
    })
    return f'https://github.com/login/oauth/authorize?{query}'


def trocar_codigo(code: str) -> TokensUsuario:
    client_id, client_secret, _ = _credenciais()
    return _pedir_tokens({
        'client_id': client_id,
        'client_secret': client_secret,
        'code': code,
        'redirect_uri': redirect_uri(),
    })


def renovar_tokens(refresh_token: str) -> TokensUsuario:
    client_id, client_secret, _ = _credenciais()
    return _pedir_tokens({
        'client_id': client_id,
        'client_secret': client_secret,
        'grant_type': 'refresh_token',
        'refresh_token': refresh_token,
    })


def _trava_do_refresh(refresh_token: str) -> threading.Lock:
    with _refresh_guard:
        trava = _refresh_travas.get(refresh_token)
        if trava is None:
            trava = threading.Lock()
            _refresh_travas[refresh_token] = trava
        return trava


def _tokens_reusaveis(refresh_token: str) -> TokensUsuario | None:
    with _refresh_guard:
        guardado = _refresh_pronto.get(refresh_token)
    if guardado is None:
        return None
    tokens, ate = guardado
    if ate <= time.monotonic():
        return None
    return tokens


def renovar_uma_vez(refresh_token: str) -> TokensUsuario:
    """Um refresh em voo por valor de refresh token.

    A aba que perde a corrida reusa o par novo. Sem isso, o GitHub
    recusa o refresh já girado e a resposta apaga a sessão da outra aba.
    """
    trava = _trava_do_refresh(refresh_token)
    with trava:
        pronto = _tokens_reusaveis(refresh_token)
        if pronto is not None:
            return pronto
        try:
            tokens = renovar_tokens(refresh_token)
        except SessaoInvalida:
            pronto = _tokens_reusaveis(refresh_token)
            if pronto is not None:
                return pronto
            raise
        agora = time.monotonic()
        with _refresh_guard:
            _refresh_pronto[refresh_token] = (
                tokens,
                agora + _REFRESH_REUSO_S,
            )
            vencidos = [
                chave
                for chave, (_tokens, ate) in _refresh_pronto.items()
                if ate <= agora
            ]
            for chave in vencidos:
                _refresh_pronto.pop(chave, None)
        return tokens


def revogar_token(access_token: str) -> None:
    """Revoga um access ou refresh token do OAuth. 404 é token já ausente."""
    client_id, client_secret, _ = _credenciais()
    caminho = urllib.parse.quote(client_id, safe='')
    url = f'https://api.github.com/applications/{caminho}/token'
    corpo = json.dumps({'access_token': access_token}).encode()
    credencial = base64.b64encode(
        f'{client_id}:{client_secret}'.encode()
    ).decode()
    status, _, _ = _abrir(
        None,
        url,
        data=corpo,
        headers={
            'Authorization': f'Basic {credencial}',
            'Content-Type': 'application/json',
        },
        method='DELETE',
    )
    if status == _HTTP_AUSENTE or status < _HTTP_ERRO:
        return
    raise GitHubError(status, 'Falha ao revogar o token no GitHub.')


def _pedir_tokens(corpo: dict[str, str]) -> TokensUsuario:
    body = json.dumps(corpo).encode()
    status, _, raw = _abrir(
        None,
        'https://github.com/login/oauth/access_token',
        data=body,
        headers={'Content-Type': 'application/json'},
    )
    if status >= _HTTP_ERRO:
        raise GitHubError(status, 'Falha ao concluir o login no GitHub.')
    payload = json.loads(raw.decode() or '{}')
    if payload.get('error'):
        raise SessaoInvalida()
    token = payload.get('access_token')
    if not isinstance(token, str) or not token:
        raise GitHubError(401, 'O GitHub não devolveu um token de acesso.')
    refresh = payload.get('refresh_token')
    if not isinstance(refresh, str) or not refresh:
        refresh = None
    return TokensUsuario(access_token=token, refresh_token=refresh)


def identidade(token: str, *, usar_cache: bool = True) -> IdentidadeGithub:
    if usar_cache:
        with _lock:
            guardada = _cache.get(token)
        if guardada is not None:
            return guardada
    _, _, org = _credenciais()
    perfil = _json(token, '/user')
    filiacao = _filiacao(token, org)
    org_info = _json(token, f'/orgs/{urllib.parse.quote(org)}')
    ident = IdentidadeGithub(
        id=str(perfil.get('id') or ''),
        login=str(perfil.get('login') or ''),
        nome=str(perfil.get('name') or '').strip(),
        admin=filiacao.get('role') == 'admin',
        team_ids=_ids_dos_times(token, org),
        org_nome=str(org_info.get('name') or '').strip() or org,
    )
    with _lock:
        _cache[token] = ident
    return ident


def times_da_organizacao(token: str) -> list[TimeGithub]:
    org = login_da_organizacao()
    caminho = f'/orgs/{urllib.parse.quote(org)}/teams?per_page=100'
    brutos = _paginas(token, caminho)
    times: list[TimeGithub] = []
    for item in brutos:
        if not isinstance(item, dict) or item.get('id') is None:
            continue
        times.append(
            TimeGithub(id=int(item['id']), rotulo=rotulo_do_time(item))
        )
    times.sort(key=lambda item: item.rotulo.casefold())
    return times


def _filiacao(token: str, org: str) -> dict[str, Any]:
    caminho = f'/user/memberships/orgs/{urllib.parse.quote(org)}'
    status, _, raw = _abrir(token, f'{API}{caminho}')
    if status == _HTTP_SESSAO:
        raise SessaoInvalida()
    detalhe = raw.decode(errors='replace')
    if status == _HTTP_PROIBIDO and _falta_permissao_membros(detalhe):
        raise PermissaoAppAusente()
    if status in {_HTTP_PROIBIDO, _HTTP_AUSENTE}:
        raise ForaDaOrganizacao()
    if status >= _HTTP_ERRO:
        raise GitHubError(
            status, 'Falha ao consultar a organização no GitHub.'
        )
    payload = json.loads(detalhe or '{}')
    if not isinstance(payload, dict) or payload.get('state') != 'active':
        raise ForaDaOrganizacao()
    return payload


def _falta_permissao_membros(detalhe: str) -> bool:
    texto = detalhe.casefold()
    return (
        'resource not accessible by integration' in texto
        or 'must have admin rights' in texto
        or 'organization permission' in texto
        or '"members"' in texto
    )


def _ids_dos_times(token: str, org: str) -> tuple[int, ...]:
    ids: list[int] = []
    for item in _paginas(token, '/user/teams?per_page=100'):
        if not isinstance(item, dict) or item.get('id') is None:
            continue
        organizacao = item.get('organization') or {}
        login = ''
        if isinstance(organizacao, dict):
            login = str(organizacao.get('login') or '')
        if login.casefold() != org.casefold():
            continue
        ids.append(int(item['id']))
    return tuple(ids)


def _json(token: str, caminho: str) -> dict[str, Any]:
    status, _, raw = _abrir(token, f'{API}{caminho}')
    if status == _HTTP_SESSAO:
        raise SessaoInvalida()
    if status >= _HTTP_ERRO:
        raise GitHubError(status, 'Falha ao consultar o GitHub.')
    payload = json.loads(raw.decode() or '{}')
    if not isinstance(payload, dict):
        raise GitHubError(502, 'Resposta inesperada do GitHub.')
    return payload


def _paginas(token: str, caminho: str) -> list[Any]:
    itens: list[Any] = []
    url: str | None = f'{API}{caminho}'
    for _ in range(_PAGINAS):
        if not url:
            break
        status, headers, raw = _abrir(token, url)
        if status == _HTTP_SESSAO:
            raise SessaoInvalida()
        if status >= _HTTP_ERRO:
            raise GitHubError(status, 'Falha ao consultar o GitHub.')
        pagina = json.loads(raw.decode() or '[]')
        if not isinstance(pagina, list):
            raise GitHubError(502, 'Resposta inesperada do GitHub.')
        itens.extend(pagina)
        url = _proxima(headers.get('Link'))
    return itens


def _proxima(link: str | None) -> str | None:
    if not link:
        return None
    for parte in link.split(','):
        trecho, _, resto = parte.partition(';')
        if 'rel="next"' not in resto:
            continue
        url = trecho.strip().lstrip('<').rstrip('>')
        if url:
            return url
    return None


def _abrir(
    token: str | None,
    url: str,
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
    method: str | None = None,
) -> tuple[int, Any, bytes]:
    req_headers = {
        'User-Agent': 'regras-orcam-app',
        'Accept': 'application/json',
    }
    if token:
        req_headers['Authorization'] = f'Bearer {token}'
        req_headers['Accept'] = 'application/vnd.github+json'
        req_headers['X-GitHub-Api-Version'] = '2022-11-28'
    if headers:
        req_headers.update(headers)
    request = urllib.request.Request(
        url, data=data, headers=req_headers, method=method
    )
    try:
        with _opener.open(request, timeout=30) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GitHubError(504, 'Falha de rede ao consultar o GitHub.') from exc
