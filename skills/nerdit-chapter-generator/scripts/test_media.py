"""Places and media elements of a lesson (media.py, spec 2026-12-10-media-plan-design.md §5.1)."""
import json
from pathlib import Path

import pytest

from media import NUMBERED, by_place, elements, parse_place, place_at, places

HERE = Path(__file__).resolve().parent

LESSON = """<div class="nerdit-wrapper nerdit-simple">
<h1>Loading rows</h1>
<p>This lesson loads rows, cleans them and adds up the totals.</p>
<section><h2>1 — Load rows</h2>
<p>A load copies rows into a table.</p>
<div class="nerdit-figure" data-visual="value-table" style="max-width:440px"><table class="nerdit-vtable"><tr><td>a</td><td>x</td></tr><tr><td>b</td><td>y</td></tr></table><div class="nerdit-figure-caption">Two rows arrive.</div></div>
</section>
<section><h2>Common mistakes</h2>
<p>Loading the same file twice doubles the rows.</p>
</section>
<section><h2>2 — Clean rows</h2>
<p>Cleaning fills the blanks.</p>
<div class="nerdit-motion" data-style="data" data-nerdit-img="c-01-motion1"><script type="application/json" class="nerdit-motion-spec">{"v": 1, "style": "data"}</script></div>
</section>
<section><h2>3 — Totals</h2>
<p>Totals add the amounts.</p>
<div class="nerdit-figure" data-visual="chart"><canvas></canvas><div class="nerdit-figure-caption">Totals by day.</div></div>
<div class="nerdit-video" data-nerdit-video="c-01-t3-video" data-title="Totals"></div>
</section>
<section class="nerdit-cheatsheet"><h2>📌 Quick Reference and Practice</h2>
<div class="nerdit-predict"><div class="nerdit-predict-head">🤔 Try It</div><p>What does a load do?</p></div>
</section></div>"""


def sample_lesson(name: str, i: int) -> dict:
    data = json.loads((HERE.parent / "references" / name).read_text(encoding="utf-8"))
    lessons = data.get("lessons") or data.get("course", {}).get("lessons")
    return lessons[i]


def test_places_split_opening_numbered_and_closing():
    assert [p.key for p in places(LESSON)] == ["opening", 1, 2, 3, "closing"]
    one = places(LESSON)[1]
    assert "Common mistakes" in LESSON[one.start:one.end]          # unnumbered h2 folds into place 1


def test_elements_count_each_medium_once():
    got = {k: [e.medium for e in v] for k, v in by_place(LESSON).items()}
    assert got == {"opening": [], 1: ["picture"], 2: ["animation"], 3: ["chart", "video"], "closing": []}


def test_figure_caption_and_practice_are_not_media():
    assert all(e.kind != "nerdit-figure-caption" for e in elements(LESSON))
    assert not by_place(LESSON)["closing"]


def test_picture_spec_and_its_drawing_count_once():
    spec = '<script type="application/json" class="nerdit-picture">{"id": "roles", "type": "icons"}</script>'
    drawn = '<div class="nerdit-figure" data-visual="icon-row" data-picture="roles"><svg></svg></div>'
    html = f"<h2>1 — Roles</h2><p>x</p>{spec}{drawn}"
    assert [e.medium for e in elements(html)] == ["picture"]
    assert [e.kind for e in elements(f"<h2>1 — Roles</h2>{spec}")] == ["picture-spec"]


def test_place_at_section_start_is_previous_place():
    one = places(LESSON)[1]
    assert place_at(LESSON, one.start).key == "opening"            # a block inserted before-section 1
    assert place_at(LESSON, one.start + 5).key == 1


def test_langchain_sample_numbered_quick_reference_is_closing():
    lesson = sample_lesson("course-introduction-to-langchain-and-llm-applications_output.json", 0)
    keys = [p.key for p in places(lesson["content"])]
    assert keys == ["opening", 1, 2, 3, 4, 5, "closing"]           # "6 — Quick Reference" starts the closing


def test_parse_place():
    assert parse_place("opening") == "opening" and parse_place("3") == 3
    with pytest.raises(ValueError):
        parse_place("three")


def test_section_numbers_match_the_story_video():
    """A place number and a story-video topic number must name the same section."""
    import re, sys
    sys.path.insert(0, str(HERE.parents[1] / "nerdit-story-video" / "scripts"))
    import lessonparts
    for heading in ("1 — a", "1 – a", "1 - a", "1. a", "1 · a", "1: a"):
        html = f"<h2>{heading}</h2>"
        assert bool(NUMBERED.match(heading)) == bool(lessonparts.TOPIC.search(html)), heading


def test_numbered_section_named_summary_is_not_the_closing():
    html = ("<p>Intro.</p><h2>4 — Mean and Median</h2><p>a</p><h2>5 — Summary Numbers from a Whole Array</h2>"
            "<p>b</p><h2>📌 Quick Reference</h2><p>c</p>")
    assert [p.key for p in places(html)] == ["opening", 4, 5, "closing"]


def test_cheatsheet_box_inside_a_section_is_not_the_closing():
    lesson = sample_lesson("course-introduction-to-langchain-and-llm-applications_output.json", 2)
    keys = [p.key for p in places(lesson["content"])]
    assert keys == ["opening", 1, 2, 3, 4, 5, "closing"]           # box in §4; "6 — Practical Exercises" closes


def test_scene_and_screen_specs_are_pictures_until_drawn():
    scene = '<script type="application/json" class="nerdit-scene">{"id": "shop-bill"}</script>'
    screen = '<script type="application/json" class="nerdit-screen">{"id": "xl-1"}</script>'
    drawn = '<div class="nerdit-figure" data-visual="screen" data-screen="xl-1"><svg></svg></div>'
    shot = ('<div class="nerdit-figure nerdit-illustration" data-nerdit-img="c-01-s1" data-visual="illustration">'
            '<img src="x.webp"></div>')
    def html(one, two):
        return f"<p>Intro.</p><h2>1 — A</h2><p>a</p>{one}<h2>2 — B</h2><p>b</p>{two}"
    assert [(e.medium, e.kind) for e in elements(html(scene, screen))] == [
        ("picture", "scene-spec"), ("picture", "screen-spec")]
    assert [e.kind for e in elements(html(scene + shot, screen + drawn))] == ["illustration", "screen"]

