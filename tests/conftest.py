from pathlib import Path

import pytest

from utility_knowledge_layer.paths import repo_root, sample_data_dir


@pytest.fixture(scope="session")
def data_dir() -> Path:
    return sample_data_dir()


@pytest.fixture(scope="session")
def root() -> Path:
    return repo_root()
