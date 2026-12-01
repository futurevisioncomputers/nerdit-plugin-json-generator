"""Drafts the Claude-writer article with Codex CLI (Article Studio plan 3).

  python codex_write.py --brief brief.json --research research.json --out article.json [--problems problems.txt]

Runs `codex exec --sandbox read-only --skip-git-repo-check -` in a new, empty temp folder with the prompt on stdin
(never with --dangerously-bypass-approvals-and-sandbox) and keeps only the last JSON object of its answer, with
`written_by: "codex"`. With --problems (article_check.py's PROBLEM lines) and an existing --out, Codex fixes that
draft instead of starting again.

Errors, exit 1, nothing written: `codex not found`, `codex exit <n>`, `codex timed out`, `no JSON in codex answer`.
Exit 5, nothing written: `codex sign-in expired` (the ChatGPT login needs `codex login` again; the GitHub writer then
lets Claude write and reports it).
Timeout 600 s; CODEX_TIMEOUT_S overrides it (tests).
"""
import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from textio import say  # noqa: E402

RULES = Path(__file__).resolve().parents[1] / "references" / "article-rules.md"
TIMEOUT_S = 600
SHAPE = '{"title": "...", "description": "...", "tags": ["..."], "markdown": "...", "pictures": [...]}'


# Codex reads untrusted research text: it gets no tokens, secrets or keys from this environment, except its own.
SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|(^|_)KEY$|_KEY_", re.I)
CODEX_OWN = {"OPENAI_API_KEY", "CODEX_API_KEY"}


class CodexError(Exception):
    pass


class CodexAuthError(CodexError):
    pass


# What Codex prints when its ChatGPT sign-in is missing, expired or its refresh token was rotated away.
AUTH_FAIL = re.compile(r"\b401\b|unauthori[sz]ed|not (signed|logged) in|log ?in again|refresh token|codex login", re.I)


# The GitHub writer's passphrase for the encrypted ChatGPT login: Codex reads web quotes, so it never gets it.
NEVER = {"CODEX_AUTH_KEY"}


def codex_env() -> dict:
    return {k: v for k, v in os.environ.items() if k.upper() not in NEVER
            and (k.upper() in CODEX_OWN or k.upper().startswith("CODEX_") or not SECRET_NAME.search(k))}


def build_prompt(brief: dict, research: list, previous: dict | None = None, problems: list[str] | None = None) -> str:
    parts = [
        "You write one blog article for NerdIT (nerdit.in), a free online learning platform from India. "
        "Do not run commands or change files: answer with the article only.",
        f"Brief (the slot, the kind of article and the course it is built on):\n{json.dumps(brief, ensure_ascii=False, indent=2)}",
        "Research: the only sources for salary, money, percentage, year and count figures. Copy each such number exactly "
        "as one of these quotes says it, and list the URLs under '## Sources':\n"
        f"{json.dumps(research, ensure_ascii=False, indent=2)}",
        f"Rules:\n{RULES.read_text(encoding='utf-8')}",
    ]
    if previous is not None:
        parts.append("Your previous draft failed the checker. Fix every problem below and keep everything else.\n"
                     f"Problems:\n{chr(10).join(problems or [])}\n\nPrevious draft:\n{json.dumps(previous, ensure_ascii=False, indent=2)}")
    parts.append(f"Return JSON only: {SHAPE}")
    return "\n\n".join(parts)


def last_json(text: str) -> dict | None:
    """The last top-level JSON object in `text` (a fenced ```json block or bare), or None."""
    dec = json.JSONDecoder()
    found, i = None, 0
    while True:
        i = text.find("{", i)
        if i < 0:
            return found
        try:
            obj, end = dec.raw_decode(text, i)
        except ValueError:
            i += 1
            continue
        if isinstance(obj, dict):
            found = obj
        i = end


def _kill_tree(p: subprocess.Popen) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
    p.kill()


def run_codex(prompt: str, timeout: float) -> str:
    codex = shutil.which("codex")
    if not codex:
        raise CodexError("codex not found (install the Codex CLI and sign in: codex login)")
    with tempfile.TemporaryDirectory(prefix="nerdit-codex-") as work, tempfile.TemporaryDirectory(prefix="nerdit-codex-out-") as outdir:
        last = Path(outdir) / "last-message.txt"
        argv = [codex, "exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral", "--color", "never",
                "-o", str(last), "-"]
        extra = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        p = subprocess.Popen(argv, cwd=work, env=codex_env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True, encoding="utf-8", errors="replace", **extra)
        try:
            stdout, stderr = p.communicate(prompt, timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(p)
            try:
                p.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            raise CodexError(f"codex timed out after {timeout:g} s") from None
        if p.returncode != 0:
            if AUTH_FAIL.search(f"{stderr}\n{stdout}"):
                raise CodexAuthError("codex sign-in expired")
            tail = (stderr or "").strip().splitlines()[-1:] or [""]
            raise CodexError(f"codex exit {p.returncode}: {tail[0][:200]}")
        answer = last.read_text(encoding="utf-8", errors="replace") if last.exists() and last.stat().st_size else ""
        return answer or stdout


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--brief", required=True)
    ap.add_argument("--research", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--problems", help="article_check.py output: Codex fixes the draft already at --out")
    a = ap.parse_args(argv)
    out = Path(a.out)
    try:
        brief = json.loads(Path(a.brief).read_text(encoding="utf-8"))
        research = json.loads(Path(a.research).read_text(encoding="utf-8"))
        previous, problems = None, None
        if a.problems:
            problems = [ln for ln in Path(a.problems).read_text(encoding="utf-8").splitlines() if ln.startswith("PROBLEM")]
            previous = json.loads(out.read_text(encoding="utf-8")) if out.exists() else None
    except (OSError, ValueError) as e:
        say(f"codex_write: cannot read the inputs: {e}")
        return 1
    timeout = float(os.environ.get("CODEX_TIMEOUT_S") or TIMEOUT_S)
    try:
        draft = last_json(run_codex(build_prompt(brief, research, previous, problems), timeout))
    except CodexAuthError as e:
        say(f"codex_write: {e}")
        return 5
    except CodexError as e:
        say(f"codex_write: {e}")
        return 1
    if not draft:
        say("codex_write: no JSON in codex answer")
        return 1
    draft["written_by"] = "codex"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    say(f"article: {out} ({len(str(draft.get('markdown', '')).split())} words)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
