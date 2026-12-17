from __future__ import annotations

import json
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import jwt

API = 'https://api.github.com'
_MARGEM_SEGUNDOS = 5 * 60
_JWT_VIDA = 9 * 60
_HTTP_ERRO = 400
_lock = threading.Lock()
_cache: dict[str, Any] = {'token': None, 'expira_em': 0.0}
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class CredencialAusente(Exception):
    pass


class TokenAppErro(Exception):
    pass


def get_github_token() -> str:
    """Devolve um installation token válido do GitHub App.

    Reusa o token em memória enquanto ainda faltam pelo menos 5 minutos
    para expirar. Caso contrário, assina um JWT com a chave do app e
    troca por um novo ``ghs_...``.
    """
    with _lock:
        guardado = _cache['token']
        expira_em = float(_cache['expira_em'])
        if (
            isinstance(guardado, str)
            and guardado
            and time.time() < expira_em - _MARGEM_SEGUNDOS
        ):
            return guardado
        token, expira_em = _pedir_installation_token()
        _cache['token'] = token
        _cache['expira_em'] = expira_em
        return token


def limpar_cache_token() -> None:
    with _lock:
        _cache['token'] = None
        _cache['expira_em'] = 0.0


def _pedir_installation_token() -> tuple[str, float]:
    app_id, installation_id, chave = _credenciais()
    agora = int(time.time())
    assertion = jwt.encode(
        {
            'iat': agora - 60,
            'exp': agora + _JWT_VIDA,
            'iss': app_id,
        },
        chave,
        algorithm='RS256',
    )
    url = f'{API}/app/installations/{installation_id}/access_tokens'
    requisicao = urllib.request.Request(
        url,
        data=b'{}',
        method='POST',
        headers={
            'Accept': 'application/vnd.github+json',
            'Authorization': f'Bearer {assertion}',
            'User-Agent': 'regras-orcam-app',
            'X-GitHub-Api-Version': '2022-11-28',
            'Content-Type': 'application/json',
        },
    )
    try:
        with _opener.open(requisicao, timeout=30) as resposta:
            bruto = resposta.read()
            status = resposta.status
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode(errors='replace')[:300]
        raise TokenAppErro(
            f'GitHub App recusou o installation token '
            f'({exc.code}): {detalhe}'
        ) from exc
    except urllib.error.URLError as exc:
        raise TokenAppErro(
            f'Falha de rede ao pedir installation token: {exc}'
        ) from exc
    if status >= _HTTP_ERRO:
        raise TokenAppErro(
            f'GitHub App recusou o installation token ({status}).'
        )
    payload = json.loads(bruto.decode() or '{}')
    token = payload.get('token')
    expires_at = payload.get('expires_at')
    if not isinstance(token, str) or not token:
        raise TokenAppErro('Resposta do GitHub App sem token.')
    if not isinstance(expires_at, str) or not expires_at:
        raise TokenAppErro('Resposta do GitHub App sem expires_at.')
    return token, _epoch_de_expires_at(expires_at)


def _epoch_de_expires_at(valor: str) -> float:
    normalizado = valor.replace('Z', '+00:00')
    momento = datetime.fromisoformat(normalizado)
    if momento.tzinfo is None:
        momento = momento.replace(tzinfo=timezone.utc)
    return momento.timestamp()


def _credenciais() -> tuple[str, str, str]:
    try:
        app_id = os.environ['GH_APP_ID'].strip()
        installation_id = os.environ['GH_APP_INSTALLATION_ID'].strip()
        chave_bruta = os.environ['GH_APP_PRIVATE_KEY'].strip()
    except KeyError as exc:
        raise CredencialAusente(
            'Configure GH_APP_ID, GH_APP_INSTALLATION_ID e '
            'GH_APP_PRIVATE_KEY.'
        ) from exc
    if not app_id or not installation_id or not chave_bruta:
        raise CredencialAusente(
            'Configure GH_APP_ID, GH_APP_INSTALLATION_ID e '
            'GH_APP_PRIVATE_KEY.'
        )
    return app_id, installation_id, _ler_chave_privada(chave_bruta)


def _ler_chave_privada(bruto: str) -> str:
    texto = bruto.strip().strip('"').strip("'")
    if '\\n' in texto:
        texto = texto.replace('\\n', '\n')
    if 'BEGIN' in texto and 'PRIVATE KEY' in texto:
        return texto if texto.endswith('\n') else f'{texto}\n'
    caminho = Path(texto)
    candidatos = [caminho]
    if not caminho.is_absolute():
        candidatos.append(Path(__file__).resolve().parent / caminho)
    for candidato in candidatos:
        try:
            if candidato.is_file():
                return candidato.read_text(encoding='utf-8')
        except OSError:
            continue
    raise CredencialAusente(
        'GH_APP_PRIVATE_KEY deve ser o caminho do .pem ou a chave PEM.'
    )
