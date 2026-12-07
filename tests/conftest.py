import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

from tests.fakes.fake_ollama import FakeOllama

CLAIMS_DIR = Path(__file__).resolve().parents[1] / "data" / "claims"

if os.getenv("CLAIMS_MAC") == "1":
    load_dotenv()  # real-model runs read OLLAMA_URL etc. from .env; fake runs never depend on it


def pytest_collection_modifyitems(config, items):
    if os.getenv("CLAIMS_MAC") == "1":
        return
    skip = pytest.mark.skip(reason="real-model test: set CLAIMS_MAC=1 and OLLAMA_URL to run against the Mac")
    for item in items:
        if "mac" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def runs_dir(tmp_path, monkeypatch):
    """Call records go to a temporary folder, never to data/runs."""
    monkeypatch.setenv("CLAIMS_RUNS_DIR", str(tmp_path / "runs"))
    return tmp_path / "runs"


@pytest.fixture
def fake_ollama(runs_dir, monkeypatch):
    with FakeOllama() as fake:
        monkeypatch.setenv("OLLAMA_URL", fake.url)
        monkeypatch.setenv("CLAIMS_MODEL", "ollama_chat/gemma4:12b")
        monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
        monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
        yield fake
