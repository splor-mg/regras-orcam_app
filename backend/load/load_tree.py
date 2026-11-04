import urllib.parse
from typing import Any

from load.helpers import (
    github_json,
    remember_default_branch,
    remember_head,
)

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
    commit_sha = None
    if ref is None:
        info = github_json(f'{GITHUB_API}/repos/{owner}/{repo}')
        ref = info['default_branch']
        remember_default_branch(ref)
        quoted_branch = urllib.parse.quote(ref, safe='')
        pointer = github_json(
            f'{GITHUB_API}/repos/{owner}/{repo}/git/ref/heads/{quoted_branch}'
        )
        commit_sha = (pointer.get('object') or {}).get('sha')
        tree_ref = commit_sha or ref
    else:
        tree_ref = ref
    quoted = urllib.parse.quote(tree_ref, safe='')
    url = f'{GITHUB_API}/repos/{owner}/{repo}/git/trees/{quoted}?recursive=1'
    payload = github_json(url)
    if payload.get('truncated'):
        raise RuntimeError(f'Árvore de {owner}/{repo}@{ref} veio truncada.')
    if commit_sha and payload.get('sha'):
        remember_head(commit_sha, payload['sha'])
    return payload
