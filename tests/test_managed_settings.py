"""The managed settings keep a seat from parking where no one can answer."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

MANAGED = (
    Path(__file__).resolve().parent.parent / "rootfs/etc/claude-code/managed-settings.d/40-claude-seat.json"
)


class PlanModeTest(unittest.TestCase):
    # A seat that enters plan mode leaves it through ExitPlanMode, whose
    # approval dialog only a person at the pane can answer. A cross-session
    # message cannot, so a dispatched seat sat there overnight (a314). The
    # brief a seat is dispatched with is the approved plan.
    def test_entering_plan_mode_is_denied(self) -> None:
        settings = json.loads(MANAGED.read_text())
        self.assertIn("EnterPlanMode", settings["permissions"]["deny"])


class NextRearmTest(unittest.TestCase):
    # `next` started only at SessionStart and exits once it hands over a
    # brief, so a working seat had no poller and the Desk's stall nudge could
    # not reach it (a2113). Every Stop re-arms it; flock keeps one per seat.
    def test_stop_rearms_next_under_a_lock(self) -> None:
        settings = json.loads(MANAGED.read_text())
        hooks = [hook for group in settings["hooks"]["Stop"] for hook in group["hooks"]]
        rearm = [hook for hook in hooks if hook["command"].endswith("ashigaru-hook next")]
        self.assertEqual(len(rearm), 1)
        self.assertTrue(rearm[0]["command"].startswith("flock -n -E 0 "))
        self.assertIn("${JOSUI_NAME", rearm[0]["command"])
        self.assertTrue(rearm[0]["async"])
        self.assertTrue(rearm[0]["asyncRewake"])
        self.assertEqual(rearm[0]["timeout"], 86400)


if __name__ == "__main__":
    unittest.main()
