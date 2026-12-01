"""import_pack.py and writer_report.py: the cloud writer's two calls to articleAction with the drafts-only key."""
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import import_pack
import writer_report

KEY = "k" * 43


@pytest.fixture
def action(monkeypatch):
    """A fake articleAction: records headers and body, answers with `reply` (status, body)."""
    state = {"reply": (200, {"ok": True})}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802
            state["headers"] = dict(self.headers)
            state["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            status, body = state["reply"]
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
    monkeypatch.setenv("NERDIT_FUNCTIONS_URL", f"http://127.0.0.1:{srv.server_port}")
    yield state
    srv.shutdown()


def pack_file(tmp_path):
    pack = tmp_path / "pack"
    pack.mkdir()
    (pack / "article.json").write_text(json.dumps({"slug": "s", "title": "T", "schedule": {"writer": "claude", "look": "B"}}), encoding="utf-8")
    return pack / "article.json"


def test_import_sends_the_key_and_the_pack(action, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("NERDIT_WRITER_KEY", KEY)
    action["reply"] = (200, {"ok": True, "article": {"slug": "s", "schedule": {"at": "2026-12-04T04:30:00.000Z", "look": "B", "state": "ready"}}})
    assert import_pack.main(["--pack", str(pack_file(tmp_path))]) == 0
    assert action["headers"]["X-Nerdit-Writer-Key"] == KEY
    assert action["body"]["action"] == "import-pack" and action["body"]["article"]["slug"] == "s"
    imported = json.loads((tmp_path / "pack" / "imported.json").read_text(encoding="utf-8"))
    assert imported == {"slug": "s", "at": "2026-12-04T04:30:00.000Z", "look": "B", "state": "ready"}
    out = capsys.readouterr().out
    assert "imported s" in out and "Ready" in out and "Fri 04 Dec" in out and KEY not in out


def test_import_reports_held_and_dropped_pictures(action, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("NERDIT_WRITER_KEY", KEY)
    action["reply"] = (200, {"ok": True, "dropped": ["picture 2: label not in the article"],
                             "article": {"slug": "s", "schedule": {"at": "2026-12-04T04:30:00.000Z", "look": "B", "state": "held", "reason": "Unsourced: 7 lakh"}}})
    assert import_pack.main(["--pack", str(pack_file(tmp_path))]) == 0
    out = capsys.readouterr().out
    assert "Held: Unsourced: 7 lakh" in out and "pictures left out: picture 2" in out
    assert json.loads((tmp_path / "pack" / "imported.json").read_text(encoding="utf-8"))["reason"] == "Unsourced: 7 lakh"


def test_a_refused_import_exits_1_without_printing_the_key(action, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("NERDIT_WRITER_KEY", KEY)
    action["reply"] = (409, {"error": "Auto-write is off."})
    assert import_pack.main(["--pack", str(pack_file(tmp_path))]) == 1
    out = capsys.readouterr()
    assert "articleAction 409: Auto-write is off." in out.out + out.err
    assert KEY not in out.out + out.err
    assert not (tmp_path / "pack" / "imported.json").exists()


def test_import_without_a_key_exits_1(tmp_path, capsys):
    assert import_pack.main(["--pack", str(pack_file(tmp_path))]) == 1
    assert "NERDIT_WRITER_KEY is not set" in capsys.readouterr().out


def test_report_posts_the_run(action, monkeypatch):
    monkeypatch.setenv("NERDIT_WRITER_KEY", KEY)
    assert writer_report.main(["--result", "wrote", "--slug", "s", "--codex", "expired", "--written-by", "sonnet"]) == 0
    assert action["body"] == {"action": "writer-report", "run": {"result": "wrote", "slug": "s", "codex": "expired", "writtenBy": "sonnet"}}
    assert action["headers"]["X-Nerdit-Writer-Key"] == KEY


def test_report_leaves_out_empty_fields(action, monkeypatch):
    monkeypatch.setenv("NERDIT_WRITER_KEY", KEY)
    assert writer_report.main(["--result", "nothing", "--reason", "No free Claude slot in the next 2 weeks.", "--codex", "skipped"]) == 0
    assert action["body"]["run"] == {"result": "nothing", "reason": "No free Claude slot in the next 2 weeks.", "codex": "skipped"}


def test_report_refused_exits_1(action, monkeypatch, capsys):
    monkeypatch.setenv("NERDIT_WRITER_KEY", KEY)
    action["reply"] = (401, {"error": "Writer key not accepted."})
    assert writer_report.main(["--result", "failed", "--reason", "x", "--codex", "failed"]) == 1
    assert "articleAction 401: Writer key not accepted." in capsys.readouterr().out
