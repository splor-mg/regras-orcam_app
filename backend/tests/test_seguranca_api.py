import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import auth
import main
from load.access import IdentidadeGithub
from models import Equipe, Pacote, Usuario

_EQUIPE = 'aaaaaaaaaaaaaaaa'
_PACOTE = 'bbbbbbbbbbbbbbbb'
_ORIGEM = 'http://localhost:5173'
_BACKEND = Path(__file__).resolve().parents[1]


def _ident() -> IdentidadeGithub:
    return IdentidadeGithub('2', 'bia', 'Bia', False, (10,), 'Splor')


def _usuario(*, equipes: list[str] | None = None) -> Usuario:
    return Usuario(
        id='2',
        nome='Bia',
        email='bia@example.com',
        login='bia',
        equipes=equipes if equipes is not None else ['OUTRA'],
        admin=False,
    )


def _catalogo() -> main.Catalogo:
    equipe = Equipe(
        id=_EQUIPE,
        nome='DCAF',
        descricao='',
        ativa=True,
    )
    pacote = Pacote(
        id=_PACOTE,
        nome='relatorios',
        descricao='',
        equipe=equipe,
        ativa=True,
        latest_version='atual',
    )
    return main.Catalogo(
        tree=[],
        equipes=[equipe],
        pacotes=[pacote],
        regras=[],
        versoes={_PACOTE: ['atual']},
        carregado_em=0.0,
        revisao=1,
    )


