"""Places and media elements of a NERDIT lesson (spec docs/superpowers/specs/2026-12-10-media-plan-design.md).

A lesson has places: the `opening` (everything before the first numbered section), each numbered
section N ("N — ..." heading; an unnumbered <h2> belongs to the place before it) and the `closing`
(from the cheat-sheet / Quick Reference / practice heading to the end). Each place holds at most one
media element, of one of five media:

    none, picture, chart, animation, video      (the ladder, simplest first)

Media elements, counted once each and outermost only:
    nerdit-figure with data-visual="chart"  -> chart
    any other nerdit-figure                 -> picture
    nerdit-picture spec                     -> picture (counts once with the figure drawn from it)
    nerdit-motion                           -> animation
    nerdit-video                            -> video
Nothing else is media: captions, runners, experiments, Try It and plain tables are the lesson itself.
Stdlib only.
"""
from __future__ import annotations

import html as htmllib
import json
import re
from dataclasses import dataclass

from motion import STYLES  # noqa: F401  (re-exported: the animation styles a plan may name)

MEDIA: tuple[str, ...] = ("none", "picture", "chart", "animation", "video")
MOVING: frozenset[str] = frozenset({"animation", "video"})

H2 = re.compile(r"<h2\b[^>]*>(.*?)</h2>", re.S | re.I)
TAG = re.compile(r"<[^>]+>")
# The same separators as the story video's topic headings (lessonparts.TOPIC), so a place number and a
# clip's topic number always name the same section.
NUMBERED = re.compile(r"^\s*(\d+)\s*[—–-]")
CLOSING_HEADING = re.compile(
    r"📌|cheat\s*sheet|quick\s*reference|practi(?:ce|cal)|exercise|quiz|summary|recap|takeaway", re.I)
CLOSING_STRONG = re.compile(r"📌|cheat\s*sheet|quick\s*reference", re.I)
_CLOSING_WORD = r"(?:practi(?:ce|cal)(?:\s+(?:exercises?|tasks?|questions?|time))?|exercises?|quiz|summary|recap|" \
                r"(?:key\s+)?takeaways?|wrap[\s-]?up)"
# A numbered heading closes the lesson only when its whole title is a closing word ("7 — Practical
# Exercises"), never when one starts a teaching title ("5 — Summary Numbers from a Whole Array").
CLOSING_TITLE = re.compile(r"^\W*" + _CLOSING_WORD + r"(?:\s*(?:&|and)\s*" + _CLOSING_WORD + r")?\W*$", re.I)
CHEATSHEET = re.compile(r'<(?:section|div)\b[^>]*\bclass="[^"]*\bnerdit-cheatsheet\b', re.I)
OPEN = re.compile(r"<(div|script)\b([^>]*)>", re.I)
CLASS = re.compile(r'\bclass="([^"]*)"', re.I)
DIV_TAG = re.compile(r"<(/?)div\b[^>]*>", re.I)
# Specs the writer leaves where a picture will be: drawn later from the spec (figures.md §16-17, §19-20).
SPECS = {"nerdit-picture": "picture-spec", "nerdit-scene": "scene-spec", "nerdit-screen": "screen-spec"}


@dataclass(frozen=True)
class Place:
    key: str | int     # "opening", a section number, or "closing"
    heading: str       # plain text of the place's <h2> ("" for an opening)
    start: int         # offset where the place starts (its <h2>, or 0 for the opening)
    end: int           # offset where the next place starts, or the end of the lesson


@dataclass(frozen=True)
class Element:
    offset: int        # offset of the element's opening tag
    medium: str        # one of MEDIA except "none"
    kind: str          # data-visual value, motion data-style, "video" or "picture-spec"


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", htmllib.unescape(TAG.sub(" ", fragment))).strip()


def _attr(attrs: str, name: str) -> str | None:
    m = re.search(r'\b' + re.escape(name) + r'="([^"]*)"', attrs, re.I)
    return m.group(1) if m else None


def _closing_like(heading: str) -> bool:
    m = NUMBERED.match(heading)
    if CLOSING_STRONG.search(heading):
        return True
    return bool(CLOSING_TITLE.match(heading[m.end():])) if m else bool(CLOSING_HEADING.search(heading))


