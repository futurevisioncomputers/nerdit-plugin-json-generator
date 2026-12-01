"""Imports a checked pack into the admin with the cloud writer's drafts-only key (no manual "Import article pack").

  python import_pack.py --pack <work>/pack/article.json

Prints the slug, the IST slot, the look and Ready or Held (with the reason), and pictures the server left out; writes
<pack dir>/imported.json ({slug, at, look, state, reason?}) for the run report. Exit 0 imported, 1 refused or failed
(`NERDIT_WRITER_KEY is not set`, `articleAction <status>: <error>`). The key is never printed.
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from textio import say  # noqa: E402

from writer_http import WriterError, post  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def ist_slot(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(IST).strftime("%a %d %b %H:%M IST")
    except ValueError:
        return iso


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", required=True)
    a = ap.parse_args(argv)
    pack_path = Path(a.pack)
    try:
        pack = json.loads(pack_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        say(f"import_pack: cannot read the pack: {e}")
        return 1
    try:
        r = post("import-pack", {"article": pack})
    except WriterError as e:
        say(f"import_pack: {e}")
        return 1
    art = r.get("article") or {}
    s = art.get("schedule") or {}
    imported = {"slug": art.get("slug", ""), "at": s.get("at", ""), "look": s.get("look", ""), "state": s.get("state", ""),
                **({"reason": s["reason"]} if s.get("reason") else {})}
    (pack_path.parent / "imported.json").write_text(json.dumps(imported, ensure_ascii=False, indent=2), encoding="utf-8")
    state = f"Held: {s.get('reason') or 'check the article'}" if s.get("state") == "held" else "Ready"
    say(f"imported {imported['slug']}: {ist_slot(imported['at'])}, look {imported['look']}, {state}")
    if r.get("dropped"):
        say(f"pictures left out: {'; '.join(map(str, r['dropped']))}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
