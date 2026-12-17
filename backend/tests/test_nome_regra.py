import pytest

from load import helpers
from load.github_write import BlobRef
from load.mutations import AppError, create_rule, rename_rule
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


def _fora() -> Usuario:
    return Usuario(
        id='9',
        nome='Eva',
        email='eva@example.com',
        login='eva',
        equipes=['OUTRA'],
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


def _arvore(*blobs: dict) -> list[dict]:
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
        _blob(
            'rules/DCAF/pacote/_meta.json',
            'pm',
            {
                'etiqueta_cor': {},
                'etiqueta_regra': {},
                'descricao_regra': {},
            },
        ),
        _blob('rules/DCAF/pacote/changelog.json', 'cl', []),
        *blobs,
        _pasta('rules/DCAF/pacote'),
    ]


_MENSAGEM = (
    'O nome icms já existe neste pacote. '
    'Um pacote não pode ter regras com o mesmo nome.'
)


def test_criar_recusa_nome_que_ja_existe_em_subpasta():
    _reset()
    tree = _arvore(
        _blob('rules/DCAF/pacote/fiscal/icms.json', 'rj', {'nodes': []}),
    )
    with pytest.raises(AppError) as erro:
        create_rule(
            tree,
            _membro(),
            'DCAF',
            'pacote',
            'icms',
            {'nodes': []},
            'motivo',
            None,
        )
    assert erro.value.status == 409  # noqa: PLR2004
    assert erro.value.detail == _MENSAGEM


def test_criar_aceita_o_mesmo_nome_em_outro_pacote(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    tree = _arvore(
        _blob('rules/DCAF/outro/icms.json', 'rj', {'nodes': []}),
    )
    create_rule(
        tree,
        _membro(),
        'DCAF',
        'pacote',
        'icms',
        {'nodes': []},
        'motivo',
        None,
    )
    assert 'rules/DCAF/pacote/icms.json' in calls[0]['files']


def test_criar_regra_exige_membro_da_equipe():
    _reset()
    with pytest.raises(AppError) as erro:
        create_rule(
            [],
            _fora(),
            'DCAF',
            'pacote',
            'icms',
            {'nodes': []},
            'motivo',
            None,
        )
    assert erro.value.status == 403  # noqa: PLR2004
    assert erro.value.detail == (
        'Apenas membros da equipe podem alterar este pacote.'
    )


def test_renomear_recusa_basename_de_outra_pasta(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    _mock_commit(monkeypatch)
    tree = _arvore(
        _blob('rules/DCAF/pacote/fiscal/icms.json', 'a', {'nodes': []}),
        _blob('rules/DCAF/pacote/outra.json', 'b', {'nodes': []}),
    )
    with pytest.raises(AppError) as erro:
        rename_rule(
            tree,
            _membro(),
            'DCAF',
            'pacote',
            'outra',
            'icms',
            None,
        )
    assert erro.value.status == 409  # noqa: PLR2004
    assert erro.value.detail == _MENSAGEM
