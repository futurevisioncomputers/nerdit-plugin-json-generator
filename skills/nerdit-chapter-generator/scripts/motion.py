#!/usr/bin/env python3
"""Motion visuals (references/motion.md): the spec schema, the closed lists, and the helpers the
gate (check_motion.py) and the lesson illustrator share.

A lesson carries `<div class="nerdit-motion">` with a JSON spec and a plain-text fallback list;
`/nerdit-motion.js` draws it. This module never draws anything. Stdlib only.
"""
from __future__ import annotations

import html as htmllib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

ICONS_FILE = Path(__file__).resolve().parents[1] / "references" / "motion-icons.json"

STYLES: tuple[str, ...] = ("bands", "journey", "data", "story")
DATA_OPS: tuple[str, ...] = ("fill", "strike", "tag", "highlight", "set", "group", "add", "result", "join")
PICTURES: tuple[str, ...] = ("split", "dots-line", "squares", "chip", "mini-table", "code")
CAST: tuple[str, ...] = ("analyst", "owner", "robot")
JOINS: tuple[str, ...] = ("inner", "left", "right", "outer")
MAX_SPEC_BYTES = 4096

# (min, max) counts per style.
BANDS_STAGES, BANDS_STEPS = (2, 4), (1, 4)
JOURNEY_STATIONS = (3, 7)
DATA_ROWS, DATA_STEPS = (1, 8), (2, 6)
STORY_PANELS = (2, 4)


def load_icons(path: Path = ICONS_FILE) -> list[str]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- validation

def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_cell(v) -> bool:
    return v is None or isinstance(v, str) or _is_num(v)


class _V:
    def __init__(self):
        self.errors: list[str] = []
        self.icons = set(load_icons())

    def err(self, msg: str) -> None:
        self.errors.append(msg)

    def text(self, obj: dict, key: str, where: str, optional: bool = False) -> None:
        if key not in obj:
            if not optional:
                self.err(f"{where}: missing {key}")
            return
        if not isinstance(obj[key], str) or not obj[key].strip():
            self.err(f"{where}: {key} must be non-empty text")

    def items(self, obj: dict, key: str, where: str, bounds: tuple[int, int]) -> list:
        val = obj.get(key)
        if not isinstance(val, list):
            self.err(f"{where}: {key} must be a list")
            return []
        lo, hi = bounds
        if not lo <= len(val) <= hi:
            self.err(f"{where}: {key} needs {lo}-{hi} entries, has {len(val)}")
        return val

    def icon(self, obj: dict, where: str) -> None:
        name = obj.get("icon")
        if name not in self.icons:
            self.err(f"{where}: unknown icon {name!r}")

    def picture(self, p, where: str) -> None:
        if not isinstance(p, dict) or p.get("type") not in PICTURES:
            self.err(f"{where}: unknown picture {p.get('type') if isinstance(p, dict) else p!r}")
            return
        kind = p["type"]
        if kind == "split":
            parts = p.get("parts")
            if (not isinstance(parts, list) or len(parts) != 2
                    or not all(isinstance(x, dict) and isinstance(x.get("label"), str) and _is_num(x.get("value"))
                               for x in parts)):
                self.err(f"{where}: split needs two parts of {{label, value}}")
        elif kind == "squares":
            right, total = p.get("right"), p.get("total")
            if not (isinstance(right, int) and isinstance(total, int) and 1 <= total <= 10 and 0 <= right <= total):
                self.err(f"{where}: squares needs 0 <= right <= total <= 10")
        elif kind in ("chip", "code"):
            self.text(p, "text", where)
        elif kind == "mini-table":
            rows = p.get("rows")
            if (not isinstance(rows, list) or not 1 <= len(rows) <= 3
                    or not all(isinstance(r, list) and 1 <= len(r) <= 3 and all(_is_cell(c) for c in r) for r in rows)):
                self.err(f"{where}: mini-table needs 1-3 rows of 1-3 cells")

    def table(self, t, where: str) -> None:
        if not isinstance(t, dict):
            self.err(f"{where}: must be {{columns, rows}}")
            return
        cols = t.get("columns")
        rows = t.get("rows")
        if not isinstance(cols, list) or not cols or not all(isinstance(c, str) for c in cols):
            self.err(f"{where}: columns must be a list of text")
            return
        if not isinstance(rows, list) or not all(isinstance(r, list) and len(r) == len(cols)
                                                 and all(_is_cell(c) for c in r) for r in rows):
            self.err(f"{where}: every row needs {len(cols)} cells")


