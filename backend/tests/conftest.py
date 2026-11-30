"""Fixtures shared by every test module."""

import pytest

from endurance.domain.training import Activity
from endurance.sources.demo import load_demo_activities


@pytest.fixture
def demo() -> list[Activity]:
    """The ten synthetic demo activities, normalized."""
    return load_demo_activities()
