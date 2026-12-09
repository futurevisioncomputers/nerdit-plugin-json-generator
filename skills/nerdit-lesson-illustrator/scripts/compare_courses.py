"""Check that an existing course changed only where the owner allowed it.

Usage: python compare_courses.py --before <export.json> --after <out.json> --allow <lessonId> [--allow ...]

Exit 0 when the lesson ids are the same and in the same order; every lesson not allowed has the same
title, content, duration and questions; allowed lessons keep their title, duration and questions; every
course-level field is unchanged; and the course still fits one Firestore document (the admin stores a whole
course in one doc). Otherwise exit 1 and list each difference.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MAX_DOC_BYTES = 1_000_000          # same budget as chapter-generator assemble_course.MAX_DOC_BYTES
LESSON_FIELDS = ("title", "content", "duration", "questions")


def doc_bytes(course: dict) -> int:
    return len(json.dumps(course, ensure_ascii=False).encode("utf-8"))


def compare(before: dict, after: dict, allow: set[str]) -> list[str]:
    problems = []
    for key in sorted(set(before) | set(after)):
        if key != "lessons" and before.get(key) != after.get(key):
            problems.append(f"course field {key} changed")
    old = {l["id"]: l for l in before.get("lessons", [])}
    new = {l["id"]: l for l in after.get("lessons", [])}
    if list(old) != list(new):
        problems.append(f"lesson ids or their order changed: {list(old)} -> {list(new)}")
    for lid in [l for l in old if l in new]:
        fields = [f for f in sorted(set(old[lid]) | set(new[lid])) if old[lid].get(f) != new[lid].get(f)]
        allowed_here = {"content"} if lid in allow else set()
        for f in fields:
            if f not in allowed_here:
                problems.append(f"lesson {lid}: {f} changed" + ("" if lid in allow else " (lesson not allowed)"))
    size = doc_bytes(after)
    if size >= MAX_DOC_BYTES:
        problems.append(f"course is {size:,} bytes; one Firestore document holds under {MAX_DOC_BYTES:,}")
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--allow", action="append", default=[])
    args = ap.parse_args()
    before = json.loads(Path(args.before).read_text(encoding="utf-8"))
    after = json.loads(Path(args.after).read_text(encoding="utf-8"))
    problems = compare(before, after, set(args.allow))
    print(f"before {doc_bytes(before):,} bytes · after {doc_bytes(after):,} bytes")
    for p in problems:
        print(f"  - {p}")
    if not problems:
        print(f"OK: only {', '.join(args.allow) or 'no lesson'} changed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