@pytest.fixture
def origem(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv('FRONTEND_ORIGIN', _ORIGEM)
    monkeypatch.setenv('GH_ORGANIZATION', 'splor-mg')
    monkeypatch.setenv('GH_APP_CLIENT_ID', 'Iv1.teste')
    monkeypatch.setenv('GH_APP_CLIENT_SECRET', 'segredo-teste')
    return _ORIGEM


@pytest.fixture
def cliente(monkeypatch: pytest.MonkeyPatch, origem: str):
    monkeypatch.setattr(main, '_sincronizar_head_externo', lambda: None)
    with TestClient(main.app) as client:
        yield client


@pytest.fixture
def sessao(monkeypatch: pytest.MonkeyPatch, cliente: TestClient):
    monkeypatch.setattr(
        main,
        '_carregar_identidade',
        lambda token: (_ident(), _usuario()),
    )
    monkeypatch.setattr(
        auth,
        'identidade',
        lambda token, usar_cache=True: _ident(),
    )
    monkeypatch.setattr(main, 'montar_usuario_atual', lambda ident: _usuario())
    dados = _catalogo()
    monkeypatch.setattr(main, 'catalogo', lambda: dados)
    monkeypatch.setattr(main, '_catalogo', dados)
    cliente.cookies.set(main.COOKIE_SESSAO, 'ghu_teste')
    return cliente


def _post(cliente: TestClient, caminho: str, origem: str, **kwargs):
    headers = {'Origin': origem, **kwargs.pop('headers', {})}
    return cliente.post(caminho, headers=headers, **kwargs)


def test_mutacao_sem_origem_e_recusada(cliente: TestClient, origem: str):
    resposta = cliente.post('/auth/logout')
    assert resposta.status_code == 403  # noqa: PLR2004
    assert resposta.json()['detail'] == 'Origem recusada.'


def test_mutacao_com_origem_estranha_e_recusada(
    cliente: TestClient, origem: str
):
    resposta = cliente.post(
        '/auth/logout',
        headers={'Origin': 'https://evil.example'},
    )
    assert resposta.status_code == 403  # noqa: PLR2004


def test_mutacao_aceita_referer_da_origem(
    cliente: TestClient, origem: str, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(auth, 'revogar_token', lambda token: None)
    resposta = cliente.post(
        '/auth/logout',
        headers={'Referer': f'{origem}/teams'},
    )
    assert resposta.status_code == 204  # noqa: PLR2004


def test_login_nao_exige_origem(cliente: TestClient, origem: str):
    resposta = cliente.get('/auth/login', follow_redirects=False)
    assert resposta.status_code == 302  # noqa: PLR2004


def test_get_nao_exige_origem(sessao: TestClient, origem: str):
    resposta = sessao.get('/teams')
    assert resposta.status_code == 200  # noqa: PLR2004


def test_api_envia_cache_control_no_store(sessao: TestClient, origem: str):
    resposta = sessao.get('/teams')
    assert resposta.headers['cache-control'] == 'no-store'


def test_sem_sessao_a_api_pede_login(cliente: TestClient, origem: str):
    resposta = cliente.get('/teams')
    assert resposta.status_code == 401  # noqa: PLR2004


def test_membro_de_outra_equipe_le_todos_os_pacotes(
    sessao: TestClient, origem: str
):
    equipes = sessao.get('/teams')
    assert equipes.status_code == 200  # noqa: PLR2004
    assert equipes.json()[0]['id'] == _EQUIPE
    pacotes = sessao.get(f'/teams/{_EQUIPE}')
    assert pacotes.status_code == 200  # noqa: PLR2004
    assert pacotes.json()[0]['id'] == _PACOTE


def test_escrita_recusa_id_que_nao_e_16_hex(sessao: TestClient, origem: str):
    resposta = _post(
        sessao,
        '/teams/DCAF/packages',
        origem,
        json={'nome': 'novo', 'descricao': ''},
    )
    assert resposta.status_code == 400  # noqa: PLR2004
    assert resposta.json()['detail'] == 'Identificador inválido.'


def test_criar_regra_recusa_nome_reservado(sessao: TestClient, origem: str):
    resposta = _post(
        sessao,
        f'/teams/{_EQUIPE}/{_PACOTE}/atual/rules',
        origem,
        json={
            'nome': '_meta',
            'jdm': {'nodes': []},
            'description': 'motivo',
        },
    )
    assert resposta.status_code == 400  # noqa: PLR2004


def test_salvar_regra_recusa_nome_reservado(sessao: TestClient, origem: str):
    resposta = sessao.put(
        f'/teams/{_EQUIPE}/{_PACOTE}/atual/rule',
        params={'name': 'changelog'},
        headers={'Origin': origem},
        json={'jdm': {'nodes': []}, 'description': 'motivo'},
    )
    assert resposta.status_code == 400  # noqa: PLR2004


def test_excluir_regra_recusa_nome_reservado(sessao: TestClient, origem: str):
    resposta = _post(
        sessao,
        f'/teams/{_EQUIPE}/{_PACOTE}/atual/rule/delete',
        origem,
        json={'nome': '_meta', 'description': 'motivo'},
    )
    assert resposta.status_code == 400  # noqa: PLR2004


def test_renomear_regra_recusa_nome_reservado(sessao: TestClient, origem: str):
    resposta = sessao.put(
        f'/teams/{_EQUIPE}/{_PACOTE}/atual/rule/name',
        params={'name': 'icms'},
        headers={'Origin': origem},
        json={'nome': '_meta'},
    )
    assert resposta.status_code == 400  # noqa: PLR2004


def test_atribuir_etiqueta_recusa_nome_reservado(
    sessao: TestClient, origem: str
):
    resposta = _post(
        sessao,
        f'/teams/{_EQUIPE}/{_PACOTE}/atual/etiquetas/assign',
        origem,
        json={'nome': '_meta', 'etiqueta': 'azul'},
    )
    assert resposta.status_code == 400  # noqa: PLR2004


def test_payload_com_campo_extra_e_recusado(sessao: TestClient, origem: str):
    resposta = _post(
        sessao,
        f'/teams/{_EQUIPE}/packages',
        origem,
        json={'nome': 'novo', 'descricao': '', 'admin': True},
    )
    assert resposta.status_code == 422  # noqa: PLR2004


def test_pdf_recusa_mais_de_40_regras_quando_ha_filtro(
    sessao: TestClient, origem: str
):
    regras = [('rule', f'r{i}') for i in range(41)]
    resposta = sessao.get(
        '/reports/pdf',
        params=[
            ('team', _EQUIPE),
            ('package', _PACOTE),
            ('version', 'atual'),
            *regras,
        ],
    )
    assert resposta.status_code == 422  # noqa: PLR2004
    assert '40' in resposta.json()['detail']


def test_pdf_do_pacote_inteiro_nao_aplica_teto_de_40(
    sessao: TestClient,
    origem: str,
    monkeypatch: pytest.MonkeyPatch,
):
    visto: dict[str, object] = {}

    def fake_alvo(team, package, version, rule):
        visto['rule'] = list(rule)
        raise HTTPException(status_code=418, detail='seguiu sem teto')

    monkeypatch.setattr(main, '_alvo_do_pdf', fake_alvo)
    resposta = sessao.get(
        '/reports/pdf',
        params={
            'team': _EQUIPE,
            'package': _PACOTE,
            'version': 'atual',
        },
    )
    assert resposta.status_code == 418  # noqa: PLR2004
    assert visto['rule'] == []


def test_pdf_serializa_geracoes_com_lock(
    sessao: TestClient,
    origem: str,
    monkeypatch: pytest.MonkeyPatch,
):
    ordem: list[str] = []

    def fake_alvo(team, package, version, rule):
        ordem.append('inicio')
        raise HTTPException(status_code=418, detail='parou')

    monkeypatch.setattr(main, '_alvo_do_pdf', fake_alvo)

    async def duas() -> None:
        await main._pdf_lock.acquire()
        try:
            tarefa = asyncio.create_task(
                main.get_report_pdf(_EQUIPE, _PACOTE, 'atual', [])
            )
            await asyncio.sleep(0.05)
            assert not tarefa.done()
            ordem.append('liberou')
        finally:
            main._pdf_lock.release()
        with pytest.raises(HTTPException):
            await tarefa
        assert ordem == ['liberou', 'inicio']

    asyncio.run(duas())


def _app_em(app_env: str) -> dict[str, str]:
    codigo = (
        'import main, json; '
        'print(json.dumps({'
        '"docs": main.app.docs_url, '
        '"redoc": main.app.redoc_url, '
        '"openapi": main.app.openapi_url, '
        '"origins": main.origins'
        '}))'
    )
    ambiente = os.environ.copy()
    ambiente['APP_ENV'] = app_env
    ambiente['FRONTEND_ORIGIN'] = 'https://regras.example.com'
    ambiente['SOURCE_REPO'] = 'org/repositorio-de-teste'
    saida = subprocess.check_output(
        [sys.executable, '-c', codigo],
        cwd=_BACKEND,
        env=ambiente,
        text=True,
    )
    return json.loads(saida)


def test_producao_desliga_docs_e_cors_local():
    dados = _app_em('production')
    assert dados['docs'] is None
    assert dados['redoc'] is None
    assert dados['openapi'] is None
    assert dados['origins'] == ['https://regras.example.com']


def test_desenvolvimento_mantem_docs_e_cors_local():
    dados = _app_em('development')
    assert dados['docs'] == '/docs'
    assert dados['redoc'] == '/redoc'
    assert dados['openapi'] == '/openapi.json'
    assert 'http://localhost:5173' in dados['origins']
    assert 'https://regras.example.com' in dados['origins']


def test_login_grava_cookie_httponly(cliente: TestClient, origem: str):
    resposta = cliente.get('/auth/login', follow_redirects=False)
    cookie = resposta.headers.get('set-cookie', '')
    assert 'gh_state=' in cookie
    assert 'HttpOnly' in cookie
    assert 'samesite=lax' in cookie.lower()
