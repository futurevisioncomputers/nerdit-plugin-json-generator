#!/usr/bin/env python3
"""Assemble a NERDIT course-[chapter]_output.json from the per-lesson files the
lesson-writer agent leaves in the run workdir. Deterministic, Python-stdlib only,
zero model tokens.

The orchestrator never holds lesson HTML or question text in context: the
lesson-writer agent writes each <id>.html and its <id>.quiz.json to disk, and this
script reads those files and injects them into the final course object. Question ids,
the course id, and timestamps are all assigned here so they are internally consistent
by construction.

--meta is a pre-merge fallback kept for re-assembling older workdirs, where the
questions lived in a single meta.json sidecar instead of per-lesson quiz files.

Usage:
  python assemble_course.py --chapter <slug> --input <input.json> \
      --html-dir <dir> --out <output.json> [--meta <meta.json>]
"""
import argparse
import datetime
import json
import os
import re
import sys
import time

from fold_repeats import fold_course
from titlecase import fix_headings, title_case

# The website serves these from future-vision/public/, which Vite exposes at the
# site root — /nerdit-excel-engine.js, not /assets/js/nerdit-excel-engine.js. The
# lesson HTML references them at the root too, so these must agree.
ASSET_URL_BASE = ""
ENGINE_FILES = [
    "nerdit-plot-runner.js", "nerdit-excel-engine.js",
    "nerdit-sql-runner.js", "nerdit-python-runner.js", "nerdit-sim.js",
    "nerdit-motion.js",
]

# Firestore hard-caps a single document at 1,048,576 bytes. The whole course object
# is stored in one doc, so keep it under this budget (margin left for Firestore's
# per-field sizing, which this JSON-byte proxy does not model exactly).
MAX_DOC_BYTES = 1_000_000

# Verbatim course-level defaults (SKILL Step 3a). This ordered list also defines the
# output field order between `id` and `duration`.
COURSE_DEFAULTS = [
    ("title", ""), ("description", ""), ("category", "Development"),
    ("difficulty", "Beginner"), ("image", ""), ("instructor", "Future vision"),
    ("rating", 0), ("students", 0), ("price", 0), ("certificatePrice", 199),
    ("hasExam", True), ("isDraft", True), ("isPrerequisiteOnly", False),
    ("isBestSeller", False), ("isTrending", False), ("isPopular", False),
    ("isTopRated", False), ("duration", "0h 0m"),
]


def certificate_fee(lesson_count: int) -> int:
    """NERDIT fee tiers: <10 lessons -> 199, 10-16 lessons -> 299, 17+ lessons -> 399."""
    if lesson_count < 10:
        return 199
    if lesson_count < 17:
        return 299
    return 399


