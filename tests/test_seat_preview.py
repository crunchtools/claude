"""seat-preview: a seat's dev server on its desktop's localhost, through ssh -R.

The port arithmetic must match the permitlisten ports seat-ssh grant writes in
crunchtools/josui, or sshd refuses the forward.
"""

from __future__ import annotations

import base64
import importlib.machinery
import importlib.util
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

TOOL = Path(__file__).resolve().parent.parent / "rootfs/usr/libexec/claude-seat/seat-preview"


def load():
    loader = importlib.machinery.SourceFileLoader("seat_preview", str(TOOL))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("seat_preview", loader))
    loader.exec_module(module)
    return module


class SlotsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.sp = load()

    def test_seat_names_map_to_seat_ssh_slots(self) -> None:
        cases = {
            "Dolza 1 - Max": 5,
            "Dolza 4 - Max": 8,
            "Vertex 1": 1,
            "Dolza 3 - Vertex": 3,
            "Breetai 2 - Max": 6,
        }
        for name, slot in cases.items():
            with self.subTest(name=name):
                self.assertEqual(self.sp.seat_slot(name), slot)
        self.assertIsNone(self.sp.seat_slot("Josui Prime"))

    def test_ports_stay_in_the_seats_block(self) -> None:
        self.assertEqual(self.sp.remote_port(5000, 5), 5050)
        self.assertEqual(self.sp.remote_port(8083, 1), 5013)
        for slot in range(1, 9):
            ports = {self.sp.remote_port(p, slot) for p in range(5000, 5100)}
            self.assertEqual(ports, set(range(5000 + 10 * slot, 5010 + 10 * slot)))

    def test_host_is_the_first_word_of_the_seat_name(self) -> None:
        self.assertEqual(self.sp.seat_host("Dolza 1 - Max"), "dolza")
        self.assertEqual(self.sp.seat_host("Breetai 2 - Vertex"), "breetai")


class WireguardTest(unittest.TestCase):
    def test_relay_command_carries_the_relay_and_its_arguments(self) -> None:
        sp = load()
        command = sp.relay_command("192.0.2.20", 5050)
        code = command.split("echo ")[1].split(" |")[0]
        self.assertEqual(base64.b64decode(code).decode(), sp.RELAY)
        self.assertTrue(command.endswith(" 192.0.2.20 5050"))

    def test_relay_forwards_and_exits_when_stdin_closes(self) -> None:
        sp = load()
        with socket.create_server(("127.0.0.1", 0)) as upstream:
            port = upstream.getsockname()[1]
            upstream.close()
        # The relay listens on one address and forwards to 127.0.0.1 on the same
        # port, so give it 127.0.0.2 to listen on and a tiny server on 127.0.0.1.
        serve = (
            "import http.server as h; "
            f"h.HTTPServer(('127.0.0.1', {port}), h.SimpleHTTPRequestHandler).serve_forever()"
        )
        server = subprocess.Popen(
            [sys.executable, "-c", serve], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        relay = subprocess.Popen(
            [sys.executable, "-c", sp.RELAY, "127.0.0.2", str(port)], stdin=subprocess.PIPE
        )
        try:
            deadline = time.monotonic() + 10
            while True:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.2:{port}/", timeout=2) as response:
                        self.assertEqual(response.status, 200)
                        break
                except OSError:
                    if time.monotonic() > deadline:
                        raise
                    time.sleep(0.2)
            assert relay.stdin is not None
            relay.stdin.close()
            self.assertEqual(relay.wait(timeout=10), 0)
        finally:
            relay.kill()
            server.kill()
            server.wait()


class CliTest(unittest.TestCase):
    def run_tool(self, *args: str) -> subprocess.CompletedProcess:
        env = {**os.environ, "HOME": self.home, "JOSUI_NAME": "Dolza 1 - Max"}
        return subprocess.run(
            [str(TOOL), *args], env=env, capture_output=True, text=True, check=False, timeout=30
        )

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.home = self.tmp.name

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_refuses_a_port_out_of_range(self) -> None:
        result = self.run_tool("70000")
        self.assertEqual(result.returncode, 2)
        self.assertIn("1 to 65535", result.stderr)

    def test_refuses_a_port_nothing_listens_on(self) -> None:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            free = sock.getsockname()[1]
        result = self.run_tool(str(free))
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing is listening", result.stderr)

    def test_list_and_stop_with_nothing_running(self) -> None:
        self.assertIn("No previews running", self.run_tool("list").stdout)
        self.assertEqual(self.run_tool("stop").returncode, 0)

    def test_stale_state_is_cleared(self) -> None:
        state = Path(self.home) / ".cache/seat-preview"
        state.mkdir(parents=True)
        (state / "5000.json").write_text('{"port": 5000, "host": "dolza", "remote": 5050, "pid": 999999}')
        self.assertIn("No previews running", self.run_tool("list").stdout)
        self.assertFalse((state / "5000.json").exists())

    def test_wireguard_restarts_a_forward_started_without_it(self) -> None:
        sp = load()
        running = {"port": 5000, "host": "dolza", "remote": 5050, "pid": 1, "wireguard": ""}
        with (
            mock.patch.object(sp, "STATE_DIR", Path(self.home) / ".cache/seat-preview"),
            mock.patch.dict(os.environ, {"JOSUI_NAME": "Dolza 1 - Max"}),
            mock.patch.object(sp, "listening", return_value=True),
            mock.patch.object(sp, "load_states", return_value=[running]),
            mock.patch.object(sp, "stop") as stop,
            mock.patch.object(sp, "wireguard_address", return_value="") as wg,
        ):
            self.assertEqual(sp.start(5000, wireguard=True), 1)  # no wg0 on the fake host
        stop.assert_called_once_with([5000])
        wg.assert_called_once_with("dolza")

    def test_the_log_starts_over_past_its_limit(self) -> None:
        sp = load()
        path = Path(self.home) / "5000.log"
        with path.open("a") as log:
            log.write("x" * 10)
            sp.log_start(log, "tunnel")
        self.assertTrue(path.read_text().startswith("x" * 10))  # under the limit: kept
        with path.open("a") as log:
            log.write("x" * (sp.LOG_LIMIT + 1))
            sp.log_start(log, "tunnel")
        self.assertRegex(path.read_text(), r"^\S+ \S+ start tunnel\n$")


class ImageTest(unittest.TestCase):
    def test_the_image_makes_it_executable_and_puts_it_on_path(self) -> None:
        containerfile = (TOOL.parents[4] / "Containerfile").read_text()
        self.assertRegex(containerfile, r"chmod 0755 [^&]*/usr/libexec/claude-seat/seat-preview")
        self.assertIn(
            "ln -s /usr/libexec/claude-seat/seat-preview /usr/local/bin/seat-preview", containerfile
        )


if __name__ == "__main__":
    unittest.main()
