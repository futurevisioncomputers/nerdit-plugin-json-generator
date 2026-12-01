#!/usr/bin/env python3
"""Draw icon rows and range bars (figures.md §19–20) as phone-sized SVG, from the lesson's own spec.

    python render_pictures.py --dir <lesson dir> [--id <lesson id>]

For every nerdit-picture spec the lesson gets, straight after the spec block:

    <div class="nerdit-figure" data-visual="icon-row|ranges" data-picture="<id>" data-picture-v="1"
         style="max-width:440px"><svg …></svg><div class="nerdit-figure-caption"><caption></div></div>

Course colours only (CORE.md §7b tokens), no title inside the drawing (the heading and caption
say it), no tick numbers on the ranges scale (every drawn number is one the lesson states). The
drawing is deterministic, so check_pictures.py can re-render and compare.
Exit 1, writing nothing, when any lesson has a problem; 2 when a named lesson does not exist.
Stdlib only.
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

from pictures import ICONS, VISUAL, number_text, read_pictures, validate_pictures
from render_screens import esc, text_width

RENDER_VERSION = "1"  # bump when a drawing changes for the same spec, so the gate can say why
W, PAD, GAP = 400, 10, 10
INNER = W - 2 * PAD
LABEL = 14            # label font size; labels are bold, so widths use the bold factor
ICON = 36             # drawn icon size (24-unit glyph scaled 1.5)
CARD_PAD = 8          # room left and right of a label inside its card
LINE = 18             # label line height
ROW = 46              # one range row: label line plus bar
BAR = 14

FIG_OPEN = re.compile(r'<div\b(?=[^>]*\bdata-picture=["\']([^"\']*)["\'])[^>]*>', re.I)
DIV_TAG = re.compile(r'<(/?)div\b[^>]*>', re.I)
VERSION = re.compile(r'\bdata-picture-v=["\']([^"\']*)["\']')


def label_lines(label: str, width: float, size: int = LABEL) -> list[str]:
    """The label wrapped at spaces to fit `width`; a word is never cut, even when it is too wide."""
    lines: list[str] = []
    for word in label.split():
        if lines and text_width(f"{lines[-1]} {word}", size, bold=True) <= width:
            lines[-1] = f"{lines[-1]} {word}"
        else:
            lines.append(word)
    return lines


def _grid(n: int) -> tuple[int, int, float]:
    cols = 3 if n == 3 else 2
    return cols, math.ceil(n / cols), (INNER - (cols - 1) * GAP) / cols


def _values(item: dict) -> str:
    return f"{number_text(item['low'])} – {number_text(item['high'])}"


def layout_problems(spec: dict) -> list[str]:
    """Text that does not fit the phone-sized drawing; empty when it fits."""
    pid, items, problems = spec["id"], spec["items"], []
    if spec["type"] == "icons":
        room = _grid(len(items))[2] - 2 * CARD_PAD
        for item in items:
            label = item["label"]
            if any(text_width(w, LABEL, bold=True) > room for w in label.split()):
                problems.append(f"{pid}: a word in '{label}' is wider than its card")
            elif len(label_lines(label, room)) > 2:
                problems.append(f"{pid}: label '{label}' needs more than two lines")
    else:
        for item in items:
            used = text_width(item["label"], LABEL, bold=True) + 12 + text_width(_values(item), 13)
            if used > INNER:
                problems.append(f"{pid}: label '{item['label']}' and its numbers do not fit one line")
    return problems


def _text(x: float, y: float, s: str, size: int, fill: str, bold: bool = False, anchor: str | None = None) -> str:
    extra = (' font-weight="700"' if bold else "") + (f' text-anchor="{anchor}"' if anchor else "")
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}"{extra}>{esc(s)}</text>'


def _icons(spec: dict) -> tuple[list[str], float]:
    items = spec["items"]
    cols, rows, card_w = _grid(len(items))
    lines = [label_lines(i["label"], card_w - 2 * CARD_PAD) for i in items]
    card_h = 16 + ICON + 14 + LINE * max(len(ls) for ls in lines) + 6
    parts = []
    for k, (item, ls) in enumerate(zip(items, lines)):
        x = PAD + (k % cols) * (card_w + GAP)
        y = PAD + (k // cols) * (card_h + GAP)
        cx = x + card_w / 2
        parts.append(f'<rect x="{x:g}" y="{y:g}" width="{card_w:g}" height="{card_h:g}" rx="10" '
                     f'fill="var(--white)" stroke="var(--bd)" stroke-width="1"/>')
        parts.append(f'<g transform="translate({cx - ICON / 2:g} {y + 16:g}) scale(1.5)" fill="none" '
                     f'stroke="var(--nb)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
                     f'{ICONS[item["icon"]]}</g>')
        for n, line in enumerate(ls):
            parts.append(_text(cx, y + 16 + ICON + 14 + LINE * n + 10, line, LABEL, "var(--tx)", True, "middle"))
    return parts, PAD + rows * card_h + (rows - 1) * GAP + PAD


def _ranges(spec: dict) -> tuple[list[str], float]:
    items = spec["items"]
    top = max(i["high"] for i in items)
    parts = []
    y = PAD
    for item in items:
        parts.append(_text(PAD, y + 14, item["label"], LABEL, "var(--tx)", True))
        parts.append(_text(W - PAD, y + 14, _values(item), 13, "var(--tx-m)", anchor="end"))
        # The spot style (light fill, blue edge) would hollow out a bar, so it marks the row's
        # track: the whole row is highlighted and the bar stays solid.
        spot = ' class="nerdit-spot"' if item.get("spot") is True else ""
        parts.append(f'<rect{spot} x="{PAD}" y="{y + 22:g}" width="{INNER}" height="{BAR}" rx="7" '
                     f'fill="var(--bg-soft)" stroke="none"/>')
        x1 = PAD + INNER * item["low"] / top
        width = max(INNER * (item["high"] - item["low"]) / top, 4)
        parts.append(f'<rect x="{x1:g}" y="{y + 22:g}" width="{width:g}" height="{BAR}" rx="7" '
                     f'fill="var(--nb)" stroke="none"/>')
        y += ROW
    parts.append(f'<line x1="{PAD}" y1="{y + 4:g}" x2="{W - PAD}" y2="{y + 4:g}" stroke="var(--bd)"/>')
    parts.append(_text(W / 2, y + 22, spec["unit"], 12, "var(--tx-m)", anchor="middle"))
    return parts, y + 22 + PAD


def render_svg(spec: dict) -> str:
    parts, height = _icons(spec) if spec["type"] == "icons" else _ranges(spec)
    return (f'<svg viewBox="0 0 {W} {height:g}" role="img" aria-label="{esc(spec["alt"])}">'
            f'{"".join(parts)}</svg>')


def figure_block(spec: dict, svg: str) -> str:
    return (f'<div class="nerdit-figure" data-visual="{VISUAL[spec["type"]]}" data-picture="{esc(spec["id"])}" '
            f'data-picture-v="{RENDER_VERSION}" style="max-width:440px">'
            f'{svg}<div class="nerdit-figure-caption">{esc(spec["caption"])}</div></div>')


def drawn_blocks(html: str) -> list[tuple[str, int, int, str | None]]:
    """Every drawn picture as (id, start, end, renderer version)."""
    out = []
    for m in FIG_OPEN.finditer(html):
        if "nerdit-figure" not in m.group(0):
            continue
        depth, end = 0, len(html)
        for tag in DIV_TAG.finditer(html, m.start()):
            depth += -1 if tag.group(1) else 1
            if depth == 0:
                end = tag.end()
                break
        version = VERSION.search(m.group(0))
        out.append((m.group(1), m.start(), end, version.group(1) if version else None))
    return out


def strip_drawings(html: str) -> str:
    for _, start, end, _ in reversed(drawn_blocks(html)):
        html = html[:start] + html[end:]
    return html


def render_lesson(html: str) -> tuple[str, list[str]]:
    """The lesson with a fresh drawing after every picture spec; unchanged on problems."""
    problems = validate_pictures(html)
    if problems:
        return html, problems
    clean = strip_drawings(html)
    specs = read_pictures(clean)
    for spec in specs:
        problems += layout_problems(spec)
    if problems:
        return html, problems
    for spec in reversed(specs):
        at = spec["_offset"]
        clean = clean[:at] + figure_block(spec, render_svg(spec)) + clean[at:]
    return clean, []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dir", required=True, help="lesson folder holding <id>.html files")
    ap.add_argument("--id", help="render only this lesson")
    args = ap.parse_args(argv)
    folder = Path(args.dir)
    # A lesson is <id>.html beside its <id>.quiz.json; previews and other pages are skipped.
    files = [folder / f"{args.id}.html"] if args.id else sorted(
        f for f in folder.glob("*.html") if f.with_suffix(".quiz.json").exists())
    missing = [str(f) for f in files if not f.exists()]
    if missing:
        print(f"no such lesson: {', '.join(missing)}", file=sys.stderr)
        return 2
    changed, problems = {}, []
    for f in files:
        before = f.read_text(encoding="utf-8")
        after, found = render_lesson(before)
        problems += [f"{f.stem}: {p}" for p in found]
        if after != before:
            changed[f] = after
    if problems:
        print("\n".join(problems))
        print(f"FAIL: {len(problems)} problem(s); no lesson was written")
        return 1
    for f, text in changed.items():
        f.write_text(text, encoding="utf-8")
    print(f"OK: {len(files)} lesson(s) checked, {len(changed)} rewritten")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
