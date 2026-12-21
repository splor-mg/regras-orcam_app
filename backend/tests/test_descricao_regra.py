import json
import sys

import pytest

from config import Settings
from load import helpers
from load.github_write import BlobRef
from load.load_packages import link_zendt
from load.load_rules import load_package_rules, load_rules
from load.mutations import (
    AppError,
    create_rule,
    delete_rule,
    rename_rule,
    save_rule,
)
from models import Equipe, Pacote, Usuario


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


def _pacote() -> Pacote:
    return Pacote(
        id='pacote',
        nome='relatorios',
        descricao='',
        equipe=Equipe(id='DCAF', nome='DCAF', descricao='', ativa=True),
        ativa=True,
        latest_version='',
    )


def test_criar_regra_grava_descricao_no_meta(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore()
    create_rule(
        tree,
        _membro(),
        'DCAF',
        'pacote',
        'nova',
        {'nodes': []},
        'motivo',
        None,
        'calcula a receita',
    )
    files = calls[0]['files']
    meta = json.loads(files['rules/DCAF/pacote/_meta.json'])
    assert meta['descricao_regra'] == {
        'regra': 'texto antigo',
        'nova': 'calcula a receita',
    }
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}
    assert 'rules/DCAF/pacote/nova.json' in files


def test_criar_regra_sem_descricao_nao_regrava_meta(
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
        '   ',
    )
    assert 'rules/DCAF/pacote/_meta.json' not in calls[0]['files']


def test_salvar_regra_atualiza_e_limpa_descricao(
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
        'texto novo',
    )
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['descricao_regra']['regra'] == 'texto novo'
    assert meta['etiqueta_cor'] == {'Azul': '#0000FF'}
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
        '',
    )
    meta = json.loads(calls[1]['files']['rules/DCAF/pacote/_meta.json'])
    assert 'regra' not in meta['descricao_regra']
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}


def test_salvar_sem_descricao_nao_mexe_no_meta(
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


def test_renomear_move_descricao(monkeypatch: pytest.MonkeyPatch):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    rename_rule(tree, _membro(), 'DCAF', 'pacote', 'regra', 'nova_regra', None)
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['descricao_regra'] == {'nova_regra': 'texto antigo'}
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}


def test_excluir_remove_descricao(monkeypatch: pytest.MonkeyPatch):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    delete_rule(tree, _membro(), 'DCAF', 'pacote', 'regra', 'saiu', None)
    meta = json.loads(calls[0]['files']['rules/DCAF/pacote/_meta.json'])
    assert meta['descricao_regra'] == {}
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}


def test_descricao_longa_e_recusada(monkeypatch: pytest.MonkeyPatch):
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
            'x' * 501,
        )
    assert erro.value.status == 400  # noqa: PLR2004


def test_lista_de_regras_traz_descricao():
    _reset()
    tree = _arvore(_blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}))
    regras = load_rules(tree, [_pacote()])
    assert regras[0].nome == 'regra'
    assert regras[0].descricao == 'texto antigo'


def test_versao_antiga_le_descricao_do_meta(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    historico = [
        _pasta('rules/DCAF/pacote'),
        _blob(
            'rules/DCAF/pacote/_meta.json',
            'pm-old',
            {'descricao_regra': {'atual': 'daquela versao'}},
        ),
        _blob('rules/DCAF/pacote/atual.json', 'rj', {'nodes': []}),
    ]
    monkeypatch.setattr(
        sys.modules['load.load_rules'],
        'tree_at',
        lambda *_args: historico,
    )
    regras = load_package_rules(
        [],
        Pacote(
            id='pacote',
            nome='relatorios',
            descricao='',
            equipe=Equipe(id='DCAF', nome='DCAF', descricao='', ativa=True),
            ativa=True,
            latest_version='v1.0.00',
        ),
        'v1.0.00',
    )
    assert regras[0].descricao == 'daquela versao'


def test_link_zendt_aponta_a_pasta_do_pacote(monkeypatch: pytest.MonkeyPatch):
    modulo = sys.modules['load.load_packages']
    monkeypatch.setattr(modulo, 'cached_default_branch', lambda: 'main')
    monkeypatch.setattr(
        modulo,
        'get_settings',
        lambda: Settings(source_repo='splor-mg/regras'),
    )
    assert (
        link_zendt('eq1', 'pk1')
        == 'https://github.com/splor-mg/regras/tree/main/rules/eq1/pk1'
    )


def test_link_zendt_sem_branch_fica_vazio(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        sys.modules['load.load_packages'],
        'cached_default_branch',
        lambda: None,
    )
    assert link_zendt('eq1', 'pk1') == ''  # noqa: PLC1901
