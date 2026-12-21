"""Story-video plan (v3): scaffold from a course, then check it.

    python storyplan.py scaffold --images-dir <images> --course <course.json>   # writes <images>/video/plan.json
    python storyplan.py check --images-dir <images>

A plan is an intro card, 4-12 scenes and a recap card. The video explains with visuals, not
characters and not quizzes. A scene is one of:

  vector  - an animated SVG written for this video (process, tree, bar/line chart, comparison),
            saved as <images>/video/vectors/<file>.svg, drawn with the lesson CSS tokens and
            animated with the lesson's na-* classes in step with the narration;
  diagram - one of the lesson's own SVG figures, by its data-nerdit-img id;
  broll   - a short real-world stock clip (Pexels) found by `query`, fetched by broll.py;
  table   - the section's own table (`table`: 1 = its first), redrawn row by row, with
            `highlight` ["row:E2", "col:branch"] ringed in the order the narration names them;
  code    - the section's own worked example (`code`: 1 = its first): the code typed in line by
            line (`highlight` ["line:3"]), then the output the lesson shows.

A complementing plan ("complement": true, the default since 2026-11-05) adds what the page lacks:
each clip has a `clips` entry (objective, what it adds, format), each scene a `purpose`, at most one
table and one code scene with at most MAX_HIGHLIGHTS highlights, at least COMPLEMENT_MIN_SCENES
scenes and COMPLEMENT_MIN_WORDS words, and no narration that reads the page aloud. An older plan
mirrors its section: the same table and code, at least MIN_TOPIC_SCENES scenes and
MIN_TOPIC_WORDS words (about a minute and a half). It explains first: its first scene after any B-roll is a concept (`vector`
or `diagram`), never the table or code. A section with no clip is listed in `skipTopics` with a reason.

Each scene belongs to one topic: `topic` is the number of the lesson section it explains (the
"2 — ..." heading). build_video.py cuts one short clip per topic, placed at the end of that section,
plus an intro clip and a recap clip; so a topic's first scene must stand on its own.

Each scene has a key-idea panel, key terms that pop in when spoken, optional camera focus
points, and an optional misconception check (myth). Narration is Hinglish, written from the
lesson text; the check refuses invented numbers in narration and in drawn vectors.
"""
import argparse, hashlib, html, json, re, shutil, sys
from pathlib import Path

import lessonparts

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-chapter-generator" / "scripts"))
from titlecase import title_case  # noqa: E402  (the same Title Case as the lesson headings)
import check_media  # noqa: E402  (the lesson's media plan from its concept manifest)
import plan_media  # noqa: E402  (the course media plan: one medium per place)

KINDS = ("vector", "diagram", "broll", "table", "code", "chart")
MIN_SCENES = 4
MAX_TOPIC_SCENES = 8   # one topic clip; a whole course is many clips, so the plan itself has no cap
MIN_TOPIC_SCENES, MIN_TOPIC_WORDS = 3, 180   # about a minute and a half of narration per topic clip
MAX_PART_SCENES = 2                          # tables / code runs the scaffold takes per section
MAX_SENTENCES, MAX_CHARS = 6, 550
MAX_KEY_IDEA, MAX_MYTH_LINE, MAX_POINT = 90, 80, 70
MAX_TERMS, MAX_FOCUS = 4, 4
MAX_BROLL_SHARE = 0.3            # B-roll sets the scene; the vectors do the explaining
# A complementing plan ("complement": true, owner 2026-11-05, supplementary video strategy): the video
# adds what the page lacks instead of mirroring it, so a simple idea may get a short clip.
FORMATS = ("process", "comparison", "story", "case-study", "whiteboard", "hybrid")
MAX_OBJECTIVE, MAX_ADDS, MAX_PURPOSE = 120, 160, 90
COMPLEMENT_MIN_SCENES, COMPLEMENT_MIN_WORDS = 2, 90   # about a minute
MAX_HIGHLIGHTS = 2      # a code or table scene points at the idea; the page's code walk explains each line
READ_ALOUD_WORDS = 8    # this many page words in a row in the narration is reading the page aloud
MAX_COMPLEMENT_WORDS = 340   # about 150 s: a longer idea is cut to its core, never crammed into one clip
MAX_QUESTION = 90            # the "Now practise" question that checks the clip's idea
DECISIONS = ("keep", "revise", "create")   # revising a course that already has a video (plan.previous)
CODE_WORD = re.compile(r"[\w./<>:-]+")
# A clip opens with the learner's question or problem, never an announcement of itself.
GENERIC_OPENER = re.compile(r"^\W*(?:in this video|this video|today we(?:'ll| will)|let's learn|"
                            r"आज हम|इस (?:video|वीडियो) में)", re.I)
ENGLISH_WORD = re.compile(r"[A-Za-z][A-Za-z']*")
MIN_VECTOR_ASPECT, MAX_VECTOR_ASPECT = 1.15, 1.55   # the picture box is 4:3
SENTENCE_END = re.compile(r"[.!?।]+(?=\s|$)")   # not the point in 0.25
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
LATIN = re.compile(r"[A-Za-z]")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
MIN_ENGLISH = 0.3   # Hinglish: natural Hindi grammar and verbs, English technical terms and key nouns
# English floor by plan language. Owner, 2026-10-27: "hi" (Hinglish, the Hindi Chirp 3 HD voice)
# is the default; "en-IN" (mostly English, an Indian-English voice) stays available.
ENGLISH_FLOOR = {"hi": MIN_ENGLISH, "en-IN": 0.8}
DEFAULT_LANGUAGE = "hi"
# Owner, 2026-11-04: male, slower for beginners. Owner, 2026-12-21 (hard rule, new plans only): the voice reads
# every word in Devanagari ("spelling": "devanagari"), English words respelled from
# nerdit-presenter-shorts/scripts/pronunciation-hi.json, so the Hindi voice keeps one Indian accent.
DEFAULT_VOICE = {"engine": "google", "name": "hi-IN-Chirp3-HD-Achird", "rate": 0.9, "spelling": "devanagari"}
VOICE_PREFIX = "hi-IN-Chirp3-HD-"
FIGURE = re.compile(r'<div[^>]*data-nerdit-img="([^"]+)"[^>]*>\s*(<svg\b.*?</svg>)', re.S)
ARIA = re.compile(r'aria-label="([^"]*)"')
SVG_TEXT = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S)
FACT_TOKEN = re.compile(r"\d+(?:[.,:/-]\d+)*|\b[A-Z][A-Za-z0-9_]*")
ANIM_ROOT = re.compile(r'\bclass="[^"]*\bnerdit-anim\b')
ANIM_PART = re.compile(r'\bclass="[^"]*\bna-(?:show|slide|draw|open|pulse)\b')
OWN_MOTION = re.compile(r"<(?:style|script|animate\w*|set|image|foreignObject)\b", re.I)
# A colour, not an id reference: url(#aab11-arrow) and href="#ab12" name an element, and a
# colour is never followed by a letter, digit, _ or - (a marker id such as aab11-arrow is).
HEX = re.compile(r'(?<!&)(?<!url\()(?<!href=")#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})(?![\w-])')
TOPIC_HEADING = re.compile(r"<h2[^>]*>\s*(\d+)\s*[—–-]\s*(.*?)</h2>", re.S)
EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]")
# A topic clip plays on its own, so its first scene cannot lean on another clip.
BACK_REFERENCE = re.compile(r"पिछले|पहले देखा|जैसा हमने देखा|ऊपर देखा|\b(?:earlier|previous(?:ly)?|as we saw|last part)\b", re.I)


def load_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def course_lessons(course_path: Path) -> list[dict]:
    data = load_json(course_path)
    course = data.get("course", data)
    lessons = []
    for chapter in course.get("chapters", []) or [course]:
        lessons += chapter.get("lessons", [])
    return lessons


