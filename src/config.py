from __future__ import annotations

import os
import sys

from dotenv import load_dotenv

load_dotenv()

_REQUIRED_KEYS = ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GITLAB_PAT")


class Config:
    """Central configuration loaded from environment / .env file."""

    def __init__(self) -> None:
        missing = [k for k in _REQUIRED_KEYS if not os.getenv(k)]
        if missing:
            print(
                f"Missing required env vars: {', '.join(missing)}\n"
                "Copy .env.example to .env and fill in your keys.",
                file=sys.stderr,
            )
            raise SystemExit(1)

        self.openai_api_key: str = os.environ["OPENAI_API_KEY"]
        self.anthropic_api_key: str = os.environ["ANTHROPIC_API_KEY"]
        self.gitlab_pat: str = os.environ["GITLAB_PAT"]
        self.gitlab_url: str = os.getenv("GITLAB_URL", "https://gitlab.com")
        self.gitlab_graphql_url: str = f"{self.gitlab_url}/api/graphql"
        self.work_dir: str = os.getenv("WORK_DIR", "/tmp/ticket-auto-repos")
        self.openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o")
        self.anthropic_model: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        self.log_level: str = os.getenv("LOG_LEVEL", "INFO")
