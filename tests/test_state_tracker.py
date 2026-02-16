from __future__ import annotations

from pathlib import Path

from src.state_tracker import StateTracker


class TestStateTracker:
    def test_update_and_get(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        tracker.update("0", "parsed")
        assert tracker.get("0")["status"] == "parsed"

    def test_past_step(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        tracker.update("0", "issue_created")

        assert tracker.past_step("0", "parsed")
        assert tracker.past_step("0", "issue_created")
        assert not tracker.past_step("0", "code_generated")
        assert not tracker.past_step("0", "mr_created")

    def test_past_step_unknown_row(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        assert not tracker.past_step("999", "parsed")

    def test_past_step_failed(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        tracker.update("0", "failed", error="something broke")
        assert not tracker.past_step("0", "parsed")

    def test_is_completed(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        tracker.update("0", "mr_created")
        assert tracker.is_completed("0")
        assert not tracker.is_completed("1")

    def test_persistence(self, tmp_path: Path) -> None:
        state_path = str(tmp_path / "state.json")
        tracker1 = StateTracker(state_path)
        tracker1.update("0", "issue_created", issue_iid=42)

        # Load from disk
        tracker2 = StateTracker(state_path)
        assert tracker2.get("0")["status"] == "issue_created"
        assert tracker2.get("0")["issue_iid"] == 42

    def test_summary(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        tracker.update("0", "mr_created")
        tracker.update("1", "mr_created")
        tracker.update("2", "failed")

        summary = tracker.summary()
        assert summary == {"mr_created": 2, "failed": 1}

    def test_extra_kwargs_stored(self, tmp_path: Path) -> None:
        tracker = StateTracker(str(tmp_path / "state.json"))
        tracker.update("0", "branch_pushed", branch_name="auto/issue-1-fix")
        assert tracker.get("0")["branch_name"] == "auto/issue-1-fix"
