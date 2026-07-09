"""共享 fixtures。"""
import pytest


@pytest.fixture
def rng_seed() -> int:
    return 42
