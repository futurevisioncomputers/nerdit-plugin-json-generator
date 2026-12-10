"""The illustrator adds a slot only where the course media plan allows it (spec 2026-12-10 §5.5)."""
import json

import manifest as mf
from lessonhtml import anchor_of
from test_motion_items import COURSE as DOT_COURSE, JOURNEY, LID, STORY, item, journey_item as dot_journey_item


def em(x):
    """The motion fixture with the lesson writer's "N — Title" headings, the only numbered headings a
    media plan knows (media.NUMBERED matches the story video's topic headings)."""
    return json.loads(json.dumps(x, ensure_ascii=False).replace("1 · ", "1 — ").replace("2 · ", "2 — "))


COURSE = em(DOT_COURSE)


def journey_item():
    return em(dot_journey_item())

FIRST_P_ANCHOR = anchor_of("Python reads your file sales_report.py and runs each line.")


def plan_with(places):
    """A minimal media plan for LID: {place: medium} or {place: (medium, style)}."""
    entries = []
    for key, value in places.items():
        medium, style = value if isinstance(value, tuple) else (value, None)
        entries.append({"place": key, "heading": "", "medium": medium, "style": style, "why": "",
                        "source": "owner", "detector": None, "warnings": []})
    return {"version": 1, "courseId": COURSE["id"], "video": False,
            "lessons": [{"lessonId": LID, "places": entries, "warnings": []}]}


def add(items, mp=None):
    return mf.add_slots_v2(mf.new_manifest(COURSE, "export.json"), COURSE, {"items": em(items)}, media_plan=mp)


def test_add_without_media_plan_is_unchanged():
    assert add([journey_item()]) == []


def test_slot_in_a_place_planned_otherwise_is_refused():
    assert add([journey_item()], plan_with({1: "none"})) == [
        "plan item 1: place 1 is planned none; a motion slot needs animation"]


def test_animation_style_must_match_the_plan():
    assert add([journey_item()], plan_with({1: ("animation", "data")})) == [
        "plan item 1: place 1 is planned animation (data); this item is journey"]


def test_new_slot_in_a_place_that_already_has_one_is_refused():
    it = item(JOURNEY, "after-explanation", anchor=FIRST_P_ANCHOR)     # not replace-figure: OLD_FIG stays
    assert add([it], plan_with({1: ("animation", "journey")})) == [
        "plan item 1: place 1 already has a picture; use replace-figure or plan nothing here"]


def test_before_section_motion_counts_for_opening():
    assert add([item(STORY, "before-section")], plan_with({"opening": ("animation", "story"), 1: "picture"})) == []


def test_cli_add_reads_the_media_plan(tmp_path):
    import json, subprocess, sys
    from pathlib import Path
    (tmp_path / "course.json").write_text(json.dumps(COURSE), encoding="utf-8")
    (tmp_path / "plan.json").write_text(json.dumps({"items": [journey_item()]}), encoding="utf-8")
    (tmp_path / "media-plan.json").write_text(json.dumps(plan_with({1: "none"})), encoding="utf-8")
    script = Path(mf.__file__)
    run = subprocess.run([sys.executable, str(script), "add", "--course", str(tmp_path / "course.json"),
                          "--plan", str(tmp_path / "plan.json"), "--images-dir", str(tmp_path / "images"),
                          "--media-plan", str(tmp_path / "media-plan.json")],
                         capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 1
    assert "place 1 is planned none; a motion slot needs animation" in run.stdout
