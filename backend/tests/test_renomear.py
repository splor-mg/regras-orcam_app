import json
import sys

import pytest

from load import helpers
from load.github_write import BlobRef
from load.load_rules import load_package_rules
from load.mutations import (
    AppError,
    delete_rule,
    rename_rule,
    update_package,
    update_team,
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


def _admin() -> Usuario:
    return Usuario(
        id='7',
        nome='Ana',
        email='ana@example.com',
        login='ana',
        equipes=[],
        admin=True,
    )


def _membro() -> Usuario:
    return Usuario(
        id='2',
        nome='Bia',
        email='bia@example.com',
        login='bia',
        equipes=['DCAF'],
        admin=False,
    )


def _membro_de(team: str) -> Usuario:
    return Usuario(
        id='2',
        nome='Bia',
        email='bia@example.com',
        login='bia',
        equipes=[team],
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


def _equipe(
    nome: str = 'DCAF', descricao: str = '', status: str = 'ativo'
) -> dict:
    return {'nome': nome, 'descricao': descricao, 'status': status}


def _pacote_meta(
    nome: str = 'relatorios', descricao: str = '', status: str = 'ativo'
) -> dict:
    return {'nome': nome, 'descricao': descricao, 'status': status}


def test_renomear_equipe_so_altera_o_nome(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob(
            'rules/_meta.json',
            'cat',
            {
                'eq1': _equipe('DCAF', 'Fiscal'),
                'eq2': _equipe('OUTRA'),
            },
        ),
        _blob('rules/_acessos.json', 'acc', {'10': ['eq1', 'eq2']}),
        _blob('rules/eq1/_meta.json', 'tm', {'pk1': _pacote_meta()}),
        _blob('rules/eq1/pk1/regra.json', 'rj', {'nodes': []}),
        _pasta('rules/eq1'),
        _pasta('rules/eq1/pk1'),
    ]
    outcome = update_team(tree, _admin(), 'eq1', 'DCPPN', 'Fiscal')
    files = calls[0]['files']
    assert list(files) == ['rules/_meta.json']
    catalogo = json.loads(files['rules/_meta.json'])
    assert catalogo['eq1']['nome'] == 'DCPPN'
    assert catalogo['eq1']['descricao'] == 'Fiscal'
    assert catalogo['eq2']['nome'] == 'OUTRA'
    assert 'rules/_acessos.json' not in files
    assert outcome.entity_id == 'eq1'
    assert calls[0]['message'] == 'Renomear equipe DCAF para DCPPN'


def test_descricao_da_equipe_nao_mexe_no_nome(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob('rules/_meta.json', 'cat', {'eq1': _equipe('DCAF', 'antiga')}),
        _pasta('rules/eq1'),
        _blob('rules/eq1/_meta.json', 'tm', {}),
    ]
    update_team(tree, _admin(), 'eq1', 'DCAF', 'nova')
    dados = json.loads(calls[0]['files']['rules/_meta.json'])
    assert dados['eq1'] == _equipe('DCAF', 'nova')
    assert calls[0]['message'] == 'Atualizar descrição da equipe DCAF'


def test_nome_de_equipe_repetido_e_recusado():
    _reset()
    tree = [
        _blob(
            'rules/_meta.json',
            'cat',
            {'eq1': _equipe('DCAF'), 'eq2': _equipe('OUTRA')},
        ),
    ]
    with pytest.raises(AppError) as erro:
        update_team(tree, _admin(), 'eq1', 'OUTRA', '')
    assert erro.value.status == 409  # noqa: PLR2004


def test_renomear_pacote_so_altera_o_nome(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob('rules/_meta.json', 'cat', {'eq1': _equipe('DCAF')}),
        _blob(
            'rules/eq1/_meta.json',
            'tm',
            {'pk1': _pacote_meta('relatorios', 'contas')},
        ),
        _blob('rules/eq1/pk1/_meta.json', 'pm', {}),
        _blob('rules/eq1/pk1/regra.json', 'rj', {'nodes': []}),
        _pasta('rules/eq1'),
        _pasta('rules/eq1/pk1'),
    ]
    outcome = update_package(
        tree, _membro_de('eq1'), 'eq1', 'pk1', 'contas', 'contas'
    )
    files = calls[0]['files']
    assert list(files) == ['rules/eq1/_meta.json']
    meta = json.loads(files['rules/eq1/_meta.json'])
    assert meta['pk1']['nome'] == 'contas'
    assert meta['pk1']['descricao'] == 'contas'
    assert outcome.entity_id == 'pk1'
    assert 'rules/eq1/pk1/regra.json' not in files


def test_nome_de_pacote_repete_na_equipe_e_nao_em_outra(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    _mock_commit(monkeypatch)
    tree = [
        _blob(
            'rules/_meta.json',
            'cat',
            {'eq1': _equipe('DCAF'), 'eq2': _equipe('OUTRA')},
        ),
        _blob(
            'rules/eq1/_meta.json',
            'tm1',
            {
                'pk1': _pacote_meta('relatorios'),
                'pk2': _pacote_meta('contas'),
            },
        ),
        _blob(
            'rules/eq2/_meta.json',
            'tm2',
            {'pk3': _pacote_meta('contas')},
        ),
    ]
    with pytest.raises(AppError) as erro:
        update_package(tree, _membro_de('eq1'), 'eq1', 'pk1', 'contas', '')
    assert erro.value.status == 409  # noqa: PLR2004
    update_package(tree, _membro_de('eq2'), 'eq2', 'pk3', 'relatorios', 'd')


def test_versao_continua_no_id_do_pacote(monkeypatch):
    _reset()
    helpers._tag_records = [
        {'name': 'pk1/v1.0.00', 'commit': {'sha': 'c1'}},
        {'name': 'pk1/v1.1.00', 'commit': {'sha': 'c2'}},
    ]
    head = [
        _blob('rules/_meta.json', 'cat', {'eq1': _equipe('DCAF')}),
        _blob(
            'rules/eq1/_meta.json',
            'tm',
            {'pk1': _pacote_meta('contas', 'd')},
        ),
        _pasta('rules/eq1'),
        _pasta('rules/eq1/pk1'),
    ]
    versoes = helpers.versions_by_package(head)
    assert versoes['pk1'] == ['v1.1.00', 'v1.0.00']
    historico = [
        _pasta('rules/eq1/pk1'),
        _blob(
            'rules/eq1/pk1/_meta.json',
            'pm',
            {'etiqueta_cor': {}, 'etiqueta_regra': {}},
        ),
        _blob('rules/eq1/pk1/atual.json', 'rj', {'nodes': []}),
    ]
    monkeypatch.setattr(
        sys.modules['load.load_rules'],
        'tree_at',
        lambda *_args: historico,
    )
    pacote = Pacote(
        id='pk1',
        nome='contas',
        descricao='d',
        equipe=Equipe(id='eq1', nome='DCAF', descricao='', ativa=True),
        ativa=True,
        latest_version='v1.1.00',
    )
    regras = load_package_rules(head, pacote, 'v1.0.00')
    assert [regra.nome for regra in regras] == ['atual']
    assert regras[0].pacote.id == 'pk1'
    assert regras[0].ativa is True


def test_renomear_regra_publica_patch_e_atualiza_decision(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tags: list[str] = []
    monkeypatch.setattr(
        'load.mutations.create_tag', lambda tag, _sha: tags.append(tag)
    )
    outra = {
        'nodes': [
            {
                'type': 'decisionNode',
                'content': {'key': 'regra', 'passThrough': True},
            }
        ]
    }
    tree = [
        _blob(
            'rules/_meta.json',
            'cat',
            {'DCAF': {'descricao': '', 'status': 'ativo'}},
        ),
        _blob(
            'rules/DCAF/_meta.json',
            'tm',
            {'pacote': {'descricao': '', 'status': 'ativo'}},
        ),
        _blob(
            'rules/DCAF/pacote/_meta.json',
            'pm',
            {
                'etiqueta_cor': {'Azul': '#0000FF'},
                'etiqueta_regra': {'regra': 'Azul'},
            },
        ),
        _blob('rules/DCAF/pacote/changelog.json', 'cl', []),
        _blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}),
        _blob('rules/DCAF/pacote/outra.json', 'oj', outra),
        _pasta('rules/DCAF'),
        _pasta('rules/DCAF/pacote'),
    ]
    outcome = rename_rule(
        tree, _membro(), 'DCAF', 'pacote', 'regra', 'nova_regra', 'v1.0.00'
    )
    files = calls[0]['files']
    assert files['rules/DCAF/pacote/regra.json'] is None
    assert files['rules/DCAF/pacote/nova_regra.json'] == BlobRef('rj')
    outra_nova = json.loads(files['rules/DCAF/pacote/outra.json'])
    assert outra_nova['nodes'][0]['content']['key'] == 'nova_regra'
    assert outra['nodes'][0]['content']['key'] == 'regra'
    meta = json.loads(files['rules/DCAF/pacote/_meta.json'])
    assert meta['etiqueta_regra'] == {'nova_regra': 'Azul'}
    assert 'inativo' not in meta
    changelog = json.loads(files['rules/DCAF/pacote/changelog.json'])
    assert changelog[0]['type'] == 'Alteração de Nome'
    assert changelog[0]['target'] == 'nova_regra'
    assert changelog[0]['description'] == (
        'Alteração nome da regra de regra para nova_regra'
    )
    assert changelog[0]['version'] == 'v1.0.01'
    assert changelog[0]['author'] == 'Bia'
    assert outcome.new_tag == 'v1.0.01'
    assert tags == ['pacote/v1.0.01']


def _arvore_do_pacote(*blobs: dict) -> list[dict]:
    meta = {
        'etiqueta_cor': {},
        'etiqueta_regra': {},
    }
    return [
        _blob(
            'rules/_meta.json',
            'cat',
            {'DCAF': {'descricao': '', 'status': 'ativo'}},
        ),
        _blob(
            'rules/DCAF/_meta.json',
            'tm',
            {'pacote': {'descricao': '', 'status': 'ativo'}},
        ),
        _blob('rules/DCAF/pacote/_meta.json', 'pm', meta),
        _blob('rules/DCAF/pacote/changelog.json', 'cl', []),
        *blobs,
        _pasta('rules/DCAF/pacote'),
    ]


def _no_decisao(chave: str) -> dict:
    return {'nodes': [{'type': 'decisionNode', 'content': {'key': chave}}]}


def test_excluir_regra_sem_chamada_apaga_arquivo(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore_do_pacote(
        _blob('rules/DCAF/pacote/regra.json', 'rj', _no_decisao('regra')),
        _blob(
            'rules/DCAF/pacote/outra.json',
            'oj',
            _no_decisao('diferente'),
        ),
    )
    outcome = delete_rule(
        tree, _membro(), 'DCAF', 'pacote', 'regra', 'não vale mais', None
    )
    files = calls[0]['files']
    assert files['rules/DCAF/pacote/regra.json'] is None
    assert 'rules/DCAF/pacote/_meta.json' not in files
    assert calls[0]['message'] == 'Excluir regra DCAF/pacote/regra'
    changelog = json.loads(files['rules/DCAF/pacote/changelog.json'])
    assert changelog[0]['type'] == 'Exclusão de Regra'
    assert changelog[0]['target'] == 'regra'
    assert changelog[0]['description'] == 'não vale mais'
    assert outcome.new_tag == 'v0.1.00'


def test_excluir_regra_remove_etiqueta(monkeypatch: pytest.MonkeyPatch):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore_do_pacote(
        _blob('rules/DCAF/pacote/regra.json', 'rj', {'nodes': []}),
    )
    tree_meta = next(
        item for item in tree if item['path'] == 'rules/DCAF/pacote/_meta.json'
    )
    helpers.remember_blob(
        'pm',
        {
            'etiqueta_cor': {'Azul': '#0000FF'},
            'etiqueta_regra': {'regra': 'Azul', 'outra': 'Azul'},
        },
    )
    tree_meta['sha'] = 'pm'
    delete_rule(
        tree, _membro(), 'DCAF', 'pacote', 'regra', 'saiu', None
    )
    files = calls[0]['files']
    assert files['rules/DCAF/pacote/regra.json'] is None
    meta = json.loads(files['rules/DCAF/pacote/_meta.json'])
    assert meta['etiqueta_regra'] == {'outra': 'Azul'}
    assert meta['etiqueta_cor'] == {'Azul': '#0000FF'}
    assert 'inativo' not in meta


def test_excluir_regra_bloqueia_quem_chama(monkeypatch: pytest.MonkeyPatch):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore_do_pacote(
        _blob('rules/DCAF/pacote/regra.json', 'rj', _no_decisao('regra')),
        _blob('rules/DCAF/pacote/beta.json', 'bj', _no_decisao('regra')),
        _blob('rules/DCAF/pacote/alfa.json', 'aj', _no_decisao('regra')),
        _blob('rules/DCAF/pacote/livre.json', 'lj', {'nodes': []}),
    )
    with pytest.raises(AppError) as erro:
        delete_rule(
            tree, _membro(), 'DCAF', 'pacote', 'regra', 'motivo', None
        )
    assert erro.value.status == 409  # noqa: PLR2004
    assert calls == []
    assert erro.value.detail == (
        'AÇÃO NÃO PERMITIDA: '
        'Não é possível excluir a regra regra. Essa regra é '
        'referenciada por outras regras (via decision nodes) e '
        'excluí-la pode causar inconsistências.\n'
        'Para excluir esta regra, altere ou exclua as demais regras '
        'que a chamam: alfa, beta'
    )
