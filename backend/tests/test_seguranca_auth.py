import json
import threading
import time

import pytest
from starlette.requests import Request
from starlette.responses import Response

import auth
import main
from load import helpers
from load.access import IdentidadeGithub
from load.helpers import GitHubError


def _credenciais(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('GH_ORGANIZATION', 'splor-mg')
    monkeypatch.setenv('GH_APP_CLIENT_ID', 'Iv1.abc')
    monkeypatch.setenv('GH_APP_CLIENT_SECRET', 'segredo')


def _pedido(cookies: str) -> Request:
    return Request({
        'type': 'http',
        'asgi': {'version': '3.0'},
        'http_version': '1.1',
        'method': 'POST',
        'scheme': 'http',
        'path': '/auth/logout',
        'raw_path': b'/auth/logout',
        'query_string': b'',
        'headers': [(b'cookie', cookies.encode())],
        'client': ('127.0.0.1', 123),
        'server': ('test', 80),
    })


def test_cookie_secure_quando_origem_e_https(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv('FRONTEND_ORIGIN', 'https://regras.example.com')
    assert main._cookie_secure() is True
    opcoes = main._opcoes_cookie()
    assert opcoes['secure'] is True
    assert opcoes['httponly'] is True
    assert opcoes['samesite'] == 'lax'
    assert opcoes['path'] == '/'


def test_cookie_sem_secure_quando_origem_e_http(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv('FRONTEND_ORIGIN', 'http://localhost:5173')
    assert main._cookie_secure() is False
    assert main._opcoes_cookie()['secure'] is False


def test_sessao_dura_8_horas_e_refresh_180_dias(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv('FRONTEND_ORIGIN', 'https://regras.example.com')
    resposta = Response()
    main._gravar_sessao(
        resposta,
        auth.TokensUsuario('ghu_access', 'ghr_refresh'),
    )
    cookies = resposta.headers.getlist('set-cookie')
    sessao = next(item for item in cookies if item.startswith('gh_session='))
    refresh = next(item for item in cookies if item.startswith('gh_refresh='))
    assert 'Max-Age=28800' in sessao
    assert 'Max-Age=15552000' in refresh
    assert 'Secure' in sessao
    assert 'HttpOnly' in sessao
    assert 'Secure' in refresh
    assert 'HttpOnly' in refresh


def test_logout_revoga_tokens_e_limpa_cache(
    monkeypatch: pytest.MonkeyPatch,
):
    revogados: list[str] = []
    monkeypatch.setattr(auth, 'revogar_token', revogados.append)
    ident = IdentidadeGithub('2', 'bia', 'Bia', False, (), 'Splor')
    with auth._lock:
        auth._cache['ghu_access'] = ident
    resposta = main.logout_github(
        _pedido('gh_session=ghu_access; gh_refresh=ghr_refresh')
    )
    assert resposta.status_code == 204  # noqa: PLR2004
    assert revogados == ['ghu_access', 'ghr_refresh']
    with auth._lock:
        assert 'ghu_access' not in auth._cache
    cookies = resposta.headers.getlist('set-cookie')
    juntos = ' '.join(cookies)
    assert 'gh_session=' in juntos
    assert 'gh_refresh=' in juntos


def test_revogar_token_aceita_404(monkeypatch: pytest.MonkeyPatch):
    _credenciais(monkeypatch)

    def fake_abrir(token, url, data=None, headers=None, method='GET'):
        assert method == 'DELETE'
        assert token is None
        return 404, {}, b''

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    auth.revogar_token('ghu_velho')


def test_revogar_token_falha_sem_corpo_do_github(
    monkeypatch: pytest.MonkeyPatch,
):
    _credenciais(monkeypatch)

    def fake_abrir(token, url, data=None, headers=None, method='GET'):
        return 500, {}, b'{"message":"secret-body"}'

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    with pytest.raises(GitHubError) as erro:
        auth.revogar_token('ghu_x')
    assert 'secret-body' not in str(erro.value)
    assert str(erro.value) == 'Falha ao revogar o token no GitHub.'


def test_login_nao_repete_corpo_de_erro_do_github(
    monkeypatch: pytest.MonkeyPatch,
):
    _credenciais(monkeypatch)

    def fake_abrir(token, url, data=None, headers=None):
        return 502, {}, b'{"error":"bad_verification_code","hint":"segredo"}'

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    with pytest.raises(GitHubError) as erro:
        auth.trocar_codigo('codigo')
    assert 'segredo' not in str(erro.value)
    assert 'bad_verification_code' not in str(erro.value)
    assert str(erro.value) == 'Falha ao concluir o login no GitHub.'


def test_consulta_github_nao_repete_corpo(
    monkeypatch: pytest.MonkeyPatch,
):
    def fake_abrir(token, url, data=None, headers=None):
        return 500, {}, b'{"message":"token leaked"}'

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    with pytest.raises(GitHubError) as erro:
        auth._json('ghu_x', '/user')
    assert 'token leaked' not in str(erro.value)
    assert str(erro.value) == 'Falha ao consultar o GitHub.'


def test_identidade_usa_cache_na_leitura(
    monkeypatch: pytest.MonkeyPatch,
):
    _credenciais(monkeypatch)
    chamadas: list[str] = []

    def fake_json(token, caminho):
        chamadas.append(caminho)
        if caminho == '/user':
            return {'id': 2, 'login': 'bia', 'name': 'Bia'}
        return {'name': 'Splor'}

    monkeypatch.setattr(auth, '_json', fake_json)
    monkeypatch.setattr(
        auth,
        '_filiacao',
        lambda token, org: {'role': 'member', 'state': 'active'},
    )
    monkeypatch.setattr(auth, '_ids_dos_times', lambda token, org: ())
    with auth._lock:
        auth._cache.clear()
    primeira = auth.identidade('ghu_cache')
    segunda = auth.identidade('ghu_cache')
    assert primeira is segunda
    assert chamadas == ['/user', '/orgs/splor-mg']


def test_identidade_sem_cache_consulta_de_novo(
    monkeypatch: pytest.MonkeyPatch,
):
    _credenciais(monkeypatch)
    chamadas: list[str] = []

    def fake_json(token, caminho):
        chamadas.append(caminho)
        if caminho == '/user':
            return {'id': 2, 'login': 'bia', 'name': 'Bia'}
        return {'name': 'Splor'}

    monkeypatch.setattr(auth, '_json', fake_json)
    monkeypatch.setattr(
        auth,
        '_filiacao',
        lambda token, org: {'role': 'member', 'state': 'active'},
    )
    monkeypatch.setattr(auth, '_ids_dos_times', lambda token, org: ())
    with auth._lock:
        auth._cache.clear()
    auth.identidade('ghu_write')
    auth.identidade('ghu_write', usar_cache=False)
    assert chamadas.count('/user') == 2  # noqa: PLR2004


def test_escrita_pede_identidade_sem_cache(
    monkeypatch: pytest.MonkeyPatch,
):
    visto: dict[str, object] = {}

    def fake_identidade(token, *, usar_cache=True):
        visto['token'] = token
        visto['usar_cache'] = usar_cache
        return IdentidadeGithub('2', 'bia', 'Bia', False, (), 'Splor')

    monkeypatch.setattr(auth, 'identidade', fake_identidade)
    token = main._token_ctx.set('ghu_write')
    try:
        main._identidade_sem_cache()
    finally:
        main._token_ctx.reset(token)
    assert visto == {'token': 'ghu_write', 'usar_cache': False}


def test_refresh_concorrente_reusa_o_mesmo_par(
    monkeypatch: pytest.MonkeyPatch,
):
    _credenciais(monkeypatch)
    with auth._refresh_guard:
        auth._refresh_pronto.clear()
        auth._refresh_travas.clear()
    chamadas = {'n': 0}
    trava = threading.Lock()

    def fake_renovar(refresh_token: str) -> auth.TokensUsuario:
        with trava:
            chamadas['n'] += 1
        time.sleep(0.05)
        return auth.TokensUsuario('ghu_novo', 'ghr_novo')

    monkeypatch.setattr(auth, 'renovar_tokens', fake_renovar)
    resultados: list[auth.TokensUsuario] = []

    def correr() -> None:
        resultados.append(auth.renovar_uma_vez('ghr_corrida'))

    fios = [threading.Thread(target=correr) for _ in range(2)]
    for fio in fios:
        fio.start()
    for fio in fios:
        fio.join()
    assert chamadas['n'] == 1
    assert len(resultados) == 2  # noqa: PLR2004
    assert resultados[0].access_token == 'ghu_novo'
    assert resultados[1].access_token == 'ghu_novo'
    assert resultados[0].refresh_token == 'ghr_novo'


def test_helpers_nao_repetem_corpo_do_github(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        helpers,
        '_github_headers',
        lambda: {'Authorization': 'Bearer x'},
    )
    monkeypatch.setattr(
        helpers,
        '_http_once',
        lambda *args, **kwargs: (500, b'{"message":"corpo secreto"}'),
    )
    with pytest.raises(GitHubError) as erro:
        helpers.github_request('https://api.github.com/repos/org/repo')
    assert 'corpo secreto' not in str(erro.value)
    assert '500' in str(erro.value)


def test_pedir_tokens_le_refresh(monkeypatch: pytest.MonkeyPatch):
    _credenciais(monkeypatch)

    def fake_abrir(token, url, data=None, headers=None):
        corpo = json.loads(data.decode())
        assert corpo['grant_type'] == 'refresh_token'
        return (
            200,
            {},
            json.dumps({
                'access_token': 'ghu_novo',
                'refresh_token': 'ghr_novo',
            }).encode(),
        )

    monkeypatch.setattr(auth, '_abrir', fake_abrir)
    tokens = auth.renovar_tokens('ghr_velho')
    assert tokens.access_token == 'ghu_novo'
