"""Check an inline SVG diagram against the lesson figure contract (CORE.md §7/§7b, figures.md)."""
from __future__ import annotations

import re

from lessonhtml import text
from svgfit import fit_problems

# A colour, not an id reference: url(#aab11-arrow) and href="#ab12" name an element, and a
# colour is never followed by a letter, digit, _ or - (a marker id such as aab11-arrow is).
HEX = re.compile(r'(?<!&)(?<!url\()(?<!href=")#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])')
MARKER_CHARS = "①②③④⑤"
# Lesson text in an SVG is ~14.7 user units and a phone column is ~314 px wide, so a viewBox
# wider than this shrinks labels below ~11.5 px. Stack the parts vertically instead.
MAX_VIEWBOX_WIDTH = 400


TEXT = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S)
# Numbers, dates, times and capitalised names: the words a diagram can get wrong (Boston for Pune).
FACT_TOKEN = re.compile(r"\d+(?:[.,:/-]\d+)*|\b[A-Z][A-Za-z0-9_]*")


def foreign_tokens(svg: str, source: str) -> list[str]:
    """Numbers and capitalised words drawn in the SVG that do not appear in `source`."""
    drawn = " ".join(text(t) for t in TEXT.findall(svg))
    return sorted({t for t in FACT_TOKEN.findall(drawn) if t not in source})


ANIM_ROOT = re.compile(r'\bclass="[^"]*\bnerdit-anim\b')
ANIM_PART = re.compile(r'\bclass="[^"]*\bna-(?:show|slide|draw|open|pulse)\b')
OWN_MOTION = re.compile(r"<(?:style|script|animate\w*|set)\b", re.I)


def check_svg(svg: str, labels: list[str], steps: int, animated: bool = False) -> list[str]:
    m = re.match(r"\s*<svg\b([^>]*)>", svg, re.S)
    if not m:
        return ["not an <svg> element"]
    attrs, errors = m.group(1), []
    # Animation comes only from the lesson CSS classes, so reduced motion and scroll-to-play
    # are handled in one place (figures.md template 18).
    if animated:
        if not ANIM_ROOT.search(attrs):
            errors.append('animated svg needs class="nerdit-anim" on <svg>')
        if not ANIM_PART.search(svg):
            errors.append("animated svg has no moving part (class na-show/na-slide/na-draw/na-open/na-pulse)")
    elif ANIM_ROOT.search(attrs) or ANIM_PART.search(svg):
        errors.append("svg animates but the slot is not planned as animated")
    if OWN_MOTION.search(svg):
        errors.append("svg carries its own <style>, <script> or SMIL; animate with the lesson CSS classes")
    vb = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)', attrs)
    if not vb:
        errors.append("svg has no viewBox")
    elif float(vb.group(1)) > MAX_VIEWBOX_WIDTH:
        errors.append(f"viewBox is {float(vb.group(1)):g} wide; labels are unreadable on a phone above "
                      f"{MAX_VIEWBOX_WIDTH} - stack the parts vertically")
    if not re.search(r'\brole="img"', attrs):
        errors.append('svg needs role="img"')
    if not re.search(r'\baria-label="[^"]+"', attrs):
        errors.append("svg has no aria-label")
    if re.search(r'\b(?:width|height)="', attrs):
        errors.append("svg must not set width/height (viewBox only)")
    if HEX.search(svg):
        errors.append("hex colour in svg - use var(--token)")
    drawn = " ".join(text(t) for t in re.findall(r"<text\b[^>]*>(.*?)</text>", svg, re.S))
    for label in labels:
        if label not in drawn:
            errors.append(f"label '{label}' is not drawn as <text>")
    markers = sum(drawn.count(c) for c in MARKER_CHARS)
    if steps >= 2 and markers != steps:
        errors.append(f"{markers} numbered markers drawn, {steps} reading steps written")
    return errors + fit_problems(svg)
