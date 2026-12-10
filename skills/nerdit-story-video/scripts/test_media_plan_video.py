"""The story video makes clips only for places the course media plan gives a video (spec 2026-12-10 §5.5)."""
import json
import subprocess
import sys
from pathlib import Path

from place_video import add_slots
import storyplan
from storyplan import lesson_part_skeleton, lesson_video_problems, scaffold_plan

HERE = Path(__file__).resolve().parent
VECTORS = HERE / "__no_vectors__"
HTML = ('<div class="nerdit-wrapper"><p>Every shop keeps a sales sheet.</p>'
        '<section><h2>1 — Load rows</h2><p>Read the file into rows.</p></section>'
        '<section><h2>2 — Clean rows</h2><p>Drop the empty rows.</p></section>'
        '<section><h2>3 — Totals</h2><p>Add each column.</p></section>'
        '<section class="nerdit-cheatsheet"><h2>📌 Quick Reference</h2><p>Load, clean, add.</p></section></div>')
CLIPS_WITH_INTRO_RECAP = (
    [{"key": "c-01-intro-video", "place": "intro", "lessonId": "c-01", "topic": None, "title": "Start"}]
    + [{"key": f"c-01-t{t}-video", "place": "topic", "lessonId": "c-01", "topic": t, "title": f"T{t}"}
       for t in (1, 2, 3)]
    + [{"key": "c-01-recap-video", "place": "recap", "lessonId": "c-01", "topic": None, "title": "End"}])


def mp(lessons):
    """A media plan: {lessonId: {place: medium}}; a place left out is planned none."""
    return {"version": 1, "courseId": "c", "video": True,
            "lessons": [{"lessonId": lid, "warnings": [],
                         "places": [{"place": k, "heading": "", "medium": m, "style": None, "why": "",
                                     "source": "owner", "detector": None, "warnings": []}
                                    for k, m in places.items()]}
                        for lid, places in lessons.items()]}


def course_dict():
    return {"title": "C", "lessons": [{"id": "c-01", "title": "T", "content": HTML}]}


def course_file(tmp_path):
    path = tmp_path / "course.json"
    path.write_text(json.dumps(course_dict()), encoding="utf-8")
    return path


def filled_part(topics):
    """A lesson video part with one vector scene and one clip per topic."""
    sk = lesson_part_skeleton(HTML, "c-01", "T")
    return dict(sk, scenes=[s for s in sk["scenes"] if s["topic"] in topics],
                clips=[c for c in sk["clips"] if c["topic"] in topics], skipTopics=[])


def test_part_skeleton_without_plan_keeps_every_topic():
    sk = lesson_part_skeleton(HTML, "c-01", "T")
    assert sorted({c["topic"] for c in sk["clips"]}) == [1, 2, 3]


def test_part_skeleton_with_plan_makes_one_clip_and_skips_the_rest():
    sk = lesson_part_skeleton(HTML, "c-01", "T", planned={1: "picture", 2: "video", 3: "none"})
    assert [c["topic"] for c in sk["clips"]] == [2]
    assert sk["skipTopics"] == [{"topic": 1, "reason": "media plan: picture"}, {"topic": 3, "reason": "media plan: none"}]


def test_clip_outside_the_plan_is_a_problem():
    part = filled_part(topics=[1, 2])
    p = lesson_video_problems(part, HTML, "c-01", "T", VECTORS, planned={1: "picture", 2: "video", 3: "none"})
    assert "c-01: topic 1 has a clip but the media plan says picture" in p


def test_scaffold_with_media_plan_only_scaffolds_video_places(tmp_path):
    plan = scaffold_plan(tmp_path, course_file(tmp_path), media_plan=mp({"c-01": {2: "video"}}))
    assert {(s["lessonId"], s["topic"]) for s in plan["scenes"]} == {("c-01", 2)}


def test_place_video_skips_intro_and_recap_unless_planned():
    course, notes = add_slots(course_dict(), CLIPS_WITH_INTRO_RECAP, media_plan=mp({"c-01": {2: "video"}}))
    html = course["lessons"][0]["content"]
    assert 'data-nerdit-video="c-01-t2-video"' in html and "intro" not in html and "recap" not in html


def test_place_video_notes_each_slot_it_skips():
    _, notes = add_slots(course_dict(), CLIPS_WITH_INTRO_RECAP, media_plan=mp({"c-01": {2: "video"}}))
    assert notes == ["skipped c-01-intro-video: media plan", "skipped c-01-t1-video: media plan",
                     "c-01-t2-video", "skipped c-01-t3-video: media plan", "skipped c-01-recap-video: media plan"]


def test_media_plan_errors_name_each_clip_outside_the_plan(tmp_path):
    plan = scaffold_plan(tmp_path, course_file(tmp_path))
    assert storyplan.media_plan_errors(plan, mp({"c-01": {2: "video", 3: "chart"}})) == [
        "c-01: topic 1 has a clip but the media plan says none",
        "c-01: topic 3 has a clip but the media plan says chart"]


def test_cli_part_reads_the_concepts_manifest(tmp_path):
    (tmp_path / "c-01.html").write_text(HTML, encoding="utf-8")
    (tmp_path / "c-01.concepts.json").write_text(json.dumps({"visuals": [
        {"section": 1, "medium": "picture"}, {"section": 2, "medium": "video"},
        {"section": 3, "medium": "none"}]}), encoding="utf-8")
    run = subprocess.run([sys.executable, str(HERE / "storyplan.py"), "part", "--video", str(tmp_path / "c-01.video.json"),
                          "--html", str(tmp_path / "c-01.html"), "--lesson-id", "c-01", "--title", "T",
                          "--concepts", str(tmp_path / "c-01.concepts.json")],
                         capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stderr
    part = json.loads((tmp_path / "c-01.video.json").read_text(encoding="utf-8"))
    assert [c["topic"] for c in part["clips"]] == [2]


def test_planned_recap_sits_inside_the_closing():
    from media import place_at
    course, _ = add_slots(course_dict(), CLIPS_WITH_INTRO_RECAP,
                          media_plan=mp({"c-01": {2: "video", "closing": "video"}}))
    html = course["lessons"][0]["content"]
    assert place_at(html, html.index('data-nerdit-video="c-01-recap-video"')).key == "closing"
    assert place_at(html, html.index('data-nerdit-video="c-01-t2-video"')).key == 2
