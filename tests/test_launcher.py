from __future__ import annotations

import shutil
import socket

from agenthat.launcher import dev, preflight
from agenthat.launcher.ports import find_free_port


def test_find_free_port_skips_busy():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    busy = sock.getsockname()[1]
    sock.listen(1)
    try:
        found = find_free_port(busy, attempts=5)
        assert found != busy
    finally:
        sock.close()


def test_token_not_in_backend_args():
    args = dev.backend_command(8756)
    assert "runner" not in " ".join(args)
    assert any("agenthat.backend" in part for part in args)
    env = dev.backend_env(8756, "secret-token-value")
    assert env["AGENTHAT_API_TOKEN"] == "secret-token-value"
    assert "secret-token-value" not in " ".join(args)


def test_preflight_reports_missing_node():
    real_which = shutil.which

    def fake_which(name, *args, **kwargs):
        if name == "node":
            return None
        return real_which(name, *args, **kwargs)

    results = preflight.run_preflight(which=fake_which, skip_ports=True, check_webkit=False)
    node = next(r for r in results if r.name == "node")
    assert node.ok is False
    assert "nodejs.org" in node.fix
