import pytest
from pydantic import ValidationError

from load import helpers
from load.github_write import BlobRef
from load.mutations import (
    AppError,
    assign_etiqueta,
    create_rule,
    delete_rule,
    rename_rule,
    save_rule,
    validar_id_caminho,
    validar_jdm,
    validar_nome_arquivo_regra,
)
from models import (
    AssignEtiquetaPayload,
    CreatePackagePayload,
    CreateRulePayload,
    CreateTeamPayload,
    NomePayload,
    RenameRulePayload,
    SaveRulePayload,
    UpdatePackagePayload,
    UpdateTeamPayload,
    Usuario,
)

_EQUIPE = 'aaaaaaaaaaaaaaaa'
_PACOTE = 'bbbbbbbbbbbbbbbb'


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
        equipes=[_EQUIPE],
        admin=False,
    )


def _reset() -> None:
    helpers._blob_cache.clear()
    helpers._tag_records = []


def _arvore(*blobs: dict) -> list[dict]:
    return [
        _blob(
            'rules/_meta.json',
            'cat',
            {
                _EQUIPE: {
                    'nome': 'DCAF',
                    'descricao': '',
                    'status': 'ativo',
                }
            },
        ),
        _blob(
            f'rules/{_EQUIPE}/_meta.json',
            'tm',
            {
                _PACOTE: {
                    'nome': 'relatorios',
                    'descricao': '',
                    'status': 'ativo',
                }
            },
        ),
        _blob(
            f'rules/{_EQUIPE}/{_PACOTE}/_meta.json',
            'pm',
            {
                'etiqueta_cor': {'azul': '#0000ff'},
                'etiqueta_regra': {},
                'descricao_regra': {},
            },
        ),
        _blob(f'rules/{_EQUIPE}/{_PACOTE}/changelog.json', 'cl', []),
        *blobs,
        _pasta(f'rules/{_EQUIPE}/{_PACOTE}'),
    ]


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


@pytest.mark.parametrize(
    'nome',
    ['_meta', 'changelog', '_acessos', '../x', 'a/b', 'a\\b', 'icms\x00'],
)
def test_nome_reservado_ou_caminho_e_recusado(nome: str):
    with pytest.raises(AppError) as erro:
        validar_nome_arquivo_regra(nome)
    assert erro.value.status == 400  # noqa: PLR2004


def test_nome_comum_de_regra_e_aceito():
    assert validar_nome_arquivo_regra(' icms ') == 'icms'


@pytest.mark.parametrize(
    'valor',
    [
        'DCAF',
        'ABCDEF0123456789',
        'aaaaaaaaaaaaaaa',
        'aaaaaaaaaaaaaaaaa',
        '../x',
    ],
)
def test_id_de_caminho_invalido_e_recusado(valor: str):
    with pytest.raises(AppError) as erro:
        validar_id_caminho(valor)
    assert erro.value.status == 400  # noqa: PLR2004
    assert erro.value.detail == 'Identificador inválido.'


def test_id_de_16_hex_e_aceito():
    assert validar_id_caminho(_EQUIPE) == _EQUIPE


def test_jdm_aceita_grafo_pequeno():
    jdm = {'nodes': [{'id': '1'}], 'edges': []}
    assert validar_jdm(jdm) is jdm


def test_jdm_recusa_tamanho_acima_de_1mb():
    jdm = {'nodes': [], 'payload': 'x' * 1_000_000}
    with pytest.raises(AppError) as erro:
        validar_jdm(jdm)
    assert erro.value.status == 413  # noqa: PLR2004


def test_jdm_recusa_profundidade_acima_de_32():
    jdm: dict = {}
    atual = jdm
    for _ in range(33):
        proximo: dict = {}
        atual['k'] = proximo
        atual = proximo
    with pytest.raises(AppError) as erro:
        validar_jdm(jdm)
    assert erro.value.status == 400  # noqa: PLR2004
    assert 'profundo' in erro.value.detail


def test_jdm_aceita_profundidade_32():
    jdm: dict = {}
    atual = jdm
    for _ in range(32):
        proximo: dict = {}
        atual['k'] = proximo
        atual = proximo
    assert validar_jdm(jdm) is jdm


def test_jdm_recusa_mais_de_2000_nos():
    jdm = {'nodes': [{'id': str(i)} for i in range(2001)]}
    with pytest.raises(AppError) as erro:
        validar_jdm(jdm)
    assert erro.value.status == 400  # noqa: PLR2004
    assert 'nós demais' in erro.value.detail


