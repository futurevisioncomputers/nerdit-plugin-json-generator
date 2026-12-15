"""The social pack, step by step (run from anywhere; paths are arguments):

  python build_pack.py plan  <workdir> --url COURSE_PAGE [--course-id ID] [--start YYYY-MM-DD] [--days 10] [--no-pad] [--force]
      -> <workdir>/social-pack/<name>-<start>/pack-plan.json   (the agent edits hooks, slides, captions)
  python build_pack.py pilot <packdir>   -> <packdir>/pilot/: the first Reel and the first carousel
  python build_pack.py build <packdir>   -> every item's media + pack.json, then the checks
  python build_pack.py check <packdir>   -> prints problems; exit 1 when there are any

Captions use {link} where the course link goes; build fills in each platform's UTM link.
Nothing here uploads or posts anything.
"""
import argparse
import json
import shutil
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import cues
import draw
import packcheck
import reel
import slides
import source
import studio
import teach
from blocks import lesson_blocks
from captions import fill_links
import shorts
import intro
import openers
from dayplan import day_plan

IST = timezone(timedelta(hours=5, minutes=30))
ITEM_KEYS = ("id", "date", "time", "format", "platforms", "title", "media", "cover", "video", "captions", "pinterestMedia",
             "lessonId", "topic", "style", "layout")


def _clip_title(src: dict, item: dict) -> str:
    return next((c["title"] for c in src["clips"] if c["key"] == item["clipKey"]), "")


def reel_hook(src: dict, item: dict) -> str:
    """The first of the topic's key ideas (or its title) that fits the Reel's two hook lines."""
    ideas = [s.get("keyIdea", "") for s in src["plan"]["scenes"]
             if s.get("lessonId") == item["lessonId"] and s.get("topic") == item["topic"]]
    for text in ideas + [_clip_title(src, item)]:
        if text and draw.fits(text, draw.HOOK_CHARS, draw.HOOK_LINES) and not draw.DEVANAGARI.search(text):
            return text
    return ""


def used_topics(workdir: Path, pack_id: str) -> set:
    """(lessonId, topic) pairs in the course's other packs (pack.json, else pack-plan.json)."""
    used = set()
    for d in sorted((Path(workdir) / "social-pack").glob("*/")):
        if d.name == pack_id:
            continue
        f = d / "pack.json" if (d / "pack.json").is_file() else d / "pack-plan.json"
        if f.is_file():
            used |= {(i.get("lessonId"), i.get("topic")) for i in json.loads(f.read_text(encoding="utf-8")).get("items", [])}
    return used


def _sources(slides: list[dict]) -> set:
    return {(x["source"]["lessonId"], x["source"]["kind"], x["source"]["index"]) for x in slides if x.get("source")}


def add_teaching(src: dict, items: list[dict], used: set) -> None:
    """Teaching carousels (else the key-idea carousel), cheat-sheet Stories on a lesson's first day, and
    Wrong vs right (else cheat sheet) LinkedIn cards. Items are in posting order."""
    last, cheat_done, story_seen = None, set(), set()
    for it in items:
        if it["format"] == "carousel" and it.get("kind") != "intro":
            tc = teach.teaching_carousel(src, it, used, last)
            it["slides"] = tc["slides"] if tc else slides.default_slides(src, it)
            if tc:
                last = tc["format"]
                used |= _sources(tc["slides"])
        elif it["format"] == "story" and it["lessonId"] not in story_seen:
            story_seen.add(it["lessonId"])
            card = teach.story_card(src, it, True, used)
            if card:
                it["card"] = card
                used |= _sources([card])
                cheat_done.add(it["lessonId"])
    for it in items:
        if it["format"] == "feed":
            card = teach.feed_card(src, it, used, it["lessonId"] in cheat_done)
            if card:
                it["card"] = card
                used |= _sources([card])
                if card["kind"] == "cheat":
                    cheat_done.add(it["lessonId"])


def plan_pack(workdir: Path, start: date, days: int, url: str, course_id: str | None = None, pad: bool = True) -> dict:
    """The draft pack. `url` is the live course page; `course_id` the live course's id when known (the admin
    import gives a course a new id, so the JSON's id is only a fallback; the server also finds it by URL)."""
    src = source.load_source(workdir)
    if not src["clips"]:
        raise SystemExit("no lesson topics found (numbered '<n> — Title' sections)"
                         + ("" if src.get("has_video") else " and no story video") + ": nothing to plan")
    pack_id = f"{src['name']}-{start.isoformat()}"
    skip = used_topics(workdir, pack_id)
    if skip:
        print(f"skipping {len(skip)} topic(s) used by earlier packs")
    items = day_plan(src, start, days, skip)
    for it in items:
        it["title"] = _clip_title(src, it)
        if it["format"] == "reel":
            it["hook"] = reel_hook(src, it)
            it["coverWords"] = ""          # the writer fills 2-3 words; the check stops the pack while it is empty
        it["captions"] = {p: "" for p in it["platforms"]}
    intro.add_intro(items, src, first_pack=not skip)          # a course's first pack opens with its intro
    add_teaching(src, items, teach.used_blocks(workdir, pack_id))
    n_days = len({it["date"] for it in items})
    return {"version": 1, "packId": pack_id, "courseId": course_id or src["course"]["id"],
            "courseUrl": url, "start": start.isoformat(), "days": n_days, "pad": pad,
            "items": items}


