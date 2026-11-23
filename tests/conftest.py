from pathlib import Path

import pytest

from san import load_system

MODELS = Path(__file__).resolve().parent.parent / "models"


@pytest.fixture
def fig1():
    return load_system(MODELS / "example_fig1.json")
