#!/usr/bin/env python3
"""One medium per place: the media plan's rules (spec docs/superpowers/specs/2026-12-10-media-plan-design.md §5.3).

    python check_media.py draft --html <id>.html --concepts <id>.concepts.json [--video]
    python check_media.py final --course <course.json> --plan <workdir>/media-plan.json

draft (the lesson gate): every numbered place has a medium in the concept manifest's `visuals`
(`medium`, `style` for an animation, `why`); hard rules 1-4; no media element the plan does not name.
A planned picture, chart, animation or video may still be missing: they are made later.
final (after illustrator apply and place_video.py): the same, and every planned medium is present.
A lesson whose manifest has no `medium` field has no media plan: draft prints that and passes.
Exit 0 = pass, 1 = a rule failed, 2 = a file is missing. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from media import MEDIA, MOVING, STYLES, by_place

Key = str | int


def read_visuals(concepts: dict) -> dict[Key, dict] | None:
    """The manifest's visuals keyed by place (section 0 is the opening; a later entry for the same
    place wins), or None when no entry names a medium."""
    entries = [v for v in concepts.get("visuals") or [] if isinstance(v, dict)]
    if not any("medium" in v for v in entries):
        return None
    out: dict[Key, dict] = {}
    for v in entries:
        section = v.get("section")
        key: Key = "opening" if section in (0, "0", "opening") else int(section)
        out[key] = v
    return out


def planned_of(visuals: dict[Key, dict]) -> dict[Key, str]:
    out: dict[Key, str] = {"opening": "none"}
    out.update({k: v.get("medium") for k, v in visuals.items()})
    out.setdefault("closing", "none")
    return out


def video_topics(planned: dict[Key, str]) -> set[int]:
    return {k for k, m in planned.items() if isinstance(k, int) and m == "video"}


def _order(keys) -> list[Key]:
    nums = sorted(k for k in keys if isinstance(k, int))
    return (["opening"] if "opening" in keys else []) + nums + (["closing"] if "closing" in keys else [])


def _common(content: str, planned: dict[Key, str], closing_video_ok: bool, opening_video_ok: bool) -> list[str]:
    problems = []
    found = by_place(content)
    for key in _order(found):
        els = found[key]
        if len(els) > 1:
            problems.append(f"place {key}: {len(els)} media elements ({', '.join(e.medium for e in els)}); "
                            "a place holds one")
        if key == "closing":
            for e in els:
                if not (closing_video_ok and e.medium == "video" and planned.get("closing") == "video"):
                    problems.append(f"closing: has a {e.medium}; the closing holds no media")
            continue
        want = planned.get(key)
        if want not in MEDIA:
            continue
        if key == "opening" and want == "video" and not opening_video_ok:
            problems.append("opening: a video opening is only the course intro clip, in the first lesson")
        for e in els:
            if e.medium != want:
                problems.append(f"place {key}: has a {e.medium} but the plan says {want}")
    for key in planned:
        if key not in found:
            problems.append(f"place {key}: no such section in the lesson")
    videos = video_topics(planned)
    if len(videos) > 1:
        problems.append(f"{len(videos)} video places; a lesson has at most one")
    return problems


def draft_problems(content: str, visuals: dict[Key, dict], video: bool) -> list[str]:
    problems = []
    found = by_place(content)
    for key in _order(found):
        if isinstance(key, int) and key not in visuals:
            problems.append(f"place {key}: no medium planned (add it to visuals in the concept manifest)")
    for key in _order(visuals):
        medium = visuals[key].get("medium")
        if medium not in MEDIA:
            problems.append(f"place {key}: unknown medium {medium}")
        elif medium == "animation" and visuals[key].get("style") not in STYLES:
            problems.append(f"place {key}: animation needs a style, one of {', '.join(STYLES)}")
        elif medium == "video" and not video:
            problems.append(f"place {key}: video, but this run makes no video (no VIDEO_PATH)")
    # A lesson does not know yet whether it opens the course: the intro clip is placed later.
    return problems + _common(content, planned_of(visuals), closing_video_ok=False, opening_video_ok=True)


def final_problems(content: str, planned: dict[Key, str], course_first: bool, course_last: bool) -> list[str]:
    problems = _common(content, planned, closing_video_ok=course_last, opening_video_ok=course_first)
    found = by_place(content)
    for key in _order(found):
        want = planned.get(key, "none")
        if key == "closing" and not course_last:
            continue
        if want in MEDIA and want != "none" and not any(e.medium == want for e in found[key]):
            problems.append(f"place {key}: planned {want} is missing")
    for key in _order(planned):
        if planned[key] == "check":   # a from-course proposal nobody decided yet
            problems.append(f"place {key}: still check; decide it with plan_media.py set")
    return problems


def soft_warnings(planned: dict[Key, str], video: bool) -> list[str]:
    warns = []
    values = list(planned.values())
    for medium, word in (("animation", "animations"), ("chart", "charts")):
        n = values.count(medium)
        if n > 2:
            warns.append(f"{n} {word} in one lesson (more than 2)")
    order = _order(planned)
    for a, b in zip(order, order[1:]):
        if planned[a] in MOVING and planned[b] in MOVING:
            warns.append(f"places {a} and {b}: two moving media side by side")
    numbered = [planned[k] for k in order if isinstance(k, int)]
    if len(numbered) > 1 and len(set(numbered)) == 1:
        warns.append(f"every numbered section is {numbered[0]}")
    if video and not video_topics(planned):
        warns.append("video run, but no video place: say why on the hardest section")
    return warns


def planned_in_plan(plan: dict, lesson_id: str) -> dict[Key, str]:
    """Place -> medium for one lesson of a media-plan.json (spec §5.4)."""
    for lesson in plan.get("lessons", []):
        if lesson.get("lessonId") == lesson_id:
            out: dict[Key, str] = {}
            for p in lesson.get("places", []):
                key = p["place"]
                out[key if key in ("opening", "closing") else int(key)] = p.get("medium", "none")
            return out
    return {}


def course_lessons(course: dict) -> list[dict]:
    lessons = course.get("lessons") or course.get("course", {}).get("lessons") or []
    return list(lessons.values()) if isinstance(lessons, dict) else list(lessons)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("draft")
    d.add_argument("--html", required=True, type=Path)
    d.add_argument("--concepts", required=True, type=Path)
    d.add_argument("--video", action="store_true", help="the run makes a video (the writer got VIDEO_PATH)")
    f = sub.add_parser("final")
    f.add_argument("--course", required=True, type=Path)
    f.add_argument("--plan", required=True, type=Path)
    args = ap.parse_args(argv)

    if args.cmd == "draft":
        for p in (args.html, args.concepts):
            if not p.is_file():
                print(f"missing: {p}")
                return 2
        visuals = read_visuals(json.loads(args.concepts.read_text(encoding="utf-8")))
        if visuals is None:
            print("no media plan, skipped")
            return 0
        content = args.html.read_text(encoding="utf-8")
        problems = draft_problems(content, visuals, args.video)
        warns = soft_warnings(planned_of(visuals), args.video)
    else:
        for p in (args.course, args.plan):
            if not p.is_file():
                print(f"missing: {p}")
                return 2
        course = json.loads(args.course.read_text(encoding="utf-8"))
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        lessons = course_lessons(course)
        problems, warns = [], []
        for i, lesson in enumerate(lessons):
            lid = lesson.get("id", "")
            planned = planned_in_plan(plan, lid)
            if not planned:
                problems.append(f"{lid}: not in the media plan")
                continue
            problems += [f"{lid}: {p}" for p in final_problems(lesson.get("content", ""), planned,
                                                                 i == 0, i == len(lessons) - 1)]
    for w in warns:
        print(f"WARN {w}")
    for p in problems:
        print(f"FAIL {p}")
    print("media plan: OK" if not problems else f"media plan: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
