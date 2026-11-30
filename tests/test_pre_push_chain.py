"""The seat pre-push chain: ashigaru before, the repo hook, ashigaru after; a failure stops it."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHAIN = ROOT / "rootfs/usr/libexec/claude-seat/pre-push"
REFS = "refs/heads/fix/a7-x abc refs/heads/fix/a7-x 000\nrefs/heads/main def refs/heads/main 111\n"


class PrePushChainTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.hooks = self.root / "hooks"
        self.hooks.mkdir()
        shutil.copy(CHAIN, self.hooks / "pre-push")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "log"

    def stub(self, path: Path, name: str, status: int = 0, help_text: str = "") -> None:
        """A stand-in that logs its name, argv and stdin, then exits `status`; `--help` prints help_text."""
        path.write_text(
            "#!/bin/sh\n"
            f'case "$*" in *--help*) printf "%s\\n" "{help_text}"; exit 0;; esac\n'
            f'printf "%s\\n" "{name} $*" >> {self.log}\n'
            f"sed 's/^/  /' >> {self.log}\n"
            f"exit {status}\n"
        )
        path.chmod(0o755)

    def ashigaru(self, before: int = 0, after: int = 0, has_step: bool = True) -> None:
        help_text = "{session-start,stop,pre-push}" if has_step else "{session-start,stop}"
        script = self.bin / "ashigaru"
        script.write_text(
            "#!/bin/sh\n"
            f'case "$*" in *--help*) printf "%s\\n" "{help_text}"; exit 0;; esac\n'
            f'printf "%s\\n" "ashigaru $*" >> {self.log}\n'
            f"sed 's/^/  /' >> {self.log}\n"
            f'case "$3" in before) exit {before};; after) exit {after};; esac\n'
        )
        script.chmod(0o755)

    def push(self, refs: str = REFS) -> subprocess.CompletedProcess[str]:
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": str(self.root)}
        return subprocess.run(
            [str(self.hooks / "pre-push"), "origin", "https://github.com/crunchtools/x"],
            input=refs,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def ran(self) -> list[str]:
        return [line for line in self.log.read_text().splitlines() if not line.startswith("  ")]

    def test_before_the_repos_hook_then_after_each_with_the_refs_and_args(self) -> None:
        self.ashigaru()
        self.stub(self.hooks / "pre-push.sdlc", "sdlc")
        result = self.push()
        self.assertEqual(result.returncode, 0, result.stderr)
        args = "origin https://github.com/crunchtools/x"
        self.assertEqual(
            self.ran(),
            [f"ashigaru hook pre-push before {args}", f"sdlc {args}", f"ashigaru hook pre-push after {args}"],
        )
        fed = "".join(f"  {line}\n" for line in REFS.splitlines())
        self.assertEqual(self.log.read_text().count(fed), 3)

    def test_a_refusal_before_stops_the_push_and_runs_nothing_else(self) -> None:
        self.ashigaru(before=1)
        self.stub(self.hooks / "pre-push.sdlc", "sdlc")
        result = self.push()
        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            self.ran(), ["ashigaru hook pre-push before origin https://github.com/crunchtools/x"]
        )

    def test_a_failing_repo_hook_stops_before_the_pass_is_recorded(self) -> None:
        self.ashigaru()
        self.stub(self.hooks / "pre-push.sdlc", "sdlc", status=3)
        result = self.push()
        self.assertEqual(result.returncode, 3)
        self.assertNotIn("after", self.log.read_text())

    def test_a_refusal_after_stops_the_push(self) -> None:
        self.ashigaru(after=1)
        self.stub(self.hooks / "pre-push.sdlc", "sdlc")
        self.assertEqual(self.push().returncode, 1)

    def test_without_ashigaru_only_the_repos_hook_runs(self) -> None:
        self.stub(self.hooks / "pre-push.sdlc", "sdlc", status=4)
        self.assertEqual(self.push().returncode, 4)
        self.assertEqual(self.ran(), ["sdlc origin https://github.com/crunchtools/x"])

    def test_an_ashigaru_without_the_step_is_passed_over(self) -> None:
        # The image's pinned ashigaru predates `hook pre-push`; its parser would refuse it.
        self.ashigaru(before=2, after=2, has_step=False)
        self.stub(self.hooks / "pre-push.sdlc", "sdlc")
        self.assertEqual(self.push().returncode, 0)
        self.assertEqual(self.ran(), ["sdlc origin https://github.com/crunchtools/x"])

    def test_nothing_pushed_feeds_nothing(self) -> None:
        self.ashigaru()
        self.stub(self.hooks / "pre-push.sdlc", "sdlc")
        self.assertEqual(self.push(refs="").returncode, 0)
        self.assertEqual(len(self.ran()), 3)
        self.assertNotIn("  ", self.log.read_text())


class TemplateWiringTest(unittest.TestCase):
    # pre-commit's generated hook keeps running sdlc's stage, under a name the chain calls.
    def test_the_template_pre_push_is_the_chain_around_pre_commits_hook(self) -> None:
        text = (ROOT / "Containerfile").read_text()
        hooks = "/usr/share/developer/git-template/hooks"
        self.assertRegex(text, rf"mv {re.escape(hooks)}/pre-push \\\s+{re.escape(hooks)}/pre-push\.sdlc")
        self.assertRegex(
            text, rf"install -m 0755 /usr/libexec/claude-seat/pre-push \\\s+{re.escape(hooks)}/pre-push"
        )
        self.assertLess(
            text.index("COPY rootfs/ /"), text.index("install -m 0755 /usr/libexec/claude-seat/pre-push")
        )
        self.assertTrue(os.access(CHAIN, os.X_OK))


if __name__ == "__main__":
    unittest.main()
