"""Queue a finished, checked Trend Reel as PENDING ("Waiting for approval") in BOTH
Brand Studio (fv-brand-studio.web.app) and NERDIT Admin (fv.nerdit.in).

Never clicks Approve, never schedules automatically, and stops if `runs.ready(run)` reports any issue.

CLI: upload_pending.py <run> [--target brand_studio|nerdit_admin|both] [--synthetic-media]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from compose import duration
from runs import ready


def build_upload_payload(run: Path, targets: list[str], synthetic_media: bool = False) -> dict:
    """Assembles normalized captions, URLs, and media paths from a verified Trend Reel run folder."""
    run = Path(run)
    errors = ready(run)
    if errors:
        raise RuntimeError("Run is not ready to upload:\n- " + "\n- ".join(errors))

    script = json.loads((run / "script.json").read_text(encoding="utf-8"))
    captions = json.loads((run / "captions_filled.json").read_text(encoding="utf-8"))
    reel_path = run / "reel.mp4"
    cover_path = run / "reel-cover.png"

    hook = str((script.get("hooks") or [script.get("line", "")])[0]).strip()
    course = script.get("course") or {}
    card = script.get("card") or {}
    course_url = str(course.get("url") or "https://nerdit.in")

    yt_raw = str(captions.get("youtube") or "").strip()
    yt_parts = [p.strip() for p in yt_raw.split("\n\n", 1)]
    yt_title = (yt_parts[0] if yt_parts and yt_parts[0] else hook)[:100]
    yt_body = (yt_parts[1] if len(yt_parts) > 1 else yt_raw)[:5000]

    ig = str(captions.get("instagram") or "").strip()
    fb = str(captions.get("facebook") or "").strip()
    pin = str(captions.get("pinterest") or "").strip()

    slug_base = re.sub(r"[^a-z0-9-]+", "-", run.name.lower()).strip("-")[:64]
    post_id = f"trend-reel-{slug_base}"

    bluesky_base = f"{hook[:175]} {course_url}".strip()

    return {
        "postId": post_id,
        "title": hook[:120],
        "courseUrl": course_url,
        "cardBadge": str(card.get("chip") or "AI & JOBS"),
        "reelPath": str(reel_path.resolve()),
        "coverPath": str(cover_path.resolve()) if cover_path.exists() else "",
        "durationSeconds": round(duration(reel_path), 2),
        "instagramCaption": ig,
        "facebookText": fb,
        "linkedinText": fb,
        "youtubeTitle": yt_title,
        "youtubeText": yt_body,
        "pinterestTitle": hook[:100],
        "pinterestText": (pin or fb)[:800],
        "threadsText": f"{hook}\n\n{fb}"[:500],
        "blueskyText": bluesky_base[:300],
        "syntheticMedia": synthetic_media,
        "targets": targets,
    }


def upload_pending(run: Path, target: str = "both", synthetic_media: bool = False) -> dict:
    run = Path(run)
    targets = ["brand_studio", "nerdit_admin"] if target == "both" else [target]
    payload = build_upload_payload(run, targets=targets, synthetic_media=synthetic_media)
    node_script = Path(__file__).resolve().with_name("upload_pending.mjs")

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        json.dump(payload, tmp, ensure_ascii=False, indent=1)
        tmp_path = Path(tmp.name)

    try:
        proc = subprocess.run(
            ["node", str(node_script), str(tmp_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f"upload failed ({proc.returncode})")
        result = json.loads(proc.stdout)
    finally:
        tmp_path.unlink(missing_ok=True)

    posted = {
        "post_id": result["postId"],
        "status": "pending",
        "brand_studio_post_id": result.get("brand_studio", {}).get("postId"),
        "nerdit_admin_post_id": result.get("nerdit_admin", {}).get("postId"),
        "brand_studio": result.get("brand_studio"),
        "nerdit_admin": result.get("nerdit_admin"),
    }
    (run / "posted.json").write_text(json.dumps(posted, indent=1), encoding="utf-8")
    return posted


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Upload ready Trend Reel as pending to Brand Studio & NERDIT Admin.")
    ap.add_argument("run", help="Path to Trend Reel run folder")
    ap.add_argument("--target", choices=("both", "brand_studio", "nerdit_admin"), default="both")
    ap.add_argument("--synthetic-media", action="store_true", help="Flag YouTube synthetic media (AI person clips)")
    args = ap.parse_args(argv)

    try:
        out = upload_pending(Path(args.run), target=args.target, synthetic_media=args.synthetic_media)
        print(json.dumps(out, indent=1))
        return 0
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