def _bands(v: _V, s: dict) -> None:
    v.text(s, "title", "bands")
    for i, stage in enumerate(v.items(s, "stages", "bands", BANDS_STAGES)):
        where = f"stage {i + 1}"
        if not isinstance(stage, dict):
            v.err(f"{where}: must be an object")
            continue
        v.text(stage, "label", where)
        v.text(stage, "note", where)
        for j, step in enumerate(v.items(stage, "steps", where, BANDS_STEPS)):
            w = f"{where} step {j + 1}"
            if not isinstance(step, dict):
                v.err(f"{w}: must be an object")
                continue
            v.text(step, "label", w)
            v.text(step, "note", w)
            v.icon(step, w)
            if "picture" in step:
                v.picture(step["picture"], w)


def _journey(v: _V, s: dict) -> None:
    tr = s.get("traveller")
    if not isinstance(tr, dict):
        v.err("journey: traveller must be {label, icon}")
    else:
        v.text(tr, "label", "traveller")
        v.icon(tr, "traveller")
    stations = v.items(s, "stations", "journey", JOURNEY_STATIONS)
    for i, st in enumerate(stations):
        where = f"station {i + 1}"
        if not isinstance(st, dict):
            v.err(f"{where}: must be an object")
            continue
        for key in ("label", "note", "badge"):
            v.text(st, key, where)
        v.icon(st, where)
        if "picture" in st:
            v.picture(st["picture"], where)
        if "test" in st:
            v.text(st, "test", where)
            if not isinstance(st.get("passes"), bool):
                v.err(f"{where}: a decision needs passes true or false")
            elif st["passes"]:
                v.text(st, "result", where)
    if "loop" not in s:
        return
    loop = s["loop"]
    if not isinstance(loop, dict):
        v.err("journey: only one loop, written as {from, to, items}")
        return
    lo, hi, items = loop.get("from"), loop.get("to"), loop.get("items")
    if not (isinstance(lo, int) and isinstance(hi, int) and 0 <= lo <= hi < len(stations)):
        v.err("journey: loop from/to must be station indexes with from <= to")
        return
    if not isinstance(items, list) or not items or not all(isinstance(x, str) and x for x in items):
        v.err("journey: loop items must be a non-empty list of text")
    if any(isinstance(st, dict) and "test" in st for st in stations[lo:hi + 1]):
        v.err("journey: a loop may not contain a decision (v1)")