def test_jdm_recusa_nodes_que_nao_e_lista():
    with pytest.raises(AppError) as erro:
        validar_jdm({'nodes': {'id': '1'}})
    assert erro.value.status == 400  # noqa: PLR2004


def test_criar_regra_recusa_nome_reservado():
    _reset()
    with pytest.raises(AppError) as erro:
        create_rule(
            _arvore(),
            _membro(),
            _EQUIPE,
            _PACOTE,
            '_meta',
            {'nodes': []},
            'motivo',
            None,
        )
    assert erro.value.status == 400  # noqa: PLR2004


def test_criar_regra_recusa_jdm_grande():
    _reset()
    with pytest.raises(AppError) as erro:
        create_rule(
            _arvore(),
            _membro(),
            _EQUIPE,
            _PACOTE,
            'icms',
            {'nodes': [], 'payload': 'x' * 1_000_000},
            'motivo',
            None,
        )
    assert erro.value.status == 413  # noqa: PLR2004


def test_salvar_regra_recusa_nome_reservado():
    _reset()
    tree = _arvore(
        _blob(
            f'rules/{_EQUIPE}/{_PACOTE}/icms.json',
            'rj',
            {'nodes': []},
        ),
    )
    with pytest.raises(AppError) as erro:
        save_rule(
            tree,
            _membro(),
            _EQUIPE,
            _PACOTE,
            'changelog',
            {'nodes': []},
            'motivo',
            False,
            None,
        )
    assert erro.value.status == 400  # noqa: PLR2004


def test_excluir_regra_recusa_nome_reservado():
    _reset()
    with pytest.raises(AppError) as erro:
        delete_rule(
            _arvore(),
            _membro(),
            _EQUIPE,
            _PACOTE,
            '_meta',
            'motivo',
            None,
        )
    assert erro.value.status == 400  # noqa: PLR2004


def test_renomear_regra_recusa_nome_reservado():
    _reset()
    tree = _arvore(
        _blob(
            f'rules/{_EQUIPE}/{_PACOTE}/icms.json',
            'rj',
            {'nodes': []},
        ),
    )
    with pytest.raises(AppError) as erro:
        rename_rule(
            tree,
            _membro(),
            _EQUIPE,
            _PACOTE,
            'icms',
            '_meta',
            None,
        )
    assert erro.value.status == 400  # noqa: PLR2004


def test_atribuir_etiqueta_recusa_nome_reservado():
    _reset()
    with pytest.raises(AppError) as erro:
        assign_etiqueta(
            _arvore(),
            _membro(),
            _EQUIPE,
            _PACOTE,
            '_meta',
            'azul',
        )
    assert erro.value.status == 400  # noqa: PLR2004


def test_criar_regra_valida_grava(
    monkeypatch: pytest.MonkeyPatch,
):
    _reset()
    calls = _mock_commit(monkeypatch)
    create_rule(
        _arvore(),
        _membro(),
        _EQUIPE,
        _PACOTE,
        'icms',
        {'nodes': []},
        'motivo',
        None,
    )
    assert f'rules/{_EQUIPE}/{_PACOTE}/icms.json' in calls[0]['files']


@pytest.mark.parametrize(
    'modelo',
    [
        CreateTeamPayload,
        CreatePackagePayload,
        UpdateTeamPayload,
        UpdatePackagePayload,
        CreateRulePayload,
        SaveRulePayload,
        NomePayload,
        RenameRulePayload,
        AssignEtiquetaPayload,
    ],
)
def test_payload_recusa_campo_extra(modelo):
    dados = {
        'nome': 'icms',
        'jdm': {'nodes': []},
        'description': 'motivo',
        'descricao': '',
        'extra': 'nao',
    }
    with pytest.raises(ValidationError):
        modelo.model_validate(dados)


def test_nome_de_entrada_acima_de_80_e_recusado():
    with pytest.raises(ValidationError):
        CreateTeamPayload(nome='a' * 81)


def test_descricao_de_entrada_acima_de_500_e_recusada():
    with pytest.raises(ValidationError):
        CreatePackagePayload(nome='pacote', descricao='a' * 501)


def test_notas_acima_de_20000_sao_recusadas():
    with pytest.raises(ValidationError):
        CreateRulePayload(
            nome='icms',
            jdm={'nodes': []},
            description='motivo',
            notas='a' * 20001,
        )


def test_descricao_de_gravacao_acima_de_500_e_recusada():
    with pytest.raises(ValidationError):
        SaveRulePayload(jdm={'nodes': []}, description='a' * 501)
