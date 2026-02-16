from __future__ import annotations

import logging
import re
from pathlib import Path

import git

from src.models import CodeChange

logger = logging.getLogger(__name__)


def ensure_repo(
    project_path: str,
    gitlab_url: str,
    pat: str,
    work_dir: str,
) -> git.Repo:
    """Clone the repo if not already present, otherwise fetch latest."""
    repo_dir = Path(work_dir) / project_path.replace("/", "_")
    host = gitlab_url.removeprefix("https://").removeprefix("http://")
    clone_url = f"https://oauth2:{pat}@{host}/{project_path}.git"

    if repo_dir.exists():
        logger.info("Fetching latest for %s", project_path)
        repo = git.Repo(repo_dir)
        repo.remotes.origin.fetch()
        return repo

    logger.info("Cloning %s into %s", project_path, repo_dir)
    repo_dir.parent.mkdir(parents=True, exist_ok=True)
    return git.Repo.clone_from(clone_url, str(repo_dir))


def read_context_files(repo: git.Repo, file_paths: list[str]) -> dict[str, str]:
    """Read the contents of specified files from the repo working directory."""
    contents: dict[str, str] = {}
    for fpath in file_paths:
        full_path = Path(repo.working_dir) / fpath
        if full_path.is_file():
            contents[fpath] = full_path.read_text(encoding="utf-8")
        else:
            logger.warning("Context file not found: %s", fpath)
    return contents


def slugify(text: str, max_length: int = 50) -> str:
    """Convert text to a git-branch-safe slug."""
    slug = text.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug[:max_length].rstrip("-")


def create_branch_and_apply(
    repo: git.Repo,
    branch_name: str,
    target_branch: str,
    changes: CodeChange,
) -> None:
    """Create a branch from target, write file changes, commit, and push."""
    logger.info("Creating branch %s from %s", branch_name, target_branch)

    # Ensure we're on the target branch and up to date
    repo.git.checkout(target_branch)
    repo.git.pull("origin", target_branch)
    repo.git.checkout("-b", branch_name)

    # Write changed files
    for filepath, content in changes.files.items():
        full_path = Path(repo.working_dir) / filepath
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")
        repo.index.add([filepath])

    # Commit and push
    repo.index.commit(changes.commit_message)
    repo.remotes.origin.push(branch_name, set_upstream=True)
    logger.info("Pushed branch %s", branch_name)