def _data(v: _V, s: dict) -> None:
    cols = s.get("columns")
    if not isinstance(cols, list) or not cols or not all(isinstance(c, str) for c in cols):
        v.err("data: columns must be a list of text")
        return
    rows = v.items(s, "rows", "data", DATA_ROWS)
    for i, r in enumerate(rows):
        if not isinstance(r, list) or len(r) != len(cols) or not all(_is_cell(c) for c in r):
            v.err(f"data: row {i + 1} needs {len(cols)} cells")
    n_rows, n_cols = len(rows), len(cols)

    def row_ok(x) -> bool:
        return isinstance(x, int) and not isinstance(x, bool) and 0 <= x < n_rows

    def col_ok(x) -> bool:
        return isinstance(x, int) and not isinstance(x, bool) and 0 <= x < n_cols

    for i, step in enumerate(v.items(s, "steps", "data", DATA_STEPS)):
        where = f"data step {i + 1}"
        if not isinstance(step, dict):
            v.err(f"{where}: must be an object")
            continue
        v.text(step, "caption", where)
        ops = step.get("ops")
        if not isinstance(ops, list) or not ops:
            v.err(f"{where}: ops must be a non-empty list")
            continue
        for op in ops:
            name = op.get("op") if isinstance(op, dict) else None
            if name not in DATA_OPS:
                v.err(f"{where}: unknown op {name!r}")
                continue
            w = f"{where} {name}"
            if name in ("fill", "set"):
                if not (row_ok(op.get("row")) and col_ok(op.get("col")) and _is_cell(op.get("value"))):
                    v.err(f"{w}: needs row, col and value")
            elif name == "strike":
                if not row_ok(op.get("row")):
                    v.err(f"{w}: needs a row index")
            elif name == "tag":
                if not (isinstance(op.get("rows"), list) and op["rows"] and all(row_ok(x) for x in op["rows"])):
                    v.err(f"{w}: needs row indexes")
                v.text(op, "tag", w)
            elif name == "highlight":
                r, c = op.get("rows"), op.get("cols")
                if r is None and c is None:
                    v.err(f"{w}: needs rows or cols")
                if r is not None and not (isinstance(r, list) and all(row_ok(x) for x in r)):
                    v.err(f"{w}: bad rows")
                if c is not None and not (isinstance(c, list) and all(col_ok(x) for x in c)):
                    v.err(f"{w}: bad cols")
            elif name == "group":
                if not col_ok(op.get("by")):
                    v.err(f"{w}: by must be a column index")
                v.table(op.get("result"), f"{w} result")
            elif name == "add":
                r = op.get("row")
                if not (isinstance(r, list) and len(r) == n_cols and all(_is_cell(c) for c in r)):
                    v.err(f"{w}: row needs {n_cols} cells")
                v.text(op, "tag", w, optional=True)
            elif name == "result":
                v.table(op, w)
            elif name == "join":
                v.table(op.get("with"), f"{w} with")
                v.text(op, "on", w)
                if op.get("how") not in JOINS:
                    v.err(f"{w}: how must be one of {', '.join(JOINS)}")
                v.table(op.get("result"), f"{w} result")


def _story(v: _V, s: dict) -> None:
    cast = s.get("cast")
    ids: list[str] = []
    if not isinstance(cast, list) or not 1 <= len(cast) <= len(CAST):
        v.err("story: cast needs 1-3 characters")
        cast = []
    for c in cast:
        if not isinstance(c, dict) or c.get("id") not in CAST:
            v.err(f"story: unknown cast {c.get('id') if isinstance(c, dict) else c!r}")
            continue
        v.text(c, "name", f"cast {c['id']}")
        ids.append(c["id"])
    if len(ids) != len(set(ids)):
        v.err("story: each character appears once in cast")
    for i, panel in enumerate(v.items(s, "panels", "story", STORY_PANELS)):
        where = f"panel {i + 1}"
        if not isinstance(panel, dict):
            v.err(f"{where}: must be an object")
            continue
        if panel.get("who") not in ids:
            v.err(f"{where}: who must be one of the cast")
        v.text(panel, "says", where)
        props = panel.get("props", [])
        if not isinstance(props, list):
            v.err(f"{where}: props must be a list")
            continue
        for prop in props:
            keys = set(prop) if isinstance(prop, dict) else set()
            if len(keys & {"icon", "chip", "stamp", "picture"}) != 1 or len(keys) != 1:
                v.err(f"{where}: a prop is exactly one of icon, chip, stamp, picture")
            elif "icon" in keys:
                v.icon(prop, where)
            elif "picture" in keys:
                v.picture(prop["picture"], where)
            else:
                v.text(prop, next(iter(keys)), where)


def validate_spec(spec: dict) -> list[str]:
    """Schema errors for one spec; [] when it is valid."""
    v = _V()
    if not isinstance(spec, dict):
        return ["spec must be a JSON object"]
    if spec.get("v") != 1:
        v.err(f"unsupported spec version {spec.get('v')!r}")
    style = spec.get("style")
    if style not in STYLES:
        v.err(f"unknown style {style!r}")
        return v.errors
    v.text(spec, "label", style)
    {"bands": _bands, "journey": _journey, "data": _data, "story": _story}[style](v, spec)
    return v.errors


# ---------------------------------------------------------------- text views

