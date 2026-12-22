import json

import pytest

from load import helpers
from load.github_write import BlobRef
from load.mutations import (
    AppError,
    create_rule,
    delete_rule,
    rename_rule,
    save_rule,
)
from load.notas import sanitizar_notas
from models import Usuario


def _blob(path: str, sha: str, payload: object) -> dict:
    helpers.remember_blob(sha, payload)
    return {
        'path': path,
        'type': 'blob',
        'sha': sha,
        'url': f'https://api.github.com/repos/org/repo/git/blobs/{sha}',
    }


def _pasta(path: str) -> dict:
    return {'path': path, 'type': 'tree', 'sha': 'tree', 'url': ''}


def _membro() -> Usuario:
    return Usuario(
        id='2',
        nome='Bia',
        email='bia@example.com',
        login='bia',
        equipes=['DCAF'],
        admin=False,
    )


def _mock_commit(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    calls: list[dict] = []

    def fake(files, message, author_name, author_email):
        calls.append({
            'files': files,
            'message': message,
            'author_name': author_name,
            'author_email': author_email,
        })
        blobs = {}
        for path, content in files.items():
            if content is None:
                continue
            if isinstance(content, BlobRef):
                blobs[path] = content.sha
            else:
                blobs[path] = f'novo:{path}'
        return {'blobs': blobs, 'commit': {'sha': 'abc'}}

    monkeypatch.setattr('load.mutations.commit_files', fake)
    monkeypatch.setattr('load.mutations.create_tag', lambda *_args: None)
    return calls


def _reset() -> None:
    helpers._blob_cache.clear()
    helpers._tag_records = []


def _arvore(*blobs: dict, meta: dict | None = None) -> list[dict]:
    documento = {
        'etiqueta_cor': {'Azul': '#0000FF'},
        'etiqueta_regra': {'outra': 'Azul'},
        'descricao_regra': {'regra': 'texto antigo'},
        'notas_regra': {
            'regra': '<p>Art. 198 da Constituição.</p>',
        },
    }
    if meta is not None:
        documento = meta
    return [
        _blob(
            'rules/_meta.json',
            'cat',
            {'DCAF': {'nome': 'DCAF', 'descricao': '', 'status': 'ativo'}},
        ),
        _blob(
            'rules/DCAF/_meta.json',
            'tm',
            {
                'pacote': {
                    'nome': 'relatorios',
                    'descricao': '',
                    'status': 'ativo',
                }
            },
        ),
        _blob('rules/DCAF/pacote/_meta.json', 'pm', documento),
        _blob('rules/DCAF/pacote/changelog.json', 'cl', []),
        *blobs,
        _pasta('rules/DCAF/pacote'),
    ]


def test_sanitizar_notas_mantem_formatacao():
    html = sanitizar_notas(
        '<p>Base <strong>legal</strong> e '
        '<em>contexto</em> <u>citado</u> '
        '<mark class="hl-azul">ASPS</mark>.</p>'
    )
    assert '<strong>legal</strong>' in html
    assert '<em>contexto</em>' in html
    assert '<u>citado</u>' in html
    assert '<mark class="hl-azul">ASPS</mark>' in html


def test_sanitizar_notas_converte_estilo_do_editor():
    html = sanitizar_notas(
        '<span style="font-weight: bold">lei</span> '
        '<span style="background-color: rgb(255, 224, 138)">mínimo</span>'
    )
    assert html == (
        '<strong>lei</strong> <mark class="hl-amarelo">mínimo</mark>'
    )


def test_sanitizar_notas_remove_script_e_atributos():
    html = sanitizar_notas(
        '<p onclick="alert(1)">ok</p>'
        '<script>alert(1)</script>'
        '<a href="javascript:alert(1)">link</a>'
        '<img src=x onerror=alert(1)>'
    )
    assert html == '<p>ok</p>link'
    assert 'script' not in html
    assert 'onclick' not in html
    assert 'javascript' not in html


def test_criar_regra_grava_notas_no_meta(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    create_rule(
        _arvore(),
        _membro(),
        'DCAF',
        'pacote',
        'nova',
        {'nodes': []},
        'motivo',
        None,
        '',
        '<p>Explica o <strong>mínimo</strong>.</p>',
    )
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['notas_regra']['nova'] == (
        '<p>Explica o <strong>mínimo</strong>.</p>'
    )
    assert meta['notas_regra']['regra'] == '<p>Art. 198 da Constituição.</p>'
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}


def test_salvar_regra_atualiza_e_limpa_notas(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    save_rule(
        tree,
        _membro(),
        'DCAF',
        'pacote',
        'regra',
        {'nodes': [{'id': '1'}]},
        'ajuste',
        False,
        None,
        None,
        '<p>Texto <em>novo</em>.</p>',
    )
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['notas_regra']['regra'] == '<p>Texto <em>novo</em>.</p>'
    assert meta['descricao_regra']['regra'] == 'texto antigo'
    save_rule(
        tree,
        _membro(),
        'DCAF',
        'pacote',
        'regra',
        {'nodes': []},
        'limpa',
        False,
        None,
        None,
        '',
    )
    meta = json.loads(calls[1]['files']['rules/DCAF/pacote/_meta.json'])
    assert 'regra' not in meta['notas_regra']
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}


def test_salvar_sem_notas_nao_mexe_no_meta(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    save_rule(
        tree,
        _membro(),
        'DCAF',
        'pacote',
        'regra',
        {'nodes': []},
        'so o grafo',
        False,
        None,
    )
    assert 'rules/DCAF/pacote/_meta.json' not in calls[0]['files']


def test_renomear_move_notas(monkeypatch: pytest.MonkeyPatch):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    rename_rule(tree, _membro(), 'DCAF', 'pacote', 'regra', 'nova_regra', None)
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['notas_regra'] == {
        'nova_regra': '<p>Art. 198 da Constituição.</p>'
    }


def test_excluir_remove_notas(monkeypatch: pytest.MonkeyPatch):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    delete_rule(tree, _membro(), 'DCAF', 'pacote', 'regra', 'saiu', None)
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['notas_regra'] == {}
    assert meta['descricao_regra'] == {}


def test_notas_longas_sao_recusadas(monkeypatch: pytest.MonkeyPatch):
    _reset()
    _mock_commit(monkeypatch)
    with pytest.raises(AppError) as erro:
        create_rule(
            _arvore(),
            _membro(),
            'DCAF',
            'pacote',
            'nova',
            {'nodes': []},
            'motivo',
            None,
            '',
            'x' * 20001,
        )
    assert erro.value.status == 400  # noqa: PLR2004
