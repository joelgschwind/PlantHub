import os
import tempfile

os.environ["PLANTHUB_DATA"] = tempfile.mkdtemp()
os.environ["PLANTHUB_BACKUP"] = tempfile.mkdtemp()

import pytest

from app import backup, db, jobs, online, photos


@pytest.fixture(autouse=True)
def fresh(tmp_path, monkeypatch):
    """Every test gets its own empty data folder, no background jobs and no network."""
    for module in (db, backup, photos):
        monkeypatch.setattr(module, "DATA", tmp_path / "data")
    for module in (db, backup):
        monkeypatch.setattr(module, "BACKUP", tmp_path / "backup")
    monkeypatch.setattr(jobs, "start", lambda: None)

    def no_network(*a, **k):
        raise AssertionError("Test tried to use the network")
    monkeypatch.setattr(online.httpx, "get", no_network)
    monkeypatch.setattr(online.httpx, "post", no_network)
    monkeypatch.setattr(online, "fetch_weather", lambda con: None)
    db.init()


@pytest.fixture
def con():
    with db.session() as c:
        yield c
