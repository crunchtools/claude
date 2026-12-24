"""xdg-open: a seat's web links go to the host's browser through the host-open socket.

The JSON line it writes is what host-open in crunchtools/josui reads; change
one and you change the other.
"""

from __future__ import annotations

import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "rootfs/usr/libexec/claude-seat/xdg-open"


def load():
    loader = importlib.machinery.SourceFileLoader("xdg_open", str(TOOL))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("xdg_open", loader))
    loader.exec_module(module)
    return module


class FakeHostOpen:
    """One-connection stand-in for host-open: records the request, sends reply."""

    def __init__(self, path: str, reply: bytes = b"ok\n") -> None:
        self.request: dict | None = None
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(path)
        self.server.listen(1)
        self.thread = threading.Thread(target=self.serve, args=(reply,), daemon=True)
        self.thread.start()

    def serve(self, reply: bytes) -> None:
        conn, _ = self.server.accept()
        with conn:
            self.request = json.loads(conn.makefile("rb").readline())
            conn.sendall(reply)

    def close(self) -> None:
        self.thread.join(5)
        self.server.close()


class XdgOpenTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.sock = os.path.join(self.tmp.name, "host-open.sock")
        self.xo = load()
        self.xo.SOCKET = self.sock

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_tool(self, *args: str) -> tuple[int, str]:
        err = io.StringIO()
        with contextlib.redirect_stderr(err), mock.patch.dict(os.environ, {"JOSUI_NAME": "Breetai 1 - Max"}):
            status = self.xo.main(list(args))
        return status, err.getvalue()

    def test_links_reach_host_open_with_the_seat_name(self) -> None:
        host = FakeHostOpen(self.sock)
        status, _ = self.run_tool("https://bank.example.com/", "http://card.example.org")
        host.close()
        self.assertEqual(status, 0)
        self.assertEqual(
            host.request,
            {"seat": "Breetai 1 - Max", "urls": ["https://bank.example.com/", "http://card.example.org"]},
        )

    def test_a_refusal_prints_the_links_to_open_by_hand(self) -> None:
        host = FakeHostOpen(self.sock, b"rate limited\n")
        status, err = self.run_tool("https://example.com/")
        host.close()
        self.assertEqual(status, self.xo.FAILED)
        self.assertIn("rate limited", err)
        self.assertIn("https://example.com/", err)

    def test_no_socket_is_status_3_with_the_links(self) -> None:
        status, err = self.run_tool("https://example.com/")
        self.assertEqual(status, self.xo.NO_OPENER)
        self.assertIn("https://example.com/", err)

    def test_any_other_socket_failure_is_status_4_with_the_links(self) -> None:
        with mock.patch.object(self.xo.socket.socket, "connect", side_effect=PermissionError("denied")):
            status, err = self.run_tool("https://example.com/")
        self.assertEqual(status, self.xo.FAILED)
        self.assertIn("denied", err)
        self.assertIn("https://example.com/", err)

    def test_only_web_links_are_handed_over(self) -> None:
        too_long = "https://example.com/" + "a" * self.xo.MAX_URL_LEN
        for bad in (
            "/tmp/draft.md",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "https://",
            "https://a b",
            "https://example.com/\tx",
            "https://example.com/\x7f",
            "https://[::1",
            too_long,
        ):
            with self.subTest(bad=bad):
                status, _ = self.run_tool(bad)
                self.assertEqual(status, self.xo.USAGE)

    def test_a_link_at_the_length_limit_passes_the_check(self) -> None:
        url = "https://example.com/" + "a" * (self.xo.MAX_URL_LEN - len("https://example.com/"))
        self.assertIsNone(self.xo.check(url))

    def test_too_many_links_is_refused_before_connecting(self) -> None:
        status, _ = self.run_tool(*[f"https://example.com/{n}" for n in range(self.xo.MAX_URLS + 1)])
        self.assertEqual(status, self.xo.USAGE)


class ImageTest(unittest.TestCase):
    def test_every_browser_name_and_browser_variable_reach_the_shim(self) -> None:
        text = (ROOT / "Containerfile").read_text()
        self.assertIn("for name in xdg-open sensible-browser x-www-browser www-browser", text)
        self.assertIn("ln -s /usr/libexec/claude-seat/xdg-open /usr/local/bin/$name", text)
        self.assertIn("BROWSER=xdg-open", text)


if __name__ == "__main__":
    unittest.main()