def iso_from_ms(ms):
    dt = datetime.datetime.fromtimestamp(ms / 1000, datetime.timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"


def detect_assets(html):
    return [f"{ASSET_URL_BASE}/{e}" for e in ENGINE_FILES if e in html]


# Concept-count floor from the v9 rulebook duration scale
# (3 concepts -> 10-14m, 4 -> 14-18m, 5+ -> 18-22m).
_CONCEPT_FLOOR = {0: 8, 1: 8, 2: 9, 3: 10, 4: 14, 5: 18}


def estimate_duration(html):
    """Deterministic lesson-duration estimate from the rendered HTML: reading time
    (~160 wpm) + ~1 min per code block, floored by concept-section count and clamped
    to 8-35m. Keeps duration a Python job so no model tokens are spent judging it."""
    if not html:
        return "8m"
    text = re.sub(r"<[^>]+>", " ", html)
    words = len(text.split())
    code_blocks = html.count("<pre")
    concepts = len(re.findall(r"<h2\b", html))
    minutes = round(words / 160) + code_blocks
    floor = _CONCEPT_FLOOR.get(concepts, 18 if concepts >= 5 else 8)
    return f"{max(min(max(minutes, floor), 35), 8)}m"


def with_ids(qs, kind, session, lesson_id, batch):
    out = []
    for i, q in enumerate(qs):
        item = {
            "id": f"{kind}-{session}-{lesson_id}-q{i + 1}-{batch}",
            "text": q["text"], "options": q["options"],
            "correctOptionIndex": q["correctOptionIndex"],
        }
        if isinstance(q.get("cognitiveType"), str) and q["cognitiveType"].strip():
            item["cognitiveType"] = q["cognitiveType"].strip()
        if isinstance(q.get("distractorFeedback"), list):
            item["distractorFeedback"] = [str(fb).strip() for fb in q["distractorFeedback"]]
        out.append(item)
    return out


def load_json_sidecar(html_dir, lesson_id, suffix, label):
    """Read an optional <lesson_id><suffix> JSON object sidecar next to <lesson_id>.html."""
    path = os.path.join(html_dir, lesson_id + suffix)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        raise ValueError(f"{lesson_id}: unreadable {label} file {path}: {e}")
    if not isinstance(data, dict):
        raise ValueError(
            f"{lesson_id}: {label} file {path} must contain a JSON object, "
            f"got {type(data).__name__}")
    return data


def load_quiz(html_dir, lesson_id):
    """Read <html_dir>/<lesson_id>.quiz.json, the question sidecar the lesson-writer
    agent writes next to its <lesson_id>.html. Returns the parsed object, or None when
    no such file exists (the lesson simply has no questions from this source).

    A present-but-broken file raises instead of being skipped: a silently dropped
    question set assembles into a file that looks fine but ships a short assessment
    bank, which QA would only catch as a confusing count mismatch."""
    data = load_json_sidecar(html_dir, lesson_id, ".quiz.json", "quiz")
    if data is None:
        return None
    path = os.path.join(html_dir, lesson_id + ".quiz.json")
    for key in ("lessonQuestions", "assessmentQuestions"):
        if key in data and not isinstance(data[key], list):
            raise ValueError(
                f"{lesson_id}: quiz file {path} field {key} must be a list, "
                f"got {type(data[key]).__name__}")
    return data


def _clean_str_list(items):
    if not isinstance(items, list):
        return []
    return [str(x).strip() for x in items if str(x).strip()]


def load_concepts(html_dir, lesson_id):
    """Read optional <lesson_id>.concepts.json into grounded tutorContext ({teaches, uses})."""
    data = load_json_sidecar(html_dir, lesson_id, ".concepts.json", "concepts")
    if data is None:
        return None
    teaches = _clean_str_list(data.get("teaches"))
    uses = _clean_str_list(data.get("uses"))
    if not teaches and not uses:
        return None
    return {"teaches": teaches, "uses": uses}


def load_practice(html_dir, lesson_id):
    """Read optional <lesson_id>.practice.json for Practice Arena & Interview prep."""
    data = load_json_sidecar(html_dir, lesson_id, ".practice.json", "practice")
    if data is None:
        return None
    path = os.path.join(html_dir, lesson_id + ".practice.json")

    def stamp_list(raw, field_name):
        if raw is None:
            return []
        if not isinstance(raw, list):
            raise ValueError(
                f"{lesson_id}: practice file {path} field {field_name} must be a list, "
                f"got {type(raw).__name__}")
        out = []
        for idx, item in enumerate(raw, 1):
            if not isinstance(item, dict):
                raise ValueError(
                    f"{lesson_id}: practice file {path} {field_name}[{idx - 1}] must be an object")
            copy_item = dict(item)
            copy_item.setdefault("lessonId", lesson_id)
            out.append(copy_item)
        return out

    traces_raw = data.get("traces")
    if traces_raw is None and isinstance(data.get("trace"), dict):
        traces_raw = [data["trace"]]
    challenges = stamp_list(data.get("challenges"), "challenges")
    traces = stamp_list(traces_raw, "traces")
    interview_qa = stamp_list(data.get("interviewQa"), "interviewQa")
    if not challenges and not traces and not interview_qa:
        return None
    return {"challenges": challenges, "traces": traces, "interviewQa": interview_qa}


def course_duration(lesson_durations):
    """The lessons' total in the site's format: the same rule as the shared formatDuration and
    parseDurationToSeconds (nerdit/shared/src/utils/durationEstimator.ts), so the plugin, the
    admin and the site agree. "35m" + "1h 5m" -> "1h 40m"; "30m" + "1h 30m" -> "2h"."""
    minutes = 0
    for d in lesson_durations:
        h, m = re.search(r"(\d+)\s*h", d or "", re.I), re.search(r"(\d+)\s*m", d or "", re.I)
        if h or m:
            minutes += int(h.group(1)) * 60 if h else 0
            minutes += int(m.group(1)) if m else 0
        elif (d or "").strip().isdigit():
            minutes += int(d.strip())
    hours, rest = divmod(minutes, 60)
    if hours and rest:
        return f"{hours}h {rest}m"
    return f"{hours}h" if hours else f"{rest}m"


def extract_trending_quiz_samples(lessons, max_items=3):
    """Build a compact non-exam MCQ sample (<= 3 items) from lesson checkpoints for /practice & weekly rotation."""
    samples = []
    # Pass 1: take 1 diagnostic/best question per lesson first so topics spread evenly.
    for lesson in lessons:
        if len(samples) >= max_items:
            break
        qs = lesson.get("questions") or []
        if not qs:
            continue
        preferred = sorted(
            qs,
            key=lambda q: (0 if q.get("distractorFeedback") else 1, 0 if q.get("cognitiveType") else 1),
        )
        q = preferred[0]
        opts = q.get("options") or []
        idx = q.get("correctOptionIndex")
        if len(opts) != 4 or not isinstance(idx, int) or not (0 <= idx < 4):
            continue
        fb = q.get("distractorFeedback")
        explanation = fb[idx].strip() if isinstance(fb, list) and len(fb) == 4 and str(fb[idx]).strip() else (
            f"Correct answer: {opts[idx]}."
        )
        item = {
            "id": q.get("id") or f"{lesson.get('id', 'lesson')}-sample-{len(samples) + 1}",
            "question": q.get("text", "").strip(),
            "options": list(opts),
            "correctIndex": idx,
            "explanation": explanation,
            "lessonId": lesson.get("id"),
        }
        if q.get("cognitiveType"):
            item["cognitiveType"] = q["cognitiveType"]
        if item["question"]:
            samples.append(item)
    return samples


def build_course(chapter, input_lessons, meta, html_dir, now_ms=None):
    now_ms = now_ms if now_ms is not None else int(time.time() * 1000)
    session = batch = now_ms
    iso = iso_from_ms(now_ms)
    meta_by_id = {m["id"]: m for m in (meta or [])}

    lessons, assessment_qs, lesson_ids = [], [], []
    bank_challenges, bank_traces, bank_qa = [], [], []
    for src in input_lessons:
        lid = src["id"]
        # Per-lesson <id>.quiz.json is the current source; meta.json is the
        # pre-merge fallback. Layering (not replacing) keeps meta-only fields
        # such as `duration` working when both are present.
        m = dict(meta_by_id.get(lid, {}))
        quiz = load_quiz(html_dir, lid)
        if quiz is not None:
            m.update(quiz)
        content = ""
        html_path = os.path.join(html_dir, lid + ".html")
        if os.path.exists(html_path):
            with open(html_path, encoding="utf-8") as f:
                content = fix_headings(f.read().strip())   # every heading in Title Case
        lesson = {
            "id": lid, "title": title_case(src["title"]), "content": content,
            "duration": m.get("duration") or estimate_duration(content),
            "questions": with_ids(m.get("lessonQuestions", []), "lesson", session, lid, batch),
        }
        tutor_ctx = load_concepts(html_dir, lid)
        if tutor_ctx is not None:
            lesson["tutorContext"] = tutor_ctx
        practice = load_practice(html_dir, lid)
        if practice is not None:
            bank_challenges += practice["challenges"]
            bank_traces += practice["traces"]
            bank_qa += practice["interviewQa"]
        assets = detect_assets(content)
        if assets:
            lesson["assets"] = assets
        lessons.append(lesson)
        assessment_qs += with_ids(m.get("assessmentQuestions", []), "assessment", session, lid, batch)
        lesson_ids.append(lid)

    fold_course(lessons)   # each code line is explained once per course (fold_repeats.py)
    course = {"id": f"course-{chapter}-{now_ms}"}
    for k, v in COURSE_DEFAULTS:
        course[k] = v
    course["createdAt"] = iso
    course["updatedAt"] = iso
    course["prerequisiteLessons"] = None
    course["assessment"] = {"questions": assessment_qs, "passingScore": 70, "examQuestionCount": 20}
    course["finalAssignment"] = None
    course["duration"] = course_duration([lesson["duration"] for lesson in lessons])
    course["certificatePrice"] = certificate_fee(len(lessons))
    course["lessons"] = lessons
    course["lessonIds"] = lesson_ids
    if bank_challenges or bank_traces or bank_qa:
        course["practiceBank"] = {
            "challenges": bank_challenges,
            "traces": bank_traces,
            "interviewQa": bank_qa,
        }
    trending = extract_trending_quiz_samples(lessons)
    if trending:
        course["trendingQuizSamples"] = trending
    return course


def _json_bytes(obj):
    return len(json.dumps(obj, ensure_ascii=False).encode("utf-8"))


def doc_size_report(course):
    """Estimate the Firestore document size of the whole course object (stored as one
    doc). `lessons` is per-lesson byte size, biggest first, so an over-budget chapter
    shows exactly which lessons to trim or split out."""
    total = _json_bytes(course)
    lessons = sorted(
        ((l["id"], _json_bytes(l)) for l in course["lessons"]),
        key=lambda x: x[1], reverse=True,
    )
    return {"total": total, "lessons": lessons, "over": total >= MAX_DOC_BYTES}


def main():
    ap = argparse.ArgumentParser(description="Assemble NERDIT course output JSON")
    ap.add_argument("--chapter", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--html-dir", required=True)
    ap.add_argument("--meta", default=None,
                    help="optional legacy meta.json sidecar; a per-lesson "
                         "<id>.quiz.json in --html-dir takes precedence")
    ap.add_argument("--out", required=True)
    ap.add_argument("--strict", action="store_true",
                    help="exit non-zero if the course object exceeds the 1 MiB Firestore budget")
    args = ap.parse_args()

    with open(args.input, encoding="utf-8") as f:
        input_lessons = json.load(f)
    meta = []
    if args.meta:
        with open(args.meta, encoding="utf-8") as f:
            meta = json.load(f)

    try:
        course = build_course(args.chapter, input_lessons, meta, args.html_dir)
    except ValueError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(course, f, ensure_ascii=False, indent=2)

    missing = [l["id"] for l in course["lessons"] if not l["content"]]
    print(f"Wrote {args.out}: {len(course['lessons'])} lessons, "
          f"{len(course['assessment']['questions'])} assessment questions")
    if missing:
        print(f"WARNING missing HTML ({len(missing)}): {', '.join(missing)}")

    noquiz = [l["id"] for l in course["lessons"] if not l["questions"]]
    if noquiz:
        print(f"WARNING missing quiz ({len(noquiz)}): {', '.join(noquiz)}")

    rep = doc_size_report(course)
    print(f"Firestore doc size (whole course object): {rep['total']:,} bytes "
          f"/ budget {MAX_DOC_BYTES:,} (hard cap 1,048,576)")
    for lid, b in rep["lessons"][:5]:
        print(f"  {lid}: {b:,} bytes")
    if rep["over"]:
        print(f"WARNING: course exceeds the {MAX_DOC_BYTES:,}-byte budget by "
              f"{rep['total'] - MAX_DOC_BYTES:,} bytes -- it will NOT fit in one Firestore "
              f"document. Split the chapter into fewer lessons, or trim the largest lesson(s) "
              f"listed above.")
        if args.strict:
            sys.exit(2)


if __name__ == "__main__":
    main()
