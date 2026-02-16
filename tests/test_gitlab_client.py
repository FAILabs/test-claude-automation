from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src.gitlab_client import GitLabAPIError, create_issue, get_project_id


def _mock_config() -> MagicMock:
    config = MagicMock()
    config.gitlab_graphql_url = "https://gitlab.com/api/graphql"
    config.gitlab_pat = "glpat-test"
    return config


class TestGetProjectID:
    @patch("src.gitlab_client.requests.post")
    def test_returns_project_id(self, mock_post: MagicMock) -> None:
        mock_post.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value={
                "data": {"project": {"id": "gid://gitlab/Project/123"}}
            }),
        )

        result = get_project_id(_mock_config(), "mygroup/myproject")
        assert result == "gid://gitlab/Project/123"

    @patch("src.gitlab_client.requests.post")
    def test_raises_on_missing_project(self, mock_post: MagicMock) -> None:
        mock_post.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value={"data": {"project": None}}),
        )

        with pytest.raises(GitLabAPIError, match="Project not found"):
            get_project_id(_mock_config(), "nonexistent/project")


class TestCreateIssue:
    @patch("src.gitlab_client.requests.post")
    def test_creates_issue_successfully(self, mock_post: MagicMock) -> None:
        mock_post.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value={
                "data": {
                    "createIssue": {
                        "issue": {"iid": 42, "webUrl": "https://gitlab.com/issue/42"},
                        "errors": [],
                    }
                }
            }),
        )

        issue = create_issue(
            _mock_config(),
            "mygroup/myproject",
            "Fix bug",
            "## Summary\nFix it",
            labels=["bug"],
        )

        assert issue.iid == 42
        assert issue.web_url == "https://gitlab.com/issue/42"
        assert issue.project_path == "mygroup/myproject"

    @patch("src.gitlab_client.requests.post")
    def test_raises_on_graphql_errors(self, mock_post: MagicMock) -> None:
        mock_post.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value={
                "errors": [{"message": "Unauthorized"}]
            }),
        )

        with pytest.raises(GitLabAPIError):
            create_issue(_mock_config(), "mygroup/myproject", "Fix", "desc")
