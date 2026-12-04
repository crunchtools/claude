"""ashigaru-pane: `ashigaru pane` once the Desk is configured, nothing before."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PANE = Path(__file__).resolve().parent.parent / "rootfs/usr/libexec/claude-seat/ashigaru-pane"
CONFIGURED = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY": "secret"}


class AshigaruPaneTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.calls = self.root / "calls"
        self.stub(0)
        self.key = self.root / "key"
        self.key.write_text("secret\n")

    def stub(self, help_status: int) -> None:
        # A stand-in ashigaru that records its argv; `pane --help` exits help_status.
        stub = self.bin / "ashigaru"
        stub.write_text(
            f'#!/bin/sh\n[ "$*" = "pane --help" ] && exit {help_status}\n'
            f'echo "$*" >> {self.calls}\nenv >> {self.calls}\n'
        )
        stub.chmod(0o755)

    def run_pane(
        self, env: dict[str, str], *args: str, path: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [shutil.which("sh") or "/bin/sh", str(PANE), *args],
            env={"PATH": path or f"{self.bin}:{os.environ['PATH']}", "HOME": str(self.root), **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_skipped(self, result: subprocess.CompletedProcess[str]) -> None:
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")
        self.assertFalse(self.calls.exists())

    def test_it_runs_ashigaru_pane_with_its_arguments_and_environment(self) -> None:
        result = self.run_pane({**CONFIGURED, "ASHIGARU_PANE_TARGET": "=dev:0"}, "--once")
        self.assertEqual(result.returncode, 0, result.stderr)
        recorded = self.calls.read_text()
        self.assertTrue(recorded.startswith("pane --once\n"))
        self.assertIn("ASHIGARU_PANE_TARGET==dev:0\n", recorded)

    def test_a_key_file_is_a_key(self) -> None:
        env = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY_FILE": str(self.key)}
        self.assertEqual(self.run_pane(env).returncode, 0)
        self.assertTrue(self.calls.read_text().startswith("pane\n"))

    def test_without_a_url_it_does_nothing(self) -> None:
        self.assert_skipped(self.run_pane({"ASHIGARU_API_KEY": "secret"}))

    def test_without_a_key_it_does_nothing(self) -> None:
        self.assert_skipped(self.run_pane({"ASHIGARU_URL": "https://desk.example"}))

    def test_a_key_file_not_yet_staged_is_no_key(self) -> None:
        env = {"ASHIGARU_URL": "https://desk.example", "ASHIGARU_API_KEY_FILE": str(self.root / "nope")}
        self.assert_skipped(self.run_pane(env))

    def test_configured_without_the_cli_says_so_and_exits_0(self) -> None:
        bare = self.root / "bare"
        bare.mkdir()
        result = self.run_pane(CONFIGURED, path=str(bare))
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("not installed", result.stderr)

    def test_an_ashigaru_without_the_pane_command_says_so_and_exits_0(self) -> None:
        self.stub(2)
        result = self.run_pane(CONFIGURED)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("no pane command", result.stderr)
        self.assertFalse(self.calls.exists())

    def test_it_is_executable(self) -> None:
        self.assertTrue(PANE.stat().st_mode & 0o111)
