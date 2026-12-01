import json
import os
import sys
import textwrap
import time

import pytest

from codex_write import build_prompt, last_json, main
from fixtures import BRIEF, RESEARCH, article


def fake_codex(tmp_path, monkeypatch, body: str, read_stdin: bool = True):
    """Puts a fake `codex` first on PATH. It records its argv, cwd and stdin, then runs `body` (Python)."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "codex-call.json"
    script = bindir / "fake_codex.py"
    script.write_text(textwrap.dedent(f"""
        import json, os, sys, time
        prompt = sys.stdin.buffer.read().decode('utf-8') if {read_stdin!r} else ''   # real Codex reads UTF-8 bytes
        json.dump({{"argv": sys.argv[1:], "cwd": os.getcwd(), "files": os.listdir(os.getcwd()), "prompt": prompt,
                   "env": sorted(os.environ)}}, open({str(log)!r}, "w", encoding="utf-8"))
    """) + textwrap.dedent(body), encoding="utf-8")
    if os.name == "nt":
        (bindir / "codex.cmd").write_text(f'@"{sys.executable}" "{script}" %*\r\n', encoding="utf-8")
    else:
        wrapper = bindir / "codex"
        wrapper.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n', encoding="utf-8")
        wrapper.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ['PATH']}")
    return log


@pytest.fixture
def inputs(tmp_path):
    (tmp_path / "brief.json").write_text(json.dumps(BRIEF), encoding="utf-8")
    (tmp_path / "research.json").write_text(json.dumps(RESEARCH), encoding="utf-8")
    return ["--brief", str(tmp_path / "brief.json"), "--research", str(tmp_path / "research.json"), "--out", str(tmp_path / "article.json")]


def test_a_json_answer_becomes_article_json(tmp_path, monkeypatch, inputs, capsys):
    answer = json.dumps(article())
    log = fake_codex(tmp_path, monkeypatch, f"print('thinking...')\nprint({answer!r})\n")
    assert main(inputs) == 0
    out = json.loads((tmp_path / "article.json").read_text(encoding="utf-8"))
    assert out["title"] == article()["title"] and out["written_by"] == "codex"
    call = json.loads(log.read_text(encoding="utf-8"))
    argv = call["argv"]
    assert argv[0] == "exec" and argv[-1] == "-"
    assert "--sandbox" in argv and argv[argv.index("--sandbox") + 1] == "read-only"
    assert "--skip-git-repo-check" in argv
    assert not any("dangerously" in a for a in argv)
    assert call["files"] == [] and os.path.realpath(call["cwd"]) != os.path.realpath(os.getcwd())
    assert BRIEF["course"]["url"] in call["prompt"] and RESEARCH[0]["quote"] in call["prompt"]


def test_codex_exit_code_is_reported_and_nothing_written(tmp_path, monkeypatch, inputs, capsys):
    fake_codex(tmp_path, monkeypatch, "print('model overloaded, try later', file=sys.stderr)\nsys.exit(3)\n")
    assert main(inputs) == 1
    assert "codex exit 3" in capsys.readouterr().out
    assert not (tmp_path / "article.json").exists()


def test_no_json_in_the_answer(tmp_path, monkeypatch, inputs, capsys):
    fake_codex(tmp_path, monkeypatch, "print('Sorry, I cannot do that.')\n")
    assert main(inputs) == 1
    assert "no JSON in codex answer" in capsys.readouterr().out
    assert not (tmp_path / "article.json").exists()


def test_a_hung_codex_times_out(tmp_path, monkeypatch, inputs, capsys):
    fake_codex(tmp_path, monkeypatch, "time.sleep(30)\n")
    monkeypatch.setenv("CODEX_TIMEOUT_S", "2")
    t0 = time.monotonic()
    assert main(inputs) == 1
    assert time.monotonic() - t0 < 20
    assert "codex timed out" in capsys.readouterr().out


def test_codex_missing(tmp_path, monkeypatch, inputs, capsys):
    empty = tmp_path / "empty-bin"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    assert main(inputs) == 1
    assert "codex not found" in capsys.readouterr().out


def test_last_json_takes_the_last_whole_object():
    text = 'Plan: {"draft": 1}\n```json\n{"title": "B", "pictures": [{"type": "steps"}]}\n```\nDone.'
    assert last_json(text) == {"title": "B", "pictures": [{"type": "steps"}]}
    assert last_json("no braces here") is None


def test_the_prompt_carries_rules_research_and_the_problems_of_a_retry():
    p = build_prompt(BRIEF, RESEARCH)
    for s in [BRIEF["keyword"], BRIEF["course"]["url"], "salary and skills guide", RESEARCH[1]["quote"], "bars | ranges | steps | compare | icons",
              "Return JSON only"]:
        assert s in p
    retry = build_prompt(BRIEF, RESEARCH, previous={"title": "Old"}, problems=["PROBLEM words: 600 words"])
    assert "PROBLEM words: 600 words" in retry and '"title": "Old"' in retry


def test_a_codex_that_never_reads_its_input_still_times_out(tmp_path, monkeypatch, inputs, capsys):
    # A prompt far bigger than any pipe buffer: writing it to a pipe nobody reads would block before the timeout starts.
    big = [*RESEARCH, {"url": "https://example.org/long", "quote": "word " * 60_000}]
    (tmp_path / "research.json").write_text(json.dumps(big), encoding="utf-8")
    fake_codex(tmp_path, monkeypatch, "time.sleep(30)\n", read_stdin=False)
    monkeypatch.setenv("CODEX_TIMEOUT_S", "2")
    t0 = time.monotonic()
    assert main(inputs) == 1
    assert time.monotonic() - t0 < 20
    assert "codex timed out" in capsys.readouterr().out


def test_codex_does_not_inherit_tokens_or_keys(tmp_path, monkeypatch, inputs):
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "t")
    monkeypatch.setenv("SOME_SERVICE_API_KEY", "k")
    monkeypatch.setenv("GITHUB_TOKEN", "g")
    monkeypatch.setenv("OPENAI_API_KEY", "codex-needs-this")
    log = fake_codex(tmp_path, monkeypatch, f"print({json.dumps(article())!r})\n")
    assert main(inputs) == 0
    env = json.loads(log.read_text(encoding="utf-8"))["env"]
    assert not {"NERDIT_MCP_TOKEN", "SOME_SERVICE_API_KEY", "GITHUB_TOKEN"} & set(env)
    assert "OPENAI_API_KEY" in env and "PATH" in {e.upper() for e in env}

# ---------- cloud writer (design 2026-12-01 §6.4): an expired ChatGPT sign-in exits 5 ----------
@pytest.mark.parametrize("err", ["Error: 401 Unauthorized. Please log in again.", "You are not signed in. Run codex login.",
                                 "token refresh failed: refresh token was already used"])
def test_a_sign_in_failure_exits_5_and_writes_nothing(tmp_path, monkeypatch, inputs, capsys, err):
    fake_codex(tmp_path, monkeypatch, f"print({err!r}, file=sys.stderr)\nsys.exit(1)\n")
    assert main(inputs) == 5
    assert "codex sign-in expired" in capsys.readouterr().out
    assert not (tmp_path / "article.json").exists()


# Final review I1: the GitHub writer's passphrase for the encrypted ChatGPT login never reaches Codex (it reads web quotes).
def test_codex_never_gets_the_login_passphrase(tmp_path, monkeypatch, inputs):
    monkeypatch.setenv("CODEX_AUTH_KEY", "passphrase")
    monkeypatch.setenv("CODEX_HOME", "/tmp/codex-home")
    log = fake_codex(tmp_path, monkeypatch, f"print({json.dumps(article())!r})\n")
    assert main(inputs) == 0
    env = json.loads(log.read_text(encoding="utf-8"))["env"]
    assert "CODEX_AUTH_KEY" not in env
    assert "CODEX_HOME" in env
