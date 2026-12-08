"""Locate the checkout. The tool reads ontology and sample data from the repo."""

from __future__ import annotations

import hashlib
from pathlib import Path


def repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in [here, *here.parents]:
        marker = candidate / "ontology" / "utility-core.ttl"
        if marker.is_file() and (candidate / "data").is_dir():
            return candidate
    raise FileNotFoundError(
        "utility-knowledge-layer checkout not found. Run from the repository so "
        "ontology/utility-core.ttl is on disk."
    )


def ontology_files() -> list[Path]:
    root = repo_root() / "ontology"
    return sorted(root.rglob("*.ttl"))


def ontology_digest() -> str:
    digest = hashlib.sha256()
    for path in ontology_files():
        digest.update(path.relative_to(repo_root()).as_posix().encode())
        digest.update(b"\0")
        digest.update(path.read_bytes())
    return digest.hexdigest()


def sample_data_dir() -> Path:
    return repo_root() / "data" / "brindleglass"


def shapes_path() -> Path:
    return repo_root() / "ontology" / "shapes" / "utility-shapes.ttl"
