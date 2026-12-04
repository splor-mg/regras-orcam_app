import json

import pytest

from load import helpers, mutations
from load.access import (
    IdentidadeGithub,
    montar_usuario,
    normalizar_acessos,
    rotulo_do_time,
    sem_equipe,
)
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
    return {'path': path, 'type': 'tree', 'sha': '', 'url': ''}


def _admin() -> Usuario:
    return Usuario(
        id='7',
        nome='Ana',
        email='7+ana@users.noreply.github.com',
        login='ana',
        equipes=[],
        admin=True,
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
        blobs = {
            path: f'sha{indice}'
            for indice, (path, content) in enumerate(files.items())
            if content is not None
        }
        return {'blobs': blobs, 'commit': {'sha': 'abc'}}

    monkeypatch.setattr(mutations, 'commit_files', fake)
    return calls


def test_rotulo_de_time_aninhado():
    assert (
        rotulo_do_time({'slug': 'dcaf', 'parent': {'slug': 'splor'}})
        == 'splor/dcaf'
    )
    assert rotulo_do_time({'slug': 'aid', 'parent': None}) == 'aid'


def test_usuario_une_times_e_ignora_equipe_inativa():
    usuario = montar_usuario(
        IdentidadeGithub(
            id='7',
            login='ana',
            nome='Ana',
            admin=False,
            team_ids=(1, 2),
            org_nome='Splor',
        ),
        {'1': ['DCAF'], '2': ['DCAF', 'DCMEFO'], '3': ['OUTRA']},
        {'DCAF'},
    )
    assert usuario.equipes == ['DCAF']
    assert usuario.admin is False
    assert usuario.email == '7+ana@users.noreply.github.com'


def test_owner_e_admin_mesmo_sem_time():
    usuario = montar_usuario(
        IdentidadeGithub('1', 'owner', '', True, (), 'Splor'),
        {},
        set(),
    )
    assert usuario.admin is True
    assert usuario.nome == 'owner'
    assert usuario.equipes == []


def test_normalizar_acompanha_times_atuais_e_equipes_ativas():
    mapa = normalizar_acessos(
        [10],
        {'10': ['DCAF', 'VELHA'], '99': ['DCAF']},
        {'DCAF'},
    )
    assert mapa == {'10': ['DCAF']}


def test_sem_equipe_tira_o_nome_de_todos_os_times():
    assert sem_equipe({'10': ['DCAF', 'OUTRA'], '11': ['DCAF']}, 'DCAF') == {
        '10': ['OUTRA'],
        '11': [],
    }


def test_criar_equipe_grava_os_dois_metas(monkeypatch: pytest.MonkeyPatch):
    helpers._blob_cache.clear()
    calls = _mock_commit(monkeypatch)
    monkeypatch.setattr(mutations, 'novo_id', lambda _ocupados: 'idDCAF')
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {'idOutra': {'nome': 'Outra', 'descricao': '', 'status': 'ativo'}},
        ),
        _pasta('rules/idOutra'),
        _blob('rules/idOutra/_meta.json', 'out', {}),
    ]
    outcome = mutations.create_team(tree, _admin(), 'DCAF', 'Equipe de teste')
    files = calls[0]['files']
    catalogo = json.loads(files['rules/_meta.json'])
    assert outcome.entity_id == 'idDCAF'
    assert catalogo['idDCAF'] == {
        'nome': 'DCAF',
        'descricao': 'Equipe de teste',
        'status': 'ativo',
    }
    assert catalogo['idOutra']['nome'] == 'Outra'
    assert json.loads(files['rules/idDCAF/_meta.json']) == {}
    assert calls[0]['author_email'] == '7+ana@users.noreply.github.com'


def test_quem_nao_e_admin_nao_cria_equipe():
    helpers._blob_cache.clear()
    membro = Usuario(
        id='2',
        nome='Bia',
        email='2+bia@users.noreply.github.com',
        login='bia',
        equipes=['DCAF'],
        admin=False,
    )
    with pytest.raises(mutations.AppError) as erro:
        mutations.create_team([], membro, 'Nova', '')
    assert erro.value.status == 403  # noqa: PLR2004


