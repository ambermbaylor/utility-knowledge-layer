"""Fail if a committed file still contains a real California plant identifier.

The denylist stores SHA-256 hashes only. Plaintext names are not in this file.
"""

from __future__ import annotations

import gzip
import hashlib
import re
import subprocess
from pathlib import Path

from utility_knowledge_layer.paths import repo_root

WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'./_+#-]*")


def _tracked_files() -> list[Path]:
    root = repo_root()
    listed = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
    )
    paths = []
    for name in listed.split(b"\0"):
        if not name:
            continue
        path = root / name.decode()
        if path.is_file():
            paths.append(path)
    return paths


def _text(path: Path) -> str:
    raw = path.read_bytes()
    if path.name.endswith(".gz"):
        raw = gzip.decompress(raw)
    return raw.decode("utf-8", errors="replace")


def _windows(text: str):
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        yield stripped
        words = WORD.findall(stripped)
        upper = min(12, len(words))
        for size in range(1, upper + 1):
            for index in range(len(words) - size + 1):
                yield " ".join(words[index : index + size])


def test_committed_files_do_not_contain_real_plant_identifiers():
    denylist = {
        line.strip()
        for line in (repo_root() / "tests" / "fixtures" / "anonymization_denylist.sha256").read_text().splitlines()
        if line.strip()
    }
    assert len(denylist) > 50
    hits = []
    for path in _tracked_files():
        if path.name == "anonymization_denylist.sha256":
            continue
        try:
            text = _text(path)
        except (OSError, gzip.BadGzipFile):
            continue
        seen = set()
        for window in _windows(text):
            if window in seen:
                continue
            seen.add(window)
            for candidate in (window, window.lower()):
                digest = hashlib.sha256(candidate.encode()).hexdigest()
                if digest in denylist:
                    rel = path.relative_to(repo_root())
                    hits.append(f"{rel} sha256:{digest}")
                    break
            if len(hits) >= 12:
                break
        if len(hits) >= 12:
            break
    assert not hits, "real identifiers still in committed files:\n" + "\n".join(hits)