def fallback_items(spec: dict) -> list[str]:
    """The plain-text list a lesson carries under the visual (no-JS, screen readers, search)."""
    style = spec.get("style")
    if style == "bands":
        return [f"{st['label']}: {step['label']}" for st in spec["stages"] for step in st["steps"]]
    if style == "journey":
        return [f"{st['label']}: {st['note']}" for st in spec["stations"]]
    if style == "data":
        return [step["caption"] for step in spec["steps"]]
    if style == "story":
        names = {c["id"]: c["name"] for c in spec["cast"]}
        return [f"{names[p['who']]}: {p['says']}" for p in spec["panels"]]
    return []


NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")
CALL = re.compile(r"[A-Za-z_][\w.]*\([^()]*\)")
DOTTED = re.compile(r"\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+\b")
UNDERSCORED = re.compile(r"\b\w*_\w+\b")


def number_text(v) -> str:
    return str(v)


def _tokens(text: str) -> list[str]:
    """The strict pieces inside free text: numbers, calls, dotted names (files, attributes), snake_case."""
    out = [n.replace(",", "") for n in NUMBER.findall(text)]
    calls = CALL.findall(text)
    out += calls
    rest = CALL.sub(" ", text)
    out += DOTTED.findall(rest)
    out += [u for u in UNDERSCORED.findall(rest) if not u.strip("_").isdigit()]
    return out


def _cells(rows) -> list[str]:
    return [number_text(c) if _is_num(c) else c for r in rows or [] for c in r if c is not None and c != ""]


def _table_items(t) -> list[str]:
    if not isinstance(t, dict):
        return []
    return list(t.get("columns") or []) + _cells(t.get("rows"))


def _picture_items(p) -> list[str]:
    if not isinstance(p, dict):
        return []
    kind = p.get("type")
    if kind == "code":
        return [p.get("text", "")]
    if kind == "split":
        return [number_text(x["value"]) for x in p.get("parts", [])] + [t for x in p.get("parts", [])
                                                                        for t in _tokens(x.get("label", ""))]
    if kind == "squares":
        return [number_text(p.get("right")), number_text(p.get("total"))]
    if kind == "mini-table":
        return _cells(p.get("rows"))
    if kind == "chip":
        return _tokens(p.get("text", ""))
    return []


def strict_items(spec: dict) -> list[str]:
    """Everything that must appear exactly in the lesson: numbers, code, cells, names."""
    out: list[str] = []
    for kind, text in loose_texts(spec):
        out += _tokens(text)
    style = spec.get("style")
    if style == "bands":
        out += _tokens(spec.get("title", ""))
        for st in spec.get("stages", []):
            for step in st.get("steps", []):
                out += _picture_items(step.get("picture"))
    elif style == "journey":
        out += _tokens(spec.get("traveller", {}).get("label", ""))
        for st in spec.get("stations", []):
            out += _picture_items(st.get("picture"))
            if st.get("test") and st["test"] != "else":
                out.append(st["test"])
        loop = spec.get("loop")
        if isinstance(loop, dict):
            out += [x for x in loop.get("items", []) if isinstance(x, str)]
    elif style == "data":
        out += list(spec.get("columns", [])) + _cells(spec.get("rows"))
        for step in spec.get("steps", []):
            for op in step.get("ops", []):
                if op.get("op") in ("fill", "set") and op.get("value") is not None:
                    out.append(number_text(op["value"]) if _is_num(op["value"]) else op["value"])
                elif op.get("op") == "add":
                    out += _cells([op.get("row", [])])
                elif op.get("op") == "group":
                    out += _table_items(op.get("result"))
                elif op.get("op") == "result":
                    out += _table_items(op)
                elif op.get("op") == "join":
                    out += _table_items(op.get("with")) + _table_items(op.get("result")) + [op.get("on", "")]
    elif style == "story":
        for p in spec.get("panels", []):
            for prop in p.get("props", []):
                if isinstance(prop, dict) and "picture" in prop:
                    out += _picture_items(prop["picture"])
    seen: dict[str, None] = {}
    for item in out:
        if isinstance(item, str) and item.strip():
            seen.setdefault(item.strip(), None)
    return list(seen)


