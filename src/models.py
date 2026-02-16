from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Ticket:
    """Raw row from CSV."""

    title: str
    description: str
    project_path: str
    labels: list[str] = field(default_factory=list)
    priority: str = "medium"
    assignee: str = ""
    issue_type: str = "task"
    target_branch: str = "main"
    context_files: list[str] = field(default_factory=list)


@dataclass
class FormattedIssue:
    """Output from OpenAI formatting step."""

    title: str
    description_md: str
    labels: list[str]
    ticket: Ticket


@dataclass
class GitLabIssue:
    """Created issue metadata."""

    iid: int
    web_url: str
    project_path: str


@dataclass
class CodeChange:
    """Output from Claude code generation."""

    files: dict[str, str]  # filepath -> new content
    commit_message: str
    explanation: str


@dataclass
class PipelineResult:
    """Final result for one ticket."""

    ticket: Ticket
    issue: GitLabIssue | None = None
    mr_url: str | None = None
    branch_name: str | None = None
    error: str | None = None
