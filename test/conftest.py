import os
import sys
import tempfile
from pathlib import Path

import pytest

os.environ["ENVMAP_HOME"] = tempfile.mkdtemp(prefix="envmap-test-")
os.environ["COLUMNS"] = "200"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))


@pytest.fixture(autouse=True)
def store_file():
    from envmap.config import STORE_FILE
    STORE_FILE.unlink(missing_ok=True)
    yield STORE_FILE
    STORE_FILE.unlink(missing_ok=True)
