from __future__ import annotations

import argparse
import logging
import sys

import anthropic
import openai

from src.claude_coder import generate_code
from src.config import Config
from src.csv_parser import parse_csv
from src.git_ops import (
    create_branch_and_apply,
    ensure_repo,
    read_context_files,
    slugify,
)
from src.gitlab_client import create_issue, create_merge_request
from src.openai_formatter import format_ticket
from src.state_tracker import StateTracker

logger = logging.getLogger(__name__)


def _setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Automate the ticket-to-merge-request pipeline.",
    )
    parser.add_argument("csv_file", help="Path to the tickets CSV file")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Format issues with OpenAI but don't create them in GitLab",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from state.json, skipping completed tickets",
    )
    parser.add_argument(
        "--skip-code",
        action="store_true",
        help="Create GitLab issues only, skip code generation and MR creation",
    )
    parser.add_argument(
        "--state-file",
        default="state.json",
        help="Path to the state tracking file (default: state.json)",
    )
    args = parser.parse_args(argv)

    config = Config()
    _setup_logging(config.log_level)

    # Parse all tickets upfront (fail fast on bad CSV)
    tickets = parse_csv(args.csv_file)
    logger.info("Loaded %d tickets from %s", len(tickets), args.csv_file)

    state = StateTracker(args.state_file)
    openai_client = openai.OpenAI(api_key=config.openai_api_key)
    anthropic_client = anthropic.Anthropic(api_key=config.anthropic_api_key)

    succeeded = 0
    failed = 0

    for idx, ticket in enumerate(tickets):
        row_id = str(idx)
        row_state = state.get(row_id)

        if args.resume and state.is_completed(row_id):
            logger.info("Skipping completed ticket %d: %s", idx, ticket.title)
            succeeded += 1
            continue

        logger.info("--- Processing ticket %d/%d: %s ---", idx + 1, len(tickets), ticket.title)

        try:
            # Step 1: Format with OpenAI
            formatted = None
            if not state.past_step(row_id, "parsed"):
                formatted = format_ticket(
                    openai_client, ticket, model=config.openai_model
                )
                state.update(row_id, "parsed")
                if args.dry_run:
                    print(f"\n{'='*60}")
                    print(f"TICKET: {formatted.title}")
                    print(f"{'='*60}")
                    print(formatted.description_md)
                    print()
                    succeeded += 1
                    continue
            elif args.dry_run:
                succeeded += 1
                continue

            # Step 2: Create GitLab issue
            issue = None
            if not state.past_step(row_id, "issue_created"):
                if formatted is None:
                    # Resuming — need to re-format
                    formatted = format_ticket(
                        openai_client, ticket, model=config.openai_model
                    )

                issue = create_issue(
                    config,
                    ticket.project_path,
                    formatted.title,
                    formatted.description_md,
                    labels=formatted.labels,
                    assignee_username=ticket.assignee,
                )
                state.update(
                    row_id,
                    "issue_created",
                    issue_iid=issue.iid,
                    issue_url=issue.web_url,
                )
            else:
                # Restore issue info from state
                issue_iid = row_state.get("issue_iid")
                issue_url = row_state.get("issue_url")
                if issue_iid is not None:
                    from src.models import GitLabIssue

                    issue = GitLabIssue(
                        iid=issue_iid,
                        web_url=issue_url or "",
                        project_path=ticket.project_path,
                    )

            if args.skip_code:
                state.update(row_id, "mr_created")
                logger.info("Issue created (skip-code): %s", issue.web_url if issue else "N/A")
                succeeded += 1
                continue

            # Step 3: Generate code with Claude
            changes = None
            if not state.past_step(row_id, "code_generated"):
                if formatted is None:
                    formatted = format_ticket(
                        openai_client, ticket, model=config.openai_model
                    )

                repo = ensure_repo(
                    ticket.project_path,
                    config.gitlab_url,
                    config.gitlab_pat,
                    config.work_dir,
                )
                file_contents = read_context_files(repo, ticket.context_files)
                changes = generate_code(
                    anthropic_client,
                    formatted,
                    file_contents,
                    model=config.anthropic_model,
                )
                state.update(row_id, "code_generated")

            # Step 4: Branch, commit, push
            branch_name = None
            if not state.past_step(row_id, "branch_pushed"):
                if issue is None:
                    raise RuntimeError("Cannot create branch: issue info not available")
                if changes is None:
                    raise RuntimeError("Cannot create branch: code changes not available")

                branch_name = f"auto/issue-{issue.iid}-{slugify(ticket.title)}"

                if "repo" not in dir():
                    repo = ensure_repo(
                        ticket.project_path,
                        config.gitlab_url,
                        config.gitlab_pat,
                        config.work_dir,
                    )

                # Append issue reference to commit message
                changes.commit_message = f"{changes.commit_message}\n\nRefs #{issue.iid}"

                create_branch_and_apply(repo, branch_name, ticket.target_branch, changes)
                state.update(row_id, "branch_pushed", branch_name=branch_name)
            else:
                branch_name = row_state.get("branch_name")

            # Step 5: Create MR linked to issue
            if not state.past_step(row_id, "mr_created"):
                if issue is None:
                    raise RuntimeError("Cannot create MR: issue info not available")
                if branch_name is None:
                    raise RuntimeError("Cannot create MR: branch name not available")

                mr_description = (
                    f"Closes #{issue.iid}\n\n"
                    f"## Changes\n\n"
                    f"{changes.explanation if changes else 'Auto-generated changes.'}\n\n"
                    f"---\n"
                    f"*Auto-generated by ticket-automation pipeline.*"
                )

                mr_url = create_merge_request(
                    config,
                    ticket.project_path,
                    branch_name,
                    ticket.target_branch,
                    title=f"Resolve #{issue.iid}: {ticket.title}",
                    description=mr_description,
                )
                state.update(row_id, "mr_created", mr_url=mr_url)
                logger.info("Completed: issue=%s mr=%s", issue.web_url, mr_url)

            succeeded += 1

        except Exception:
            logger.exception("Failed on ticket %d: %s", idx, ticket.title)
            state.update(row_id, "failed", error=str(sys.exc_info()[1]))
            failed += 1
            continue

    # Print summary
    print(f"\nPipeline complete: {succeeded} succeeded, {failed} failed out of {len(tickets)}")
    if state.summary():
        print(f"State breakdown: {state.summary()}")


if __name__ == "__main__":
    main()
