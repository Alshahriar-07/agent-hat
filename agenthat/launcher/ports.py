"""Local port helpers."""

from __future__ import annotations

import socket


class PortUnavailable(RuntimeError):
    pass


def is_port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
            return True
        except OSError:
            return False


def find_free_port(preferred: int = 8756, host: str = "127.0.0.1", attempts: int = 50) -> int:
    for port in range(preferred, preferred + attempts):
        if is_port_free(port, host):
            return port
    raise PortUnavailable(f"No free port found on {host} between {preferred} and {preferred + attempts - 1}.")