_SUP = str.maketrans("0123456789+-−=()nibT", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱᵇᵀ")
_SUB = str.maketrans("0123456789+-−=()aeijknox", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑᵢⱼₖₙₒₓ")
_MARK = re.compile(r"<(sup|sub)\b[^>]*>(.*?)</\1>", re.S | re.I)


def marks(markup: str) -> str:
    """<sup>/<sub> as their characters ("2<sup>3</sup>" -> "2³", "a<sub>21</sub>" -> "a₂₁"), so stripping tags never
    turns 2³ into 23; text with no such characters falls back to ^ / _ ("x<sub>new</sub>" -> "x_new")."""
    def one(m: re.Match) -> str:
        sup = m.group(1).lower() == "sup"
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        table = _SUP if sup else _SUB
        if text and all(c in "".join(chr(k) for k in table) for c in text):
            return text.translate(table)
        mark = "^" if sup else "_"
        return f"{mark}({text})" if " " in text else f"{mark}{text}"
    return _MARK.sub(one, markup or "")


def plain(markup: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", marks(markup)))


def lesson_texts(course_path: Path) -> dict:
    """Plain text of each lesson, by lesson id, for the number and fact checks."""
    return {l.get("id", ""): plain(l.get("content") or l.get("html") or "") for l in course_lessons(course_path)}


def lesson_topics(course_path: Path) -> dict:
    """{lessonId: {topic number: heading text}} from each lesson's numbered sections ("2 — Title")."""
    out = {}
    for lesson in course_lessons(course_path):
        out[lesson.get("id", "")] = {int(n): " ".join(EMOJI.sub("", plain(h)).split())
                                     for n, h in TOPIC_HEADING.findall(lesson.get("content") or "")}
    return out


def lesson_parts(course_path: Path) -> dict:
    """{lessonId: {topic: {"heading", "tables", "runs", "terms"}}} from each numbered section."""
    out = {}
    for lesson in course_lessons(course_path):
        content = lesson.get("content") or ""
        out[lesson.get("id", "")] = {n: lessonparts.section_parts(content, n)
                                     for n in lessonparts.numbered_topics(content)}
    return out


TRYIT = re.compile(r'class="nerdit-(?:predict|fillblank|tryit)\b')
MAX_TRYIT = 60   # chars of the card's "Try It:" line


def lesson_practice(course_path: Path) -> dict:
    """{lessonId: {"tryits": {topic: count}, "starter": name or None, "tasks": n}} for the
    "Now practise" card: each section's Try It blocks, and the chapter's starter (the notebook
    first) with its number of practice tasks (practice files plan §5b)."""
    from practice_files import practice_tasks, read_spec
    out = {}
    for lesson in course_lessons(course_path):
        content = lesson.get("content") or ""
        tryits = {}
        for n in lessonparts.numbered_topics(content):
            found = lessonparts.section_html(content, n)
            tryits[n] = len(TRYIT.findall(found[1])) if found else 0
        try:
            spec = read_spec(content) or {}
        except ValueError:
            spec = {}
        starters = [f["name"] for f in spec.get("files", []) if "practice" in (f.get("from") or {})]
        starters.sort(key=lambda name: not name.endswith(".ipynb"))
        out[lesson.get("id", "")] = {"tryits": tryits, "starter": starters[0] if starters else None,
                                     "tasks": len(practice_tasks(content)) if starters else 0}
    return out


def check_practise(plan: dict, practice: dict, covered: set) -> list[str]:
    """Every topic clip ends with a "Now practise" card naming a Try It its section has and,
    when the chapter has a starter, a task that exists in it."""
    errors = []
    entries = {(e.get("lessonId"), e.get("topic")): e for e in plan.get("practise") or []}
    for lid, topic in sorted(covered, key=lambda k: (str(k[0]), k[1] if isinstance(k[1], int) else 0)):
        info = practice.get(lid)
        if info is None:
            continue
        entry = entries.get((lid, topic))
        if entry is None:
            errors.append(f"{lid} section {topic}: no practise card; add a practise entry naming its Try It")
            continue
        tag = f"practise {lid} section {topic}"
        _limit(tag, "tryIt", entry.get("tryIt"), MAX_TRYIT, errors)
        if not info["tryits"].get(topic):
            errors.append(f"{tag}: the section has no Try It for the card to name")
        task = entry.get("task")
        if info["starter"]:
            if not isinstance(task, int) or isinstance(task, bool) or not 1 <= task <= info["tasks"]:
                errors.append(f"{tag}: task {task} — the starter has tasks 1-{info['tasks']}; name the one this "
                              "clip leads to")
        elif task is not None:
            errors.append(f"{tag}: task {task}, but the chapter has no practice starter")
    return errors


def practise_cards(plan: dict, practice: dict) -> dict:
    """{(lessonId, topic): {"tryIt", "pack"}}: the card text, the file name taken from the spec."""
    cards = {}
    for e in plan.get("practise") or []:
        info = practice.get(e.get("lessonId")) or {}
        pack = (f"Pack: {info['starter']}, Task {e['task']}"
                if info.get("starter") and isinstance(e.get("task"), int) else None)
        card = {"tryIt": f"Try It: {e.get('tryIt', '')}", "pack": pack}
        if e.get("question"):
            card["question"] = e["question"]   # a complementing plan's question, shown first
        cards[(e.get("lessonId"), e.get("topic"))] = card
    return cards


def resolve_image(ref: str | None, video_dir: Path) -> Path | None:
    """Locate a chart/visual asset relative to video/, video/charts/, images/, or images/upload/."""
    if not (ref or "").strip():
        return None
    p = Path(ref)
    if p.is_absolute() and p.is_file():
        return p
    for base in (video_dir, video_dir / "charts", video_dir.parent, video_dir.parent / "upload"):
        cand = base / ref
        if cand.is_file():
            return cand
    return None


def lesson_figures(course_path: Path, images_dir: Path | None = None) -> dict:
    """Every SVG figure in the lessons (and the illustrator's diagrams), by figure id."""
    figures = {}
    for lesson in course_lessons(course_path):
        for fid, svg in FIGURE.findall(lesson.get("content") or ""):
            label = (ARIA.search(svg) or [None, ""])[1]
            figures[fid] = {"lessonId": lesson.get("id", ""), "svg": svg, "label": html.unescape(label)}
    if images_dir is not None and (images_dir / "manifest.json").is_file():
        for img in load_json(images_dir / "manifest.json").get("images", []):
            path = images_dir / "upload" / img.get("outputFile", "")
            if img.get("kind") == "diagram" and path.suffix == ".svg" and path.is_file():
                figures[img["id"]] = {"lessonId": img["lessonId"], "svg": path.read_text(encoding="utf-8-sig"),
                                      "label": img.get("alt", "")}
    return figures


RASTER_FIGURE = re.compile(
    r'<div[^>]*data-nerdit-img="([^"]+)"[^>]*>.*?<img\b[^>]*src="([^"]+)"[^>]*>', re.S | re.I)


def lesson_chart_images(course_path: Path, images_dir: Path | None = None) -> dict:
    """Raster chart/figure images referenced by data-nerdit-img in lessons, resolved to local paths."""
    out = {}
    if images_dir is None:
        return out
    for lesson in course_lessons(course_path):
        for fid, src in RASTER_FIGURE.findall(lesson.get("content") or ""):
            path = resolve_image(src, images_dir / "video")
            if path:
                out[fid] = {"lessonId": lesson.get("id", ""), "path": path}
    return out


def check_vector(svg: str, source: str) -> list[str]:
    """A video vector: 4:3-ish, animated with the lesson classes, tokens only, facts from the lesson."""
    m = re.match(r"\s*<svg\b([^>]*)>", svg, re.S)
    if not m:
        return ["not an <svg> element"]
    attrs, errors = m.group(1), []
    vb = re.search(r'viewBox="\s*[-\d.]+[\s,]+[-\d.]+[\s,]+([\d.]+)[\s,]+([\d.]+)', attrs)
    if not vb:
        errors.append("svg has no viewBox")
    else:
        ratio = float(vb.group(1)) / float(vb.group(2))
        if not MIN_VECTOR_ASPECT <= ratio <= MAX_VECTOR_ASPECT:
            errors.append(f"viewBox is {ratio:.2f}:1; the video box is 4:3, so keep it between "
                          f"{MIN_VECTOR_ASPECT} and {MAX_VECTOR_ASPECT} (e.g. 480 x 360)")
    if not ANIM_ROOT.search(attrs):
        errors.append('svg needs class="nerdit-anim": a video vector builds up while it is explained')
    if not ANIM_PART.search(svg):
        errors.append("svg has no moving part (class na-show/na-slide/na-draw/na-open/na-pulse with --d delays)")
    if OWN_MOTION.search(svg):
        errors.append("svg carries <style>, <script>, SMIL, <image> or <foreignObject>; draw with shapes and "
                      "animate with the lesson classes")
    if not re.search(r'\brole="img"', attrs) or not re.search(r'\baria-label="[^"]+"', attrs):
        errors.append('svg needs role="img" and an aria-label')
    if re.search(r'\b(?:width|height)="', attrs):
        errors.append("svg must not set width/height (viewBox only)")
    if HEX.search(svg):
        errors.append("hex colour in svg; use var(--token)")
    drawn = " ".join(plain(t) for t in SVG_TEXT.findall(svg))
    invented = sorted({t for t in FACT_TOKEN.findall(drawn) if t not in source})
    if invented:
        errors.append(f"draws numbers or names the lesson does not contain: {', '.join(invented[:6])}")
    return errors


def scaffold(images_dir: Path, course_path: Path, previous: Path | None = None,
             media_plan: dict | None = None) -> Path:
    """One clip per numbered section, starting from a concept vector. The writer adds narration,
    key ideas and the vectors. With `previous` (the course's old video plan.json) the plan revises
    that video: each clip lists the old clip's key ideas, and the writer says what the old clip
    taught (`oldVideo`) and whether to keep, revise or create it (`decision`)."""
    plan = scaffold_plan(images_dir, course_path, media_plan)
    if previous is not None:
        old = load_json(Path(previous))
        plan["previous"] = str(Path(previous).resolve())
        for clip in plan["clips"]:
            clip.update(oldKeyIdeas=[s.get("keyIdea", "") for s in old.get("scenes") or []
                                     if (s.get("lessonId"), s.get("topic")) == (clip["lessonId"], clip["topic"])
                                     and s.get("keyIdea")],
                        oldVideo="", decision="")
    return _write_plan(images_dir, plan)


def _write_plan(images_dir: Path, plan: dict) -> Path:
    out = images_dir / "video" / "plan.json"
    (out.parent / "vectors").mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise SystemExit(f"{out} already exists; edit it or delete it first")
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def _plan_skips(media_plan: dict | None, lid: str, topics) -> tuple[set, list[dict]]:
    """(topics that get a clip, skipTopics entries for the rest) under the course media plan; with
    no media plan every topic gets a clip (spec 2026-12-10-media-plan-design.md §5.5)."""
    if media_plan is None:
        return set(topics), []
    planned = plan_media.planned(media_plan, lid)
    keep = {t for t in topics if planned.get(t, "none") == "video"}
    return keep, [{"lessonId": lid, "topic": t, "reason": f"media plan: {planned.get(t, 'none')}"}
                  for t in topics if t not in keep]


def scaffold_plan(images_dir: Path, course_path: Path, media_plan: dict | None = None) -> dict:
    """The scaffolded v3 plan, not yet written. With `media_plan`, only the places it plans as
    video get scenes; every other section is listed in skipTopics with the plan's medium."""
    lessons = course_lessons(course_path)
    data = load_json(course_path)
    title = data.get("title") or data.get("course", {}).get("title", "")
    parts = lesson_parts(course_path)

    def scene(kind: str, lid: str, topic: int, heading: str, **extra) -> dict:
        return {"kind": kind, "lessonId": lid, "topic": topic, "title": heading, **extra, "purpose": "",
                "narration": "", "keyIdea": "", "terms": [], "focus": [], "myth": None}

    scenes, skips = [], []
    for l in lessons:
        lid = l["id"]
        keep, skipped = _plan_skips(media_plan, lid, list(parts.get(lid) or {}) or [1])
        skips += skipped
        if not parts.get(lid):
            if 1 in keep:
                scenes.append(scene("vector", lid, 1, l.get("title", ""), vector=f"{lid}-v1.svg"))
            continue
        for topic, part in parts[lid].items():   # the page already shows its tables and code: no copies
            if topic in keep:
                scenes.append(scene("vector", lid, topic, part["heading"], vector=f"{lid}-t{topic}-concept.svg"))
    figures = [{"id": fid, "lessonId": f["lessonId"], "label": f["label"]}
               for fid, f in lesson_figures(course_path, images_dir).items()]
    clips = [{"lessonId": s["lessonId"], "topic": s["topic"], "objective": "", "pageHas": "", "adds": "",
              "format": ""} for s in scenes]
    plan = {"version": 3, "explain": True, "complement": True, "clips": clips, "course": title, "source": str(Path(course_path).resolve()), "language": DEFAULT_LANGUAGE,
            "voice": dict(DEFAULT_VOICE),
            "intro": {"title": title, "points": [], "narration": ""},
            "scenes": scenes,
            "skipTopics": skips,
            "practise": [{"lessonId": lid, "topic": topic, "tryIt": "", "task": None, "question": ""}
                         for lid, sections in parts.items() for topic in sections
                         if (lid, topic) not in {(k["lessonId"], k["topic"]) for k in skips}],
            "recap": {"points": [], "narration": ""},
            "availableFigures": figures}
    return plan


def merge(images_dir: Path, course_path: Path, lessons_dir: Path) -> Path:
    """plan.json from the lessons' own video parts (<id>.video.json, written by each lesson writer):
    the scaffold, with every lesson's scenes, Try It cards and skipped topics replaced by its part,
    and its vectors copied from <lessons_dir>/video-vectors. Intro and recap stay for the skill to
    write. Nothing is written when a part is missing, stale (its lesson HTML changed since) or
    reuses another lesson's vector name. The hash is of <lessons_dir>/<id>.html, the bytes the
    writer hashed: the assembler normalises the HTML it puts in the course JSON."""
    out = images_dir / "video" / "plan.json"
    if out.exists():
        raise SystemExit(f"{out} already exists; edit it or delete it first")
    plan = scaffold_plan(images_dir, course_path)
    lessons_dir, errors, scenes, skips, vectors, owner = Path(lessons_dir), [], [], [], [], {}
    clips, flags = [], []
    cards = {(c["lessonId"], c["topic"]): c for c in plan["practise"]}
    for lesson in course_lessons(course_path):
        lid = lesson.get("id", "")
        path = lessons_dir / f"{lid}.video.json"
        if not path.is_file():
            errors.append(f"{lid}: no {path.name}; its writer did not write the lesson's video part")
            continue
        part = load_json(path)
        html_file = lessons_dir / f"{lid}.html"
        if not html_file.is_file() or part.get("htmlSha256") != html_sha256(html_file.read_text(encoding="utf-8")):
            errors.append(f"{lid}: the lesson changed after its video part was written; rewrite it")
        for s in part.get("scenes") or []:
            name = s.get("vector")
            if name:
                if name in owner and owner[name] != lid:
                    errors.append(f"{lid}: vector {name} is also used by {owner[name]}; names are unique per course")
                owner[name] = lid
                vectors.append(lessons_dir / "video-vectors" / name)
        scenes += part.get("scenes") or []
        clips += [dict(c, lessonId=lid) for c in part.get("clips") or []]
        skips += [dict(k, lessonId=lid) for k in part.get("skipTopics") or []]
        for card in part.get("practise") or []:
            if (lid, card.get("topic")) in cards:
                cards[(lid, card["topic"])].update(tryIt=card.get("tryIt", ""), task=card.get("task"),
                                                   question=card.get("question", ""))
        flags += [dict(f, lessonId=lid) for f in part.get("reviewFlags") or []]
    if errors:
        raise SystemExit("\n".join(errors))
    plan.update(scenes=scenes, skipTopics=skips, clips=clips, reviewFlags=flags)
    path = _write_plan(images_dir, plan)
    for svg in vectors:
        if svg.is_file():
            shutil.copy(svg, path.parent / "vectors" / svg.name)
    return path


def narrated_parts(plan: dict):
    """(tag, lessonId or None, narration) for every narration in the plan, in speaking order."""
    yield "intro", None, (plan.get("intro") or {}).get("narration", "")
    for n, s in enumerate(plan.get("scenes") or [], 1):
        lid = s.get("lessonId")
        yield f"scene {n}", lid, s.get("narration", "")
        if s.get("myth"):
            yield f"scene {n} myth", lid, s["myth"].get("narration", "")
    yield "recap", None, (plan.get("recap") or {}).get("narration", "")


def english_share(text: str) -> float:
    """Share of words written in English (Latin script) among English and Hindi words."""
    words = text.split()
    latin = sum(1 for w in words if LATIN.search(w))
    hindi = sum(1 for w in words if DEVANAGARI.search(w) and not LATIN.search(w))
    return latin / (latin + hindi) if latin + hindi else 0.0


# Owner 2026-11-27: maths and explanation words are said in English (add, subtract, multiply, equals, double, power,
# square, sum, difference, reverse), never in Hindi. A word starting with one of these stems is refused.
HINDI_MATHS = ("जोड़", "जोड", "घटा", "गुणा", "गुना", "भाग", "बराबर", "दोगुन", "दुगुन", "घात", "वर्ग", "योग", "अंतर", "उलट")


def hindi_maths_words(text: str) -> list[str]:
    return sorted({w for w in re.findall(r"[ऀ-ॿ]+", text or "") if w.startswith(HINDI_MATHS)})


def _check_text(tag: str, text: str, errors: list, floor: float = MIN_ENGLISH) -> bool:
    text = (text or "").strip()
    if not text:
        errors.append(f"{tag}: narration is empty")
        return False
    sentences = [p for p in SENTENCE_END.split(text) if p.strip()]
    if len(sentences) > MAX_SENTENCES or len(text) > MAX_CHARS:
        errors.append(f"{tag}: narration too long ({len(sentences)} sentences, {len(text)} chars); "
                      f"keep to {MAX_SENTENCES} sentences and {MAX_CHARS} chars")
    share = english_share(text)
    if share < floor:
        errors.append(f"{tag}: narration is {share:.0%} English words; say the technical terms and key nouns "
                      f"in English (at least {floor:.0%})")
    hindi = hindi_maths_words(text)
    if hindi:
        errors.append(f"{tag}: say maths words in English, not Hindi: {', '.join(hindi)} "
                      f"(add, subtract, multiply, equals, double, power, square, sum, reverse)")
    return True


def _limit(tag: str, field: str, value: str, most: int, errors: list) -> None:
    value = (value or "").strip()
    if not value:
        errors.append(f"{tag}: {field} is empty")
    elif len(value) > most:
        errors.append(f"{tag}: {field} is {len(value)} chars; keep to {most} so it fits the screen")


def check_topics(scenes: list[dict], topics: dict | None) -> list[str]:
    """Every scene names its lesson section; one topic's scenes sit together; each clip stands alone."""
    errors, done, last = [], set(), None
    for n, s in enumerate(scenes, 1):
        tag, topic = f"scene {n}", s.get("topic")
        if not isinstance(topic, int) or isinstance(topic, bool) or topic < 1:
            errors.append(f"{tag}: topic must be the number of the lesson section it explains (1, 2, ...)")
            continue
        known = (topics or {}).get(s.get("lessonId"))
        if known and topic not in known:
            errors.append(f"{tag}: lesson {s.get('lessonId')} has no section {topic} "
                          f"(sections: {', '.join(map(str, known))})")
        key = (s.get("lessonId"), topic)
        if key != last:
            if key in done:
                errors.append(f"{tag}: keep the scenes of {key[0]} topic {topic} together; it starts earlier")
            elif BACK_REFERENCE.search(s.get("narration") or ""):
                errors.append(f"{tag}: first scene of a topic clip refers back to another clip; "
                              "each clip plays on its own")
            done.add(key)
            last = key
    return errors


def part_of(s: dict, parts: dict | None) -> dict | None:
    """The lesson table or code run a table/code scene shows, or None."""
    section = ((parts or {}).get(s.get("lessonId")) or {}).get(s.get("topic"))
    n, pool = (s.get("table"), "tables") if s.get("kind") == "table" else (s.get("code"), "runs")
    if not section or not isinstance(n, int) or not 1 <= n <= len(section[pool]):
        return None
    return section[pool][n - 1]


def check_coverage(plan: dict, parts: dict) -> list[str]:
    """Every section covered (or skipped with a reason), with enough scenes and narration and all
    its key terms spoken; an older (mirroring) plan must also show the section's own table or code."""
    errors = []
    complement = bool(plan.get("complement"))
    min_scenes = COMPLEMENT_MIN_SCENES if complement else MIN_TOPIC_SCENES
    min_words = COMPLEMENT_MIN_WORDS if complement else MIN_TOPIC_WORDS
    skipped = {(k.get("lessonId"), k.get("topic")) for k in plan.get("skipTopics") or []
               if (k.get("reason") or "").strip()}
    by_topic = {}
    for s in plan.get("scenes") or []:
        by_topic.setdefault((s.get("lessonId"), s.get("topic")), []).append(s)
    for lid, sections in parts.items():
        for topic, part in sections.items():
            tag = f"{lid} section {topic} ({part['heading']})"
            scenes = by_topic.get((lid, topic), [])
            if not scenes:
                if (lid, topic) not in skipped:
                    errors.append(f"{tag}: no clip; add scenes or list it in skipTopics with a reason")
                continue
            words = " ".join((s.get("narration") or "") + " " + ((s.get("myth") or {}).get("narration") or "")
                             for s in scenes)
            steps = len(scenes) + sum(1 for s in scenes if s.get("myth"))   # a myth is the "mistake" step
            if steps < min_scenes:
                errors.append(f"{tag}: {len(scenes)} scene(s); explain it in at least {min_scenes} steps "
                              "(the idea, how it works or where it is used; a myth counts as one)")
            if len(scenes) > MAX_TOPIC_SCENES:
                errors.append(f"{tag}: {len(scenes)} scenes; one clip uses at most {MAX_TOPIC_SCENES}")
            if len(words.split()) < min_words:
                errors.append(f"{tag}: {len(words.split())} words of narration; give at least {min_words}, "
                              "or list the topic in skipTopics when the page already makes it clear")
            first = next((s for s in scenes if s.get("kind") != "broll"), None)
            if first is not None and first.get("kind") not in ("vector", "diagram"):
                errors.append(f"{tag}: opens with a {first.get('kind')} scene; explain the idea first with a "
                              "vector or diagram scene, then the case study's table or code")
            if (not complement and (part["tables"] or part["runs"])
                    and not any(s.get("kind") in ("table", "code") for s in scenes)):
                errors.append(f"{tag}: show the section's own table or code (a table or code scene)")
            for term in part["terms"]:
                if term.lower() not in words.lower():
                    errors.append(f"{tag}: key term {term!r} from the page is never spoken")
    return errors


DEVANAGARI = re.compile(r"[ऀ-ॿ]")


def _read_aloud(narration: str, page: str) -> str | None:
    """The first READ_ALOUD_WORDS-word run the narration shares with the page, or None.
    Code in backticks is left out: naming a line is not reading the page."""
    said = [w.lower() for w in ENGLISH_WORD.findall(re.sub(r"`[^`]*`", " ", narration or ""))]
    if len(said) < READ_ALOUD_WORDS:
        return None
    words = [w.lower() for w in ENGLISH_WORD.findall(page or "")]
    runs = {tuple(words[i:i + READ_ALOUD_WORDS]) for i in range(len(words) - READ_ALOUD_WORDS + 1)}
    for i in range(len(said) - READ_ALOUD_WORDS + 1):
        if tuple(said[i:i + READ_ALOUD_WORDS]) in runs:
            return " ".join(said[i:i + READ_ALOUD_WORDS])
    return None


def _repeats(question: str, try_it: str) -> bool:
    """The question names the Try It's own example (a code-shaped word such as a/b.txt or show_file)
    or reuses most of its words."""
    def words(text):
        return {w.strip(".:-") for w in CODE_WORD.findall(text.lower())} - {""}
    q, t = words(question), words(try_it)
    shaped = {w for w in q & t if re.search(r"[/._<>:\d]", w)}
    plain = {w for w in q if len(w) > 3}
    return bool(shaped) or (bool(plain) and len(plain & t) / len(plain) >= 0.7)


def complement_errors(plan: dict, parts: dict, texts: dict) -> list[str]:
    """The rules of a complementing plan ("complement": true, owner 2026-11-05): every clip says its
    objective, what it adds beyond the page and its format; every scene says what it teaches; a clip
    shows at most one table and one code scene, each pointing at no more than MAX_HIGHLIGHTS lines or
    rows (the page's code walk explains each line); and no narration reads the page aloud."""
    if not plan.get("complement"):
        return []
    errors = []
    scenes = plan.get("scenes") or []
    clips = {(c.get("lessonId"), c.get("topic")): c for c in plan.get("clips") or []}
    by_topic = {}
    for s in scenes:
        by_topic.setdefault((s.get("lessonId"), s.get("topic")), []).append(s)
    for (lid, topic), group in by_topic.items():
        tag = f"{lid} section {topic}"
        clip = clips.get((lid, topic))
        if clip is None:
            errors.append(f"{tag}: no clips entry; give its objective, what the page already covers (pageHas), "
                          "what the clip adds and its format")
        else:
            _limit(tag, "clip objective", clip.get("objective"), MAX_OBJECTIVE, errors)
            _limit(tag, "clip pageHas", clip.get("pageHas"), MAX_ADDS, errors)
            _limit(tag, "clip adds", clip.get("adds"), MAX_ADDS, errors)
            if clip.get("format") not in FORMATS:
                errors.append(f"{tag}: clip format {clip.get('format')!r}; use one of {', '.join(FORMATS)}")
            if plan.get("previous"):   # revising: say what the old clip taught and what to do with it
                _limit(tag, "clip oldVideo", clip.get("oldVideo"), MAX_ADDS, errors)
                if clip.get("decision") not in DECISIONS:
                    errors.append(f"{tag}: clip decision {clip.get('decision')!r}; use one of {', '.join(DECISIONS)}")
        for kind in ("table", "code"):
            if sum(1 for s in group if s.get("kind") == kind) > 1:
                errors.append(f"{tag}: one {kind} scene per clip; the page already shows them all")
        words = sum(len(((s.get("narration") or "") + " " + ((s.get("myth") or {}).get("narration") or "")).split())
                    for s in group)
        if words > MAX_COMPLEMENT_WORDS:
            errors.append(f"{tag}: {words} words of narration; keep a clip within about 150 s "
                          f"({MAX_COMPLEMENT_WORDS} words): cut it to the one idea the clip adds")
        if GENERIC_OPENER.search(group[0].get("narration") or ""):
            errors.append(f"{tag}: opens with an announcement; open with the learner's question or problem")
    covered = set(by_topic) - {(k.get("lessonId"), k.get("topic")) for k in plan.get("skipTopics") or []}
    objectives = {}
    for key in sorted(covered, key=str):
        objective = " ".join(re.findall(r"\w+", ((clips.get(key) or {}).get("objective") or "").lower()))
        if objective and objective in objectives:
            errors.append(f"{key[0]} section {key[1]}: same objective as {objectives[objective][0]} section "
                          f"{objectives[objective][1]}; a clip must teach something no other clip does")
        objectives.setdefault(objective, key)
    for e in plan.get("practise") or []:
        if (e.get("lessonId"), e.get("topic")) not in covered:
            continue
        tag = f"practise {e.get('lessonId')} section {e.get('topic')}"
        question = (e.get("question") or "").strip()
        _limit(tag, "question", question, MAX_QUESTION, errors)
        if question and not question.endswith("?"):
            errors.append(f"{tag}: question {question!r} must ask something (end with ?): predict, identify, "
                          "explain why, compare or apply the clip's idea")
        if question and _repeats(question, e.get("tryIt") or ""):
            errors.append(f"{tag}: question repeats the page's Try It ({e.get('tryIt')!r}); ask about a new "
                          "small case the clip prepares the learner for")
    for n, s in enumerate(scenes, 1):
        tag = f"scene {n}"
        _limit(tag, "purpose", s.get("purpose"), MAX_PURPOSE, errors)
        if len(SENTENCE_END.findall((s.get("keyIdea") or "").strip())) > 1:
            errors.append(f"{tag}: keyIdea must be one sentence; the panel holds one takeaway")
        if s.get("kind") in ("table", "code") and len(s.get("highlight") or []) > MAX_HIGHLIGHTS:
            errors.append(f"{tag}: {len(s['highlight'])} highlights; point at the idea with at most "
                          f"{MAX_HIGHLIGHTS}, the page's code walk explains each line")
        for text in (s.get("narration"), (s.get("myth") or {}).get("narration")):
            copied = _read_aloud(text, texts.get(s.get("lessonId"), ""))
            if copied:
                errors.append(f'{tag}: narration reads the page aloud ("{copied}"); explain it another way')
    return errors


def screen_text_errors(plan: dict, video_dir: Path) -> list[str]:
    """Owner, 2026-11-03: every word printed on screen is English; only the narration is Hinglish."""
    found = []
    intro, recap = plan.get("intro") or {}, plan.get("recap") or {}
    found += [("intro title", intro.get("title"))] + [("intro point", p) for p in intro.get("points") or []]
    found += [("recap point", p) for p in recap.get("points") or []]
    found += [("editorTitle", plan.get("editorTitle")), ("courseLabel", plan.get("courseLabel"))]
    for n, s in enumerate(plan.get("scenes") or [], 1):
        found += [(f"scene {n}: title", s.get("title")), (f"scene {n}: keyIdea", s.get("keyIdea"))]
        found += [(f"scene {n}: editorTitle", s.get("editorTitle")), (f"scene {n}: visualLabel", s.get("visualLabel"))]
        found += [(f"scene {n}: term", t) for t in s.get("terms") or []]
        found += [(f"scene {n}: point", pt) for pt in s.get("points") or []]
        if isinstance(s.get("code"), str):
            found.append((f"scene {n}: code", s.get("code")))
        myth = s.get("myth") or {}
        found += [(f"scene {n}: myth.wrong", myth.get("wrong")), (f"scene {n}: myth.right", myth.get("right"))]
        svg = Path(video_dir) / "vectors" / str(s.get("vector") or "")
        if s.get("kind") == "vector" and svg.is_file():
            drawn = re.sub(r"<[^>]+>", " ", svg.read_text(encoding="utf-8"))
            found.append((f"scene {n}: vector {s['vector']} text", drawn))
    found += [(f"practise {e.get('lessonId')} topic {e.get('topic')}: {field}", e.get(field))
              for e in plan.get("practise") or [] for field in ("tryIt", "question")]
    return [f"{where}: screen text must be English (Hindi only in the narration): {str(text).strip()[:60]!r}"
            for where, text in found if text and DEVANAGARI.search(str(text))]


def voice_rule_errors(plan: dict) -> list[str]:
    """Owner rule, 2026-12-21, for every plan scaffolded since (voice.spelling "devanagari"): Google Chirp 3 HD
    hi-IN reads the narration with every English word respelled in Devanagari. A word with no spelling would be
    read in Latin letters and switch the accent mid-sentence, so it must be added to pronunciation-hi.json."""
    voice = plan.get("voice") or {}
    if voice.get("spelling") != "devanagari":
        return []                                   # a plan made before the rule keeps its own voice
    errors = []
    if voice.get("engine", "google") == "google" and not str(voice.get("name") or "").startswith(VOICE_PREFIX):
        errors.append(f"voice.name must be a Google Chirp 3 HD Hindi voice ({VOICE_PREFIX}Achird by default), "
                      f"not {voice.get('name')!r}")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-presenter-shorts" / "scripts"))
    from shorts import hi_lexicon, respell   # lazy: shorts imports this module
    lex, missing = hi_lexicon(), set()
    for _tag, _lid, text in narrated_parts(plan):
        missing.update(respell(text or "", lex)[1])
    if missing:
        words = sorted(missing, key=str.lower)
        more = f" and {len(words) - 25} more" if len(words) > 25 else ""
        errors.append("voice: no Devanagari spelling for " + ", ".join(words[:25]) + more +
                      "; add each (lowercase) to nerdit-presenter-shorts/scripts/pronunciation-hi.json, spelled the "
                      "way an Indian teacher says it, so the Hindi voice never reads Latin letters")
    return errors


LONG_CODE = 30   # characters: a longer code span is explained by what it does, never read aloud


def unnamed_parts(plan: dict, video_dir: Path) -> list[str]:
    """The explanation rules of a new plan ("explain": true, owner 2026-11-04):
    - each vector part appears when the narration names it (timeline.part_cues), so every labelled
      part must be named, in drawing order;
    - a code span the narration would read aloud is short (`@app.route("/home")`); a longer line is
      explained by what it does ("the last line prints every path of the endpoint home, sorted")."""
    if not plan.get("explain"):
        return []
    import build_video, timeline, voice   # lazy: both import this module
    errors = []
    for n, s in enumerate(plan.get("scenes", []), 1):
        for text in (s.get("narration", ""), (s.get("myth") or {}).get("narration", "")):
            for span in re.findall(r"`([^`]+)`", text or ""):
                if len(span) > LONG_CODE:
                    errors.append(f"scene {n}: `{span}` is read aloud; say what the line does instead "
                                  f"(code spans up to {LONG_CODE} characters)")
        path = video_dir / "vectors" / s.get("vector", "")
        if s.get("kind") != "vector" or not path.is_file():
            continue
        labels = build_video.svg_parts(path.read_text(encoding="utf-8-sig"))
        if labels and timeline.part_cues(labels, voice.estimate_words(s.get("narration", ""), 60.0), 0.0) is None:
            named = [l for l in labels if l]
            errors.append(f"scene {n}: the narration must name every drawn part, in drawing order: {named}")
    return errors


def check_plan(plan: dict, video_dir: Path, figures: dict | None = None, texts: dict | None = None,
               topics: dict | None = None, parts: dict | None = None,
               practice: dict | None = None) -> list[str]:
    errors = []
    if plan.get("version") != 3:
        return ["plan.version must be 3; delete plan.json and scaffold again"]
    scenes = plan.get("scenes") or []
    if len(scenes) < MIN_SCENES:
        errors.append(f"plan has {len(scenes)} scenes; use at least {MIN_SCENES}")
    engine = (plan.get("voice") or {}).get("engine")
    if engine not in ("google", "edge", "clone"):
        errors.append(f"voice.engine must be 'google', 'edge' or 'clone', not {engine!r}")
    for part, lo, hi in (("intro", 2, 4), ("recap", 3, 5)):
        points = (plan.get(part) or {}).get("points") or []
        if not lo <= len(points) <= hi:
            errors.append(f"{part}: give {lo}-{hi} points, not {len(points)}")
        for p in points:
            _limit(part, "point", p, MAX_POINT, errors)
    errors += screen_text_errors(plan, video_dir)
    errors += voice_rule_errors(plan)
    errors += unnamed_parts(plan, video_dir)
    brolls = sum(1 for s in scenes if s.get("kind") == "broll")
    if scenes and brolls / len(scenes) > MAX_BROLL_SHARE:
        errors.append(f"{brolls} of {len(scenes)} scenes are B-roll; keep B-roll to {MAX_BROLL_SHARE:.0%} "
                      "and explain with vectors")
    all_text = " ".join((texts or {}).values())
    raster_figs = (lesson_chart_images(Path(plan["source"]), video_dir.parent)
                   if plan.get("source") and Path(plan["source"]).is_file() else {})
    seen = set()
    for n, s in enumerate(scenes, 1):
        kind = s.get("kind")
        ref = {"vector": s.get("vector"), "diagram": s.get("figure"), "broll": s.get("query"),
               "chart": s.get("image") or s.get("figure"),
               "table": f"{s.get('lessonId')} section {s.get('topic')} table {s.get('table')}",
               "code": f"{s.get('lessonId')} section {s.get('topic')} code {s.get('code')}"}.get(kind)
        tag = f"scene {n} ({ref or '?'})"
        if "quiz" in s:
            errors.append(f"{tag}: the video has no quizzes; remove quiz")
        if kind == "vector":
            path = video_dir / "vectors" / (ref or "")
            if not ref or not path.is_file():
                errors.append(f"{tag}: write the vector to video/vectors/{ref}")
            else:
                source = (texts or {}).get(s.get("lessonId"), all_text) if texts is not None else None
                for e in check_vector(path.read_text(encoding="utf-8-sig"), source if source is not None else
                                      path.read_text(encoding="utf-8-sig")):
                    errors.append(f"{tag}: {e}")
        elif kind == "diagram":
            if figures is None:
                errors.append(f"{tag}: diagram scenes need the course JSON (plan.source)")
            elif ref not in figures:
                errors.append(f"{tag}: no figure with this id in the lessons or diagrams")
            elif s.get("lessonId") != figures[ref]["lessonId"]:
                errors.append(f"{tag}: lessonId should be {figures[ref]['lessonId']}")
        elif kind == "chart":
            img = resolve_image(s.get("image"), video_dir)
            if s.get("image") and img is None:
                errors.append(f"{tag}: chart image {s.get('image')} not found in video/, charts/, images/, or upload/")
            elif not s.get("image"):
                if figures is None and not raster_figs:
                    errors.append(f"{tag}: chart scenes without 'image' need the course JSON (plan.source)")
                elif ref not in (figures or {}) and ref not in raster_figs:
                    errors.append(f"{tag}: no chart figure {ref!r} in lessons or charts")
        elif kind in ("table", "code"):
            if kind == "code" and isinstance(s.get("code"), str):
                if not s["code"].strip():
                    errors.append(f"{tag}: code snippet is empty")
                else:
                    errors += [f"{tag}: {e}" for e in lessonparts.highlight_problems("code", {"code": s["code"]}, s.get("highlight"))]
            elif parts is None:
                errors.append(f"{tag}: {kind} scenes need the course JSON (plan.source)")
            else:
                part = part_of(s, parts)
                if part is None:
                    errors.append(f"{tag}: the section has no {kind} {s.get(kind)!r}; count from 1 in page order")
                else:
                    errors += [f"{tag}: {e}" for e in lessonparts.highlight_problems(kind, part, s.get("highlight"))]
        elif kind == "broll":
            if not (ref or "").strip():
                errors.append(f"{tag}: broll needs a search query (2-5 plain English words)")
            if s.get("focus"):
                errors.append(f"{tag}: B-roll has no camera focus points")
        else:
            errors.append(f"{tag}: kind must be one of {', '.join(KINDS)}")
        if kind != "code" and s.get("code") is not None:
            if isinstance(s["code"], int) and not isinstance(s["code"], bool):
                if parts is None:
                    errors.append(f"{tag}: code index {s['code']} needs the course JSON (plan.source)")
                else:
                    run = part_of({**s, "kind": "code"}, parts)
                    if run is None:
                        errors.append(f"{tag}: the section has no code {s['code']!r}; count from 1 in page order")
                    else:
                        errors += [f"{tag}: {e}" for e in lessonparts.highlight_problems("code", run, s.get("highlight"))]
            elif isinstance(s["code"], str):
                if not s["code"].strip():
                    errors.append(f"{tag}: code snippet is empty")
                elif kind != "table":
                    errors += [f"{tag}: {e}" for e in lessonparts.highlight_problems("code", {"code": s["code"]}, s.get("highlight"))]
            else:
                errors.append(f"{tag}: code must be a snippet string or 1-based section code index")
        if s.get("codeSteps") is not None:
            code_txt = s.get("code") if isinstance(s.get("code"), str) else (
                (part_of({**s, "kind": "code"}, parts) or {}).get("code", "") if parts and isinstance(s.get("code"), int) else "")
            n_lines = len(code_txt.split("\n")) if code_txt else 0
            for step in s.get("codeSteps") or []:
                lines = step.get("lines") if isinstance(step, dict) else ([step] if isinstance(step, int) else [])
                if not lines:
                    errors.append(f"{tag}: codeSteps entry needs 'lines' list")
                elif n_lines and any(not isinstance(ln, int) or not 1 <= ln <= n_lines for ln in lines):
                    errors.append(f"{tag}: codeSteps line out of range (1..{n_lines})")
                if isinstance(step, dict) and step.get("at") and step["at"].lower() not in (s.get("narration") or "").lower():
                    errors.append(f"{tag}: codeSteps 'at' {step['at']!r} is never spoken in the narration")
        if ref in seen:
            errors.append(f"{tag}: visual used twice")
        seen.add(ref)
        if not (s.get("title") or "").strip():
            errors.append(f"{tag}: title is empty")
        _limit(tag, "keyIdea", s.get("keyIdea"), MAX_KEY_IDEA, errors)
        lowered = (s.get("narration") or "").lower()
        terms = s.get("terms") or []
        if len(terms) > MAX_TERMS:
            errors.append(f"{tag}: at most {MAX_TERMS} terms")
        for term in terms:
            if term.lower() not in lowered:
                errors.append(f"{tag}: term {term!r} is never spoken in the narration")
        focus = s.get("focus") or []
        if len(focus) > MAX_FOCUS:
            errors.append(f"{tag}: at most {MAX_FOCUS} focus points")
        for f in focus:
            if not (0 <= f.get("x", -1) <= 1 and 0 <= f.get("y", -1) <= 1):
                errors.append(f"{tag}: focus x and y must be between 0 and 1")
            if not 1 <= f.get("zoom", 1) <= 2.5:
                errors.append(f"{tag}: focus zoom must be between 1 and 2.5")
            if f.get("at") and f["at"].lower() not in lowered:
                errors.append(f"{tag}: focus 'at' {f['at']!r} is never spoken in the narration")
        myth = s.get("myth")
        if myth:
            _limit(tag, "myth.wrong", myth.get("wrong"), MAX_MYTH_LINE, errors)
            _limit(tag, "myth.right", myth.get("right"), MAX_MYTH_LINE, errors)
        say = s.get("say")
        if say is not None:
            if LATIN.search(say):
                errors.append(f"{tag}: say must be all Devanagari (write English terms as डेटा, मॉडल)")
            if NUMBER.findall(say) != NUMBER.findall(s.get("narration") or ""):
                errors.append(f"{tag}: say and narration must carry the same numbers")
    errors += check_topics(scenes, topics)
    if parts is not None:
        errors += check_coverage(plan, parts)
    errors += complement_errors(plan, parts or {}, texts or {})
    if practice is not None:
        skipped = {(k.get("lessonId"), k.get("topic")) for k in plan.get("skipTopics") or []}
        covered = {(s.get("lessonId"), s.get("topic")) for s in scenes} - skipped
        errors += check_practise(plan, practice, covered)
    if "quiz" in json.dumps(plan.get("intro") or {}) + json.dumps(plan.get("recap") or {}):
        errors.append("intro/recap: the video has no quizzes")
    floor = ENGLISH_FLOOR.get(plan.get("language") or "hi", MIN_ENGLISH)
    for tag, lid, text in narrated_parts(plan):
        if not _check_text(tag, text, errors, floor) or texts is None:
            continue
        source = texts.get(lid, "") if lid else all_text
        for num in NUMBER.findall(text):
            if num not in source:
                errors.append(f"{tag}: number {num} is not in the lesson text")
    return errors


COURSE_ONLY = ("plan has ", "intro", "recap", "intro/recap")   # errors a single lesson cannot cause


def html_sha256(html_text: str) -> str:
    return hashlib.sha256(html_text.encode("utf-8")).hexdigest()


def _clip_topics(plan_or_part: dict) -> set:
    return ({c.get("topic") for c in plan_or_part.get("clips") or []}
            | {s.get("topic") for s in plan_or_part.get("scenes") or []})


def _outside_plan(lesson_id: str, topics, planned: dict) -> list[str]:
    return [f"{lesson_id}: topic {t} has a clip but the media plan says {planned.get(t, 'none')}"
            for t in sorted(t for t in topics if isinstance(t, int)) if planned.get(t, "none") != "video"]


def media_plan_errors(plan: dict, media_plan: dict) -> list[str]:
    """Each clip of the course video plan whose place the media plan does not plan as video."""
    by_lesson: dict = {}
    for item in (plan.get("clips") or []) + (plan.get("scenes") or []):
        by_lesson.setdefault(item.get("lessonId"), set()).add(item.get("topic"))
    return [e for lid in sorted(by_lesson, key=str)
            for e in _outside_plan(lid, by_lesson[lid], plan_media.planned(media_plan, lid))]


def lesson_video_problems(video: dict, html_text: str, lesson_id: str, title: str, vectors_dir: Path,
                          planned: dict | None = None) -> list[str]:
    """One lesson's video part (<id>.video.json, written by the lesson writer) checked as check_plan
    would check it inside the course plan, minus what only the whole course decides. With `planned`
    ({section: medium} from the lesson's media plan), a clip on a section not planned video is a problem."""
    import tempfile
    errors = [] if planned is None else _outside_plan(lesson_id, _clip_topics(video), planned)
    if video.get("htmlSha256") != html_sha256(html_text):
        errors.append(f"{lesson_id}: the lesson changed after its video part was written; rewrite it")
    with tempfile.TemporaryDirectory() as tmp:
        course = Path(tmp) / "course.json"
        course.write_text(json.dumps({"title": title, "lessons": [{"id": lesson_id, "title": title,
                                                                   "content": html_text}]}), encoding="utf-8")
        (Path(tmp) / "video" / "vectors").mkdir(parents=True)
        for svg in Path(vectors_dir).glob(f"{lesson_id}-*.svg"):
            shutil.copy(svg, Path(tmp) / "video" / "vectors" / svg.name)
        plan = {"version": 3, "explain": True, "complement": True,
                "clips": [dict(c, lessonId=lesson_id) for c in video.get("clips") or []],
                "course": title, "language": video.get("language") or DEFAULT_LANGUAGE,
                "voice": dict(DEFAULT_VOICE), "intro": {"title": title, "points": ["a", "b"], "narration": ""},
                "scenes": video.get("scenes") or [],
                "skipTopics": [dict(k, lessonId=lesson_id) for k in video.get("skipTopics") or []],
                "practise": [dict(p, lessonId=lesson_id) for p in video.get("practise") or []],
                "recap": {"points": ["a", "b", "c"], "narration": ""}, "availableFigures": []}
        found = check_plan(plan, Path(tmp) / "video", lesson_figures(course, Path(tmp)), lesson_texts(course),
                           lesson_topics(course), lesson_parts(course), lesson_practice(course))
    errors += [e for e in found if not e.startswith(COURSE_ONLY)]
    return errors


def lesson_part_skeleton(html_text: str, lesson_id: str, title: str, planned: dict | None = None) -> dict:
    """A lesson writer's starting <id>.video.json: the scaffold's scenes, clips and Try It cards for
    this one lesson (one concept vector per numbered section, every field present and empty), with
    `htmlSha256` already set. The writer fills the text and draws the vectors."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        course = Path(tmp) / "course.json"
        course.write_text(json.dumps({"title": title, "lessons": [{"id": lesson_id, "title": title,
                                                                   "content": html_text}]}), encoding="utf-8")
        media_plan = None
        if planned is not None:   # the lesson's own plan as a one-lesson course media plan
            media_plan = {"lessons": [{"lessonId": lesson_id,
                                       "places": [{"place": k, "medium": m} for k, m in planned.items()]}]}
        plan = scaffold_plan(Path(tmp), course, media_plan)
    return {"lessonId": lesson_id, "htmlSha256": html_sha256(html_text), "language": DEFAULT_LANGUAGE,
            "scenes": plan["scenes"], "clips": plan["clips"],
            "practise": [{k: v for k, v in p.items() if k != "lessonId"} for p in plan["practise"]],
            "skipTopics": [{k: v for k, v in s.items() if k != "lessonId"} for s in plan["skipTopics"]]}


def stamp(video_path: Path, html_path: Path) -> str:
    """Set the part's htmlSha256 to the lesson as it is now, hashed exactly as merge and the gate
    hash it (the UTF-8 text, newlines as Python reads them). Run it after the last HTML edit, once
    the narration still matches the page."""
    video = load_json(video_path)
    video["htmlSha256"] = html_sha256(html_path.read_text(encoding="utf-8"))
    video_path.write_text(json.dumps(video, ensure_ascii=False, indent=2), encoding="utf-8")
    return video["htmlSha256"]


def print_review_flags(flags: list[dict]) -> None:
    """A writer that found the lesson itself unclear or wrong says so in `reviewFlags` instead of
    changing it in the video; the owner reads these lines. They never fail the check."""
    for f in flags:
        print(f"REVIEW {f.get('lessonId')} section {f.get('topic')}: {f.get('issue', '')}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["scaffold", "check", "check-lesson", "merge", "part", "stamp"])
    ap.add_argument("--images-dir", type=Path)
    ap.add_argument("--course", type=Path, help="course JSON (scaffold; check defaults to plan.source)")
    ap.add_argument("--video", type=Path, help="check-lesson: the lesson's <id>.video.json")
    ap.add_argument("--html", type=Path, help="check-lesson: the lesson's <id>.html")
    ap.add_argument("--lesson-id", help="check-lesson: the lesson id")
    ap.add_argument("--title", default="", help="check-lesson: the lesson title")
    ap.add_argument("--vectors", type=Path, help="check-lesson: folder of the lesson's vector SVGs")
    ap.add_argument("--lessons-dir", type=Path, help="merge: the workdir holding every <id>.video.json")
    ap.add_argument("--previous", type=Path, help="scaffold: the course's old video plan.json, to revise it")
    ap.add_argument("--concepts", type=Path, help="part: the lesson's <id>.concepts.json (its media plan)")
    ap.add_argument("--media-plan", type=Path, help="scaffold/check: the course media-plan.json")
    a = ap.parse_args(argv)
    if a.command in ("part", "stamp"):
        if not (a.video and a.html):
            raise SystemExit(f"{a.command} needs --video and --html")
        if a.command == "stamp":
            print(f"htmlSha256 {stamp(a.video, a.html)} written to {a.video}")
            return 0
        if a.video.exists():
            raise SystemExit(f"{a.video} already exists; edit it, and run `stamp` after the last HTML edit")
        if not a.lesson_id:
            raise SystemExit("part needs --lesson-id")
        planned = None
        if a.concepts:
            visuals = check_media.read_visuals(load_json(a.concepts))
            if visuals is not None:
                planned = {k: m for k, m in check_media.planned_of(visuals).items() if isinstance(k, int)}
        part = lesson_part_skeleton(a.html.read_text(encoding="utf-8"), a.lesson_id, a.title, planned)
        a.video.write_text(json.dumps(part, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"wrote {a.video}: {len(part['scenes'])} scene(s), {len(part['practise'])} Try It card(s); "
              f"fill every empty field, draw each vector, then run the gate with --video")
        return 0
    if a.command == "check-lesson":
        video = load_json(a.video)
        errors = lesson_video_problems(video, a.html.read_text(encoding="utf-8"), a.lesson_id, a.title, a.vectors)
        for e in errors:
            print("ERROR", e)
        print_review_flags([dict(f, lessonId=a.lesson_id) for f in video.get("reviewFlags") or []])
        print("lesson video part OK" if not errors else f"{len(errors)} problem(s)")
        return 1 if errors else 0
    if a.images_dir is None:
        raise SystemExit(f"{a.command} needs --images-dir")
    if a.command == "merge":
        if not (a.course and a.lessons_dir):
            raise SystemExit("merge needs --course and --lessons-dir")
        print(f"wrote {merge(a.images_dir, a.course, a.lessons_dir)}")
        return 0
    if a.command == "scaffold":
        if not a.course:
            raise SystemExit("scaffold needs --course")
        media_plan = plan_media.load_plan(a.media_plan) if a.media_plan else None
        print(f"wrote {scaffold(a.images_dir, a.course, a.previous, media_plan)}")
        return 0
    plan = load_json(a.images_dir / "video" / "plan.json")
    course = a.course or (Path(plan["source"]) if plan.get("source") else None)
    texts = lesson_texts(course) if course else None
    figures = lesson_figures(course, a.images_dir) if course else None
    topics = lesson_topics(course) if course else None
    parts = lesson_parts(course) if course else None
    practice = lesson_practice(course) if course else None
    errors = check_plan(plan, a.images_dir / "video", figures, texts, topics, parts, practice)
    if a.media_plan:
        errors += media_plan_errors(plan, plan_media.load_plan(a.media_plan))
    for e in errors:
        print("ERROR", e)
    print_review_flags(plan.get("reviewFlags") or [])
    print("plan OK" if not errors else f"{len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
