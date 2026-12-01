#!/usr/bin/env python3
"""Gate check for picture specs (figures.md §19 icon row, §20 range bars).

    check_lesson(html, new_course) -> (fails, warns)
    python check_pictures.py --course <course.json> [--new-course]   # every lesson; exit 1 on any failure

Fails: any picture in a course that is not new (owner, 2026-12-01: new courses only); a spec that
breaks pictures.validate_pictures (schema, icon list, the sync rule, ids); text that does not fit
the drawing; a spec with no drawing, or one that differs from a fresh render (the lesson changed
after render_pictures.py ran); a drawing whose spec is gone; a picture drawn twice.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from pictures import read_pictures, validate_pictures
from render_pictures import RENDER_VERSION, drawn_blocks, figure_block, layout_problems, render_svg

GAP = re.compile(r">\s+<")


def check_lesson(html: str, new_course: bool = False, need_drawing: bool = True) -> tuple[list[str], list[str]]:
    """`need_drawing=False` is the writer's gate (Step 2b): the drawing comes later, in Step 3b, so a
    valid spec with no drawing passes there; Step 4c checks with the default and needs every drawing."""
    specs = read_pictures(html)
    if not new_course:
        return [f"{s.get('id') or '?'}: pictures are for new courses only (owner 2026-12-01); "
                f"pass --new-course for a new course" for s in specs], []
    fails = validate_pictures(html)
    blocks = drawn_blocks(html)
    drawn = {pid: (html[start:end], start, version) for pid, start, end, version in blocks}
    if not fails:
        for spec in specs:
            pid, problems = spec["id"], layout_problems(spec)
            if problems:
                fails += problems
            elif pid not in drawn:
                if need_drawing:
                    fails.append(f"{pid}: no drawn picture; run render_pictures.py")
            elif drawn[pid][2] != RENDER_VERSION:
                fails.append(f"{pid}: drawn by an older renderer; run render_pictures.py")
            elif html[spec["_offset"]:drawn[pid][1]].strip():
                fails.append(f"{pid}: the drawing is not right after its spec; run render_pictures.py")
            elif GAP.sub("><", drawn[pid][0]) != GAP.sub("><", figure_block(spec, render_svg(spec))):
                fails.append(f"{pid}: drawn picture is out of date; run render_pictures.py")
    ids = {s.get("id") for s in specs if isinstance(s.get("id"), str)}
    fails += [f"{pid}: a drawn picture has no spec; run render_pictures.py" for pid in drawn if pid not in ids]
    counts: dict[str, int] = {}
    for pid, *_ in blocks:
        counts[pid] = counts.get(pid, 0) + 1
    fails += [f"{pid}: the picture is drawn twice; run render_pictures.py" for pid, n in counts.items() if n > 1]
    return fails, []


def main(argv: list[str] | None = None) -> int:
    """Check every lesson of an assembled course (SKILL.md Step 4c)."""
    ap = argparse.ArgumentParser(description="Check every lesson's picture specs")
    ap.add_argument("--course", required=True, help="course output JSON")
    ap.add_argument("--new-course", action="store_true", help="the course is new (pictures allowed)")
    args = ap.parse_args(argv)
    course = json.loads(Path(args.course).read_text(encoding="utf-8"))
    failed = 0
    for lesson in course.get("lessons", []):
        fails, warns = check_lesson(lesson.get("content") or "", args.new_course)
        failed += len(fails)
        for line in [f"FAIL {f}" for f in fails] + [f"WARN {w}" for w in warns]:
            print(f"{lesson.get('id', '?')}: {line}")
    print(f"{'FAIL' if failed else 'OK'}: {failed} picture failure(s) in {len(course.get('lessons', []))} lesson(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