def places(content: str) -> list[Place]:
    """The closing starts at the first closing heading (or cheat-sheet box) that no numbered teaching
    section follows, so a cheat-sheet box inside §4 or a "Practical tip" heading mid-lesson stays in
    its section."""
    heads = [(m.start(), _text(m.group(1))) for m in H2.finditer(content)]
    last_teaching = max((start for start, heading in heads if NUMBERED.match(heading) and not _closing_like(heading)),
                        default=-1)
    closing_at, closing_heading = len(content), ""
    for start, heading in heads:
        if start > last_teaching and _closing_like(heading):
            closing_at, closing_heading = start, heading
            break
    sheet = next((m for m in CHEATSHEET.finditer(content) if m.start() > last_teaching), None)
    if sheet and sheet.start() < closing_at:
        closing_at = sheet.start()
        closing_heading = next((h for s, h in heads if s >= closing_at), "")
    numbered = [(start, int(m.group(1)), heading) for start, heading in heads
                if start < closing_at and (m := NUMBERED.match(heading))]
    out = [Place("opening", "", 0, numbered[0][0] if numbered else closing_at)]
    for i, (start, number, heading) in enumerate(numbered):
        end = numbered[i + 1][0] if i + 1 < len(numbered) else closing_at
        out.append(Place(number, heading, start, end))
    out.append(Place("closing", closing_heading, closing_at, len(content)))
    return out


def place_at(content: str, offset: int) -> Place:
    """The place an offset belongs to. An offset exactly at a place's start (a block inserted just
    before a section's <h2>) belongs to the place before it."""
    found = None
    for p in places(content):
        if p.key == "opening" or p.start < offset:
            found = p
    return found


def _div_end(content: str, start: int) -> int:
    depth = 0
    for m in DIV_TAG.finditer(content, start):
        depth += -1 if m.group(1) else 1
        if depth == 0:
            return m.end()
    return len(content)


def elements(content: str) -> list[Element]:
    found: list[tuple[Element, str | None, str | None]] = []   # element, picture id it is drawn from / declares
    inside_until = -1
    for m in OPEN.finditer(content):
        if m.start() < inside_until:
            continue
        tag, attrs = m.group(1).lower(), m.group(2)
        cls = CLASS.search(attrs)
        tokens = set(cls.group(1).split()) if cls else set()
        if tag == "script":
            kind = next((SPECS[t] for t in tokens if t in SPECS), None)
            if kind is None:
                continue
            end = content.find("</script>", m.end())
            body = content[m.end():end if end != -1 else len(content)]
            try:
                spec_id = json.loads(body).get("id")
            except (ValueError, AttributeError):
                spec_id = None
            found.append((Element(m.start(), "picture", kind), None, spec_id))
            inside_until = end if end != -1 else len(content)
            continue
        if "nerdit-figure" in tokens:
            visual = _attr(attrs, "data-visual") or "figure"
            el = Element(m.start(), "chart" if visual == "chart" else "picture", visual)
            found.append((el, _attr(attrs, "data-picture") or _attr(attrs, "data-screen"), None))
        elif "nerdit-motion" in tokens:
            found.append((Element(m.start(), "animation", _attr(attrs, "data-style") or "motion"), None, None))
        elif "nerdit-video" in tokens:
            found.append((Element(m.start(), "video", "video"), None, None))
        else:
            continue
        inside_until = _div_end(content, m.start())
    drawn = {drawn_from for _, drawn_from, _ in found if drawn_from}
    # A scene or B screen becomes an AI image the illustrator inserts in the same place.
    shot_in = {place_at(content, el.offset).key for el, _, _ in found if el.kind == "illustration"}
    return [el for el, _, spec_id in found
            if not (el.kind in SPECS.values() and spec_id in drawn)
            and not (el.kind in ("scene-spec", "screen-spec") and place_at(content, el.offset).key in shot_in)]


def by_place(content: str) -> dict[str | int, list[Element]]:
    ps = places(content)
    out: dict[str | int, list[Element]] = {p.key: [] for p in ps}
    for el in elements(content):
        out[place_at(content, el.offset).key].append(el)
    return out


def parse_place(token: str) -> str | int:
    token = str(token).strip()
    if token in ("opening", "closing"):
        return token
    if token.isdigit():
        return int(token)
    raise ValueError(f"unknown place {token!r}: use opening, closing or a section number")
