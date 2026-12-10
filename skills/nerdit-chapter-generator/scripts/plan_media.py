#!/usr/bin/env python3
"""The course media plan (spec docs/superpowers/specs/2026-12-10-media-plan-design.md §5.2-5.4).

One medium per place in every lesson: none, picture, chart, animation or video. The lesson writer
picks it (the concept manifest's `visuals[].medium`); the detector here reads each section and only
warns when it would pick differently.
Stdlib only.
"""
from __future__ import annotations

import html as htmllib
import re
from collections import namedtuple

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
