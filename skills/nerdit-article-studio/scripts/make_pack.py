"""Writes the Article Studio pack for a checked Claude-writer article (pack format v2: picture data, no PNGs).

  python make_pack.py --article article.json --brief brief.json --research research.json --out <packdir>

<packdir>/article.json = the article plus slug, category, relatedCourseIds and the schedule block (look, kind,
courseId, writer "claude", preferredAt = the brief's slot, sources = research.json). The admin imports it from
Articles -> Schedule -> Import article pack; the server draws the pictures and the cover in the slot's look.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from textio import say  # noqa: E402


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:80].rstrip("-") or "article"


def pack_article(article: dict, brief: dict, research: list) -> dict:
    topic, slot = brief["topic"], brief["slot"]
    sources = [{"url": str(r["url"]), "quote": str(r["quote"])} for r in research
               if isinstance(r, dict) and str(r.get("url") or "").strip() and str(r.get("quote") or "").strip()]
    return {
        "slug": slugify(str(article["title"])),
        "title": article["title"],
        "description": article["description"],
        "markdown": article["markdown"],
        "tags": article["tags"],
        "category": topic["category"],
        "relatedCourseIds": [topic["courseId"]],
        "pictures": article.get("pictures") or [],
        "schedule": {"look": slot["look"], "kind": topic["kind"], "courseId": topic["courseId"], "writer": "claude",
                     "preferredAt": slot["at"], "sources": sources},
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ("--article", "--brief", "--research", "--out"):
        ap.add_argument(name, required=True)
    a = ap.parse_args(argv)
    try:
        article, brief, research = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (a.article, a.brief, a.research))
        pack = pack_article(article, brief, research)
    except (OSError, ValueError, KeyError, TypeError) as e:
        say(f"make_pack: cannot build the pack: {e}")
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "article.json").write_text(json.dumps(pack, ensure_ascii=False, indent=2), encoding="utf-8")
    say(f"pack: {out / 'article.json'} (slot {pack['schedule']['preferredAt']}, look {pack['schedule']['look']}, "
        f"{len(pack['pictures'])} pictures, {len(pack['schedule']['sources'])} sources)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
