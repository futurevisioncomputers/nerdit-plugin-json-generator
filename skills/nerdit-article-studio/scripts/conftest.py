"""Tests never read the owner's ~/.claude.json or MCP token."""
import pytest


@pytest.fixture(autouse=True)
def private_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.delenv("NERDIT_MCP_TOKEN", raising=False)
    monkeypatch.delenv("NERDIT_MCP_URL", raising=False)
    monkeypatch.delenv("NERDIT_WRITER_KEY", raising=False)
    monkeypatch.delenv("NERDIT_FUNCTIONS_URL", raising=False)
    return home
