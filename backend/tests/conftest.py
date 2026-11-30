import os
import sys
import tempfile

# Les données de test vont dans un dossier jetable, avant tout import de l'app.
_DATA = tempfile.mkdtemp(prefix="turbochat-test-")
os.environ["TURBOCHAT_DATA_DIR"] = _DATA
os.environ.pop("SERPAPI_KEY", None)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient

import app as app_module


@pytest.fixture(scope="session")
def client():
    with TestClient(app_module.app) as c:
        yield c


@pytest.fixture(scope="session")
def data_dir():
    return _DATA
