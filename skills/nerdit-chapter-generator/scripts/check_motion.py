#!/usr/bin/env python3
"""Check a lesson's motion visuals (references/motion.md): spec schema, the three rules, siblings,
the engine loader, and that every number, code fragment, cell and name is in the lesson.

    python check_motion.py --course <course.json> [--lesson <id> ...]

The gate (gate_lesson.py) calls check_lesson(html) for a lesson it is building. The command line is
for a course exported from the admin, which has no input/quiz/concepts files for the full gate.
Prints `<lesson id>: <problem>` per problem; exit 1 on any problem, 2 when a named lesson is missing.
Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from motion import MAX_SPEC_BYTES, NUMBER, Motion, fallback_items, loose_texts, plain, read_motions, \
    strict_items, validate_spec

LOADER = '<script src="/nerdit-motion.js"></script>'

FIRST_SECTION = re.compile(r"<h2\b[^>]*>\s*\d", re.I)
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
RAW_TAG = re.compile(r"<[A-Za-z/!]")
SENTENCE_END = re.compile(r"[.!?](?:\s|$)")
LIMITS = {"caption": 20, "says": 15, "note": 12}
BADGE_CHARS = 18


def _sibling_spans(html: str, vid: str) -> list[tuple[int, int, str]]:
    """(start, end, class) of every p/ol/div tagged with this visual's data-nerdit-img."""
    out = []
    start_tag = re.compile(r'<(p|ol|div)\b[^>]*\bdata-nerdit-img="' + re.escape(vid) + r'"[^>]*>', re.I)
    for m in start_tag.finditer(html):
        tag = m.group(1).lower()
        tokens = re.compile(rf"</?{tag}\b[^>]*>", re.I)
        depth, end = 0, len(html)
        for t in tokens.finditer(html, m.start()):
            depth += -1 if t.group(0).startswith("</") else 1
            if depth == 0:
                end = t.end()
                break
        cls = re.search(r'\bclass="([^"]*)"', m.group(0))
        out.append((m.start(), end, cls.group(1) if cls else ""))
    return out


def lesson_text(html: str, motions: list[Motion]) -> str:
    """The lesson's own words, code and output, without the motion visuals and their siblings."""
    spans = []
    for mo in motions:
        spans.append((mo.start, mo.end))
        if mo.id:
            spans += [(s, e) for s, e, _ in _sibling_spans(html, mo.id)]
    kept, pos = [], 0
    for s, e in sorted(spans):
        if s >= pos:
            kept.append(html[pos:s])
            pos = e
        elif e > pos:
            pos = e
    kept.append(html[pos:])
    return plain("".join(kept).replace(LOADER, " "))


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in NUMBER.findall(text)}


def _trace(mo: Motion, text: str, numbers: set[str]) -> list[str]:
    problems = []
    for item in strict_items(mo.spec):
        is_number = NUMBER.fullmatch(item) is not None
        found = item.replace(",", "") in numbers if is_number else " ".join(item.split()) in text
        if not found:
            problems.append(f"{mo.id}: {item!r} is not in the lesson (numbers, code, cells and names must be)")
    for kind, words in loose_texts(mo.spec):
        if kind == "badge":
            if len(words) > BADGE_CHARS:
                problems.append(f"{mo.id}: badge {words!r} has {len(words)} characters; at most {BADGE_CHARS}")
            continue
        n = len(words.split())
        if n > LIMITS[kind]:
            problems.append(f"{mo.id}: {kind} {words!r} has {n} words; at most {LIMITS[kind]}")
        if kind == "caption" and len(SENTENCE_END.findall(words.strip())) > 1:
            problems.append(f"{mo.id}: caption {words!r} must be one sentence")
    return problems


def _siblings(html: str, mo: Motion) -> list[str]:
    classes = " ".join(cls for _, _, cls in _sibling_spans(html, mo.id))
    problems = []
    if "nerdit-visual-intro" not in classes:
        problems.append(f"{mo.id}: needs a one-line intro (nerdit-visual-intro)")
    style = mo.spec.get("style")
    checked = style in ("journey", "data")
    if checked and "nerdit-predict" not in classes:
        problems.append(f"{mo.id}: a {style} visual needs a check question (nerdit-predict)")
    if not checked and "nerdit-predict" in classes:
        problems.append(f"{mo.id}: a {style} visual gets only intro and caption, no check question")
    # The animation steps through the process itself; a numbered list under it says it twice.
    if "nerdit-visual-read" in classes:
        problems.append(f"{mo.id}: a motion visual shows its own steps: no reading steps (nerdit-visual-read)")
    return problems


def _one(html: str, mo: Motion, text: str, numbers: set[str]) -> list[str]:
    if mo.error:
        return [f"{mo.id or '?'}: {mo.error}"]
    problems = []
    size = len(mo.raw.encode("utf-8"))
    if size > MAX_SPEC_BYTES:
        problems.append(f"{mo.id}: spec is {size} bytes; at most {MAX_SPEC_BYTES}")
    if RAW_TAG.search(mo.raw):
        problems.append(f"{mo.id}: write < before a letter, / or ! as \\u003c in the spec")
    schema = validate_spec(mo.spec)
    if schema:
        return problems + [f"{mo.id}: {e}" for e in schema]
    if mo.style != mo.spec["style"]:
        problems.append(f"{mo.id}: data-style {mo.style!r} differs from the spec's style {mo.spec['style']!r}")
    if mo.fallback != fallback_items(mo.spec):
        problems.append(f"{mo.id}: fallback list differs from fallback_items(spec)")
    problems += _trace(mo, text, numbers)
    if HEX.search(html[mo.start:mo.end]):
        problems.append(f"{mo.id}: hex colour inside the visual; use course tokens")
    problems += _siblings(html, mo)
    return problems


def check_lesson(html: str) -> list[str]:
    motions = read_motions(html)
    loaders = [m.start() for m in re.finditer(re.escape(LOADER), html)]
    if not motions:
        return ["engine loader without a motion visual"] if loaders else []
    text = lesson_text(html, motions)
    numbers = _numbers(text)
    problems: list[str] = []
    for mo in motions:
        problems += _one(html, mo, text, numbers)
    styles = [mo.spec.get("style") if mo.spec else None for mo in motions]
    if styles.count("story") > 1:
        problems.append("a lesson gets at most one story")
    if styles.count("bands") > 1:
        problems.append("a lesson gets at most one bands")
    first = FIRST_SECTION.search(html)
    for mo, style in zip(motions, styles):
        if style == "story" and first and mo.start > first.start():
            problems.append(f"{mo.id}: a story goes before the lesson's first numbered section")
    if len(loaders) != 1:
        problems.append(f"engine loader {LOADER} must appear once, found {len(loaders)}")
    elif loaders[0] < motions[0].end:
        problems.append("engine loader must come after the first motion visual")
    return problems


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--course", required=True)
    ap.add_argument("--lesson", action="append", default=[])
    args = ap.parse_args()
    course = json.loads(Path(args.course).read_text(encoding="utf-8"))
    lessons = {lesson["id"]: lesson for lesson in course.get("lessons", [])}
    missing = [lid for lid in args.lesson if lid not in lessons]
    if missing:
        print(f"no such lesson: {', '.join(missing)}", file=sys.stderr)
        return 2
    bad = False
    for lid in args.lesson or list(lessons):
        for problem in check_lesson(lessons[lid].get("content") or ""):
            print(f"{lid}: {problem}")
            bad = True
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
