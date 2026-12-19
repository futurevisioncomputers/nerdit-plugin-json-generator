"""Do the words in an SVG figure fit? Stdlib only, so the lesson gate can run it without a browser.

Three faults, each seen on a live lesson (2026-12-16): a label wider than its box ("Notebook,1171"
over both edges), two labels on one line running into each other ("Best for:" under "Multi-step
work"), and a label cut off by the edge of the picture. Widths are the Segoe UI Bold advances a
Windows learner sees; the lesson font stack falls back to it.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET

# Segoe UI Bold advance widths, 1/1000 em, for chr(32)..chr(126).
_BOLD = (276, 327, 493, 592, 575, 867, 850, 293, 369, 369, 455, 707, 271, 404, 271, 443,
         575, 575, 575, 575, 575, 575, 575, 575, 575, 575, 271, 271, 707, 707, 707, 438,
         954, 703, 641, 624, 737, 532, 520, 711, 766, 317, 445, 649, 511, 957, 790, 758,
         614, 758, 653, 561, 586, 723, 667, 1005, 655, 607, 607, 369, 436, 369, 707, 415,
         314, 538, 620, 480, 619, 541, 383, 619, 602, 284, 284, 559, 284, 916, 605, 611,
         620, 619, 398, 440, 389, 605, 542, 797, 552, 538, 479, 369, 326, 369, 707)
REGULAR = 0.93        # regular weight is about 7 % narrower than bold
CODE = 0.55           # every character of the code font (Consolas), in em
OTHER = 0.8           # arrows, ①, Devanagari and other characters outside ASCII, in em
FLOW_SIZE = 14.72     # .nerdit-flow-text is .92rem and wins over a font-size attribute
BASE_SIZE = 16.0      # a label with neither the class nor a font-size
SLACK = 1.5           # user units a label may pass an edge before a reader sees it


def _num(value, default: float = 0.0) -> float:
    m = re.match(r"\s*(-?\d*\.?\d+)", value or "")
    return float(m.group(1)) if m else default


def text_width(words: str, size: float, bold: bool = True, code: bool = False) -> float:
    if code:
        return len(words) * CODE * size
    units = sum(_BOLD[ord(c) - 32] if 32 <= ord(c) <= 126 else OTHER * 1000 for c in words)
    return units / 1000 * size * (1 if bold else REGULAR)


def _style(node) -> dict:
    pairs = (p.split(":", 1) for p in node.get("style", "").split(";") if ":" in p)
    return {**node.attrib, **{k.strip(): v.strip() for k, v in pairs}}


def _walk(node, inherited: dict):
    """Every drawn <rect> and <text> with its inherited font settings. Moved groups are skipped:
    their children's x and y are not where the reader sees them."""
    tag = node.tag.split("}")[-1]
    if tag in ("defs", "marker", "clipPath", "mask", "symbol", "pattern") or node.get("transform"):
        return
    style = _style(node)
    here = {**inherited, **{k: style[k] for k in ("font-size", "font-weight", "font-family", "text-anchor")
                            if k in style}}
    if tag in ("rect", "text"):
        yield tag, node, here
        return
    for child in node:
        yield from _walk(child, here)


def _runs(node, font: dict) -> list[dict]:
    """The lines of one <text>: itself, or one per <tspan> that starts a new position."""
    flow = "nerdit-flow-text" in node.get("class", "")
    size = FLOW_SIZE if flow else _num(font.get("font-size"), BASE_SIZE)
    weight = font.get("font-weight", "")
    bold = flow or weight == "bold" or _num(weight) >= 600
    family = font.get("font-family", "").lower()
    code = not flow and any(f in family for f in ("code", "mono", "consolas"))
    x, y = _num(node.get("x")), _num(node.get("y"))
    lines = [[x, y, node.text or ""]]
    for span in node:
        words = "".join(span.itertext())
        if span.get("x") or span.get("y") or span.get("dy"):
            y = _num(span.get("y"), y) + (_num(span.get("dy")) * (size if "em" in span.get("dy", "") else 1))
            lines.append([_num(span.get("x"), x), y, words])
        else:
            lines[-1][2] += words
        lines[-1][2] += span.tail or ""
    out = []
    for lx, ly, words in lines:
        words = re.sub(r"\s+", " ", words).strip()
        if not words:
            continue
        width = text_width(words, size, bold, code)
        anchor = font.get("text-anchor", "start")
        left = lx - (width / 2 if anchor == "middle" else width if anchor == "end" else 0)
        middle = ly if "middle" in str(node.get("dominant-baseline")) + str(node.get("alignment-baseline")) \
            else ly - size * .33
        out.append({"words": words, "left": left, "right": left + width, "mid": middle, "size": size})
    return out


def fit_problems(svg: str) -> list[str]:
    """Labels that leave their box, the picture, or run into another label on the same line."""
    svg = re.sub(r"&(?!#|amp;|lt;|gt;|quot;|apos;)(\w+);", " ", svg)   # HTML entities are not XML
    try:
        root = ET.fromstring(svg.strip())
    except ET.ParseError:
        return []   # other checks read the markup
    box = [_num(n) for n in re.split(r"[\s,]+", root.get("viewBox", "").strip()) if n]
    if len(box) != 4:
        return []
    rects, labels = [], []
    for tag, node, font in _walk(root, {}):
        if tag == "text":
            labels += _runs(node, font)
        elif _num(node.get("width")) and _num(node.get("height")) and "%" not in node.get("width"):
            x, y = _num(node.get("x")), _num(node.get("y"))
            rects.append((x, y, x + _num(node.get("width")), y + _num(node.get("height"))))
    problems = []
    for t in labels:
        if t["left"] < box[0] - SLACK or t["right"] > box[0] + box[2] + SLACK:
            problems.append(f"label '{t['words']}' is cut off by the edge of the picture; shorten it or split it on two lines")
            continue
        centre = (t["left"] + t["right"]) / 2
        around = [r for r in rects if r[0] <= centre <= r[2] and r[1] <= t["mid"] <= r[3]]
        if around:
            r = min(around, key=lambda r: (r[2] - r[0]) * (r[3] - r[1]))
            over = max(r[0] - t["left"], t["right"] - r[2])
            if over > SLACK:
                problems.append(f"label '{t['words']}' is about {t['right'] - t['left']:.0f} wide in a box "
                                f"{r[2] - r[0]:.0f} wide; widen the box or split the label on two lines")
    for i, a in enumerate(labels):
        for b in labels[i + 1:]:
            if abs(a["mid"] - b["mid"]) < min(a["size"], b["size"]) * .6 \
                    and min(a["right"], b["right"]) - max(a["left"], b["left"]) > 0:
                problems.append(f"labels '{a['words']}' and '{b['words']}' run into each other; "
                                "move them apart or put one on its own line")
    return problems
