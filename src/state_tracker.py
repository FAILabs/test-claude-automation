from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Ordered pipeline steps — each ticket progresses through these linearly.
STEPS = ("parsed", "issue_created", "code_generated", "branch_pushed", "mr_created")


class StateTracker:
    """Tracks per-ticket progress in a JSON file for resume capability."""

    def __init__(self, path: str = "state.json") -> None:
        self.path = Path(path)
        self._state: dict[str, dict[str, Any]] = {}
        if self.path.exists():
            self._state = json.loads(self.path.read_text(encoding="utf-8"))
            logger.info("Loaded state from %s (%d tickets)", self.path, len(self._state))

    def _save(self) -> None:
        self.path.write_text(json.dumps(self._state, indent=2), encoding="utf-8")

    def get(self, row_id: str) -> dict[str, Any]:
        return self._state.get(row_id, {})

    def update(self, row_id: str, status: str, **extra: Any) -> None:
        """Update the state for a ticket row."""
        if row_id not in self._state:
            self._state[row_id] = {}
        self._state[row_id]["status"] = status
        self._state[row_id].update(extra)
        self._save()
        logger.debug("State updated: row %s -> %s", row_id, status)

    def past_step(self, row_id: str, step: str) -> bool:
        """Check if a ticket has already completed the given step (or a later one)."""
        current = self._state.get(row_id, {}).get("status")
        if current is None:
            return False
        if current == "failed":
            return False
        try:
            return STEPS.index(current) >= STEPS.index(step)
        except ValueError:
            return False

    def is_completed(self, row_id: str) -> bool:
        """Check if a ticket has fully completed the pipeline."""
        return self._state.get(row_id, {}).get("status") == "mr_created"

    def is_failed(self, row_id: str) -> bool:
        return self._state.get(row_id, {}).get("status") == "failed"

    def summary(self) -> dict[str, int]:
        """Return a count of tickets in each state."""
        counts: dict[str, int] = {}
        for entry in self._state.values():
            status = entry.get("status", "unknown")
            counts[status] = counts.get(status, 0) + 1
        return counts
