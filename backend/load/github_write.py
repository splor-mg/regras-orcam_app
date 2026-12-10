import hashlib
import urllib.parse
from dataclasses import dataclass
from typing import Any

from config import get_settings
from load.helpers import (
    GITHUB_API,
    GitHubError,
    cached_default_branch,
    cached_head,
    clear_cached_head,
    github_json,
    github_request,
    remember_default_branch,
    remember_head,
)
from load.load_tree import _owner_repo

_CONFLICT_STATUSES = {409, 422}


@dataclass(frozen=True)
class BlobRef:
    """Blob que já existe: o commit só aponta o caminho para este SHA."""

    sha: str


FileChange = str | BlobRef | None


def repo_api() -> str:
    owner, repo = _owner_repo(get_settings().source_repo)
    return f'{GITHUB_API}/repos/{owner}/{repo}'


def owner_repo() -> tuple[str, str]:
    return _owner_repo(get_settings().source_repo)


def blob_url(sha: str) -> str:
    owner, repo = owner_repo()
    return f'{GITHUB_API}/repos/{owner}/{repo}/git/blobs/{sha}'


def default_branch() -> str:
    cached = cached_default_branch()
    if cached:
        return cached
    info = github_json(f'{repo_api()}')
    remember_default_branch(info['default_branch'])
    return info['default_branch']


def _normalize_head(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get('tree') and payload.get('sha'):
        tree = payload['tree']
        if isinstance(tree, dict) and tree.get('sha'):
            return {'sha': payload['sha'], 'tree': tree}
    commit = payload.get('commit') or {}
    tree = commit.get('tree') or payload.get('tree') or {}
    sha = payload.get('sha') or payload.get('object', {}).get('sha')
    if not sha or not isinstance(tree, dict) or not tree.get('sha'):
        raise GitHubError(502, 'Resposta de commit sem SHA ou árvore.')
    return {'sha': sha, 'tree': tree}


def branch_head_sha() -> str:
    """SHA do commit da branch padrão, sem baixar o commit nem a árvore."""
    branch = urllib.parse.quote(default_branch(), safe='')
    payload = github_json(f'{repo_api()}/git/ref/heads/{branch}')
    objeto = payload.get('object') if isinstance(payload, dict) else None
    sha = objeto.get('sha') if isinstance(objeto, dict) else None
    if not isinstance(sha, str) or not sha:
        raise GitHubError(502, 'Resposta de referência sem SHA.')
    return sha


def head_commit(*, force: bool = False) -> dict[str, Any]:
    if not force:
        cached = cached_head()
        if cached:
            return cached
    branch = urllib.parse.quote(default_branch(), safe='')
    payload = github_json(f'{repo_api()}/commits/{branch}')
    head = _normalize_head(payload)
    remember_head(head['sha'], head['tree']['sha'])
    return head


def git_blob_sha(content: str) -> str:
    data = content.encode('utf-8')
    header = b'blob ' + str(len(data)).encode('ascii') + b'\0'
    return hashlib.sha1(header + data, usedforsecurity=False).hexdigest()


def _tree_entries(
    changes: dict[str, FileChange],
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    tree_entries: list[dict[str, Any]] = []
    blob_shas: dict[str, str] = {}
    for path, content in changes.items():
        if content is None:
            tree_entries.append({
                'path': path,
                'mode': '100644',
                'type': 'blob',
                'sha': None,
            })
            continue
        if isinstance(content, BlobRef):
            blob_shas[path] = content.sha
            tree_entries.append({
                'path': path,
                'mode': '100644',
                'type': 'blob',
                'sha': content.sha,
            })
            continue
        sha = git_blob_sha(content)
        blob_shas[path] = sha
        tree_entries.append({
            'path': path,
            'mode': '100644',
            'type': 'blob',
            'content': content,
        })
    return tree_entries, blob_shas


def _commit_on_head(
    head: dict[str, Any],
    changes: dict[str, FileChange],
    message: str,
    author_name: str,
    author_email: str,
) -> dict[str, Any]:
    tree_entries, blob_shas = _tree_entries(changes)
    tree = github_request(
        f'{repo_api()}/git/trees',
        method='POST',
        body={'base_tree': head['tree']['sha'], 'tree': tree_entries},
    )
    commit = github_request(
        f'{repo_api()}/git/commits',
        method='POST',
        body={
            'message': message,
            'tree': tree['sha'],
            'parents': [head['sha']],
            'author': {
                'name': author_name,
                'email': author_email,
            },
            'committer': {
                'name': author_name,
                'email': author_email,
            },
        },
    )
    _update_ref(commit['sha'])
    tree_sha = (commit.get('tree') or {}).get('sha') or tree['sha']
    remember_head(commit['sha'], tree_sha)
    return {'commit': commit, 'blobs': blob_shas}


def _update_ref(commit_sha: str) -> None:
    branch = urllib.parse.quote(default_branch(), safe='')
    try:
        github_request(
            f'{repo_api()}/git/refs/heads/{branch}',
            method='PATCH',
            body={'sha': commit_sha},
        )
    except GitHubError as exc:
        if exc.status in _CONFLICT_STATUSES:
            raise GitHubError(
                exc.status,
                'Não foi possível atualizar a branch '
                '(conflito de commit). Tente de novo.',
            ) from exc
        raise


def commit_files(
    changes: dict[str, FileChange],
    message: str,
    author_name: str,
    author_email: str,
    base: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Cria um commit na branch padrão.

    `changes` mapeia caminho → texto, BlobRef (reusa o blob) ou None
    para apagar. Devolve o commit criado e os SHAs dos blobs gravados.
    """
    if not changes:
        raise ValueError('Nenhum arquivo para commitar')
    head = _normalize_head(base) if base else head_commit()
    try:
        return _commit_on_head(
            head, changes, message, author_name, author_email
        )
    except GitHubError as exc:
        if exc.status not in _CONFLICT_STATUSES:
            raise
        clear_cached_head()
        head = head_commit(force=True)
        try:
            return _commit_on_head(
                head, changes, message, author_name, author_email
            )
        except GitHubError as retry_exc:
            if retry_exc.status in _CONFLICT_STATUSES:
                raise GitHubError(
                    retry_exc.status,
                    'Não foi possível atualizar a branch '
                    '(conflito de commit). Tente de novo.',
                ) from retry_exc
            raise


def create_tag(tag: str, sha: str) -> None:
    github_request(
        f'{repo_api()}/git/refs',
        method='POST',
        body={'ref': f'refs/tags/{tag}', 'sha': sha},
    )