CAROUSEL_KIND = {"predict-q": "predict", "wrong": "compare", "data": "run"}


def _pilot_key(item: dict):
    fmt = item["format"]
    if item.get("kind") == "intro":
        return ("carousel", "intro")
    if fmt == "reel":
        return ("reel",)
    if fmt == "carousel":
        slides = item.get("slides") or []
        return ("carousel", CAROUSEL_KIND.get(slides[1]["kind"] if len(slides) > 1 else "", "key-idea"))
    return (fmt, (item.get("card") or {}).get("kind") or "picture")   # part 2b: every card is drawn anew


def pilot_items(items: list[dict]) -> list[dict]:
    """One of each kind of post the pack has: the first Reel, the first carousel of each format, the first
    teaching Story card and the first teaching feed card, in posting order."""
    seen, out = set(), []
    for item in items:
        key = _pilot_key(item)
        if key and key not in seen:
            seen.add(key)
            out.append(item)
    return out


def picture_turn(plan: dict, item: dict) -> int:
    """The item's place among the whole pack's picture cards of its format (Story or feed), so a pilot draws a card
    the same way the full build does."""
    same = [i["id"] for i in plan["items"] if i["format"] == item["format"]
            and (i.get("card") or {}).get("kind") not in ("cheat", "compare")]
    return same.index(item["id"]) if item["id"] in same else 0


def render_items(src: dict, plan: dict, items: list[dict], out_dir: Path) -> list[dict]:
    """Draw every item's media into out_dir; return the manifest items."""
    out_dir.mkdir(parents=True, exist_ok=True)
    tl = cues.checked_timeline(src) if any(i["format"] == "reel" for i in items) else None
    made = []
    marker = out_dir / "pack-plan.json" if (out_dir / "pack-plan.json").is_file() else out_dir.parent / "pack-plan.json"
    look = studio.reel_look(src, marker) if any(i["format"] == "reel" for i in items) else None   # the course's look
    for it in items:
        print(f"  {it['id']} ({it['format']})", flush=True)
        entry = dict(it)
        day = studio.day_of(plan, it) if plan.get("start") and it.get("date") else 0
        if it.get("kind") == "intro":
            entry["media"] = [p.name for p in intro.render_intro(it, src, out_dir, marker)]
        elif it["format"] == "reel":
            mp4, cover = reel.make_reel(src, it, it["hook"], out_dir, tl, pad=plan.get("pad", True), look=look,
                                        opener=openers.opener_for(Path(src["course_path"]).parent, plan, it))
            entry["media"], entry["cover"] = [mp4.name], cover.name
        elif it["format"] == "carousel":
            entry["media"] = [p.name for p in slides.make_carousel(src, it, it["slides"], out_dir, marker, day)]
        else:
            entry["media"] = [slides.make_card(src, it, 1920 if it["format"] == "story" else 1350, out_dir, marker, day,
                                               picture_turn(plan, it)).name]
        entry["captions"] = {p: fill_links((it.get("captions") or {}).get(p, ""), plan["courseUrl"], p, it)
                             for p in it["platforms"]}
        if it["format"] == "carousel" and "pinterest" in it["platforms"]:
            kinds = list(intro.PIN_KINDS) if it.get("kind") == "intro" else [s.get("kind", "") for s in it.get("slides") or []]
            picks = slides.pinterest_media(kinds)
            if len(picks) >= 2:                  # fewer: the server pins the first slide as an image
                entry["pinterestMedia"] = picks
        made.append({k: entry[k] for k in ITEM_KEYS if k in entry})
    add_story_videos(made, out_dir)
    shutil.rmtree(out_dir / "_work", ignore_errors=True)
    return made


def add_story_videos(made: list[dict], out_dir: Path) -> None:
    """Each Story carries its day's Reel as `video` (reel.story_video: cut to a Story's length when longer). Its picture
    card stays in `media`: Pinterest pins it, and the server posts it when a video Story fails. A day without a Reel
    (a course without video, or a pilot that drew no Reel that day) keeps the picture Story."""
    reels = {m["date"]: m["media"][0] for m in made if m["format"] == "reel" and m.get("media")}
    for m in made:
        if m["format"] == "story" and m.get("date") in reels:
            m["video"] = reel.story_video(out_dir / reels[m["date"]], out_dir).name


def _read_plan(packdir: Path) -> dict:
    path = packdir / "pack-plan.json"
    if not path.is_file():
        raise SystemExit(f"no pack-plan.json in {packdir}; run plan first")
    return json.loads(path.read_text(encoding="utf-8"))


