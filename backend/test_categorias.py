import pytest

from load import helpers, mutations


def _reset() -> None:
    helpers._blob_cache.clear()


def _meta_tree(payload: dict) -> list[dict]:
    helpers.remember_blob('blob-meta', payload)
    return [
        {
            'path': 'rules/equipe/pacote/_meta.json',
            'type': 'blob',
            'sha': 'blob-meta',
            'url': 'https://api.github.com/repos/org/repo/git/blobs/blob-meta',
        }
    ]


def test_meta_sem_categorias_ganha_dicionarios_vazios():
    _reset()
    meta = mutations.read_package_meta(
        _meta_tree({'inativo': ['regra_teste']}), 'equipe', 'pacote'
    )
    assert meta == {
        'inativo': ['regra_teste'],
        'categoria_cor': {},
        'categoria_regra': {},
    }


def test_meta_preserva_categorias():
    _reset()
    meta = mutations.read_package_meta(
        _meta_tree(
            {
                'inativo': [],
                'categoria_cor': {'receita': '#F54927', 'despesa': '#F54925'},
                'categoria_regra': {'is_asps_desp': 'despesa'},
            }
        ),
        'equipe',
        'pacote',
    )
    assert meta['categoria_cor']['receita'] == '#F54927'
    assert meta['categoria_regra']['is_asps_desp'] == 'despesa'


def test_descricoes_de_alteracao():
    assert (
        mutations._descricao_alteracao('receita', 'receita', '#AAAAAA', '#BBBBBB')
        == 'Altera cor da categoria receita: #AAAAAA --> #BBBBBB'
    )
    assert (
        mutations._descricao_alteracao('receita', 'despesa', '#AAAAAA', '#AAAAAA')
        == 'Altera nome da categoria receita: receita --> despesa'
    )
    assert 'nome receita --> impostos' in mutations._descricao_alteracao(
        'receita', 'impostos', '#111111', '#222222'
    )


def test_nome_de_categoria_rejeita_duplicata():
    try:
        mutations._validar_nome_categoria('Receita', {'receita': '#112233'})
    except mutations.AppError as exc:
        assert exc.status == 409
    else:
        raise AssertionError('duplicata deveria falhar')


def test_cor_normaliza_hex():
    assert mutations._validar_cor('#f54927') == '#F54927'


def _equipe_tree(status: str) -> list[dict]:
    helpers.remember_blob(
        'blob-equipe',
        {'pacote': {'descricao': '', 'status': status}},
    )
    return [
        {
            'path': 'rules/equipe/_meta.json',
            'type': 'blob',
            'sha': 'blob-equipe',
            'url': 'https://api.github.com/repos/org/repo/git/blobs/blob-equipe',
        }
    ]


def test_pacote_inativo_bloqueia_alteracao():
    _reset()
    with pytest.raises(mutations.AppError) as erro:
        mutations.assert_package_active(
            _equipe_tree('inativo'),
            'equipe',
            'pacote',
        )
    assert erro.value.status == 409  # noqa: PLR2004


def test_pacote_ativo_permite_alteracao():
    _reset()
    mutations.assert_package_active(
        _equipe_tree('ativo'),
        'equipe',
        'pacote',
    )
