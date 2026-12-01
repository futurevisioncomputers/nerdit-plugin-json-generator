import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from fetch_brief import main
from fixtures import BRIEF


@pytest.fixture
def no_real_config(private_home):
    """conftest.py points HOME at a temp folder and clears the MCP env vars."""
    return private_home


def serve(status: int, body: dict):
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            seen["token"] = self.headers.get("X-Nerdit-Token")
            seen["accept"] = self.headers.get("Accept")
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}/nerditMcp", seen, srv


def tool_reply(value) -> dict:
    return {"jsonrpc": "2.0", "id": 1, "result": {"content": [{"type": "text", "text": json.dumps(value)}]}}


def test_no_token_exits_1_with_the_message(tmp_path, capsys):
    assert main(["--out", str(tmp_path)]) == 1
    assert "NERDIT_MCP_TOKEN is not set" in capsys.readouterr().out
    assert not (tmp_path / "brief.json").exists()


def test_writes_brief_json_and_sends_the_token_header(tmp_path, monkeypatch, capsys):
    url, seen, srv = serve(200, tool_reply(BRIEF))
    monkeypatch.setenv("NERDIT_MCP_URL", url)
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "t0k")
    try:
        assert main(["--out", str(tmp_path)]) == 0
    finally:
        srv.shutdown()
    assert json.loads((tmp_path / "brief.json").read_text(encoding="utf-8")) == BRIEF
    assert seen["token"] == "t0k" and "text/event-stream" in seen["accept"]
    assert seen["body"]["method"] == "tools/call" and seen["body"]["params"]["name"] == "article_brief"
    assert "t0k" not in capsys.readouterr().out


def test_a_wrong_token_gives_the_server_message_not_a_traceback(tmp_path, monkeypatch, capsys):
    url, _, srv = serve(401, {"error": "unauthorized"})
    monkeypatch.setenv("NERDIT_MCP_URL", url)
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "wrong")
    try:
        assert main(["--out", str(tmp_path)]) == 1
    finally:
        srv.shutdown()
    assert "MCP 401: unauthorized" in capsys.readouterr().out


def test_nothing_to_write_this_week_exits_2(tmp_path, monkeypatch, capsys):
    url, _, srv = serve(200, tool_reply({"none": "No free Claude slot in the next 2 weeks."}))
    monkeypatch.setenv("NERDIT_MCP_URL", url)
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "t0k")
    try:
        assert main(["--out", str(tmp_path), "--scheduled"]) == 2
    finally:
        srv.shutdown()
    assert "No Claude article this week: No free Claude slot in the next 2 weeks." in capsys.readouterr().out


def test_a_tool_error_is_reported(tmp_path, monkeypatch, capsys):
    url, _, srv = serve(200, {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [{"type": "text", "text": "nerdit: quota"}]}})
    monkeypatch.setenv("NERDIT_MCP_URL", url)
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "t0k")
    try:
        assert main(["--out", str(tmp_path)]) == 1
    finally:
        srv.shutdown()
    assert "MCP error: nerdit: quota" in capsys.readouterr().out


def test_url_and_token_come_from_claude_json_when_env_is_unset(tmp_path, no_real_config):
    url, seen, srv = serve(200, tool_reply(BRIEF))
    (no_real_config / ".claude.json").write_text(json.dumps(
        {"mcpServers": {"nerdit": {"type": "http", "url": url, "headers": {"X-Nerdit-Token": "from-config"}}}}), encoding="utf-8")
    try:
        assert main(["--out", str(tmp_path)]) == 0
    finally:
        srv.shutdown()
    assert seen["token"] == "from-config"


def test_a_named_course_and_kind_are_sent_to_the_tool(tmp_path, monkeypatch):
    url, seen, srv = serve(200, tool_reply(BRIEF))
    monkeypatch.setenv("NERDIT_MCP_URL", url)
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "t0k")
    try:
        assert main(["--out", str(tmp_path), "--course", "sql-basics", "--kind", "career roadmap"]) == 0
    finally:
        srv.shutdown()
    assert seen["body"]["params"]["arguments"] == {"course": "sql-basics", "kind": "career roadmap"}

# ---------- cloud writer (design 2026-12-01 §6.1, §6.3): scheduled exits, all five kinds ----------
def _run(tmp_path, monkeypatch, value, argv):
    url, seen, srv = serve(200, tool_reply(value))
    monkeypatch.setenv("NERDIT_MCP_URL", url)
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "t0k")
    try:
        return main(["--out", str(tmp_path), *argv]), seen
    finally:
        srv.shutdown()


def test_scheduled_stops_when_auto_write_is_off(tmp_path, monkeypatch, capsys):
    code, _ = _run(tmp_path, monkeypatch, {**BRIEF, "autoWrite": False}, ["--scheduled"])
    assert code == 3
    assert "Auto-write is off" in capsys.readouterr().out
    assert not (tmp_path / "brief.json").exists()


def test_scheduled_treats_a_brief_without_auto_write_as_off(tmp_path, monkeypatch):
    old = {k: v for k, v in BRIEF.items() if k != "autoWrite"}
    assert _run(tmp_path, monkeypatch, old, ["--scheduled"])[0] == 3


def test_scheduled_writes_the_brief_when_auto_write_is_on(tmp_path, monkeypatch):
    assert _run(tmp_path, monkeypatch, BRIEF, ["--scheduled"])[0] == 0
    assert (tmp_path / "brief.json").exists()


def test_a_manual_run_ignores_auto_write(tmp_path, monkeypatch):
    assert _run(tmp_path, monkeypatch, {**BRIEF, "autoWrite": False}, [])[0] == 0
    assert (tmp_path / "brief.json").exists()


def test_kind_accepts_the_course_kinds(tmp_path, monkeypatch):
    code, seen = _run(tmp_path, monkeypatch, BRIEF, ["--kind", "how-to guide"])
    assert code == 0
    assert seen["body"]["params"]["arguments"] == {"kind": "how-to guide"}
