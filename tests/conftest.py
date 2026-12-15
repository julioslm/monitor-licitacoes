import pytest

from monitor.config import carregar_config


@pytest.fixture
def cfg():
    return carregar_config("config.yaml")
