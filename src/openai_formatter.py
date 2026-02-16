from __future__ import annotations

import logging

import openai

from src.models import FormattedIssue, Ticket
from src.retry import retry

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a technical project manager. Given a raw ticket description, \
format it into a GitLab issue body with these markdown sections:

## Summary
(1-2 sentence overview)

## Requirements
(Bulleted list of specific requirements)

## Acceptance Criteria
(Bulleted list of testable criteria)

## Technical Notes
(Implementation hints, if inferable from the description. Omit this section if nothing useful can be inferred.)

Return ONLY the markdown body. Do not include the title or any fenced code blocks wrapping the output."""


@retry(max_attempts=3, backoff_base=2)
def format_ticket(
    client: openai.OpenAI,
    ticket: Ticket,
    model: str = "gpt-4o",
) -> FormattedIssue:
    """Send a ticket description to OpenAI and return a formatted GitLab issue."""
    logger.info("Formatting ticket with OpenAI: %s", ticket.title)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"Issue type: {ticket.issue_type}\n"
                    f"Priority: {ticket.priority}\n"
                    f"Title: {ticket.title}\n"
                    f"Description: {ticket.description}"
                ),
            },
        ],
        temperature=0.3,
    )

    body = response.choices[0].message.content or ""
    logger.debug("OpenAI response:\n%s", body)

    return FormattedIssue(
        title=ticket.title,
        description_md=body,
        labels=ticket.labels,
        ticket=ticket,
    )
