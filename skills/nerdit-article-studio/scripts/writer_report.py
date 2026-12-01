"""Sends the nightly cloud writer's run report (articleSettings/writerRun) with the drafts-only key.

  python writer_report.py --result wrote|nothing|failed [--slug S] [--reason R] --codex ok|expired|failed|skipped
                          [--written-by codex|"codex, fixed by sonnet"|sonnet]

The admin's Cloud writer line and the 20:00 article email show it. Exit 0 sent, 1 refused or failed.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from textio import say  # noqa: E402

from writer_http import WriterError, post  # noqa: E402


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--result", required=True, choices=["wrote", "nothing", "failed"])
    ap.add_argument("--slug")
    ap.add_argument("--reason")
    ap.add_argument("--codex", required=True, choices=["ok", "expired", "failed", "skipped"])
    ap.add_argument("--written-by", choices=["codex", "codex, fixed by sonnet", "sonnet"])
    a = ap.parse_args(argv)
    run = {k: v for k, v in (("result", a.result), ("slug", a.slug), ("reason", a.reason), ("codex", a.codex),
                             ("writtenBy", a.written_by)) if v}
    try:
        post("writer-report", {"run": run})
    except WriterError as e:
        say(f"writer_report: {e}")
        return 1
    say(f"report: {a.result} (codex {a.codex})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