def loose_texts(spec: dict) -> list[tuple[str, str]]:
    """Teaching words the AI may write itself: (kind, text), kind in caption|note|badge|says."""
    out: list[tuple[str, str]] = []
    style = spec.get("style")
    if style == "bands":
        out.append(("note", spec.get("title", "")))
        for st in spec.get("stages", []):
            out += [("note", st.get("label", "")), ("note", st.get("note", ""))]
            for step in st.get("steps", []):
                out += [("note", step.get("label", "")), ("note", step.get("note", ""))]
                if (step.get("picture") or {}).get("type") == "chip":
                    out.append(("badge", step["picture"].get("text", "")))
    elif style == "journey":
        out.append(("note", spec.get("traveller", {}).get("label", "")))
        for st in spec.get("stations", []):
            out += [("note", st.get("label", "")), ("note", st.get("note", "")), ("badge", st.get("badge", ""))]
            if st.get("result"):
                out.append(("badge", st["result"]))
    elif style == "data":
        out += [("caption", step.get("caption", "")) for step in spec.get("steps", [])]
        for step in spec.get("steps", []):
            for op in step.get("ops", []):
                if op.get("op") in ("tag", "add") and op.get("tag"):
                    out.append(("badge", op["tag"]))
    elif style == "story":
        for p in spec.get("panels", []):
            out.append(("says", p.get("says", "")))
            for prop in p.get("props", []):
                if isinstance(prop, dict) and ("chip" in prop or "stamp" in prop):
                    out.append(("badge", prop.get("chip") or prop.get("stamp")))
    return [(k, t) for k, t in out if isinstance(t, str) and t.strip()]


# ---------------------------------------------------------------- lesson HTML

@dataclass
class Motion:
    id: str
    style: str
    spec: dict | None
    raw: str
    fallback: list[str] = field(default_factory=list)
    start: int = 0
    end: int = 0
    error: str | None = None


BLOCK_START = re.compile(r'<div\b[^>]*\bclass="(?:[^"]*\s)?nerdit-motion(?:\s[^"]*)?"[^>]*>', re.I)
DIV_TOKEN = re.compile(r"</?div\b[^>]*>", re.I)
SPEC = re.compile(r'<script\b[^>]*class="nerdit-motion-spec"[^>]*>(.*?)</script>', re.S | re.I)
FALLBACK = re.compile(r'<ol\b[^>]*class="nerdit-motion-fallback"[^>]*>(.*?)</ol>', re.S | re.I)
LI = re.compile(r"<li\b[^>]*>(.*?)</li>", re.S | re.I)
TAG = re.compile(r"<[^>]+>")
ATTR = re.compile(r'\b(data-nerdit-img|data-style)="([^"]*)"')


def element_end(content: str, start: int) -> int:
    """End offset of the <div> starting at `start`, counting nested divs."""
    depth = 0
    for t in DIV_TOKEN.finditer(content, start):
        depth += -1 if t.group(0).startswith("</") else 1
        if depth == 0:
            return t.end()
    raise ValueError(f"unclosed <div> at offset {start}")


def plain(fragment: str) -> str:
    return " ".join(htmllib.unescape(TAG.sub(" ", fragment)).split())


def read_motions(html: str) -> list[Motion]:
    out: list[Motion] = []
    for m in BLOCK_START.finditer(html):
        start = m.start()
        end = element_end(html, start)
        body = html[start:end]
        attrs = dict(ATTR.findall(m.group(0)))
        spec_m = SPEC.search(body)
        raw = spec_m.group(1) if spec_m else ""
        spec, error = None, None
        if not spec_m:
            error = "no nerdit-motion-spec script"
        else:
            try:
                spec = json.loads(raw)
                if not isinstance(spec, dict):
                    spec, error = None, "spec is not a JSON object"
            except json.JSONDecodeError as e:
                error = f"spec is not valid JSON ({e.msg}, char {e.pos})"
        fb = FALLBACK.search(body)
        items = [plain(li) for li in LI.findall(fb.group(1))] if fb else []
        out.append(Motion(id=attrs.get("data-nerdit-img", ""), style=attrs.get("data-style", ""),
                          spec=spec, raw=raw, fallback=items, start=start, end=end, error=error))
    return out
