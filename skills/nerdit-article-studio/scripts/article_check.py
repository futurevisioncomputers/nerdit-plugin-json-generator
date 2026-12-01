"""Checks a Claude-writer article.json against the Article Studio rules (references/article-rules.md).

  python article_check.py article.json --brief brief.json [--research research.json]

Prints one `PROBLEM <rule>: <detail>` line per problem (ASCII-safe) and exits 1, or prints `OK` and exits 0.
Fact numbers are counted the way the server's fact check counts them (nerdit functions/src/articleFacts.ts), and
pictures are checked the way the server checks them (functions/src/articlePictures.ts pictureProblems), so a draft
that passes here imports as Ready with every picture drawn.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-social-craft" / "scripts"))
from humanize import slop_errors  # noqa: E402
from textio import say  # noqa: E402

from fetch_brief import BriefError, endpoint  # noqa: E402

TITLE = (30, 95)
DESCRIPTION = (110, 160)
WORDS = (900, 3000)
MIN_H2 = 5
MIN_NERDIT_LINKS = 3
TAGS = (3, 6)
PICTURES = (2, 3)
MIN_SOURCE_LINKS = 2

FENCE = re.compile(r"^\s*(`{3}|~{3})")
LINK_URL = re.compile(r"https?://[^\s)<>\]\"']+")
WORD = re.compile(r"[^\W_][\w'’]*")

# ---------- fact numbers (port of articleFacts.ts; keep the two in step) ----------

NUM = r"\d[\d,]*(?:\.\d+)?"
DASH = r"\s?(?:–|—|-|\bto\b)\s?"
RANGE = rf"{NUM}(?:{DASH}{NUM})?"
MONEY_PREFIX = r"(?:₹|\bRs\.?|\bINR|\$)"
MONEY_SUFFIX = r"(?:lakhs?|crores?|LPA|k)\b"
COUNT_NOUNS = ("people|jobs|companies|students|professionals|employers|employees|learners|users|roles|openings|vacancies"
               "|developers|engineers|candidates|members|customers|graduates|freshers|hires|analysts|workers|businesses")
FACT = re.compile("|".join([
    rf"{MONEY_PREFIX}\s?{RANGE}(?:\s?{MONEY_SUFFIX})?",
    rf"(?<![\d.]){RANGE}\s?{MONEY_SUFFIX}",
    rf"(?<![\d.]){RANGE}\s?(?:%|percent\b)",
    r"(?<![\d.,])\b(?:19|20)\d{2}\b(?![.,]\d)",
    rf"(?<![\d.]){NUM}(?:\s(?:million|billion|thousand))?\+?\s(?:{COUNT_NOUNS})\b",
    rf"(?<![\d.]){NUM}\s(?:million|billion)\b",
    r"(?<![\w.])\d+(?:\.\d+)?x\b",
]), re.ASCII)
BARE_CELL = re.compile(rf"^\s*{RANGE}\s*$", re.ASCII)
TABLE_ROW = re.compile(r"^\s*\|")
TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}")
LIST_MARK = re.compile(r"^\s*(?:\d+[.)]|[-*+])\s+")
URL = re.compile(r"https?://\S+")
# Spaces JavaScript's \s matches beyond ASCII (no-break, thin, narrow, ideographic...): the server's regexes see them
# as spaces, so they become plain spaces here before scanning (the patterns above are ASCII-only).
JS_SPACES = re.compile("[\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]")


def _digits(s: str) -> list[str]:
    return [n.replace(",", "") for n in re.findall(NUM, s, re.ASCII)]


def _unit_of(snippet: str) -> str:
    if re.search(r"₹|\bRs\b|\bINR\b|\$|lakh|crore|LPA|\dk\b", snippet, re.I | re.ASCII):
        return "money"
    if re.search(r"%|percent", snippet, re.I):
        return "percent"
    if re.fullmatch(r"(?:19|20)\d{2}", snippet):
        return "year"
    return "count"


def _table_unit(header: str) -> str:
    if re.search(r"₹|\bRs\b|INR|lakh|crore|LPA|salary|ctc|\bpay\b|package", header, re.I | re.ASCII):
        return "money"
    if re.search(r"%|percent", header, re.I):
        return "percent"
    return "count"


def _fact_lines(markdown: str) -> list[str]:
    text = re.sub(r"```[\s\S]*?```", "\n", markdown)
    text = re.sub(r"~~~[\s\S]*?~~~", "\n", text)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "]", text)
    text = re.sub(r"<https?:[^>\s]+>", " ", text)
    text = URL.sub(" ", text)
    return [LIST_MARK.sub("", line) for line in text.split("\n")]


def _scan(text: str, out: list) -> None:
    for m in FACT.finditer(text):
        snippet = m.group(0).strip()
        numbers = _digits(snippet)
        if numbers:
            out.append((snippet, numbers, _unit_of(snippet)))


def fact_numbers(markdown: str) -> list[tuple[str, list[str], str]]:
    """Every fact number as (snippet, numbers, unit), in reading order."""
    markdown = JS_SPACES.sub(" ", markdown)
    out: list = []
    header = None
    in_table = False
    for line in _fact_lines(markdown):
        if not TABLE_ROW.match(line):
            in_table, header = False, None
            _scan(line, out)
            continue
        if not in_table:
            in_table, header = True, line
        if TABLE_RULE.match(line):
            continue
        for cell in line.split("|")[1:-1]:
            if BARE_CELL.match(cell):
                out.append((cell.strip(), _digits(cell), _table_unit(header or "")))
            else:
                _scan(cell, out)
    return out


def _backed(hay: str, n: str, unit: str) -> bool:
    num = rf"(?<!\d)(?<!\d\.){re.escape(n)}(?!\.?\d)"
    tail = rf"(?:{DASH}{NUM})?"
    if unit == "money":
        return bool(re.search(rf"{MONEY_PREFIX}\s?(?:{NUM}{DASH})?{num}", hay, re.I | re.ASCII)
                    or re.search(rf"{num}{tail}\s?{MONEY_SUFFIX}", hay, re.I | re.ASCII))
    if unit == "percent":
        return bool(re.search(rf"{num}{tail}\s?(?:%|percent\b)", hay, re.I | re.ASCII))
    return bool(re.search(num, hay, re.ASCII))


def unsourced(text: str, allowed: list[str]) -> list[str]:
    hay = re.sub(r"(\d),(?=\d)", r"\1", URL.sub(" ", JS_SPACES.sub(" ", "\n".join(allowed))))
    out: list[str] = []
    for snippet, numbers, unit in fact_numbers(text):
        if not all(_backed(hay, n, unit) for n in numbers) and snippet not in out:
            out.append(snippet)
    return out


# ---------- pictures (port of articlePictures.ts pictureProblems; keep the two in step) ----------

ICON_NAMES = ["table", "chart", "bolt", "check", "book", "code", "briefcase", "clock", "target", "filter"]
PICTURE_TYPES = ["bars", "ranges", "steps", "compare", "icons"]
MAX_LABEL, MAX_PIC_TITLE, MAX_COMPARE_NAME, MAX_COMPARE_POINT, ICON_LINE, MAX_UNIT = 48, 40, 22, 28, 16, 12


def _paragraph_lines(markdown: str) -> list[str]:
    out, in_fence = [], False
    for line in markdown.split("\n"):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        t = line.strip()
        if not in_fence and t and not t.startswith("#") and not t.startswith("|"):
            out.append(t)
    return out


def wrap_words(text: str, width: int) -> list[str]:
    lines, line = [], ""
    for word in text.split():
        if not line:
            line = word
        elif len(f"{line} {word}") <= width:
            line = f"{line} {word}"
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def _number_text(n) -> str:
    return str(int(n)) if isinstance(n, float) and n.is_integer() else str(n)


def _is_number(n) -> bool:
    return isinstance(n, (int, float)) and not isinstance(n, bool) and n == n and abs(n) != float("inf")


def _has_number(markdown: str, n, unit: str = "") -> bool:
    pattern = rf"(?<!\d)(?<!\d\.){re.escape(_number_text(n))}(?!\.?\d)" + (rf"\s?{re.escape(unit)}" if unit else "")
    return bool(re.search(pattern, re.sub(r"(\d),(?=\d)", r"\1", markdown), re.I))


def _parts(p: dict):
    t = p["type"]
    if t == "bars":
        return [len(p["items"])], [i["label"] for i in p["items"]], [i["value"] for i in p["items"]], []
    if t == "ranges":
        return [len(p["items"])], [i["label"] for i in p["items"]], [x for i in p["items"] for x in (i["low"], i["high"])], []
    if t == "steps":
        return [len(p["steps"])], list(p["steps"]), [], []
    if t == "compare":
        left, right = p["left"], p["right"]
        return ([len(left["points"]), len(right["points"])],
                [left["name"], *left["points"], right["name"], *right["points"]], [], [])
    return [len(p["items"])], [i["label"] for i in p["items"]], [], [i["icon"] for i in p["items"]]


def picture_problems(p, markdown: str) -> list[str]:
    if not isinstance(p, dict):
        return ["not an object"]
    if p.get("type") not in PICTURE_TYPES:
        return [f"type must be one of {', '.join(PICTURE_TYPES)}"]
    try:
        return _picture_problems(p, markdown)
    except (KeyError, TypeError, AttributeError):
        return ["malformed (see the picture schema in references/article-rules.md)"]


def _picture_problems(p: dict, markdown: str) -> list[str]:
    # The server's check throws on a non-text anchor, title or label (`.trim` is not a function) and drops the picture.
    counts, labels, numbers, icons = _parts(p)
    if not isinstance(p.get("anchor"), str) or not isinstance(p.get("title", ""), (str, type(None))) \
            or not all(isinstance(x, str) for x in labels):
        raise TypeError("text field is not a string")
    out = []
    if str(p.get("anchor", "")).strip() not in _paragraph_lines(markdown):
        out.append("anchor is not a whole paragraph line of the article")
    if not str(p.get("alt") or "").strip():
        out.append("alt is empty")
    if not str(p.get("caption") or "").strip():
        out.append("caption is empty")
    lower = markdown.lower()
    title = str(p.get("title") or "")
    if not title.strip() or len(title) > MAX_PIC_TITLE:
        out.append(f"title must be 1 to {MAX_PIC_TITLE} characters")
    elif title.strip().lower() not in lower:
        out.append(f'title "{title}" is not in the article')
    if any(n < 2 or n > 8 for n in counts):
        out.append("needs 2 to 8 items")
    for label in labels:
        label = str(label)
        if len(label) > MAX_LABEL:
            out.append(f'label "{label[:20]}..." is longer than {MAX_LABEL} characters')
        elif not label.strip() or label.strip().lower() not in lower:
            out.append(f'label "{label}" is not in the article')
    out += [f'icon "{i}" is not allowed' for i in icons if i not in ICON_NAMES]
    if p["type"] == "compare":
        for name in (p["left"]["name"], p["right"]["name"]):
            if len(name) > MAX_COMPARE_NAME:
                out.append(f'compare name "{name[:20]}..." is longer than {MAX_COMPARE_NAME} characters')
        for pt in [*p["left"]["points"], *p["right"]["points"]]:
            if len(pt) > MAX_COMPARE_POINT:
                out.append(f'compare point "{pt[:20]}..." is longer than {MAX_COMPARE_POINT} characters')
    if p["type"] == "icons":
        for it in p["items"]:
            lines = wrap_words(str(it["label"]), ICON_LINE)
            if len(lines) > 2 or any(len(x) > ICON_LINE for x in lines):
                out.append(f'icon label "{it["label"]}" needs more than two lines')
    unit = str(p.get("unit") or "").strip() if p["type"] in ("bars", "ranges") else ""
    if len(unit) > MAX_UNIT:
        out.append(f"unit is longer than {MAX_UNIT} characters")
        return out
    if unit:
        with_unit = [i["value"] for i in p["items"]] if p["type"] == "bars" else [i["high"] for i in p["items"]]
        plain = [i["low"] for i in p["items"]] if p["type"] == "ranges" else []
        out += [f'number {n} with "{unit}" is not in the article' for n in with_unit if not _is_number(n) or not _has_number(markdown, n, unit)]
        out += [f"number {n} is not in the article" for n in plain if not _is_number(n) or not _has_number(markdown, n)]
        return out
    out += [f"number {n} is not in the article" for n in numbers if not _is_number(n) or not _has_number(markdown, n)]
    return out


# ---------- the article rules ----------

def _prose(markdown: str) -> str:
    """The markdown without fenced code blocks."""
    out, in_fence = [], False
    for line in markdown.split("\n"):
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def _words(prose: str) -> list[str]:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", prose)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return WORD.findall(URL.sub(" ", text))


def _host(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower()
    except ValueError:
        return ""


def _nerdit(url: str) -> bool:
    h = _host(url)
    return h == "nerdit.in" or h.endswith(".nerdit.in")


def _sources_section(prose: str) -> str | None:
    m = re.search(r"^##\s+Sources\s*$", prose, re.M | re.I)
    if not m:
        return None
    rest = prose[m.end():]
    nxt = re.search(r"^##\s", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def server_sources(rows) -> list[dict]:
    """The research rows import-pack keeps (articleFunctions.ts): the first 50, url cut to 500 and quote to 1000
    characters, then only rows that still have both. make_pack writes these; only these back numbers on the server."""
    out = []
    for r in (rows if isinstance(rows, list) else [])[:50]:
        r = r if isinstance(r, dict) else {}
        s = {"url": str(r.get("url") or "")[:500], "quote": str(r.get("quote") or "")[:1000]}
        if s["url"] and s["quote"]:
            out.append(s)
    return out


def _mcp_token() -> str:
    try:
        return endpoint()[1]
    except BriefError:
        return ""


def course_fact_text(course: dict) -> str:
    lines = []
    if course.get("lessonTitles"):
        lines.append(f"{len(course['lessonTitles'])} lessons")
    if course.get("duration"):
        lines.append(f"duration {course['duration']}")
    return "\n".join(lines)


def problems(article: dict, brief: dict, research: list | None = None) -> list[str]:
    """Each problem as `<rule>: <detail>`; empty when the draft may be packed."""
    out: list[str] = []
    title = str(article.get("title") or "").strip()
    description = str(article.get("description") or "").strip()
    markdown = str(article.get("markdown") or "")
    keyword = str(brief.get("keyword") or "").strip()
    course = brief.get("course") or {}
    prose = _prose(markdown)

    if not TITLE[0] <= len(title) <= TITLE[1]:
        out.append(f"title: {len(title)} characters (needs {TITLE[0]}-{TITLE[1]})")
    if keyword and keyword.lower() not in title.lower():
        out.append(f'title: does not contain the keyword "{keyword}"')
    if not DESCRIPTION[0] <= len(description) <= DESCRIPTION[1]:
        out.append(f"description: {len(description)} characters (needs {DESCRIPTION[0]}-{DESCRIPTION[1]})")

    words = _words(prose)
    if not WORDS[0] <= len(words) <= WORDS[1]:
        out.append(f"words: {len(words)} words of prose (needs {WORDS[0]}-{WORDS[1]}, code not counted)")
    if re.search(r"^#\s", prose, re.M):
        out.append("h1: remove the '# ' heading (the page title is the H1); use '## '")
    h2 = len(re.findall(r"^##\s", prose, re.M))
    if h2 < MIN_H2:
        out.append(f"h2: {h2} '## ' headings (needs at least {MIN_H2})")
    first = " ".join(w.lower() for w in words[:100])
    kw = " ".join(w.lower() for w in WORD.findall(keyword))
    if kw and f" {kw} " not in f" {first} ":
        out.append(f'keyword: "{keyword}" is not in the first 100 words')

    links = [u.rstrip(".,;:") for u in LINK_URL.findall(prose)]
    nerdit = [u for u in links if _nerdit(u)]
    if len(nerdit) < MIN_NERDIT_LINKS:
        out.append(f"links: {len(nerdit)} links to nerdit.in (needs at least {MIN_NERDIT_LINKS})")
    if course.get("url") and course["url"] not in links:
        out.append(f"links: the course page {course['url']} is not linked")

    tags = article.get("tags")
    if not isinstance(tags, list) or not TAGS[0] <= len([t for t in tags if str(t).strip()]) <= TAGS[1]:
        out.append(f"tags: needs {TAGS[0]}-{TAGS[1]} tags")

    for text, label in [(title, "title"), (description, "description"), (prose, "markdown")]:
        out += [f"slop: {e}" for e in slop_errors(text, label)]

    pictures = article.get("pictures")
    pictures = pictures if isinstance(pictures, list) else []
    if not PICTURES[0] <= len(pictures) <= PICTURES[1]:
        out.append(f"pictures: {len(pictures)} pictures (needs {PICTURES[0]} or {PICTURES[1]})")
    for i, p in enumerate(pictures, 1):
        out += [f"picture {i}: {e}" for e in picture_problems(p, markdown)]
    # Charts by kind (cloud writer design 2026-12-01 §6.6): pay needs a chart, a roadmap needs its steps.
    kinds_drawn = {p.get("type") for p in pictures if isinstance(p, dict)}
    kind = (brief.get("topic") or {}).get("kind")
    if kind == "salary and skills guide" and not kinds_drawn & {"bars", "ranges"}:
        out.append("pictures: a salary and skills guide needs a bars or ranges chart")
    if kind == "career roadmap" and "steps" not in kinds_drawn:
        out.append("pictures: a career roadmap needs a steps picture")

    # Fact numbers: title, description, body and picture alt / caption (the server checks the text with pictures in).
    extra = [str(p.get(k) or "") for p in pictures if isinstance(p, dict) for k in ("alt", "caption")]
    checked = "\n".join([title, description, markdown, *extra])
    facts = fact_numbers(checked)
    if any(unit in ("money", "percent") for _, _, unit in facts):
        section = _sources_section(prose)
        outside = {u for u in LINK_URL.findall(section or "") if not _nerdit(u)}
        if len(outside) < MIN_SOURCE_LINKS:
            out.append(f"sources: money or % figures need a '## Sources' section with at least {MIN_SOURCE_LINKS} outside links")
    quotes = [s["quote"] for s in server_sources(research or [])]
    allowed = [*quotes, *[str(f) for f in brief.get("facts") or []], course_fact_text(course)]
    out += [f'fact: "{s}" is in no research quote or facts line (add its source to research.json or remove it)'
            for s in unsourced(checked, allowed)]
    # Research is untrusted web text in Codex's prompt: never let a draft carry the MCP token onto a public page.
    token = _mcp_token()
    if len(token) >= 8 and token in json.dumps(article, ensure_ascii=False):
        out.append("secret: the draft contains the nerdit MCP token; delete this draft and write it again")
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("article")
    ap.add_argument("--brief", required=True)
    ap.add_argument("--research")
    a = ap.parse_args(argv)
    try:
        article = json.loads(Path(a.article).read_text(encoding="utf-8"))
        brief = json.loads(Path(a.brief).read_text(encoding="utf-8"))
        research = json.loads(Path(a.research).read_text(encoding="utf-8")) if a.research else []
    except (OSError, ValueError) as e:
        say(f"PROBLEM input: {e}")
        return 1
    found = problems(article, brief, research)
    for p in found:
        say(f"PROBLEM {p}")
    if not found:
        say("OK")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
