"""seat-rejoin and `ashigaru-hook next`: a seat whose session the Desk ended types /clear (a2168)."""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SEAT = Path(__file__).resolve().parent.parent / "rootfs/usr/libexec/claude-seat"
REJOIN = SEAT / "seat-rejoin"
HOOK = SEAT / "ashigaru-hook"
RULE = "─" * 60
EMPTY = f"╭ Claude Code\n\n❯ hi\n● hello\n{RULE}\n❯ \n{RULE}\n  Opus | 2%\n  ⏵⏵ bypass permissions on\n"
HALF_TYPED = EMPTY.replace("\n❯ \n", "\n❯ fix the te\n")
# After typing: Claude Code shows the line with a no-break space, and the race shows a person's keystrokes.
TYPED = EMPTY.replace("\n❯ \n", "\n❯\xa0/clear\n").replace(
    "╭ Claude Code\n", "╭ Claude Code\n  ❯ /clear  Start a new session\n"
)
RACE = EMPTY.replace("\n❯ \n", "\n❯ rm -rf x/clear\n")
# A keystroke that landed while /clear was being typed: the line no longer ends with what was typed.
INTERLEAVED = EMPTY.replace("\n❯ \n", "\n❯ /clxear\n")
TWO_LINES = EMPTY.replace("\n❯ \n", "\n❯ first line\n  second\n")
SUMMARY_DIALOG = (
    f"╭ Claude Code\n{RULE}\n This session is 3h old and 210k tokens.\n"
    " Resuming the full session will consume a substantial portion of your usage limits.\n"
    " ❯ 1. Resume from summary (recommended)\n"
    "   2. Resume full session as-is\n"
    "   3. Don't ask me again\n"
)
BYPASS_DIALOG = (
    f"{RULE}\n  WARNING: Claude Code running in Bypass Permissions mode\n  ❯ No, exit\n    Yes, I accept\n"
)
STALE = (
    "Ashigaru Desk: this session is stale: seat 'S' session old has ended; /clear to rejoin. Any earlier "
    "Desk assignment is no longer yours: stop work on it and do not push, comment or report on it. Ask "
    "for /clear to rejoin."
)
# A stand-in tmux: the pane's mode, screen and clients' last keystroke (before and once input is
# off) from the environment, each command of a `;` list logged, and on Enter the new session started
# (REGISTER=yes registered with the Desk, slow only started).
TMUX = """#!/bin/sh
run() {
  echo "$*" >> "$TMUX_LOG"
  case "$1" in
  display-message) echo "${PANE_MODE:-0}" ;;
  list-clients) if [ -e "$STATE/off" ]; then echo "${ACTIVE_OFF:-${ACTIVE:-}}"; else echo "${ACTIVE:-}"; fi ;;
  capture-pane) if [ -e "$STATE/typed" ]; then cat "$AFTER"; else cat "$SCREEN"; fi ;;
  select-pane)
    case "$*" in *-d*) : > "$STATE/off" ;; *) rm -f "$STATE/off" ;; esac
    case "$*" in *-e*) [ -z "${ON_FAILS:-}" ] || [ ! -e "$STATE/entered" ] || return 1 ;; esac ;;
  send-keys)
    if [ -n "${SEND_FAILS:-}" ]; then echo "no server running" >&2; return 1; fi
    case "$*" in *" -l /clear") : > "$STATE/typed" ;; *BSpace*) rm -f "$STATE/typed" ;; esac
    case "$*" in *Enter)
      : > "$STATE/entered"
      [ -z "${REGISTER:-}" ] || echo new-session > "$STATE/latest-session"
      [ "${REGISTER:-}" != yes ] || : > "$STATE/registered-new-session"
      [ -z "${BLOCK_RECORD:-}" ] || mkdir "$STATE/rejoin.tmp" ;;
    esac ;;
  esac
}
echo "$*" | tr ';' '\\n' | while read -r line; do run $line || exit 1; done
"""


