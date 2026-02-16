from __future__ import annotations

from unittest.mock import MagicMock

from src.models import Ticket
from src.openai_formatter import format_ticket


class TestFormatTicket:
    def test_returns_formatted_issue(self) -> None:
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = MagicMock(
            choices=[
                MagicMock(
                    message=MagicMock(
                        content="## Summary\nFix the login bug.\n\n## Requirements\n- Validate email"
                    )
                )
            ]
        )

        ticket = Ticket(
            title="Fix login",
            description="Login is broken",
            project_path="mygroup/app",
            labels=["bug"],
            priority="high",
            issue_type="bug",
        )

        result = format_ticket(mock_client, ticket, model="gpt-4o")

        assert result.title == "Fix login"
        assert "## Summary" in result.description_md
        assert result.labels == ["bug"]
        assert result.ticket is ticket

        # Verify the OpenAI call was made correctly
        call_args = mock_client.chat.completions.create.call_args
        assert call_args.kwargs["model"] == "gpt-4o"
        assert call_args.kwargs["temperature"] == 0.3
        messages = call_args.kwargs["messages"]
        assert len(messages) == 2
        assert "bug" in messages[1]["content"].lower()


class TestFormatTicketAPICall:
    def test_includes_ticket_metadata_in_prompt(self) -> None:
        mock_client = MagicMock()
        mock_client.chat.completions.create.return_value = MagicMock(
            choices=[MagicMock(message=MagicMock(content="## Summary\nTest"))]
        )

        ticket = Ticket(
            title="Add feature",
            description="Build a dashboard",
            project_path="mygroup/app",
            issue_type="feature",
            priority="low",
        )

        format_ticket(mock_client, ticket)

        user_msg = mock_client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
        assert "feature" in user_msg
        assert "low" in user_msg
        assert "Add feature" in user_msg
        assert "Build a dashboard" in user_msg
