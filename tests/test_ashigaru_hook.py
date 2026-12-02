"""ashigaru-hook: `ashigaru hook` once the Desk is configured, nothing before."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "rootfs/usr/libexec/claude-seat/ashigaru-hook"
EVENT = '{"hook_event_name": "UserPromptSubmit", "prompt": "hi"}'


class AshigaruHookTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # A stand-in ashigaru that records its argv and what it read.
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        self.calls = self.root / "calls"
        stub = bin_dir / "ashigaru"
        stub.write_text(f'#!/bin/sh\necho "$*" >> {self.calls}\ncat >> {self.calls}\n')
        stub.chmod(0o755)
        self.key = self.root / "key"
        self.key.write_text("secret\n")
        self.path = f"{bin_dir}:{os.environ['PATH']}"

    def run_hook(self, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(HOOK), *args],
            input=EVENT,
            env={"PATH": self.path, "HOME": str(self.root), **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_skipped(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        self.assertFalse(self.calls.exists())

    def test_it_runs_ashigaru_hook_with_the_event(self) -> None:
        env = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY_FILE": str(self.key)}
        result = self.run_hook(env, "prompt-submit")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.calls.read_text(), f"hook prompt-submit\n{EVENT}")

    def test_a_key_in_the_environment_is_a_key(self) -> None:
        env = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY": "secret"}
        self.assertEqual(self.run_hook(env, "stop").returncode, 0)
        self.assertTrue(self.calls.read_text().startswith("hook stop\n"))

    def test_without_a_url_it_does_nothing(self) -> None:
        self.assert_skipped(self.run_hook({"ASHIGARU_API_KEY_FILE": str(self.key)}, "stop"))

    def test_without_a_key_it_does_nothing(self) -> None:
        self.assert_skipped(self.run_hook({"ASHIGARU_URL": "https://desk.example"}, "stop"))

    def test_a_key_file_not_yet_staged_is_no_key(self) -> None:
        env = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY_FILE": str(self.root / "nope")}
        self.assert_skipped(self.run_hook(env, "stop"))

    def test_configured_without_the_cli_says_so_and_exits_0(self) -> None:
        # A PATH with cat and nothing else, so an ashigaru on this host is not found.
        bare = self.root / "bare"
        bare.mkdir()
        (bare / "cat").symlink_to(shutil.which("cat") or "/bin/cat")
        env = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY": "secret"}
        result = subprocess.run(
            [shutil.which("sh") or "/bin/sh", str(HOOK), "stop"],
            input=EVENT,
            env={"PATH": str(bare), "HOME": str(self.root), **env},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("not installed", result.stderr)

    def test_it_is_executable(self) -> None:
        self.assertTrue(HOOK.stat().st_mode & 0o111)


STALE = (
    "Ashigaru Desk: this session is stale: seat 'S' session x has ended; /clear to rejoin. Any earlier "
    "Desk assignment is no longer yours: stop work on it and do not push, comment or report on it. Ask "
    "for /clear to rejoin."
)


class NextRejoinTest(unittest.TestCase):
    """`next` on a session the Desk ended: an idle, unattended seat in tmux types /clear (a2168)."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        self.typed = self.root / "typed"
        # A stand-in ashigaru whose `hook next` says what $NEXT_SAYS says and exits $NEXT_EXIT, and a
        # stand-in tmux that records what it was told to type.
        stub = bin_dir / "ashigaru"
        stub.write_text('#!/bin/sh\ncat > /dev/null\nprintf "%s\\n" "$NEXT_SAYS" >&2\nexit "$NEXT_EXIT"\n')
        stub.chmod(0o755)
        tmux = bin_dir / "tmux"
        tmux.write_text(f'#!/bin/sh\necho "$*" >> {self.typed}\n')
        tmux.chmod(0o755)
        (self.root / ".claude").mkdir()
        self.state = self.root / ".claude/seat-state.json"
        self.seat({"state": "free", "turn": "idle"})
        self.env = {
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "HOME": str(self.root),
            "TMPDIR": str(self.root),
            "ASHIGARU_URL": "https://desk.example",
            "ASHIGARU_API_KEY": "secret",
            "TMUX_PANE": "%0",
            "NEXT_SAYS": STALE,
            "NEXT_EXIT": "2",
        }

    def seat(self, state: dict[str, str]) -> None:
        self.state.write_text(json.dumps(state))

    def run_next(self, **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(HOOK), "next"],
            input='{"hook_event_name": "SessionStart", "source": "resume"}',
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_told_the_model(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 2)
        self.assertIn(STALE, result.stderr)
        self.assertFalse(self.typed.exists())

    def test_an_idle_seat_types_clear_into_its_own_pane(self) -> None:
        result = self.run_next()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(STALE, result.stderr)
        self.assertEqual(self.typed.read_text(), "send-keys -t %0 -l /clear\nsend-keys -t %0 Enter\n")

    def test_a_seat_mid_turn_is_told_instead(self) -> None:
        self.seat({"state": "free", "turn": "active"})
        self.assert_told_the_model(self.run_next())

    def test_a_seat_a_person_is_driving_is_told_instead(self) -> None:
        self.seat({"state": "busy", "owner": "manual", "turn": "idle"})
        self.assert_told_the_model(self.run_next())

    def test_without_seat_state_it_is_told_instead(self) -> None:
        self.state.unlink()
        self.assert_told_the_model(self.run_next())

    def test_outside_tmux_it_is_told_instead(self) -> None:
        self.env.pop("TMUX_PANE")
        self.assert_told_the_model(self.run_next())

    def test_a_brief_still_wakes_the_session(self) -> None:
        result = self.run_next(NEXT_SAYS="Desk assignment a1 (lane l): do the thing")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Desk assignment a1", result.stderr)
        self.assertFalse(self.typed.exists())

    def test_a_wait_that_ran_out_passes_through(self) -> None:
        result = self.run_next(NEXT_SAYS="", NEXT_EXIT="0")
        self.assertEqual(result.returncode, 0)
        self.assertFalse(self.typed.exists())

    def test_it_leaves_no_temporary_file(self) -> None:
        self.run_next()
        self.run_next(NEXT_SAYS="brief")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), [".claude", "bin", "typed"])
