import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

MODULES_DIR = PROJECT_ROOT / "modules"


@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    """Point SETUP_HOME at a tmp_path so apply/tests never touch the real $HOME."""
    monkeypatch.setenv("SETUP_HOME", str(tmp_path))
    return tmp_path
