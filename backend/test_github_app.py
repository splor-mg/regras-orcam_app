from __future__ import annotations

import json
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

import github_app
from load import helpers


def _chave_pem() -> str:
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return chave.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()


@contextmanager
def _resposta(token: str, minutos: int = 60):
    expira = datetime.now(timezone.utc) + timedelta(minutes=minutos)
    corpo = json.dumps({
        'token': token,
        'expires_at': expira.strftime('%Y-%m-%dT%H:%M:%SZ'),
    }).encode()
    yield SimpleNamespace(status=201, read=lambda: corpo)


def _preparar_env(monkeypatch, tmp_path: Path, pem_texto: str | None = None):
    github_app.limpar_cache_token()
    pem = tmp_path / 'app.pem'
    texto = pem_texto if pem_texto is not None else _chave_pem()
    pem.write_text(texto, encoding='utf-8')
    monkeypatch.setenv('GH_APP_ID', '12345')
    monkeypatch.setenv('GH_APP_INSTALLATION_ID', '67890')
    monkeypatch.setenv('GH_APP_PRIVATE_KEY', str(pem))
    return texto


def test_get_github_token_usa_cache_com_margem(monkeypatch, tmp_path: Path):
    _preparar_env(monkeypatch, tmp_path)
    pedidos: list[str] = []

    def fake_urlopen(requisicao, timeout=30):
        pedidos.append(requisicao.full_url)
        return _resposta(f'ghs_cache_{len(pedidos)}')

    monkeypatch.setattr(github_app._opener, 'open', fake_urlopen)

    primeiro = github_app.get_github_token()
    segundo = github_app.get_github_token()
    assert primeiro == 'ghs_cache_1'
    assert segundo == 'ghs_cache_1'
    assert len(pedidos) == 1


def test_get_github_token_renova_perto_de_expirar(monkeypatch, tmp_path: Path):
    _preparar_env(monkeypatch, tmp_path)
    fila = [
        _resposta('ghs_velho', minutos=3),
        _resposta('ghs_novo', minutos=60),
    ]

    def fake_urlopen(requisicao, timeout=30):
        return fila.pop(0)

    monkeypatch.setattr(github_app._opener, 'open', fake_urlopen)

    assert github_app.get_github_token() == 'ghs_velho'
    assert github_app.get_github_token() == 'ghs_novo'


def test_jwt_usa_app_id_e_rs256(monkeypatch, tmp_path: Path):
    _preparar_env(monkeypatch, tmp_path)
    monkeypatch.setenv('GH_APP_ID', '4242')
    monkeypatch.setenv('GH_APP_INSTALLATION_ID', '99')
    visto: dict[str, str] = {}

    def fake_urlopen(requisicao, timeout=30):
        auth = requisicao.get_header('Authorization')
        assert auth.startswith('Bearer ')
        assertion = auth.removeprefix('Bearer ')
        payload = jwt.decode(
            assertion,
            options={
                'verify_signature': False,
                'verify_exp': False,
            },
            algorithms=['RS256'],
        )
        visto['iss'] = str(payload['iss'])
        visto['url'] = requisicao.full_url
        return _resposta('ghs_ok')

    monkeypatch.setattr(github_app._opener, 'open', fake_urlopen)
    assert github_app.get_github_token() == 'ghs_ok'
    assert visto['iss'] == '4242'
    assert visto['url'].endswith('/app/installations/99/access_tokens')


def test_headers_usam_get_github_token(monkeypatch):
    monkeypatch.setattr(helpers, 'get_github_token', lambda: 'ghs_header')
    cabecalhos = helpers._github_headers()
    assert cabecalhos['Authorization'] == 'Bearer ghs_header'


def test_ler_chave_com_escaped_n(monkeypatch):
    github_app.limpar_cache_token()
    pem = _chave_pem().replace('\n', '\\n')
    monkeypatch.setenv('GH_APP_ID', '1')
    monkeypatch.setenv('GH_APP_INSTALLATION_ID', '2')
    monkeypatch.setenv('GH_APP_PRIVATE_KEY', pem)
    monkeypatch.setattr(
        github_app._opener,
        'open',
        lambda *a, **k: _resposta('ghs_pem'),
    )
    assert github_app.get_github_token() == 'ghs_pem'


def test_epoch_de_expires_at_com_z():
    momento = datetime(2030, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    valor = momento.strftime('%Y-%m-%dT%H:%M:%SZ')
    assert github_app._epoch_de_expires_at(valor) == momento.timestamp()
    assert github_app._epoch_de_expires_at(valor) > time.time()
