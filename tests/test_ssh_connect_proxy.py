"""ssh-connect-proxy, the ProxyCommand that sends a seat's ssh through the gateway (a2165, a2171).

A stand-in gateway on 127.0.0.1 answers CONNECT the way Trentina's egress
listener does: 200 then a byte relay, or 403 with X-Trentina-Reason.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

ROOTFS = Path(__file__).resolve().parent.parent / "rootfs"
HELPER = ROOTFS / "usr/libexec/claude-seat/ssh-connect-proxy"
DROPIN = ROOTFS / "etc/ssh/ssh_config.d/40-claude-seat-ssh.conf"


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


def tunnel(
    proxy: str | None, stdin: bytes = b"", *args: str, config_dir: str = "/nonexistent"
) -> subprocess.CompletedProcess[bytes]:
    env = {k: v for k, v in os.environ.items() if k.lower() != "https_proxy"}
    env["JOSUI_CONFIG_DIR"] = config_dir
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

    def test_an_alias_goes_by_the_name_the_hosts_file_gives(self) -> None:
        gw = FakeGateway(b"HTTP/1.1 200 Connection established\r\n\r\n")
        try:
            with tempfile.TemporaryDirectory() as conf:
                hosts = "# alias name\ndolza dolza.overlay.example\ngloval gloval.overlay.example  # wg\n"
                (Path(conf) / "ssh-hosts").write_text(hosts)
                out = tunnel(f"http://127.0.0.1:{gw.port}", b"", "gloval", "22422", config_dir=conf)
        finally:
            gw.close()
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertTrue(gw.request.startswith(b"CONNECT gloval.overlay.example:22422 HTTP/1.1\r\n"))

    def test_an_alias_the_hosts_file_lacks_is_refused_before_the_gateway(self) -> None:
        with tempfile.TemporaryDirectory() as conf:
            (Path(conf) / "ssh-hosts").write_text("dolza dolza.overlay.example\n")
            out = tunnel("http://127.0.0.1:1", b"", "breetai", "22", config_dir=conf)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"names no host for the alias breetai", out.stderr)

    def test_an_alias_without_a_hosts_file_is_refused(self) -> None:
        out = tunnel("http://127.0.0.1:1", b"", "exedore", "22")
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"exedore is an alias and /nonexistent/ssh-hosts is missing", out.stderr)

    def test_an_unreadable_hosts_file_says_why(self) -> None:
        with tempfile.TemporaryDirectory() as conf:
            (Path(conf) / "ssh-hosts").mkdir()
            out = tunnel("http://127.0.0.1:1", b"", "dolza", "22", config_dir=conf)
        self.assertEqual(out.returncode, 1)
        self.assertIn(b"ssh-hosts cannot be read: Is a directory", out.stderr)

    def test_the_image_names_no_overlay_host(self) -> None:
        for path in (HELPER, DROPIN):
            self.assertNotRegex(path.read_text(), r"\b(gloval|exedore|dolza|breetai)\.[a-z0-9-]+\.", path)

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

    def resolved(self, host: str, seat_config: str = "") -> dict[str, str]:
        """`ssh -G` for `host`: the seat's own config first, as ~/.ssh/config is, then the drop-in."""
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            config.write_text(f"{seat_config}\nMatch all\nInclude {DROPIN}\n")
            out = subprocess.run(
                ["ssh", "-G", "-F", str(config), host], capture_output=True, text=True, check=True
            )
        return dict(line.split(" ", 1) for line in out.stdout.splitlines() if " " in line)

    def test_each_host_goes_to_the_gateway_by_its_alias(self) -> None:
        # The seat config's WireGuard HostName must not reach the helper: the
        # gateway refuses an address, so the helper gets the alias (%n) and
        # looks its name up in the host's ssh-hosts.
        seat = "Host gloval\n  HostName 192.0.2.1\n  Port 22422\nHost exedore\n  HostName 192.0.2.24\n"
        helper = f"/{HELPER.relative_to(ROOTFS)}"
        for host, arg, port in [
            ("gloval", "%n", "22422"),
            ("exedore", "%n", "22"),
            ("dolza", "%n", "22"),
            ("breetai", "%n", "22"),
            ("gitlab.cee.redhat.com", "%h", "22"),
        ]:
            with self.subTest(host=host):
                got = self.resolved(host, seat)
                self.assertEqual(got["proxycommand"], f"{helper} {arg} %p")
                self.assertEqual(got["port"], port)

    def test_gloval_keeps_its_port_without_the_seat_config(self) -> None:
        self.assertEqual(self.resolved("gloval")["port"], "22422")

    def test_the_image_makes_the_helper_executable(self) -> None:
        containerfile = (ROOTFS.parent / "Containerfile").read_text()
        chmod = re.search(r"RUN chmod 0755 (.*?) && \\\n", containerfile, re.S)
        assert chmod is not None, "no RUN chmod 0755 in the Containerfile"
        self.assertIn("/usr/libexec/claude-seat/ssh-connect-proxy", chmod.group(1))


if __name__ == "__main__":
    unittest.main()
