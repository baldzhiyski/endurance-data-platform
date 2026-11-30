"""Fixtures shared by every test module."""

import pytest

from endurance.domain.training import Activity
from endurance.sources.demo import load_demo_activities


@pytest.fixture
def demo() -> list[Activity]:
    """The ten synthetic demo activities, normalized."""
    return load_demo_activities()


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Async tests marked with pytest.mark.anyio run on asyncio, the loop the app uses."""
    return "asyncio"
