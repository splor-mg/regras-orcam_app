from __future__ import annotations

import json
from urllib.parse import parse_qs, urlparse

import auth


def test_url_de_login_usa_offline_access(monkeypatch):
    monkeypatch.setenv('GH_ORGANIZATION', 'splor-mg')
    monkeypatch.setenv('GH_APP_CLIENT_ID', 'Iv1.abc')
    monkeypatch.setenv('GH_APP_CLIENT_SECRET', 'segredo')
    monkeypatch.setenv('FRONTEND_ORIGIN', 'http://localhost:5173')

    url = auth.url_de_login('estado-teste')
    partes = urlparse(url)
    query = parse_qs(partes.query)
    assert partes.scheme == 'https'
    assert partes.netloc == 'github.com'
    assert partes.path == '/login/oauth/authorize'
    assert query['client_id'] == ['Iv1.abc']
    assert query['scope'] == ['offline_access']
    assert query['state'] == ['estado-teste']
    assert query['allow_signup'] == ['false']
    assert query['redirect_uri'] == [
        'http://localhost:5173/api/auth/callback'
    ]


def test_trocar_codigo_le_refresh(monkeypatch):
    monkeypatch.setenv('GH_ORGANIZATION', 'splor-mg')
    monkeypatch.setenv('GH_APP_CLIENT_ID', 'Iv1.abc')
    monkeypatch.setenv('GH_APP_CLIENT_SECRET', 'segredo')

    def fake_abrir(token, url, data=None, headers=None):
        assert token is None
        assert url.endswith('/login/oauth/access_token')
        corpo = json.loads(data.decode())
        assert corpo['code'] == 'codigo'
        return 200, {}, json.dumps({
            'access_token': 'ghu_access',
            'refresh_token': 'ghr_refresh',
            'expires_in': 28800,
        }).encode()

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    tokens = auth.trocar_codigo('codigo')
    assert tokens.access_token == 'ghu_access'
    assert tokens.refresh_token == 'ghr_refresh'


def test_filiacao_detecta_permissao_do_app(monkeypatch):
    def fake_abrir(token, url, data=None, headers=None):
        return (
            403,
            {},
            b'{"message":"Resource not accessible by integration"}',
        )

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    try:
        auth._filiacao('ghu_x', 'splor-mg')
    except auth.PermissaoAppAusente:
        return
    raise AssertionError('esperava PermissaoAppAusente')


def test_renovar_tokens(monkeypatch):
    monkeypatch.setenv('GH_ORGANIZATION', 'splor-mg')
    monkeypatch.setenv('GH_APP_CLIENT_ID', 'Iv1.abc')
    monkeypatch.setenv('GH_APP_CLIENT_SECRET', 'segredo')

    def fake_abrir(token, url, data=None, headers=None):
        corpo = json.loads(data.decode())
        assert corpo['grant_type'] == 'refresh_token'
        assert corpo['refresh_token'] == 'ghr_velho'
        return 200, {}, json.dumps({
            'access_token': 'ghu_novo',
            'refresh_token': 'ghr_novo',
        }).encode()

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    tokens = auth.renovar_tokens('ghr_velho')
    assert tokens.access_token == 'ghu_novo'
    assert tokens.refresh_token == 'ghr_novo'
