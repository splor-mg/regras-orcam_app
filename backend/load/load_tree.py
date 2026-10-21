import urllib.parse
from typing import Any

from load.helpers import github_json

GITHUB_API = 'https://api.github.com'


def _owner_repo(repo_url: str) -> tuple[str, str]:
    path = urllib.parse.urlparse(repo_url).path.strip('/')
    path = path.removesuffix('.git')
    try:
        owner, repo = path.split('/')
    except ValueError as exc:
        raise ValueError(f'URL de repositório inválida: {repo_url}') from exc
    if not owner or not repo:
        raise ValueError(f'URL de repositório inválida: {repo_url}')
    return owner, repo


def load_repo(repo_url: str, ref: str | None = None) -> dict[str, Any]:
    """Conecta ao repositório source e retorna a árvore do GitHub.

    Sem ref, usa a branch padrão: a versão mais recente do repositório.
    """
    owner, repo = _owner_repo(repo_url)
    if ref is None:
        info = github_json(f'{GITHUB_API}/repos/{owner}/{repo}')
        ref = info['default_branch']
    tree_ref = urllib.parse.quote(ref, safe='')
    url = f'{GITHUB_API}/repos/{owner}/{repo}/git/trees/{tree_ref}?recursive=1'
    payload = github_json(url)
    if payload.get('truncated'):
        raise RuntimeError(f'Árvore de {owner}/{repo}@{ref} veio truncada.')
    return payload
