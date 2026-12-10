#!/usr/bin/env python3
"""One-lesson gate: every check a lesson must pass before it joins its course.

    python gate_lesson.py --input <course_input.json> --dir <lesson dir> --id <lesson-id>
                          [--contract v11] [--before-dir <dir> --modes figures,sql-layout,programs,readability]

Builds a one-lesson course from <dir>/<id>.html, .quiz.json and .concepts.json, then runs:
verify_course (schema, structure, density) -> outline coverage (check_outline, when the input
lesson has an `outline`) -> check_world (with --world; without one, its SVG
number check) -> check_sql_outputs -> check_python_outputs (only
when the lesson has Python, every answer included; a missing engine fails it) -> deprecated code
(check_modern_code) -> prose names only code the page has (check_code_prose) -> computable quiz
answers (check_quiz) -> practice file names (files spec) -> SVG checks -> check_screens -> check_pictures ->
check_prose -> check_refresh (only with --before-dir). Offline examples and the practice pack
need a venv; they are course-level steps (SKILL.md Step 4c and 5c). Replaces the course-specific rollout/gate.py.
Exit 0 = pass, 1 = a check failed, 2 = a file or the lesson id is missing. Stdlib only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "nerdit-lesson-illustrator" / "scripts"))

from assemble_course import build_course  # noqa: E402
from check_case import case_problems, case_warnings, world_names  # noqa: E402
from check_code_prose import check_lesson as check_code_prose, repeat_problems, walk_problems  # noqa: E402
from check_sims import check_lesson as check_sims  # noqa: E402
from check_motion import check_lesson as check_motion  # noqa: E402
from check_media import draft_problems, planned_of, read_visuals, soft_warnings  # noqa: E402
from check_modern_code import lesson_code, scan as scan_modern  # noqa: E402
from check_outline import outline_problems  # noqa: E402
from check_prose import banned_patterns, check_lesson as check_voice  # noqa: E402
from check_quiz import check_questions as check_quiz  # noqa: E402
from practice_files import name_problems, read_spec  # noqa: E402
from check_python_outputs import check_lesson as check_python, has_python  # noqa: E402
from pyodide_engine import EngineError, engine_available  # noqa: E402
from check_refresh import check as check_refresh  # noqa: E402
from check_screens import check_lesson as check_screens  # noqa: E402
from check_pictures import check_lesson as check_pictures  # noqa: E402
from check_sql_outputs import check_lesson as check_sql  # noqa: E402
from check_world import check_lesson as check_world, svg_label_failures  # noqa: E402
from check_offline_outputs import is_capstone  # noqa: E402
from lesson_runs import ensure_venv, lesson_runs  # noqa: E402
from practice_files import build_file  # noqa: E402
from make_world_data import generate, load_world  # noqa: E402
from svgcheck import check_svg  # noqa: E402
from verify_course import Report, _has_setup, verify_density, verify_programs, verify_schema, verify_structure  # noqa: E402

SVG_RE = re.compile(r"<svg\b.*?</svg>", re.S | re.I)


def gate(input_path: Path, lesson_dir: Path, lid: str, contract: str = "v11",
         before_dir: Path | None = None, modes=(), world_path: Path | None = None,
         new_course: bool = False, run_dir: Path | None = None, requirements: str | None = None,
         pythons: tuple[str, ...] = ("3.14", "3.12"), capstone: Path | None = None,
         video: bool = False) -> tuple[list[str], list[str]]:
    lessons = json.loads(Path(input_path).read_text(encoding="utf-8"))
    one = [s for s in lessons if s.get("id") == lid]
    if not one:
        raise KeyError(f"{lid} is not in {input_path}")
    for ext in (".html", ".quiz.json", ".concepts.json"):
        if not (Path(lesson_dir) / f"{lid}{ext}").is_file():
            raise FileNotFoundError(Path(lesson_dir) / f"{lid}{ext}")

    course = build_course("gate", one, None, str(lesson_dir), now_ms=0)
    fails: list[str] = []
    warns: list[str] = []

    rep = Report()
    verify_schema(rep, course, one)
    verify_structure(rep, course, contract)
    if contract == "v11":
        verify_density(rep, course, one)
        # The venv + pip setup lives in an earlier lesson: read the ones already on disk.
        earlier = [s["id"] for s in lessons[:lessons.index(one[0])]]
        seen = any(_has_setup(p.read_text(encoding="utf-8")) for p in
                   (Path(lesson_dir) / f"{e}.html" for e in earlier) if p.is_file())
        verify_programs(rep, course, one, new_course or bool({"programs"} & set(modes)), setup_seen=seen)
    fails += [f"verify: {f}" for f in rep.failures]
    warns += [f"verify: {w}" for w in rep.warnings]

    html = course["lessons"][0]["content"]
    fails += [f"outline: {p}" for p in outline_problems(html, one[0].get("outline") or [])]
    world = rows = None
    if world_path is not None:
        world = load_world(Path(world_path))
        rows = generate(world)
        wf, ww = check_world(html, world, rows)
        fails += [f"world: {f}" for f in wf]
        warns += [f"world: {w}" for w in ww]
        # Topic first, case study second: world names only after the section's case study heading.
        first = next(i for i, s in enumerate(lessons) if s.get("id") == lid) == 0
        if before_dir is None:
            fails += [f"case: {p}" for p in case_problems(html, world_names(world), first)]
            warns += [f"case: {w}" for w in case_warnings(html)]
    else:
        # No world: a diagram must still not draw a number the lesson never states.
        fails += [f"labels: {f}" for f in svg_label_failures(html, {})]
    sql = check_sql(html)
    fails += [f"sql: {m}" for m in sql["mismatch"]]
    warns += [f"sql: {u}" for u in sql["unchecked"]]
    if has_python(html):
        # Python outputs are checked on the website's engine; without it nothing is verified.
        if not engine_available()[0]:
            fails.append("python: engine missing (tools/pyodide/README.md)")
        else:
            try:
                py = check_python(html)
                fails += [f"python: {m}" for m in py["mismatch"] + py["tryit_fail"] + py.get("answer_fail", [])]
                warns += [f"python: {o}" for o in py["offline"]]
            except EngineError as exc:
                fails.append(f"python: engine error: {exc}")

    # Strict code accuracy: modern code only, prose that matches its code, computed quiz answers,
    # and practice file names that trace to this lesson.
    for i, code in enumerate(lesson_code(html), 1):
        fails += [f"modern: block {i} line {h['line']}: {h['found']} -> write {h['instead']}"
                  for h in scan_modern(code, new_course)]
    fails += [f"prose-code: {p}" for p in check_code_prose(html)]
    w_fails, w_warns = walk_problems(html, new_course or bool({"programs"} & set(modes)))
    fails += [f"walk: {p}" for p in w_fails]
    warns += [f"walk: {p}" for p in w_warns]
    fails += [f"sim: {p}" for p in check_sims(html)]   # the experiment runs, offline, on every case
    fails += [f"motion: {p}" for p in check_motion(html)]   # references/motion.md
    # Repeats inside this lesson; verify_course.py checks them across the course.
    r_fails, r_warns = repeat_problems([{"id": "lesson", "content": html}], new_course, know_earlier=False)
    fails += [f"walk: {p}" for p in r_fails]
    warns += [f"walk: {p}" for p in r_warns]
    labelled = [(f"question {i}", qn) for i, qn in enumerate(course["lessons"][0].get("questions", []), 1)]
    labelled += [(f"assessment {i}", qn) for i, qn in enumerate(course["assessment"]["questions"], 1)]
    try:
        q_fails, q_warns = check_quiz(html, labelled, new_course=new_course)
        fails += [f"quiz: {f}" for f in q_fails]
        warns += [f"quiz: {w}" for w in q_warns]
    except EngineError as exc:
        fails.append(f"quiz: engine missing for a Python question ({exc})")
    try:
        spec = read_spec(html)
    except ValueError as exc:
        fails.append(f"files: {exc}")
        spec = None
    position = next(i for i, s in enumerate(lessons, 1) if s.get("id") == lid)
    for entry in (spec or {}).get("files", []):
        if "name" in entry:
            fails += [f"files: {p}" for p in name_problems(entry["name"], position)]

    if run_dir is not None and requirements is not None:
        # Offline examples and practice answers in real Python now, while the writer still has the
        # lesson in hand, instead of a cold resume after the course-level checks (lesson_runs.py).
        vpy, err = ensure_venv(Path(run_dir), requirements, list(pythons))
        if err:
            fails.append(f"run: {err}")
        else:
            data_dir = Path(run_dir) / "files" / lid
            data_dir.mkdir(parents=True, exist_ok=True)
            files = []
            chapter = {"position": position, "title": one[0].get("title", ""), "html": html}
            for entry in (spec or {}).get("files", []):
                if "name" not in entry or {"practice", "solutions"} & set(entry.get("from", {})):
                    continue
                try:
                    (data_dir / entry["name"]).write_bytes(build_file(entry, rows, Path(lesson_dir), chapter))
                    files.append(data_dir / entry["name"])
                except (OSError, ValueError, KeyError) as exc:
                    fails.append(f"run: {entry['name']}: {exc}")
            project = Path(capstone) / "solution" if capstone and is_capstone(html) else None
            r_fails, r_warns = lesson_runs({"id": lid, "title": one[0].get("title", ""), "content": html},
                                           position, vpy, Path(run_dir), files, project)
            fails += [f"run: {f}" for f in r_fails]
            warns += [f"run: {w}" for w in r_warns]

    for n, svg in enumerate(SVG_RE.findall(html), 1):
        fails += [f"svg {n}: {e}" for e in check_svg(svg, [], 0)]
    s_fails, s_warns = check_screens(html)
    fails += [f"screen: {f}" for f in s_fails]
    warns += [f"screen: {w}" for w in s_warns]
    p_fails, p_warns = check_pictures(html, new_course, need_drawing=False)  # drawn in Step 3b
    fails += [f"picture: {f}" for f in p_fails]
    warns += [f"picture: {w}" for w in p_warns]
    # The media plan (spec 2026-12-10): only when the writer named a medium for its places, and never in
    # a refresh run (before_dir): refresh mode makes or changes no media plan, and may not fix old media.
    visuals = None if before_dir is not None else read_visuals(
        json.loads((Path(lesson_dir) / f"{lid}.concepts.json").read_text(encoding="utf-8")))
    planned = planned_of(visuals) if visuals is not None else None
    if visuals is not None:
        fails += [f"media: {p}" for p in draft_problems(html, visuals, video)]
        warns += [f"media: {w}" for w in soft_warnings(planned, video)]

    patterns = banned_patterns()
    v_fails, v_warns = check_voice(html, patterns)
    if before_dir is not None:
        # A refresh may not touch prose, so a phrase the original already had cannot be fixed
        # here; report it, but do not fail a lesson the refresh is not allowed to repair.
        old_html = (Path(before_dir) / f"{lid}.html").read_text(encoding="utf-8")
        inherited = set(check_voice(old_html, patterns)[0])
        v_warns += [f"{f} (already in the original lesson)" for f in v_fails if f in inherited]
        v_fails = [f for f in v_fails if f not in inherited]
    fails += [f"voice: {f}" for f in v_fails]
    warns += [f"voice: {w}" for w in v_warns]

    if before_dir is not None:
        fails += [f"refresh: {p}" for p in check_refresh(Path(before_dir), Path(lesson_dir), lid, set(modes))]
    if video:   # the lesson's own part of the story-video plan (written by its writer)
        raw_html = (Path(lesson_dir) / f"{lid}.html").read_text(encoding="utf-8")   # the bytes the writer hashed
        numbered = {k: m for k, m in planned.items() if isinstance(k, int)} if planned is not None else None
        fails += [f"video: {p}" for p in video_problems(Path(lesson_dir), lid, one[0].get("title", ""), raw_html,
                                                         numbered)]
    return fails, warns


def video_problems(lesson_dir: Path, lid: str, title: str, html: str,
                   planned: dict[int, str] | None = None) -> list[str]:
    part = lesson_dir / f"{lid}.video.json"
    if not part.is_file():
        return [f"{part.name} missing; write the lesson's video part after its gate passes"]
    story = Path(__file__).resolve().parents[2] / "nerdit-story-video" / "scripts"
    if str(story) not in sys.path:
        sys.path.insert(0, str(story))
    from storyplan import lesson_video_problems
    part_json = json.loads(part.read_text(encoding="utf-8"))
    if planned is None:   # no media plan: today's check, unchanged
        return lesson_video_problems(part_json, html, lid, title, lesson_dir / "video-vectors")
    return lesson_video_problems(part_json, html, lid, title, lesson_dir / "video-vectors", planned=planned)


def hints(fails: list[str], lesson_dir: Path, lid: str) -> list[str]:
    """One fix line per known failure, so a writer acts on it instead of reading checker code."""
    story = Path(__file__).resolve().parents[2] / "nerdit-story-video" / "scripts" / "storyplan.py"
    here = Path(__file__).resolve().parent
    found = []
    if any("changed after its video part was written" in f for f in fails):
        found.append("the video part's htmlSha256 is stale. If its narration still matches the page, run "
                     f'python "{story.as_posix()}" stamp --video "{(lesson_dir / (lid + ".video.json")).as_posix()}" '
                     f'--html "{(lesson_dir / (lid + ".html")).as_posix()}"  (never hash the file yourself)')
    if any("engine missing" in f or "Pyodide engine is not installed" in f for f in fails):
        found.append("the browser engine is not set up. Run once (do not npm ci yourself): "
                     f'python "{(here / "course_env.py").as_posix()}" --workdir "{lesson_dir.as_posix()}"')
    if any("ModuleNotFoundError" in f for f in fails):
        found.append(f"a module did not load. Installed versions are in {(lesson_dir / '_env.md').as_posix()}; "
                     "a library the browser engine cannot load goes in an offline run line (runners/python.md)")
    return found


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--id", required=True)
    ap.add_argument("--contract", choices=["v10", "v11"], default="v11")
    ap.add_argument("--before-dir")
    ap.add_argument("--world", help="check seed and figure records against the course world")
    ap.add_argument("--modes", default="", help="comma list for the refresh guard")
    ap.add_argument("--run-dir", help="<workdir>/gate-run: run offline examples and practice answers in real "
                                      "Python (one cached venv per course); needs --requirements")
    ap.add_argument("--requirements", help="the course requirements file, for --run-dir")
    ap.add_argument("--pythons", default="3.14,3.12")
    ap.add_argument("--capstone", help="the capstone project folder: its solution/ modules are importable")
    ap.add_argument("--video", action="store_true", help="also check the lesson's <id>.video.json part")
    ap.add_argument("--new-course", action="store_true",
                    help="a course made after 2026-10-23: also require httpx2 (references/deprecated.md)")
    args = ap.parse_args()
    modes = {m.strip() for m in args.modes.split(",") if m.strip()}
    try:
        fails, warns = gate(Path(args.input), Path(args.dir), args.id, args.contract,
                            Path(args.before_dir) if args.before_dir else None, modes,
                            Path(args.world) if args.world else None, args.new_course,
                            Path(args.run_dir) if args.run_dir else None,
                            Path(args.requirements).read_text(encoding="utf-8") if args.requirements else
                            ("" if args.run_dir else None),
                            tuple(args.pythons.split(",")), Path(args.capstone) if args.capstone else None,
                            args.video)
    except (OSError, KeyError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(f"{'FAIL' if fails else 'PASS'}  {args.id}: {len(fails)} failure(s), {len(warns)} warning(s)")
    for f in fails:
        print(f"  - {f}")
    for h in hints(fails, Path(args.dir), args.id):
        print(f"  FIX {h}")
    for w in warns:
        print(f"  WARN {w}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
