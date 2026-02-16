from __future__ import annotations

import csv
from pathlib import Path

from src.models import Ticket

_REQUIRED_COLUMNS = {"title", "description", "project_path"}


def _split_csv_list(value: str) -> list[str]:
    """Split a comma-separated string into a list, stripping whitespace."""
    if not value.strip():
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def parse_csv(path: str | Path) -> list[Ticket]:
    """Parse a CSV file into a list of Ticket objects.

    Raises ValueError for missing required columns or fields.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"CSV file not found: {path}")

    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        if reader.fieldnames is None:
            raise ValueError("CSV file is empty or has no header row")

        missing_cols = _REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing_cols:
            raise ValueError(f"CSV missing required columns: {', '.join(sorted(missing_cols))}")

        tickets: list[Ticket] = []
        for row_num, row in enumerate(reader, start=2):  # row 1 is header
            # Strip whitespace from all values
            row = {k: v.strip() for k, v in row.items()}

            for col in _REQUIRED_COLUMNS:
                if not row.get(col):
                    raise ValueError(f"Row {row_num}: missing required field '{col}'")

            tickets.append(
                Ticket(
                    title=row["title"],
                    description=row["description"],
                    project_path=row["project_path"],
                    labels=_split_csv_list(row.get("labels", "")),
                    priority=row.get("priority", "").strip() or "medium",
                    assignee=row.get("assignee", "").strip(),
                    issue_type=row.get("issue_type", "").strip() or "task",
                    target_branch=row.get("target_branch", "").strip() or "main",
                    context_files=_split_csv_list(row.get("context_files", "")),
                )
            )

    if not tickets:
        raise ValueError("CSV file contains no data rows")

    return tickets
