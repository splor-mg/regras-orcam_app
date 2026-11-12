from load import helpers, mutations


def test_bump_version_formato_dois_digitos_no_patch():
    assert helpers.bump_version(None, 'major') == 'v1.0.00'
    assert helpers.bump_version(None, 'minor') == 'v0.1.00'
    assert helpers.bump_version(None, 'patch') == 'v0.0.01'
    assert helpers.bump_version('v0.1.01', 'minor') == 'v0.2.00'
    assert helpers.bump_version('v0.1.01', 'patch') == 'v0.1.02'
    assert helpers.bump_version('v0.1.01', 'major') == 'v1.0.00'
    assert helpers.bump_version('v0.1.0', 'patch') == 'v0.1.01'


def _tree(entries: list[dict]) -> list[dict]:
    helpers.remember_blob('blob-changelog', entries)
    return [
        {
            'path': 'rules/equipe/pacote/changelog.json',
            'type': 'blob',
            'sha': 'blob-changelog',
            'url': 'https://api.github.com/repos/org/repo/git/blobs/blob-changelog',
        }
    ]


def _reset() -> None:
    helpers._tag_records = []
    helpers._blob_cache.clear()
    mutations.drop_grouped_changelog()


def _entry(**kwargs) -> dict:
    base = {
        'date': '2026-10-29',
        'author': 'Ana',
        'type': 'Nova Regra',
        'target': 'regra',
        'description': 'motivo',
    }
    base.update(kwargs)
    return base


def test_pending_sem_version():
    _reset()
    item = _entry(commit='abc123')
    assert mutations._is_pending_item(item) is True
    assert 'commit' not in mutations._as_entry(item)


def test_pending_com_version_nao_e_pendente():
    item = _entry(version='v1.0.0')
    assert mutations._is_pending_item(item) is False


def test_stamp_so_marca_pendentes():
    entries = [
        _entry(target='nova'),
        _entry(target='velha', version='v1.0.0'),
    ]
    stamped = mutations._stamp_pending(entries, 'v1.1.0')
    assert stamped[0]['version'] == 'v1.1.0'
    assert stamped[1]['version'] == 'v1.0.0'


def test_group_e_pending_pelo_campo_version():
    _reset()
    helpers.remember_tag('pacote/v1.0.0', 'sha-tag')
    tree = _tree([
        _entry(target='pendente'),
        _entry(target='publicada', version='v1.0.0'),
    ])
    pending = mutations.pending_entries(tree, 'equipe', 'pacote')
    assert [item['target'] for item in pending] == ['pendente']
    groups = mutations.group_changelog(tree, 'equipe', 'pacote')
    assert [name for name, _ in groups] == ['versão atual', 'v1.0.0']
    assert [item['target'] for item in groups[0][1]] == ['pendente']
    assert [item['target'] for item in groups[1][1]] == ['publicada']


def test_group_sem_tag_fica_versao_atual():
    _reset()
    tree = _tree([_entry(target='a'), _entry(target='b')])
    groups = mutations.group_changelog(tree, 'equipe', 'pacote')
    assert groups[0][0] == 'versão atual'
    assert [item['target'] for item in groups[0][1]] == ['a', 'b']


def test_group_ignora_commit_e_ordena_pela_versao():
    _reset()
    tree = _tree([
        _entry(target='pendente', commit='sha-novo'),
        _entry(target='antiga', version='v1.0.0', commit='sha-antiga'),
        _entry(target='recente', version='v1.10.0'),
        _entry(target='meio', version='v1.2.0'),
    ])
    groups = mutations.group_changelog(tree, 'equipe', 'pacote')
    assert [name for name, _ in groups] == [
        'versão atual',
        'v1.10.0',
        'v1.2.0',
        'v1.0.0',
    ]
    assert 'commit' not in groups[0][1][0]
    assert [item['target'] for item in groups[0][1]] == ['pendente']


def test_cache_permanece_ate_o_pacote_mudar():
    _reset()
    tree = _tree([_entry(target='primeira', version='v1.0.0')])
    first = mutations.grouped_changelog(tree, 'equipe', 'pacote')
    helpers.remember_blob(
        'blob-changelog',
        [_entry(target='trocada', version='v2.0.0')],
    )
    second = mutations.grouped_changelog(tree, 'equipe', 'pacote')
    assert [item['target'] for item in second[0][1]] == ['primeira']
    assert first == second
    mutations.drop_grouped_changelog('equipe', 'pacote')
    third = mutations.grouped_changelog(tree, 'equipe', 'pacote')
    assert [item['target'] for item in third[0][1]] == ['trocada']
