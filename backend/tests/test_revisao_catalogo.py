import asyncio

import pytest

import main
from load import github_write, helpers
from load.helpers import GitHubError


def test_branch_head_sha_le_a_referencia(monkeypatch: pytest.MonkeyPatch):
    def fake_json(url: str):
        assert url.endswith('/git/ref/heads/main')
        return {'object': {'sha': 'abc123', 'type': 'commit'}}

    monkeypatch.setattr(github_write, 'github_json', fake_json)
    monkeypatch.setattr(
        github_write, 'repo_api', lambda: 'https://api.github.com/repos/o/r'
    )
    monkeypatch.setattr(github_write, 'default_branch', lambda: 'main')

    assert github_write.branch_head_sha() == 'abc123'


def test_branch_head_sha_sem_sha_falha(monkeypatch: pytest.MonkeyPatch):
    def sem_sha(_url: str) -> dict[str, dict[str, str]]:
        return {'object': {}}

    monkeypatch.setattr(github_write, 'github_json', sem_sha)
    monkeypatch.setattr(
        github_write, 'repo_api', lambda: 'https://api.github.com/repos/o/r'
    )
    monkeypatch.setattr(github_write, 'default_branch', lambda: 'main')

    with pytest.raises(GitHubError):
        github_write.branch_head_sha()


def test_revisao_le_so_a_memoria(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(main, '_catalogo', None)

    def boom():
        raise AssertionError('não deveria consultar o GitHub')

    monkeypatch.setattr(main, 'branch_head_sha', boom)
    assert main.revisao_do_catalogo().revision is None

    revisao = 7
    monkeypatch.setattr(
        main, '_catalogo', type('Cat', (), {'revisao': revisao})()
    )
    assert main.revisao_do_catalogo().revision == revisao


def test_sha_igual_nao_toma_o_lock(monkeypatch: pytest.MonkeyPatch):
    helpers.clear_cached_head()
    helpers.remember_head('mesmo', 'tree')
    entrou: list[str] = []

    class Trava:
        def __enter__(self):
            entrou.append('lock')

        def __exit__(self, *args: object):
            return False

    monkeypatch.setattr(main, '_write_lock', Trava())
    monkeypatch.setattr(main, 'branch_head_sha', lambda: 'mesmo')
    monkeypatch.setattr(
        main, '_reload_from_github', lambda: entrou.append('reload')
    )

    main._sincronizar_head_externo()

    assert entrou == []
    helpers.clear_cached_head()


def test_sha_divergente_recarrega_com_o_lock(
    monkeypatch: pytest.MonkeyPatch,
):
    helpers.clear_cached_head()
    helpers.remember_head('velho', 'tree')
    segurou: list[bool] = []

    def recarregar():
        segurou.append(main._write_lock.locked())
        helpers.remember_head('novo', 'tree')

    monkeypatch.setattr(main, 'branch_head_sha', lambda: 'novo')
    monkeypatch.setattr(main, '_reload_from_github', recarregar)

    main._sincronizar_head_externo()

    assert segurou == [True]
    helpers.clear_cached_head()


def test_rechecagem_depois_do_lock_evita_recarga(
    monkeypatch: pytest.MonkeyPatch,
):
    helpers.clear_cached_head()
    helpers.remember_head('velho', 'tree')
    chamadas: list[str] = []

    class Trava:
        def __enter__(self):
            helpers.remember_head('novo', 'tree')

        def __exit__(self, *args: object):
            return False

    monkeypatch.setattr(main, '_write_lock', Trava())
    monkeypatch.setattr(main, 'branch_head_sha', lambda: 'novo')
    monkeypatch.setattr(
        main, '_reload_from_github', lambda: chamadas.append('reload')
    )

    main._sincronizar_head_externo()

    assert chamadas == []
    helpers.clear_cached_head()


def test_vigia_continua_depois_de_falha_de_rede(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(main, '_HEAD_POLL_SECONDS', 0)
    parar = asyncio.Event()
    falhou = True

    def sincronizar():
        nonlocal falhou
        if falhou:
            falhou = False
            raise RuntimeError('rede')
        parar.set()

    monkeypatch.setattr(main, '_sincronizar_head_externo', sincronizar)

    asyncio.run(main._vigiar_head(parar))

    assert not falhou
    assert parar.is_set()
