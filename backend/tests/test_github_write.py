from load import github_write, helpers


def test_git_blob_sha_arquivo_vazio():
    assert (
        github_write.git_blob_sha('')
        == 'e69de29bb2d1d6434b8b29ae775ad8c2e48c5391'
    )


def test_git_blob_sha_hello():
    assert (
        github_write.git_blob_sha('hello\n')
        == 'ce013625030ba8dba906f756967f9e9ca394464a'
    )


def test_commit_grava_content_na_tree_e_reusa_head(monkeypatch):
    helpers.clear_cached_head()
    helpers.remember_head('headsha', 'treesha')
    calls: list[tuple[str, str, dict | None]] = []

    def fake_request(url, method='GET', body=None):
        calls.append((method, url, body))
        if url.endswith('/git/trees'):
            return {'sha': 'newtree'}
        if url.endswith('/git/commits'):
            return {'sha': 'newcommit', 'tree': {'sha': 'newtree'}}
        if '/git/refs/heads/' in url:
            return {'ref': 'refs/heads/main'}
        raise AssertionError(url)

    monkeypatch.setattr(github_write, 'github_request', fake_request)
    monkeypatch.setattr(
        github_write, 'repo_api', lambda: 'https://api.github.com/repos/o/r'
    )
    monkeypatch.setattr(github_write, 'default_branch', lambda: 'main')

    result = github_write.commit_files(
        {'rules/a.json': '{"x": 1}\n', 'gone.json': None},
        'msg',
        'Ana',
        'ana@x',
    )

    urls = [url for _, url, _ in calls]
    assert all('/git/blobs' not in url for url in urls)
    assert not any(url.endswith('/commits/main') for url in urls)
    tree_body = next(
        body for method, url, body in calls if url.endswith('/git/trees')
    )
    by_path = {item['path']: item for item in tree_body['tree']}
    assert tree_body['base_tree'] == 'treesha'
    assert by_path['rules/a.json']['content'] == '{"x": 1}\n'
    assert 'sha' not in by_path['rules/a.json']
    assert by_path['gone.json']['sha'] is None
    assert result['commit']['sha'] == 'newcommit'
    assert result['blobs']['rules/a.json'] == github_write.git_blob_sha(
        '{"x": 1}\n'
    )
    cached = helpers.cached_head()
    assert cached is not None
    assert cached['sha'] == 'newcommit'
    assert cached['tree']['sha'] == 'newtree'


def test_commit_reusa_blob_existente_sem_reenviar_conteudo(monkeypatch):
    helpers.clear_cached_head()
    helpers.remember_head('headsha', 'treesha')
    calls: list[dict] = []

    def fake_request(url, method='GET', body=None):
        calls.append(body)
        if url.endswith('/git/trees'):
            return {'sha': 'newtree'}
        if url.endswith('/git/commits'):
            return {'sha': 'newcommit', 'tree': {'sha': 'newtree'}}
        if '/git/refs/heads/' in url:
            return {'ref': 'refs/heads/main'}
        raise AssertionError(url)

    monkeypatch.setattr(github_write, 'github_request', fake_request)
    monkeypatch.setattr(
        github_write, 'repo_api', lambda: 'https://api.github.com/repos/o/r'
    )
    monkeypatch.setattr(github_write, 'default_branch', lambda: 'main')

    result = github_write.commit_files(
        {
            'rules/nova/a.json': github_write.BlobRef('abc123'),
            'rules/velha/a.json': None,
        },
        'renomear',
        'Ana',
        'ana@x',
    )
    tree_body = next(body for body in calls if body and body.get('tree'))
    by_path = {item['path']: item for item in tree_body['tree']}
    assert by_path['rules/nova/a.json']['sha'] == 'abc123'
    assert 'content' not in by_path['rules/nova/a.json']
    assert by_path['rules/velha/a.json']['sha'] is None
    assert result['blobs']['rules/nova/a.json'] == 'abc123'
