import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def test_skill_md_names_only_scripts_that_exist():
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    names = set(re.findall(r"(?<!illustrator/)(?<!story-video/)(?<!walkthrough-video/)scripts/([a-z_]+\.py)", skill))
    assert {"gate_lesson.py", "build_preview.py", "check_prose.py", "check_refresh.py"} <= names
    assert [n for n in names if not (HERE / n).exists()] == []
    story = set(re.findall(r"nerdit-story-video/scripts/([a-z_]+\.py)", skill))
    assert [n for n in story if not (HERE.parents[1] / "nerdit-story-video" / "scripts" / n).exists()] == []
    walkthrough = set(re.findall(r"nerdit-walkthrough-video/scripts/([a-z_]+\.py)", skill))
    assert [n for n in walkthrough if not (HERE.parents[1] / "nerdit-walkthrough-video" / "scripts" / n).exists()] == []


def test_writer_knows_refresh_mode_and_voice():
    writer = (ROOT / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    modes = (HERE.parent / "references" / "writer-modes.md").read_text(encoding="utf-8")
    assert "references/writer-modes.md" in writer and "SOURCE_PATH" in writer
    assert "## Refresh mode" in modes and "## Reform mode" in modes and "## Refresh mode" not in writer
    assert "references/voice.md" in writer and "data-visual" in writer + modes


def test_writer_trim_rule_matches_the_refresh_guard():
    # check_refresh.py fails a trim that seeds a view, trigger or computed table;
    # the writer and CORE.md must say the same, or the writer keeps tripping the guard.
    writer = (HERE.parent / "references" / "writer-modes.md").read_text(encoding="utf-8")
    core = (HERE.parent / "references" / "CORE.md").read_text(encoding="utf-8")
    trim = " ".join(writer.split("- `trim`", 1)[1].split("\n\n", 1)[0].split())
    assert "Never seed a view, a trigger or a computed table" in trim
    assert "view, trigger or computed table" in " ".join(core.split())
    assert "shows in full" not in trim and "seed or a view" not in core
    assert "seed or a view" not in (HERE / "verify_course.py").read_text(encoding="utf-8")


def test_plugin_version_is_semver_from_3_22_0():
    # A pinned version went stale at every release (it said 3.22.0 through 3.24.5); keep the floor only.
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    parts = version.split(".")
    assert len(parts) == 3 and all(p.isdigit() for p in parts), version
    assert tuple(map(int, parts)) >= (3, 22, 0)


def test_skill_md_matches_the_v11_figure_rules():
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "nine figure templates" not in skill.lower()
    assert "Every lesson ships at least one figure" not in skill


def test_docs_name_python_checker_and_dataset_rules():
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    python = (HERE.parent / "references" / "runners" / "python.md").read_text(encoding="utf-8")
    plot = (HERE.parent / "references" / "runners" / "plot.md").read_text(encoding="utf-8")
    core = (HERE.parent / "references" / "CORE.md").read_text(encoding="utf-8")
    writer = (ROOT / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    qa = (ROOT / "agents" / "nerdit-qa-validator.md").read_text(encoding="utf-8")
    assert "scripts/check_python_outputs.py" in skill and "--probe" in skill
    assert "nerdit-dataset" in python and "40 KB" in python and 'data-run="offline"' in python
    assert "no seed block" not in python
    assert "nerdit-dataset" in plot and "runners/python.md" in core
    assert 'data-run="offline"' in writer and "runners/python.md" in writer
    assert "check_python_outputs.py" in qa


def test_dataset_lessons_mark_their_tables_for_the_world_check():
    """check_world.py fails a figure table with neither data-world-entity nor data-world-derived;
    a dataset lesson's file table and CSV rows come from the recipe, not the course world."""
    python = " ".join((HERE.parent / "references" / "runners" / "python.md").read_text(encoding="utf-8").split())
    assert 'data-world-derived="dataset block' in python
    assert "make_world_data.py --recipe" in python
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "Python prints" in skill


def test_writer_knows_screen_and_scene_specs():
    writer = (ROOT / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    assert "nerdit-screen" in writer and "nerdit-scene" in writer and "render_screens.py" in writer


def test_figures_has_templates_16_and_17():
    figures = (HERE.parent / "references" / "figures.md").read_text(encoding="utf-8")
    assert "## 16 · Screen walkthrough" in figures and "## 17 · Scene" in figures
    assert "never hand-draw a screen" in figures.lower()
    assert "figures.md template 16" in (HERE.parent / "references" / "runners" / "excel.md").read_text(encoding="utf-8")


def test_visual_map_has_screen_and_scene_rows():
    core = " ".join((HERE.parent / "references" / "CORE.md").read_text(encoding="utf-8").split())
    assert "| a click-path in an app | `screen`" in core
    assert "| one simple idea through a familiar scene | scene spec" in core
    assert "complex to explain → A (drawn)" in core


def test_skill_names_visual_scripts():
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    for name in ("render_screens.py", "check_screens.py", "visual_briefs.py"):
        assert f"scripts/{name}" in skill
    qa = (ROOT / "agents" / "nerdit-qa-validator.md").read_text(encoding="utf-8")
    assert "nerdit-screen" in qa and "image forced" in qa


def test_skill_draws_and_checks_screens_after_every_regeneration():
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    assert re.search(r"check_screens.py\"? --course", skill)
    assert skill.count("Step 3b") >= 4  # the overview, Step 3, and the regeneration loops


SCREEN_EXCEPTION = "A screen may picture the worked example beside it"


def test_r13_lets_a_screen_picture_its_worked_example():
    # Owner, 2026-10-19: screens follow the lesson's own examples, as the hand-made images did,
    # because they show where to click and type. QA must not flag that as a repeat.
    refs = HERE.parent / "references"
    for path in (refs / "CORE.md", refs / "figures.md", ROOT / "agents" / "nerdit-qa-validator.md"):
        text = " ".join(path.read_text(encoding="utf-8").split())
        assert SCREEN_EXCEPTION in text, path.name
        for old in ("never repeats the run line", "no screen repeats the run line",
                    "Do not repeat the run line beside the screen"):
            assert old not in text, (path.name, old)


def test_screen_docs_state_every_limit():
    figures = " ".join((HERE.parent / "references" / "figures.md").read_text(encoding="utf-8").split())
    section = figures.split("## 16 · Screen walkthrough", 1)[1].split("## 17 ·", 1)[0]
    for limit in ("goal ≤60", "typed text ≤40", "cell ≤24", "keys ≤24", '"you"'):
        assert limit in section, limit
    style = (ROOT / "skills" / "nerdit-lesson-illustrator" / "references" / "style.md").read_text(encoding="utf-8")
    assert "① to ⑤" in style.split("```screen-style", 1)[1].split("```", 1)[0]


def test_practice_files_rules_and_their_checkers_ship_together():
    core = (HERE.parent / "references" / "CORE.md").read_text(encoding="utf-8")
    writer = (ROOT / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    qa = (ROOT / "agents" / "nerdit-qa-validator.md").read_text(encoding="utf-8")
    assert "### 6e. Practice files" in core and "## 8b. CAPSTONE CHAPTER" in core
    assert "nerdit-files-spec" in core and "deprecated.md" in core and "course world only" in core
    assert "references/deprecated.md" in writer and "§8b" in writer and "§6e" in qa
    for name in ("practice_files.py", "check_modern_code.py"):
        assert name in core + writer + qa and (HERE / name).exists()
    # Every source the rules name is one practice_files.py builds.
    for source in ("world", "json", "table", "sql", "practice", "solutions", "file"):
        assert f"| `{source}` |" in core and f"'{source}'" in (HERE / "practice_files.py").read_text(encoding="utf-8")


def test_every_skill_says_how_any_model_runs_it():
    # The plugin also runs on OpenAI/Codex models: each skill must say so plainly.
    for skill in sorted((ROOT / "skills").glob("*/SKILL.md")):
        text = skill.read_text(encoding="utf-8")
        assert "Any model" in text or "Running on any model" in text, skill.parent.name
    main = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "${CLAUDE_PLUGIN_ROOT}`** means the plugin's root folder" in main and "## Step 5c" in main
    for name in ("check_modern_code.py", "check_quiz.py", "check_offline_outputs.py", "practice_files.py",
                 "check_files.py"):
        assert f"scripts/{name}" in main


def test_picture_docs_match_the_code():
    from pictures import ICONS
    refs = HERE.parent / "references"
    figures = (refs / "figures.md").read_text(encoding="utf-8")
    s19 = re.search(r"^## 19 · .*?(?=^## |\Z)", figures, re.S | re.M).group(0)
    icon_line = next(line for line in s19.splitlines() if line.startswith("**Icons:**"))
    assert set(re.findall(r"`([a-z]+)`", icon_line)) == set(ICONS)
    assert "`icon-row`" in figures and "`ranges`" in figures  # rule 14's data-visual list
    core = (refs / "CORE.md").read_text(encoding="utf-8")
    assert "`icon-row` (figures.md §19)" in core and "`ranges` (figures.md §20)" in core
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "scripts/render_pictures.py" in skill and "scripts/check_pictures.py" in skill
    assert "always pass `--new-course` for a new course" in skill
    writer = (ROOT / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    assert "figures.md §19" in writer and "§20" in writer


def test_the_pilot_ok_runs_the_course_to_the_end():
    # Owner 2026-12-01: after the pilot OK, a run (on any model) stopped at the course JSON and
    # never made the practice pack, the video or the bundle until asked again.
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    after = re.search(r"\*\*After the owner's OK: run to the end\.\*\*(.*?)\n\n(?=\S)", skill, re.S)
    assert after, "the pilot paragraph must say what happens after the OK"
    steps = after.group(1)
    for must in ("video/pilot/OWNER_OK", "Step 5c", "PROMPTS.md", "nerdit-lesson-illustrator", "apply",
                 "nerdit-story-video", "Step 5d", "Do not stop to ask"):
        assert must in steps, must
    assert "One file is produced and delivered per run" not in skill
    deliver = skill[skill.index("## Step 6"):skill.index("## Multi-Lesson Handling")]
    assert "bundle" in deliver and "practice pack" in deliver


def test_course_run_makes_no_social_posts():
    # owner 2026-12-08: social posts are made separately with Brand Studio, never by a course run or its pilot.
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "nerdit-social-posts" not in skill and "build_pack.py" not in skill
    assert "No social posts" in skill and "Brand Studio" in skill
    # owner 2026-12-08: none for the pilot or after it, until the owner asks for one.
    assert "until the owner asks" in skill


def test_docs_name_the_media_plan():
    core = (HERE.parent / "references" / "CORE.md").read_text(encoding="utf-8")
    writer = (HERE.parents[2] / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "none → picture → chart → animation → video" in core
    assert '"medium"' in writer and "VIDEO_PATH" in writer and "--concepts" in writer
    assert "plan_media.py build" in skill and "check_media.py final" in skill and "MEDIA-PLAN.md" in skill


def test_docs_make_the_animation_places_and_keep_refresh_out():
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    modes = (HERE.parent / "references" / "writer-modes.md").read_text(encoding="utf-8")
    assert "one motion item per `animation` place" in skill
    assert "never add `medium`" in modes
