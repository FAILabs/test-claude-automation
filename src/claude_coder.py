from __future__ import annotations

import json
import logging

import anthropic

from src.models import CodeChange, FormattedIssue
from src.retry import retry

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a senior software engineer. Given a GitLab issue description \
and optionally the contents of relevant source files, produce the code \
changes needed to resolve the issue.

Respond in this exact JSON format:
{
  "files": {
    "path/to/file.py": "full file content after changes"
  },
  "commit_message": "Short imperative commit message (max 72 chars)",
  "explanation": "Brief explanation of what was changed and why"
}

Rules:
- Return ONLY valid JSON. No markdown fences or extra text.
- Include the FULL file content for each changed file, not just diffs.
- If creating a new file, include its full content.
- Keep changes minimal and focused on the issue requirements."""


@retry(max_attempts=2, backoff_base=3)
def generate_code(
    client: anthropic.Anthropic,
    issue: FormattedIssue,
    file_contents: dict[str, str],
    model: str = "claude-sonnet-4-20250514",
) -> CodeChange:
    """Call the Anthropic API to generate code changes for a formatted issue."""
    logger.info("Generating code with Claude for: %s", issue.title)

    context = ""
    if file_contents:
        context = "\n\nExisting file contents:\n"
        for path, content in file_contents.items():
            context += f"\n--- {path} ---\n{content}\n"

    response = client.messages.create(
        model=model,
        max_tokens=4096,
        system=SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Issue: {issue.title}\n\n{issue.description_md}{context}",
            }
        ],
    )

    raw_text = response.content[0].text
    logger.debug("Claude response:\n%s", raw_text)

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Claude returned invalid JSON: {e}\nRaw: {raw_text[:500]}") from e

    if "files" not in data or "commit_message" not in data:
        raise ValueError(f"Claude response missing required keys. Got: {list(data.keys())}")

    return CodeChange(
        files=data["files"],
        commit_message=data["commit_message"],
        explanation=data.get("explanation", ""),
    )
