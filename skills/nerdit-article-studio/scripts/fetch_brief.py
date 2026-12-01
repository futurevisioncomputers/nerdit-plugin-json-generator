"""Fetches the writer's brief from the nerdit MCP server (read-only tool `article_brief`) into <out>/brief.json.

  python fetch_brief.py --out <dir> [--course <id or slug>] [--kind "career roadmap"] [--scheduled]

--course / --kind: the owner's choice ("make a career roadmap for SQL"); the server holds it to the same rules and
answers with the reason when it is not allowed.

URL: NERDIT_MCP_URL, else the `nerdit` server in ~/.claude.json, else the production endpoint.
Token: NERDIT_MCP_TOKEN, else that server's X-Nerdit-Token header in ~/.claude.json. It is sent as the
X-Nerdit-Token header (not Authorization) and never printed.

Exit 0: brief written. Exit 2: `No Claude article this week: <reason>` (nothing to write). Exit 3, only with
--scheduled (the nightly GitHub writer): `Auto-write is off` (the brief's autoWrite is not true; nothing written).
Errors, exit 1: `NERDIT_MCP_TOKEN is not set`, `MCP <status>: <message>`, `MCP error: <message>`.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from textio import say  # noqa: E402

DEFAULT_URL = "https://us-central1-future-vision-skill-learning.cloudfunctions.net/nerditMcp"
TOKEN_HEADER = "X-Nerdit-Token"


class BriefError(Exception):
    pass


class NothingToWrite(BriefError):
    """The server says there is nothing to write (no free slot, no topic left)."""


def _claude_json_server() -> dict:
    """The `nerdit` MCP server entry from ~/.claude.json (top level first, then any project), or {}."""
    try:
        data = json.loads((Path.home() / ".claude.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    servers = [data.get("mcpServers") or {}, *[(p or {}).get("mcpServers") or {} for p in (data.get("projects") or {}).values()]]
    return next((s["nerdit"] for s in servers if isinstance(s.get("nerdit"), dict)), {})


def endpoint() -> tuple[str, str]:
    server = _claude_json_server()
    url = os.environ.get("NERDIT_MCP_URL") or server.get("url") or DEFAULT_URL
    token = os.environ.get("NERDIT_MCP_TOKEN", "").strip()
    if not token:
        headers = {k.lower(): str(v) for k, v in (server.get("headers") or {}).items()}
        value = headers.get(TOKEN_HEADER.lower(), "").strip()
        token = "" if value.startswith("${") else value
    if not token:
        raise BriefError("NERDIT_MCP_TOKEN is not set")
    return url, token


def _message(raw: bytes) -> str:
    try:
        body = json.loads(raw)
    except ValueError:
        return raw.decode("utf-8", "replace").strip()[:200]
    err = body.get("error") if isinstance(body, dict) else None
    if isinstance(err, dict):
        return str(err.get("message") or err)[:200]
    return str(err or body)[:200]


def _rpc_body(text: str) -> dict:
    """The JSON-RPC reply: plain JSON, or the last `data:` line of an event stream."""
    text = text.strip()
    if not text.startswith("{"):
        data = [ln[5:].strip() for ln in text.splitlines() if ln.startswith("data:")]
        text = data[-1] if data else text
    return json.loads(text)


def fetch(url: str, token: str, arguments: dict | None = None) -> dict:
    payload = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "article_brief", "arguments": arguments or {}}}
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST", headers={
        "Content-Type": "application/json", "Accept": "application/json, text/event-stream", TOKEN_HEADER: token})
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            body = _rpc_body(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        raise BriefError(f"MCP {e.code}: {_message(e.read())}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise BriefError(f"MCP unreachable: {getattr(e, 'reason', e)}") from None
    except ValueError:
        raise BriefError("MCP error: the reply is not JSON") from None
    if body.get("error"):
        raise BriefError(f"MCP error: {_message(json.dumps(body).encode())}")
    result = body.get("result") or {}
    text = "".join(c.get("text", "") for c in result.get("content") or [] if isinstance(c, dict))
    if result.get("isError"):
        raise BriefError(f"MCP error: {text[:200]}")
    try:
        brief = json.loads(text)
    except ValueError:
        raise BriefError("MCP error: article_brief did not return JSON (is the server at version 1.5.0?)") from None
    if "none" in brief:
        raise NothingToWrite(f"No Claude article this week: {brief['none']}")
    return brief


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="work folder; brief.json goes here")
    ap.add_argument("--course", help="course id or slug the owner named")
    ap.add_argument("--kind", choices=["how-to guide", "beginner explainer", "course spotlight", "salary and skills guide", "career roadmap"], help="kind the owner named")
    ap.add_argument("--scheduled", action="store_true", help="nightly GitHub writer: stop (exit 3) unless Auto-write is on")
    a = ap.parse_args(argv)
    wanted = {k: v for k, v in (("course", a.course), ("kind", a.kind)) if v}
    try:
        brief = fetch(*endpoint(), wanted)
    except NothingToWrite as e:
        say(f"fetch_brief: {e}")
        return 2
    except BriefError as e:
        say(f"fetch_brief: {e}")
        return 1
    if a.scheduled and brief.get("autoWrite") is not True:
        say("fetch_brief: Auto-write is off (turn it on in the admin: Articles -> Schedule)")
        return 3
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "brief.json").write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")
    slot, topic = brief.get("slot", {}), brief.get("topic", {})
    say(f"brief: {out / 'brief.json'} (slot {slot.get('at')}, look {slot.get('look')}, {topic.get('kind')} for {topic.get('courseId')})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
