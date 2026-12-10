#!/usr/bin/env python3
"""The course media plan (spec docs/superpowers/specs/2026-12-10-media-plan-design.md §5.2-5.4).

One medium per place in every lesson: none, picture, chart, animation or video. The lesson writer
picks it (the concept manifest's `visuals[].medium`); the detector here reads each section and only
warns when it would pick differently.

    python plan_media.py build --course <course.json> --concepts-dir <workdir> --out <workdir> [--video]
    python plan_media.py from-course --course <export.json> --out <dir>
    python plan_media.py set --plan <workdir>/media-plan.json --lesson <id> --place <opening|N|closing>
                             --medium <none|picture|chart|animation|video> [--style <bands|journey|data|story>]

build (SKILL.md Step 4d) writes media-plan.json and MEDIA-PLAN.md from the writers' manifests.
from-course makes the same plan for an existing course (no manifests): the detector proposes, places
it is unsure of say `check`, and each place lists the media it has today.
set changes one place (source "owner") and rewrites both files. Stdlib only.
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
from collections import namedtuple
from pathlib import Path

from check_media import course_lessons, planned_in_plan, read_visuals, soft_warnings
from media import MEDIA, STYLES, by_place, parse_place, places

Guess = namedtuple("Guess", "medium style reason")

TAG = re.compile(r"<[^>]+>")
PRE = re.compile(r"<pre\b.*?</pre>", re.S | re.I)
TABLE = re.compile(r"<table\b.*?</table>", re.S | re.I)
ROW = re.compile(r"<tr\b.*?</tr>", re.S | re.I)
CELL = re.compile(r"<td\b[^>]*>(.*?)</td>", re.S | re.I)
OL = re.compile(r"<ol\b.*?</ol>", re.S | re.I)
UL = re.compile(r"<ul\b.*?</ul>", re.S | re.I)
LI = re.compile(r"<li\b[^>]*>(.*?)</li>", re.S | re.I)
TABLE_CHANGE = re.compile(r"fillna|dropna|drop_duplicates|groupby|merge\(|\.join\(|pivot|GROUP BY|\bJOIN\b|"
                          r"\bUPDATE\b|DELETE FROM")
NUMBER = re.compile(r"^[₹$€£]?\s*-?\d[\d,]*(?:\.\d+)?\s*%?$")
ANALOGY = re.compile(r"\blike an?\b|\bimagine\b|\bthink of\b", re.I)
WHY = re.compile(r"\bwhy\b|behind the scenes|under the hood|\bmistake|\berror", re.I)


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", fragment))).strip()


def _number_column_rows(section_html: str) -> int:
    """The most data rows of a table whose cells in one column are all numbers (0 when none)."""
    best = 0
    for table in TABLE.findall(section_html):
        rows = [[_text(c) for c in CELL.findall(r)] for r in ROW.findall(table)]
        rows = [r for r in rows if r]
        if len(rows) < 3:
            continue
        width = min(len(r) for r in rows)
        for col in range(width):
            if all(NUMBER.match(r[col]) for r in rows):
                best = max(best, len(rows))
    return best


def detect(section_html: str) -> Guess:
    """The medium the section's content suggests (spec §5.2's table), checked in this order:
    a table that changes, numbers to compare, ordered steps, an analogy or named parts, a long
    "why", a short section; otherwise "check" (a person decides)."""
    code = " ".join(_text(p) for p in PRE.findall(section_html))
    prose_html = PRE.sub(" ", section_html)
    prose = _text(prose_html)
    words = len(_text(section_html).split())

    change = TABLE_CHANGE.search(code)
    if change:
        return Guess("animation", "data", f"the table changes: {change.group(0).rstrip('(')}")
    rows = _number_column_rows(section_html)
    if rows:
        return Guess("chart", None, f"a table of {rows} numbers")
    steps = max((len(LI.findall(ol)) for ol in OL.findall(prose_html)), default=0)
    if steps >= 3 or prose.count("→") >= 2:
        return Guess("animation", "journey", f"{steps} ordered steps" if steps >= 3 else "an arrow chain")
    if ANALOGY.search(prose):
        return Guess("picture", None, "an analogy or a scene")
    for ul in UL.findall(prose_html):
        items = LI.findall(ul)
        if 3 <= len(items) <= 6 and all(i.lstrip().lower().startswith("<strong") for i in items):
            return Guess("picture", None, f"{len(items)} named parts")
    if words >= 180 and WHY.search(prose):
        return Guess("video", None, "a long why with no table or steps")
    if words < 100 and len(PRE.findall(section_html)) <= 1:
        return Guess("none", None, "short, at most one command")
    return Guess("check", None, "no clear signal")


# ---- the plan (spec §5.4) ----

def _entry(place, heading, medium, style, why, source, detector=None, warnings=None) -> dict:
    return {"place": place, "heading": heading, "medium": medium, "style": style, "why": why,
            "source": source, "detector": detector, "warnings": list(warnings or [])}


def _closing(heading: str) -> dict:
    return _entry("closing", heading, "none", None, "the closing holds no media", "rule")


def _lesson_warnings(plan: dict, lesson: dict) -> list[str]:
    return soft_warnings(planned_in_plan(plan, lesson["lessonId"]), bool(plan.get("video")))


def _course_id(course: dict) -> str:
    return course.get("id") or course.get("course", {}).get("id", "")


def build_plan(course: dict, concepts_dir: Path, video: bool) -> dict:
    """The media plan from the writers' picks (concept manifests), the detector's guess beside each."""
    plan = {"version": 1, "courseId": _course_id(course), "video": bool(video), "lessons": []}
    for lesson in course_lessons(course):
        lid, content = lesson.get("id", ""), lesson.get("content", "")
        path = Path(concepts_dir) / f"{lid}.concepts.json"
        visuals = read_visuals(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() else None
        out = []
        for p in places(content):
            if p.key == "closing":
                out.append(_closing(p.heading))
                continue
            guess = detect(content[p.start:p.end])
            if visuals is None:
                out.append(_entry(p.key, p.heading, guess.medium, guess.style, guess.reason, "detector",
                                  guess.medium))
                continue
            v = visuals.get(p.key) or {"medium": "none", "style": None, "why": "no medium named: none"}
            source = "owner" if v.get("source") == "owner" else "writer"   # `set` writes the owner's pick back
            e = _entry(p.key, p.heading, v.get("medium"), v.get("style"), v.get("why", ""), source, guess.medium)
            if guess.medium != "check" and guess.medium != e["medium"]:
                e["warnings"].append(f"writer {e['medium']}, detector {guess.medium}")
            out.append(e)
        if visuals is None:
            _guard_video(out, _words(content), bool(video), first=not plan["lessons"])
        plan["lessons"].append({"lessonId": lid, "places": out, "warnings": []})
    for lesson in plan["lessons"]:
        lesson["warnings"] = _lesson_warnings(plan, lesson)
    return plan


def _words(content: str) -> dict:
    return {p.key: len(re.sub(r"<[^>]+>", " ", content[p.start:p.end]).split()) for p in places(content)}


def _guard_video(entries: list[dict], words: dict, video: bool, first: bool) -> None:
    """Hard rules 2-3 on the detector's proposals: no video place in a course with no video, a video
    opening only in lesson 1 (the course intro clip), and at most one numbered video place per lesson
    (the place with today's clip keeps it, else the longest section). The others become `check`."""
    for e in entries:
        if e["place"] == "opening" and e["medium"] == "video" and not (video and first):
            e["medium"] = "check"
            e["warnings"].append("detector says video, but this course has no video" if not video else
                                 "detector says video, but only lesson 1's opening holds the course intro clip")
    videos = [e for e in entries if isinstance(e["place"], int) and e["medium"] == "video"]
    keep = max(videos, key=lambda e: ("video" in e.get("today", []), words.get(e["place"], 0)),
               default=None) if video else None
    for e in videos:
        if e is keep:
            continue
        e["medium"] = "check"
        e["warnings"].append("detector says video, but this course has no video" if keep is None else
                             f"detector says video, but place {keep['place']} is the lesson's one video place")


def sync_concepts(plan: dict, lesson_id: str, concepts_dir: Path) -> bool:
    """Write the plan's media for one lesson back into its concept manifest, so the gate and a later
    `build` see the owner's `set`. False when the lesson has no manifest (an existing course)."""
    path = Path(concepts_dir) / f"{lesson_id}.concepts.json"
    lesson = next((l for l in plan.get("lessons", []) if l.get("lessonId") == lesson_id), None)
    if lesson is None or not path.is_file():
        return False
    concepts = json.loads(path.read_text(encoding="utf-8"))
    visuals = [v for v in concepts.get("visuals") or [] if isinstance(v, dict)]
    for p in lesson["places"]:
        if p["place"] == "closing":
            continue
        section = 0 if p["place"] == "opening" else int(p["place"])
        entry = next((v for v in reversed(visuals) if v.get("section") in (section, str(section))
                      or (section == 0 and v.get("section") == "opening")), None)
        if entry is None:
            entry = {"section": section, "visual": "none", "illustration": None}
            visuals.append(entry)
        entry.update(medium=p["medium"], style=p.get("style"), why=p.get("why", ""))
        if p.get("source") == "owner":
            entry["source"] = "owner"
    concepts["visuals"] = visuals
    path.write_text(json.dumps(concepts, ensure_ascii=False, indent=2), encoding="utf-8")
    return True


def from_course(course: dict) -> dict:
    """A plan for an existing course: the detector proposes, and each place lists today's media."""
    lessons = course_lessons(course)
    has_video = any("nerdit-video" in (l.get("content") or "") for l in lessons)
    plan = {"version": 1, "courseId": _course_id(course), "video": has_video, "lessons": []}
    for lesson in lessons:
        content = lesson.get("content", "")
        today = by_place(content)
        out = []
        for p in places(content):
            if p.key == "closing":
                e = _closing(p.heading)
            else:
                guess = detect(content[p.start:p.end])
                e = _entry(p.key, p.heading, guess.medium, guess.style, guess.reason, "detector", guess.medium)
            e["today"] = [el.kind for el in today.get(p.key, [])]
            if len(e["today"]) > 1:
                e["warnings"].append(f"today: {len(e['today'])} media")
            out.append(e)
        _guard_video(out, _words(content), has_video, first=not plan["lessons"])
        plan["lessons"].append({"lessonId": lesson.get("id", ""), "places": out, "warnings": []})
    for lesson in plan["lessons"]:
        lesson["warnings"] = _lesson_warnings(plan, lesson)
    return plan


def planned(plan: dict, lesson_id: str) -> dict:
    """Place -> medium for one lesson (what the illustrator, story video and Veo prompts obey)."""
    return planned_in_plan(plan, lesson_id)


def load_plan(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def set_place(plan: dict, lesson_id: str, place, medium: str, style: str | None = None) -> list[str]:
    """Change one place (the owner's call). Setting `video` moves the lesson's one clip here."""
    lessons = plan.get("lessons", [])
    lesson = next((l for l in lessons if l.get("lessonId") == lesson_id), None)
    if lesson is None:
        return [f"{lesson_id} is not in the media plan"]
    entry = next((p for p in lesson["places"] if p["place"] == place), None)
    if entry is None:
        return [f"{lesson_id} has no place {place}"]
    if medium not in MEDIA:
        return [f"place {place}: unknown medium {medium}"]
    if medium == "animation" and style not in STYLES:
        return [f"place {place}: animation needs a style, one of {', '.join(STYLES)}"]
    if medium == "video" and not plan.get("video"):
        return ["this course makes no video"]
    if place == "closing" and medium != "none" and not (medium == "video" and lesson is lessons[-1]):
        return ["closing: the closing holds no media (only the last lesson's recap clip)"]
    if place == "opening" and medium == "video" and lesson is not lessons[0]:
        return ["opening: a video opening is only the course intro clip, in the first lesson"]
    if medium == "video" and isinstance(place, int):
        for other in lesson["places"]:
            if isinstance(other["place"], int) and other is not entry and other["medium"] == "video":
                other.update(medium="none", style=None, source="owner",
                             why=f"the lesson's one clip moved to place {place}")
    entry.update(medium=medium, style=style if medium == "animation" else None, source="owner",
                 why="set by the owner")
    lesson["warnings"] = _lesson_warnings(plan, lesson)
    return []


def render_md(plan: dict) -> str:
    """MEDIA-PLAN.md: one table per lesson, then the course totals."""
    today = any("today" in p for l in plan.get("lessons", []) for p in l["places"])
    head = "| Place | Heading | Medium | Style | Why | Warnings |" + (" Today |" if today else "")
    rule = "|---|---|---|---|---|---|" + ("---|" if today else "")
    lines = [f"# Media plan: {plan.get('courseId', '')}", "",
             "One medium per place: none, picture, chart, animation or video. "
             f"Video run: {'yes' if plan.get('video') else 'no'}. Change a place with `plan_media.py set`.", ""]
    totals: dict[str, int] = {}

    def cell(s) -> str:
        return str(s if s not in (None, "") else "").replace("|", "/").replace("\n", " ")

    for lesson in plan.get("lessons", []):
        lines += [f"## {lesson['lessonId']}", "", head, rule]
        for p in lesson["places"]:
            totals[p["medium"]] = totals.get(p["medium"], 0) + 1
            row = (f"| {p['place']} | {cell(p['heading'])} | {p['medium']} | {cell(p['style'])} | {cell(p['why'])} | "
                   f"{cell('; '.join(p['warnings']))} |")
            if today:
                row += f" {cell(', '.join(p.get('today', [])))} |"
            lines.append(row)
        if lesson.get("warnings"):
            lines += ["", "Lesson warnings: " + "; ".join(lesson["warnings"])]
        lines.append("")
    lines += ["## Course totals", "", "| Medium | Places |", "|---|---|"]
    lines += [f"| {m} | {totals[m]} |" for m in list(MEDIA) + sorted(set(totals) - set(MEDIA)) if m in totals]
    return "\n".join(lines) + "\n"


def _write(out_dir: Path, plan: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "media-plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "MEDIA-PLAN.md").write_text(render_md(plan), encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--course", required=True, type=Path)
    b.add_argument("--concepts-dir", required=True, type=Path)
    b.add_argument("--out", required=True, type=Path)
    b.add_argument("--video", action="store_true")
    f = sub.add_parser("from-course")
    f.add_argument("--course", required=True, type=Path)
    f.add_argument("--out", required=True, type=Path)
    s = sub.add_parser("set")
    s.add_argument("--plan", required=True, type=Path)
    s.add_argument("--lesson", required=True)
    s.add_argument("--place", required=True)
    s.add_argument("--medium", required=True)
    s.add_argument("--style")
    args = ap.parse_args(argv)

    if args.cmd == "set":
        plan = load_plan(args.plan)
        try:
            place = parse_place(args.place)
        except ValueError as e:
            print(e)
            return 1
        errors = set_place(plan, args.lesson, place, args.medium, args.style)
        if errors:
            print("\n".join(errors))
            return 1
        _write(args.plan.parent, plan)
        synced = sync_concepts(plan, args.lesson, args.plan.parent)
        print(f"{args.lesson} place {place}: {args.medium}. Rewrote {args.plan.parent / 'MEDIA-PLAN.md'}"
              + (f" and {args.lesson}.concepts.json" if synced else ""))
        return 0
    course = json.loads(args.course.read_text(encoding="utf-8"))
    plan = build_plan(course, args.concepts_dir, args.video) if args.cmd == "build" else from_course(course)
    _write(args.out, plan)
    warned = sum(1 for l in plan["lessons"] for p in l["places"] if p["warnings"]) + sum(
        1 for l in plan["lessons"] if l["warnings"])
    print(f"Media plan: {len(plan['lessons'])} lessons, {warned} warning line(s). "
          f"Read {args.out / 'MEDIA-PLAN.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