def test_inativar_equipe_com_pacote_remove_do_dicionario(
    monkeypatch: pytest.MonkeyPatch,
):
    helpers._blob_cache.clear()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {'DCAF': {'descricao': '', 'status': 'ativo'}},
        ),
        _pasta('rules/DCAF'),
        _blob(
            'rules/DCAF/_meta.json',
            'pacotes',
            {'pacote': {'descricao': '', 'status': 'ativo'}},
        ),
        _blob(
            'rules/_acessos.json',
            'acessos',
            {'10': ['DCAF', 'OUTRA'], '11': ['DCAF']},
        ),
    ]
    mutations.deactivate_team(tree, _admin(), 'DCAF')
    files = calls[0]['files']
    assert json.loads(files['rules/_meta.json'])['DCAF']['status'] == 'inativo'
    assert json.loads(files['rules/_acessos.json']) == {
        '10': ['OUTRA'],
        '11': [],
    }
    assert 'rules/DCAF/_meta.json' not in files


def test_equipe_sem_pacote_e_apagada(monkeypatch: pytest.MonkeyPatch):
    helpers._blob_cache.clear()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {'DCAF': {'descricao': '', 'status': 'ativo'}},
        ),
        _pasta('rules/DCAF'),
        _blob('rules/DCAF/_meta.json', 'pacotes', {}),
        _blob('rules/_acessos.json', 'acessos', {'10': ['DCAF']}),
    ]
    outcome = mutations.deactivate_team(tree, _admin(), 'DCAF')
    files = calls[0]['files']
    assert 'DCAF' not in json.loads(files['rules/_meta.json'])
    assert files['rules/DCAF/_meta.json'] is None
    assert json.loads(files['rules/_acessos.json']) == {'10': []}
    assert outcome.delete_prefixes == ['rules/DCAF']


def test_reativar_nao_devolve_acesso(monkeypatch: pytest.MonkeyPatch):
    helpers._blob_cache.clear()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {'DCAF': {'descricao': '', 'status': 'inativo'}},
        )
    ]
    mutations.activate_team(tree, _admin(), 'DCAF')
    files = calls[0]['files']
    assert json.loads(files['rules/_meta.json'])['DCAF']['status'] == 'ativo'
    assert 'rules/_acessos.json' not in files


def test_gravar_acessos_so_mantem_times_e_equipes_atuais(
    monkeypatch: pytest.MonkeyPatch,
):
    helpers._blob_cache.clear()
    calls = _mock_commit(monkeypatch)
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {
                'DCAF': {'descricao': '', 'status': 'ativo'},
                'VELHA': {'descricao': '', 'status': 'inativo'},
            },
        )
    ]
    mutations.save_acessos(
        tree,
        _admin(),
        [10],
        {'10': ['DCAF', 'VELHA'], '99': ['DCAF']},
    )
    assert json.loads(calls[0]['files']['rules/_acessos.json']) == {
        '10': ['DCAF']
    }


def test_equipe_inativa_bloqueia_edicao_ate_de_admin():
    helpers._blob_cache.clear()
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {'DCAF': {'descricao': '', 'status': 'inativo'}},
        )
    ]
    with pytest.raises(mutations.AppError) as erro:
        mutations.assert_editor(_admin(), tree, 'DCAF')
    assert erro.value.status == 409  # noqa: PLR2004


def test_membro_edita_so_as_equipes_mapeadas():
    helpers._blob_cache.clear()
    tree = [
        _blob(
            'rules/_meta.json',
            'meta',
            {'DCAF': {'descricao': '', 'status': 'ativo'}},
        )
    ]
    membro = Usuario(
        id='2',
        nome='Bia',
        email='2+bia@users.noreply.github.com',
        login='bia',
        equipes=['DCAF'],
        admin=False,
    )
    mutations.assert_editor(membro, tree, 'DCAF')
    with pytest.raises(mutations.AppError) as erro:
        mutations.assert_editor(membro, tree, 'OUTRA')
    assert erro.value.status == 403  # noqa: PLR2004