class Fixture(unittest.TestCase):
    """A seat in a stand-in tmux pane, its seat-state and the hooks' tmpfs; no tests of its own."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        tmux = self.bin / "tmux"
        tmux.write_text(TMUX)
        tmux.chmod(0o755)
        self.log = self.root / "tmux.log"
        self.screen = self.root / "screen"
        self.screen.write_text(EMPTY)
        self.after = self.root / "after"
        self.after.write_text(TYPED)
        self.state = self.root / "run/ashigaru"
        self.state.mkdir(parents=True, mode=0o700)
        (self.state / "latest-session").write_text("old")
        (self.root / ".claude").mkdir()
        self.seat({"state": "free", "turn": "idle"})
        self.env = {
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "HOME": str(self.root),
            "TMPDIR": str(self.root),
            "XDG_RUNTIME_DIR": str(self.root / "run"),
            "TMUX_PANE": "%0",
            "TMUX_LOG": str(self.log),
            "SCREEN": str(self.screen),
            "AFTER": str(self.after),
            "STATE": str(self.state),
            "REGISTER": "yes",
            "SEAT_REJOIN_VERIFY_SECONDS": "1",
        }

    def seat(self, state: dict[str, str] | str) -> None:
        text = state if isinstance(state, str) else json.dumps(state)
        (self.root / ".claude/seat-state.json").write_text(text)

    def rejoin(self, session: str = "old", **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(REJOIN)],
            input=json.dumps({"hook_event_name": "SessionStart", "session_id": session}),
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def typed(self) -> list[str]:
        calls = self.log.read_text().splitlines() if self.log.exists() else []
        return [call for call in calls if call.startswith("send-keys")]

    def panes(self) -> list[str]:
        return [call for call in self.log.read_text().splitlines() if call.startswith("select-pane")]

    def record(self) -> dict[str, object]:
        return json.loads((self.state / "rejoin.json").read_text())

    def assert_refused(self, result: subprocess.CompletedProcess[str], why: str) -> None:
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn(why, result.stderr)
        self.assertEqual(self.typed(), [])


class SeatRejoinTest(Fixture):
    def test_an_idle_seat_types_clear_and_waits_for_the_desk(self) -> None:
        result = self.rejoin()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("registered new-session", result.stdout)
        self.assertEqual(self.typed(), ["send-keys -t %0 -l /clear", "send-keys -t %0 Enter"])
        self.assertEqual(self.record()["failures"], 0)

    def test_a_new_session_the_desk_never_registered_is_a_failure(self) -> None:
        result = self.rejoin(REGISTER="slow")
        self.assertEqual(result.returncode, 1)
        self.assertIn("registered no new session", result.stderr)
        self.assertEqual(len(self.typed()), 2)
        self.assertEqual(self.record()["failures"], 1)

    def test_a_send_keys_failure_is_a_failure_and_no_try(self) -> None:
        result = self.rejoin(SEND_FAILS="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("failed: no server running", result.stderr)
        # Nothing was typed, so the session may be tried again at once.
        self.assertEqual(self.record(), {})
        self.assertEqual(self.rejoin().returncode, 0)

    def test_a_keystroke_landing_after_the_check_is_erased_not_sent(self) -> None:
        # A person typed between the empty-prompt check and the typing: the line is theirs plus /clear.
        self.after.write_text(RACE)
        result = self.rejoin()
        self.assertEqual(result.returncode, 1)
        self.assertIn("erased and not sent", result.stderr)
        self.assertEqual(
            self.typed(), ["send-keys -t %0 -l /clear", "send-keys -t %0 " + " ".join(["BSpace"] * 6)]
        )
        # Nothing was submitted, so the session is not spent.
        self.assertEqual(self.record(), {})

    def test_a_typed_line_that_never_shows_is_not_sent_or_erased(self) -> None:
        # The line does not end with /clear, so backspaces could only eat something else.
        self.after.write_text(EMPTY)
        self.assertIn("left as is and not sent", self.rejoin().stderr)
        self.assertEqual(self.typed(), ["send-keys -t %0 -l /clear"])

    def test_a_keystroke_landing_mid_typing_is_left_for_the_person(self) -> None:
        self.after.write_text(INTERLEAVED)
        result = self.rejoin()
        self.assertEqual(result.returncode, 1)
        self.assertIn("left as is and not sent", result.stderr)
        self.assertEqual(self.typed(), ["send-keys -t %0 -l /clear"])
        self.assertEqual(self.record(), {})

    def test_a_person_active_in_the_session_is_not_typed_over(self) -> None:
        self.assert_refused(self.rejoin(ACTIVE=f"{time.time() - 5:.0f}"), "a person pressed a key")
        self.assertFalse((self.state / "rejoin.json").exists())

    def test_a_keystroke_that_beat_the_input_lock_refuses(self) -> None:
        result = self.rejoin(ACTIVE_OFF=f"{time.time():.0f}")
        self.assertEqual(result.returncode, 1)
        self.assertIn("a person pressed a key", result.stderr)
        self.assertEqual(self.typed(), [])
        self.assertEqual(self.panes(), ["select-pane -d -t %0", "select-pane -e -t %0"])
        self.assertEqual(self.record(), {})

    def test_people_cannot_type_from_the_last_check_to_enter(self) -> None:
        self.assertEqual(self.rejoin().returncode, 0)
        calls = [
            c
            for c in self.log.read_text().splitlines()
            if c.split()[0] in ("select-pane", "send-keys", "list-clients", "capture-pane")
        ]
        off = calls.index("select-pane -d -t %0")
        self.assertIn("list-clients -t %0 -F #{client_activity}", calls[off:])
        for i, call in enumerate(calls):
            if call.startswith("send-keys"):
                self.assertEqual(
                    (calls[i - 1], calls[i + 1]), ("select-pane -e -t %0", "select-pane -d -t %0")
                )
        self.assertEqual(calls[-1], "select-pane -e -t %0")

    def test_input_comes_back_when_typing_fails(self) -> None:
        self.after.write_text(RACE)
        self.assertEqual(self.rejoin().returncode, 1)
        self.assertEqual(self.panes()[-1], "select-pane -e -t %0")

    def test_input_that_cannot_be_turned_back_on_is_said_not_a_failed_try(self) -> None:
        # Enter went, so the rejoin stands; the input left off is said for a person to give back.
        result = self.rejoin(ON_FAILS="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("input is still off", result.stderr)

    def test_an_attached_client_idle_for_a_while_is_no_bar(self) -> None:
        idle = f"{time.time() - 300:.0f}"
        self.assertEqual(self.rejoin(ACTIVE=idle).returncode, 0)

    def test_a_lock_that_cannot_be_opened_types_nothing(self) -> None:
        (self.state / "rejoin.lock").mkdir()
        self.assert_refused(self.rejoin(), "cannot take the rejoin lock")

    def test_a_held_lock_types_nothing(self) -> None:
        # Another stale `next` is mid-rejoin.
        with open(self.state / "rejoin.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assert_refused(self.rejoin(), "another rejoin is in progress")
        self.assertFalse((self.state / "rejoin.json").exists())

    def test_two_rejoins_at_once_type_once(self) -> None:
        # The Desk is slow to register, so the first holds the lock while the second starts.
        env = {**self.env, "REGISTER": "slow", "SEAT_REJOIN_VERIFY_SECONDS": "3"}
        event = self.root / "event"
        event.write_text(json.dumps({"session_id": "old"}))
        with event.open() as stdin:
            first = subprocess.Popen(
                [sys.executable, str(REJOIN)], stdin=stdin, stderr=subprocess.DEVNULL, env=env, text=True
            )
        deadline = time.monotonic() + 5
        while not (self.log.exists() and "Enter" in self.log.read_text()) and time.monotonic() < deadline:
            time.sleep(0.05)
        second = self.rejoin("other", REGISTER="slow")
        first.wait(timeout=10)
        self.assertIn("another rejoin is in progress", second.stderr)
        self.assertEqual(self.typed().count("send-keys -t %0 Enter"), 1)

    def test_a_record_that_cannot_be_written_types_nothing(self) -> None:
        (self.state / "rejoin.tmp").mkdir()
        result = self.rejoin()
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot record the attempt", result.stderr)
        self.assertEqual(self.typed(), [])

    def test_a_backoff_that_cannot_be_reset_is_said(self) -> None:
        # The stand-in tmux blocks the record's next write once Enter is typed.
        result = self.rejoin(BLOCK_RECORD="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("the backoff was not reset", result.stdout)

    def test_without_tmux_it_refuses(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        self.assert_refused(self.rejoin(PATH=str(empty)), "tmux display-message failed")

    def test_outside_tmux_it_refuses(self) -> None:
        self.env.pop("TMUX_PANE")
        self.assert_refused(self.rejoin(), "not in tmux")

    def test_a_corrupt_seat_state_is_not_idle(self) -> None:
        self.seat("{not json")
        self.assert_refused(self.rejoin(), "no readable seat-state")
        self.assertFalse(self.log.exists())

    def test_a_seat_mid_turn_refuses(self) -> None:
        self.seat({"state": "free", "turn": "active"})
        self.assert_refused(self.rejoin(), "mid-turn")

    def test_a_seat_a_person_is_driving_refuses(self) -> None:
        self.seat({"state": "busy", "owner": "manual", "turn": "idle"})
        self.assert_refused(self.rejoin(), "a person is driving")

    def test_a_pane_in_copy_mode_is_not_typed_into(self) -> None:
        self.assert_refused(self.rejoin(PANE_MODE="1"), "copy-mode")

    def test_half_typed_input_is_not_typed_into(self) -> None:
        self.screen.write_text(HALF_TYPED)
        self.assert_refused(self.rejoin(), "prompt is not empty")

    def test_multi_line_input_is_not_typed_into(self) -> None:
        self.screen.write_text(TWO_LINES)
        self.assert_refused(self.rejoin(), "prompt is not empty")

    def test_the_resume_from_summary_dialog_is_not_typed_into(self) -> None:
        self.screen.write_text(SUMMARY_DIALOG)
        self.assert_refused(self.rejoin(), "a dialog is open")

    def test_the_bypass_dialog_is_not_typed_into(self) -> None:
        self.screen.write_text(BYPASS_DIALOG)
        self.assert_refused(self.rejoin(), "a dialog is open")

    def test_refusals_record_no_attempt(self) -> None:
        self.screen.write_text(HALF_TYPED)
        self.rejoin()
        self.assertFalse((self.state / "rejoin.json").exists())

    def test_one_clear_per_ended_session(self) -> None:
        self.assertEqual(self.rejoin(REGISTER="slow").returncode, 1)
        (self.state / "rejoin.json").write_text(json.dumps({**self.record(), "last": 0}))
        self.log.unlink()
        self.assert_refused(self.rejoin(), "already typed /clear once for session old")

    def test_the_loop_backs_off_between_sessions(self) -> None:
        # A rejoined session ended again at once: its own /clear waits out BACKOFF.
        self.assertEqual(self.rejoin().returncode, 0)
        self.log.unlink()
        self.assert_refused(self.rejoin("new-session"), "backing off")

    def test_the_backoff_doubles_after_a_try_the_desk_did_not_register(self) -> None:
        (self.state / "rejoin.json").write_text(
            json.dumps({"ended": ["a"], "last": time.time() - 900, "failures": 1})
        )
        self.assert_refused(self.rejoin(), "next may come after 1200s")
        (self.state / "rejoin.json").write_text(
            json.dumps({"ended": ["a"], "last": time.time() - 1300, "failures": 1})
        )
        self.assertEqual(self.rejoin().returncode, 0)

    def test_without_a_session_id_it_uses_the_latest(self) -> None:
        result = subprocess.run(
            [sys.executable, str(REJOIN)], input="", env=self.env, capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.record()["ended"], ["old"])

    def test_it_is_executable(self) -> None:
        self.assertTrue(REJOIN.stat().st_mode & 0o111)


class NextHookTest(Fixture):
    """ashigaru-hook next around seat-rejoin: the stale notice goes to the model unless the rejoin landed."""

    def setUp(self) -> None:
        super().setUp()
        ashigaru = self.bin / "ashigaru"
        ashigaru.write_text(
            '#!/bin/sh\ncat > /dev/null\nprintf "%s\\n" "$NEXT_SAYS" >&2\nexit "$NEXT_EXIT"\n'
        )
        ashigaru.chmod(0o755)
        self.env.update(
            ASHIGARU_URL="https://desk.example", ASHIGARU_API_KEY="secret", NEXT_SAYS=STALE, NEXT_EXIT="2"
        )

    def next(self, **env: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["sh", str(HOOK), "next"],
            input=json.dumps({"hook_event_name": "SessionStart", "source": "resume", "session_id": "old"}),
            env={**self.env, **env},
            capture_output=True,
            text=True,
            check=False,
        )

    def test_a_rejoin_the_desk_registered_ends_quietly(self) -> None:
        result = self.next()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(STALE, result.stderr)
        self.assertIn("registered new-session", result.stderr)

    def test_a_refused_rejoin_tells_the_model_why(self) -> None:
        self.screen.write_text(HALF_TYPED)
        result = self.next()
        self.assertEqual(result.returncode, 2)
        self.assertIn(STALE, result.stderr)
        self.assertIn("prompt is not empty", result.stderr)

    def test_a_failed_rejoin_tells_the_model(self) -> None:
        result = self.next(REGISTER="slow")
        self.assertEqual(result.returncode, 2)
        self.assertIn(STALE, result.stderr)
        self.assertIn("registered no new session", result.stderr)

    def test_a_brief_still_wakes_the_session(self) -> None:
        result = self.next(NEXT_SAYS="Desk assignment a1 (lane l): do the thing")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Desk assignment a1", result.stderr)
        self.assertEqual(self.typed(), [])

    def test_a_wait_that_ran_out_passes_through(self) -> None:
        self.assertEqual(self.next(NEXT_SAYS="", NEXT_EXIT="0").returncode, 0)
        self.assertEqual(self.typed(), [])

    def test_it_leaves_no_temporary_files(self) -> None:
        self.next()
        self.next(NEXT_SAYS="brief")
        self.assertEqual([p for p in self.root.iterdir() if p.name.startswith("ashigaru-next")], [])


if __name__ == "__main__":
    unittest.main()
