from __future__ import annotations

import logging
from typing import Any

import requests

from src.config import Config
from src.models import GitLabIssue
from src.retry import retry

logger = logging.getLogger(__name__)


class GitLabAPIError(Exception):
    """Raised when a GitLab GraphQL request fails."""


@retry(max_attempts=3, backoff_base=2)
def _graphql_request(config: Config, query: str, variables: dict[str, Any] | None = None) -> dict:
    """Execute a GraphQL request against the GitLab API."""
    response = requests.post(
        config.gitlab_graphql_url,
        json={"query": query, "variables": variables or {}},
        headers={"Authorization": f"Bearer {config.gitlab_pat}"},
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()

    if "errors" in data:
        raise GitLabAPIError(f"GraphQL errors: {data['errors']}")

    return data["data"]


def get_project_id(config: Config, project_path: str) -> str:
    """Get the global ID for a GitLab project by its full path."""
    query = """
    query($fullPath: ID!) {
        project(fullPath: $fullPath) {
            id
        }
    }
    """
    data = _graphql_request(config, query, {"fullPath": project_path})
    project = data.get("project")
    if not project:
        raise GitLabAPIError(f"Project not found: {project_path}")
    return project["id"]


def create_issue(
    config: Config,
    project_path: str,
    title: str,
    description: str,
    labels: list[str] | None = None,
    assignee_username: str = "",
) -> GitLabIssue:
    """Create a GitLab issue via GraphQL mutation."""
    logger.info("Creating GitLab issue: %s (project: %s)", title, project_path)

    mutation = """
    mutation($input: CreateIssueInput!) {
        createIssue(input: $input) {
            issue {
                iid
                webUrl
            }
            errors
        }
    }
    """
    input_vars: dict[str, Any] = {
        "projectPath": project_path,
        "title": title,
        "description": description,
    }
    if labels:
        input_vars["labels"] = labels
    if assignee_username:
        input_vars["assigneeUsernames"] = [assignee_username]

    data = _graphql_request(config, mutation, {"input": input_vars})
    result = data["createIssue"]

    if result["errors"]:
        raise GitLabAPIError(f"createIssue errors: {result['errors']}")

    issue = result["issue"]
    logger.info("Created issue #%s: %s", issue["iid"], issue["webUrl"])

    return GitLabIssue(
        iid=issue["iid"],
        web_url=issue["webUrl"],
        project_path=project_path,
    )


def create_merge_request(
    config: Config,
    project_path: str,
    source_branch: str,
    target_branch: str,
    title: str,
    description: str,
) -> str:
    """Create a GitLab merge request via GraphQL mutation. Returns the MR web URL."""
    logger.info("Creating MR: %s (project: %s)", title, project_path)

    mutation = """
    mutation($input: MergeRequestCreateInput!) {
        mergeRequestCreate(input: $input) {
            mergeRequest {
                webUrl
            }
            errors
        }
    }
    """
    variables = {
        "input": {
            "projectPath": project_path,
            "sourceBranch": source_branch,
            "targetBranch": target_branch,
            "title": title,
            "description": description,
        }
    }

    data = _graphql_request(config, mutation, variables["input"])
    result = data["mergeRequestCreate"]

    if result["errors"]:
        raise GitLabAPIError(f"mergeRequestCreate errors: {result['errors']}")

    mr_url = result["mergeRequest"]["webUrl"]
    logger.info("Created MR: %s", mr_url)
    return mr_url
