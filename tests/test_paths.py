from __future__ import annotations

import pytest

from agenthat.backend.security.paths import PathTraversalError, safe_filename, safe_join


def test_safe_filename_strips_paths_and_bad_chars(tmp_path):
    assert safe_filename("../../etc/passwd") == "passwd"
    assert safe_filename('a<b>c:d"e|f?g*h.txt') == "abcdefgh.txt"
    assert safe_filename("..") == "file"
    assert safe_filename("") == "file"
    assert len(safe_filename("x" * 500)) <= 120


def test_safe_join_blocks_traversal(tmp_path):
    base = tmp_path / "base"
    base.mkdir()
    assert safe_join(base, "a", "b.txt") == (base / "a" / "b.txt").resolve()
    with pytest.raises(PathTraversalError):
        safe_join(base, "..", "escape.txt")
    with pytest.raises(PathTraversalError):
        safe_join(base, "C:/Windows/System32")
