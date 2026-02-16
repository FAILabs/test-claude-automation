from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from src.csv_parser import parse_csv


def _write_csv(tmp_path: Path, content: str) -> Path:
    p = tmp_path / "tickets.csv"
    p.write_text(textwrap.dedent(content).strip(), encoding="utf-8")
    return p


class TestParseCSV:
    def test_basic_parsing(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path,
            """
            title,description,project_path,labels,priority
            Fix bug,The login is broken,mygroup/app,"bug,urgent",high
            Add feature,New dashboard,mygroup/app,,low
            """,
        )
        tickets = parse_csv(csv_path)
        assert len(tickets) == 2

        assert tickets[0].title == "Fix bug"
        assert tickets[0].description == "The login is broken"
        assert tickets[0].project_path == "mygroup/app"
        assert tickets[0].labels == ["bug", "urgent"]
        assert tickets[0].priority == "high"

        assert tickets[1].labels == []
        assert tickets[1].priority == "low"

    def test_defaults(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path,
            """
            title,description,project_path
            Do thing,Some description,mygroup/app
            """,
        )
        tickets = parse_csv(csv_path)
        assert tickets[0].priority == "medium"
        assert tickets[0].issue_type == "task"
        assert tickets[0].target_branch == "main"
        assert tickets[0].assignee == ""
        assert tickets[0].context_files == []

    def test_missing_required_column(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path,
            """
            title,description
            Fix bug,The login is broken
            """,
        )
        with pytest.raises(ValueError, match="missing required columns.*project_path"):
            parse_csv(csv_path)

    def test_missing_required_field_value(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path,
            """
            title,description,project_path
            Fix bug,,mygroup/app
            """,
        )
        with pytest.raises(ValueError, match="Row 2.*missing required field.*description"):
            parse_csv(csv_path)

    def test_empty_csv(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path,
            """
            title,description,project_path
            """,
        )
        with pytest.raises(ValueError, match="no data rows"):
            parse_csv(csv_path)

    def test_file_not_found(self, tmp_path: Path) -> None:
        with pytest.raises(FileNotFoundError):
            parse_csv(tmp_path / "nonexistent.csv")

    def test_context_files_parsing(self, tmp_path: Path) -> None:
        csv_path = _write_csv(
            tmp_path,
            """
            title,description,project_path,context_files
            Fix bug,Broken,mygroup/app,"src/app.py, src/utils.py"
            """,
        )
        tickets = parse_csv(csv_path)
        assert tickets[0].context_files == ["src/app.py", "src/utils.py"]
