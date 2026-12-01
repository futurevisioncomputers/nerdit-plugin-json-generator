#!/usr/bin/env python3
"""Picture specs a lesson writer puts in a lesson (figures.md §19 icon row, §20 range bars).

    <script type="application/json" class="nerdit-picture">{"id": …, "type": "icons" | "ranges", …}</script>

The writer never draws these: render_pictures.py draws them from the spec in course colours,
and check_pictures.py (run by gate_lesson.py) fails a spec that breaks the rules below. Every
label, the unit and every number drawn must appear in the lesson's visible text (the sync rule,
matched as screens.validate_spec matches screen words). New courses only (owner, 2026-12-01).
Stdlib only.
"""
from __future__ import annotations

import re

from screens import SLUG, _norm, _read, _text, lesson_text, read_scenes, read_specs

TYPES = ("icons", "ranges")
VISUAL = {"icons": "icon-row", "ranges": "ranges"}
ICON_ITEMS = (3, 6)
RANGE_ITEMS = (2, 6)
MAX_ALT, MAX_CAPTION, MAX_UNIT, MAX_RANGE_LABEL = 90, 140, 16, 30

# 24-unit stroke icons. The first ten are the Article Studio set (nerdit/functions/src/
# articlePictures.ts GLYPHS); the last eight are drawn in the same style for courses. No
# fill or stroke here: the renderer sets them, so every icon takes the course colours.
ICONS: dict[str, str] = {
    "table": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M9 4v16"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "bolt": '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
    "check": '<path d="M4 12l5 5L20 6"/>',
    "book": '<path d="M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z"/>',
    "code": '<path d="M8 7l-5 5 5 5M16 7l5 5-5 5"/>',
    "briefcase": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5h6v2"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "filter": '<path d="M3 5h18l-7 8v6l-4-2v-4z"/>',
    "database": '<ellipse cx="12" cy="6" rx="8" ry="3"/>'
                '<path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    "file": '<path d="M6 3h8l4 4v14H6zM14 3v4h4"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/>',
    "cloud": '<path d="M7 18h10a4 4 0 0 0 .5-8A6 6 0 0 0 6 9.5 4.3 4.3 0 0 0 7 18z"/>',
    "terminal": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/>'
             '<path d="M3 12h18M12 3c2.5 2.5 3.5 5.5 3.5 9s-1 6.5-3.5 9c-2.5-2.5-3.5-5.5-3.5-9s1-6.5 3.5-9z"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
}


def read_pictures(html: str) -> list[dict]:
    """Picture specs in page order, each with "_offset" (where the drawing goes)."""
    specs = _read(html, "nerdit-picture")
    for s in specs:
        s.pop("_grid", None)
    return specs


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def number_text(v: int | float) -> str:
    """A number as the picture draws it and the lesson must state it: 4.0 -> "4", 0.8 -> "0.8"."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v) if isinstance(v, int) else repr(v)


def _items(spec: dict) -> list[dict]:
    items = spec.get("items")
    return [i for i in items if isinstance(i, dict)] if isinstance(items, list) else []


def drawn_strings(spec: dict) -> list[str]:
    """Every string the drawing shows apart from the caption: labels, the unit and the numbers."""
    out = [i["label"] for i in _items(spec) if _text(i.get("label"))]
    if spec.get("type") == "ranges":
        if _text(spec.get("unit")):
            out.append(spec["unit"])
        for i in _items(spec):
            out += [number_text(i[k]) for k in ("low", "high") if _is_number(i.get(k))]
    return out


def found_in(needle: str, hay: str, number: bool = False) -> bool:
    """Whole-word match. A number never matches inside another number ("2" is not in "0.2",
    "4" is not in "2024", "4.5" or "4,00,000"). A word edge is required only where the needle
    has a word character, so "%", "₹ lakh" and "C#" match as written."""
    if number:
        pattern = rf"(?<![\w.,]){re.escape(needle)}(?!\w|[.,]\d)"
    else:
        head = r"(?<!\w)" if re.match(r"\w", needle) else ""
        tail = r"(?!\w)" if re.search(r"\w$", needle) else ""
        pattern = head + re.escape(needle) + tail
    return re.search(pattern, hay) is not None


def validate_picture(spec: dict, text: str) -> list[str]:
    """Problems with one picture spec; empty when it is ready to draw."""
    if "_error" in spec:
        return [spec["_error"]]
    pid = spec.get("id") if _text(spec.get("id")) else "?"
    problems: list[str] = []

    def bad(msg: str) -> None:
        problems.append(f"{pid}: {msg}")

    if pid == "?" or not SLUG.match(pid):
        bad("id must be a slug")
    kind = spec.get("type")
    if kind not in TYPES:
        bad("type must be icons or ranges")
        return problems
    for key, limit in (("alt", MAX_ALT), ("caption", MAX_CAPTION)):
        if not _text(spec.get(key)):
            bad(f"needs {key}")
        elif len(spec[key]) > limit:
            bad(f"{key} is longer than {limit} characters")
    items = _items(spec)
    low, high = ICON_ITEMS if kind == "icons" else RANGE_ITEMS
    if not low <= len(items) <= high or len(items) != len(spec.get("items") or []):
        bad(f"{kind} need {low} to {high} items")
    for item in items:
        if not _text(item.get("label")):
            bad("every item needs a label")
    if kind == "icons":
        for item in items:
            icon = item.get("icon")
            if not (isinstance(icon, str) and icon in ICONS):
                bad(f"icon '{icon}' is not in the icon list (figures.md §19)")
    else:
        unit = spec.get("unit")
        if not _text(unit) or len(unit) > MAX_UNIT:
            bad(f"ranges need a unit of at most {MAX_UNIT} characters")
        negative = False
        for item in items:
            label = item.get("label")
            if _text(label) and len(label) > MAX_RANGE_LABEL:
                bad(f"label '{label}' is longer than {MAX_RANGE_LABEL} characters")
            lo, hi = item.get("low"), item.get("high")
            if not (_is_number(lo) and _is_number(hi)):
                bad(f"low and high must be numbers for '{label}'")
                continue
            negative = negative or lo < 0 or hi < 0
            if lo >= hi:
                bad(f"low must be below high for '{label}'")
        if negative:
            bad("numbers must be 0 or more")
        if sum(1 for i in items if i.get("spot") is True) > 1:
            bad("only one item may be the spot")
    hay = _norm(text).casefold()
    numbers = {number_text(i[k]) for i in items for k in ("low", "high") if _is_number(i.get(k))}
    for s in drawn_strings(spec):
        if not found_in(_norm(s).casefold(), hay, number=kind == "ranges" and s in numbers):
            bad(f"'{s}' is not in the lesson")
    return problems


def validate_pictures(html: str) -> list[str]:
    """Problems with every picture spec in a lesson, plus ids shared with a screen or scene."""
    text = lesson_text(html)
    pictures = read_pictures(html)
    problems: list[str] = []
    for spec in pictures:
        problems += validate_picture(spec, text)
    ids = [s["id"] for s in read_specs(html) + read_scenes(html) + pictures if _text(s.get("id"))]
    for spec in pictures:
        pid = spec.get("id")
        if _text(pid) and ids.count(pid) > 1:
            problems.append(f"{pid}: duplicate id; every screen, scene and picture needs its own")
            ids = [i for i in ids if i != pid]
    return problems
