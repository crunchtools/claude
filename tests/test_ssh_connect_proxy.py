"""ssh-connect-proxy, the ProxyCommand that sends a seat's GitLab ssh through the gateway (a2165).

A stand-in gateway on 127.0.0.1 answers CONNECT the way Trentina's egress
listener does: 200 then a byte relay, or 403 with X-Trentina-Reason.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import threading
import unittest
from pathlib import Path

ROOTFS = Path(__file__).resolve().parent.parent / "rootfs"
HELPER = ROOTFS / "usr/libexec/claude-seat/ssh-connect-proxy"
DROPIN = ROOTFS / "etc/ssh/ssh_config.d/40-claude-seat-gitlab.conf"


class FakeGateway:
    """One-connection CONNECT proxy. `reply` is its answer; after a 200 it echoes, upper-cased."""

    def __init__(self, reply: bytes, early: bytes = b"") -> None:
        self.reply, self.early, self.request = reply, early, b""
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def serve(self) -> None:
        conn, _ = self.listener.accept()
        with conn:
            while b"\r\n\r\n" not in self.request:
                self.request += conn.recv(4096)
            conn.sendall(self.reply + self.early)
            if not self.reply.startswith(b"HTTP/1.1 200"):
                return
            while data := conn.recv(4096):
                conn.sendall(data.upper())

    def close(self) -> None:
        self.listener.close()
        self.thread.join(5)


def tunnel(proxy: str | None, stdin: bytes = b"", *args: str) -> subprocess.CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if k.lower() != "https_proxy"}
    if proxy is not None:
        env["HTTPS_PROXY"] = proxy
    argv = list(args) or ["gitlab.cee.redhat.com", "22"]
    return subprocess.run(
        ["python3", str(HELPER), *argv], input=stdin, env=env, capture_output=True, timeout=10, check=False
    )


class SshConnectProxyTest(unittest.TestCase):
    def test_it_connects_by_name_and_relays_both_ways(self) -> None:
        gw = FakeGateway(b"HTTP/1.1 200 Connection established\r\n\r\n", early=b"SSH-2.0-x\r\n")
        try:
            proxy = "http://127.0.0.1:" + str(gw.port)
            out = tunnel(proxy, b"ssh-2.0-client\r\n")
        finally:
            gw.close()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(gw.request.startswith(b"CONNECT gitlab.cee.redhat.com:22 HTTP/1.1\r\n"))
        # The bytes that came with the 200 reach ssh first, then the relayed reply.
        self.assertEqual(out.stdout, b"SSH-2.0-x\r\nSSH-2.0-CLIENT\r\n")

    def test_a_refusal_names_the_gateways_reason(self) -> None:
        gw = FakeGateway(b"HTTP/1.1 403 Forbidden\r\nX-Trentina-Reason: port\r\nContent-Length: 0\r\n\r\n")
        try:
            proxy = "http://127.0.0.1:" + str(gw.port)
            out = tunnel(proxy)
        finally:
            gw.close()
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"403 Forbidden (X-Trentina-Reason: port)", out.stderr)
        self.assertEqual(out.stdout, b"")

    def test_without_a_proxy_it_refuses_rather_than_dialling_direct(self) -> None:
        out = tunnel(None)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"HTTPS_PROXY is not set", out.stderr)

    def test_an_unreadable_proxy_is_not_echoed(self) -> None:
        out = tunnel("http://user:s3cret@:8021")
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"cannot read a host from HTTPS_PROXY", out.stderr)
        self.assertNotIn(b"s3cret", out.stderr)

    def test_it_wants_a_host_and_a_port(self) -> None:
        self.assertEqual(tunnel("http://127.0.0.1:1", b"", "onlyhost").returncode, 2)

    def test_the_drop_in_routes_gitlab_through_the_helper(self) -> None:
        text = DROPIN.read_text()
        self.assertIn("Host gitlab.cee.redhat.com\n", text)
        self.assertIn(f"ProxyCommand /{HELPER.relative_to(ROOTFS)} %h %p", text)

    def test_the_image_makes_the_helper_executable(self) -> None:
        containerfile = (ROOTFS.parent / "Containerfile").read_text()
        chmod = re.search(r"RUN chmod 0755 (.*?) && \\\n", containerfile, re.S)
        assert chmod is not None, "no RUN chmod 0755 in the Containerfile"
        self.assertIn("/usr/libexec/claude-seat/ssh-connect-proxy", chmod.group(1))


if __name__ == "__main__":
    unittest.main()