def _report(problems: list[str]) -> int:
    for p in problems:
        print("PROBLEM", p)
    print(f"{len(problems)} problem(s)" if problems else "checks passed")
    return 1 if problems else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="NERDIT social pack")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_plan = sub.add_parser("plan")
    p_plan.add_argument("workdir", type=Path)
    p_plan.add_argument("--start", type=date.fromisoformat,
                        default=(datetime.now(IST) + timedelta(days=1)).date())
    p_plan.add_argument("--days", type=int, default=10)
    p_plan.add_argument("--url", required=True, help="the live course page, e.g. https://nerdit.in/course/<slug>/preview")
    p_plan.add_argument("--course-id", help="the live course's id (admin); else the JSON's id")
    p_plan.add_argument("--force", action="store_true", help="replace an existing pack-plan.json")
    p_plan.add_argument("--no-pad", action="store_true", help="Reels carry the narration only, no background pad")
    for name in ("pilot", "build", "check"):
        sub.add_parser(name).add_argument("packdir", type=Path)
    p_shorts = sub.add_parser("shorts", help="YouTube Shorts kit for YouTube Studio: <packdir>/youtube/")
    p_shorts.add_argument("packdir", type=Path)
    p_shorts.add_argument("--start", type=date.fromisoformat, help="Day 1 as the admin showed it after import")
    a = ap.parse_args(argv)

    if a.cmd == "plan":
        plan = plan_pack(a.workdir, a.start, a.days, a.url, a.course_id, pad=not a.no_pad)
        packdir = Path(a.workdir).resolve() / "social-pack" / plan["packId"]
        target = packdir / "pack-plan.json"
        if target.exists() and not a.force:
            print(f"{target} exists and may hold your edits; pass --force to replace it")
            return 1
        # every post of a course is drawn in its one brand-studio look; no other course may take it
        look, problem = studio.reserve(source.load_source(a.workdir), target)
        if problem:
            print(f"No fresh looks left ({problem}): run the trend refresh (SKILL.md step 0) to add a brand-studio look.")
            return 1
        packdir.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {target}: {len(plan['items'])} items over {plan['days']} days")
        print(f"course look: {look}")
        return 0

    packdir = Path(a.packdir).resolve()
    if a.cmd == "check":
        return _report(packcheck.check(packdir))
    plan = _read_plan(packdir)
    src = source.load_source(packdir.parents[1])
    texts = packcheck.lesson_texts(packdir.parents[1])
    if a.cmd == "shorts":
        problems = shorts.shorts_errors(plan, packdir, texts)
        if problems:
            return _report(problems)
        md = shorts.write_kit(plan, packdir, start=a.start.isoformat() if a.start else None,
                              course=src["course"]["title"], texts=texts)
        print(f"wrote {md}")
        return 0
    todo = pilot_items(plan["items"]) if a.cmd == "pilot" else plan["items"]
    blocks = {lid: lesson_blocks(lesson["content"]) for lid, lesson in src["lessons"].items()}
    written = packcheck.plan_text_errors(todo, texts) + packcheck.source_errors(todo, blocks, packdir.parents[1])
    written += [e for it in todo if it.get("kind") == "intro" for e in intro.intro_errors(it, src)]
    # (checked before drawing: cheap to fix in pack-plan.json)
    if written:
        return _report(written)
    if a.cmd == "pilot":
        out = packdir / "pilot"
        items = render_items(src, plan, todo, out)
        print(f"pilot written to {out}")
        return _report(packcheck.check_items({**plan, "items": items}, out, texts))
    items = render_items(src, plan, plan["items"], packdir)
    manifest = {k: plan[k] for k in ("version", "packId", "courseId", "courseUrl", "start", "days")}
    manifest["items"] = items
    (packdir / "pack.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {packdir / 'pack.json'}")
    result = _report(packcheck.check_items(manifest, packdir, texts))
    _youtube_kit(plan, packdir, src["course"]["title"], texts)
    return result


def _youtube_kit(plan: dict, packdir: Path, course: str, texts: dict) -> None:
    """After build: the YouTube Shorts kit when every Reel has its YouTube caption (else say how to make it)."""
    reels = [it for it in plan["items"] if it["format"] == "reel"]
    if not all((it.get("captions") or {}).get("youtube", "").strip() for it in reels):
        print(f"YouTube kit: write captions.youtube for every Reel, then run: build_pack.py shorts \"{packdir}\" --start <Day 1>")
        return
    problems = shorts.shorts_errors(plan, packdir, texts)
    if problems:
        print("YouTube kit not written:")
        for line in problems:
            print("PROBLEM", line)
        return
    print(f"wrote {shorts.write_kit(plan, packdir, course=course, texts=texts)} (rerun shorts --start <Day 1> after import)")


if __name__ == "__main__":
    sys.exit(main())
