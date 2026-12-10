"""The course media plan (plan_media.py, spec §5.2-5.4): detector, build, set and report."""
from plan_media import detect


def section(text="A short line.", code=None, table=None, ol=None, ul=None):
    """One numbered section in the lesson writer's markup."""
    parts = ["<section><h2>2 — Topic</h2>", f"<p>{text}</p>"]
    if ol:
        parts.append("<ol>" + "".join(f"<li>{x}</li>" for x in ol) + "</ol>")
    if ul:
        parts.append("<ul>" + "".join(f"<li>{x}</li>" for x in ul) + "</ul>")
    if table:
        rows = "<tr><th>Name</th><th>Sales</th></tr>" + "".join(
            f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in table)
        parts.append(f'<div class="nerdit-figure" data-visual="value-table"><table class="nerdit-vtable">{rows}'
                     '</table><div class="nerdit-figure-caption">Sales.</div></div>')
    if code:
        parts.append('<div class="nerdit-run"><div class="nerdit-in"><span class="nerdit-tag">You type</span>'
                     f'<pre data-lang="python"><code>{code}</code></pre></div></div>')
    parts.append("</section>")
    return "\n".join(parts)


def test_table_change_in_code_is_a_data_animation():
    assert detect(section(code="df = df.fillna(0)"))[:2] == ("animation", "data")


def test_number_table_is_a_chart():
    rows = [("Aarav", "1,200"), ("Diya", "950"), ("Kabir", "1,500")]
    assert detect(section(table=rows)).medium == "chart"


def test_three_ordered_steps_are_a_journey():
    assert detect(section(ol=["save", "run", "read the output"]))[:2] == ("animation", "journey")


def test_analogy_or_named_parts_are_a_picture():
    assert detect(section(text="Think of a variable like a labelled box.")).medium == "picture"
    assert detect(section(ul=["<strong>int</strong> whole", "<strong>str</strong> text",
                              "<strong>bool</strong> yes/no"])).medium == "picture"


def test_long_why_with_no_structure_is_a_video():
    assert detect(section(text=("Why does Python stop at the first error? " * 30))).medium == "video"


def test_short_section_with_one_command_is_none():
    assert detect(section(text="print() shows a value.", code="print(5)")).medium == "none"


def test_nothing_clear_is_check():
    assert detect(section(text="word " * 140)).medium == "check"


# ---- build, set and report (Task 5) ----
import json  # noqa: E402

from plan_media import build_plan, from_course, render_md, set_place  # noqa: E402
from test_check_media import V  # noqa: E402
from test_media import LESSON  # noqa: E402

V_CHART_ON_1 = [dict(x, medium="chart") if x["section"] == 1 else x for x in V]
V_VIDEO_ON_3 = [dict(x, medium="video") if x["section"] == 3 else x for x in V]


def course_of(html):
    return {"id": "c", "lessons": [{"id": "c-01", "title": "T", "content": html}]}


def concepts_dir_with(tmp, visuals):
    d = tmp / "w"
    d.mkdir(exist_ok=True)
    concepts = {"teaches": ["load"], "uses": []}
    if visuals is not None:
        concepts["visuals"] = visuals
    (d / "c-01.concepts.json").write_text(json.dumps(concepts), encoding="utf-8")
    return d


def place_of(plan, lid, key):
    lesson = next(l for l in plan["lessons"] if l["lessonId"] == lid)
    return next(p for p in lesson["places"] if p["place"] == key)


def test_build_takes_the_writers_pick_and_warns_on_disagreement(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V_CHART_ON_1), video=True)
    one = place_of(plan, "c-01", 1)
    assert (one["medium"], one["source"], one["detector"]) == ("chart", "writer", "none")
    assert "writer chart, detector none" in one["warnings"]
    closing = place_of(plan, "c-01", "closing")
    assert (closing["medium"], closing["source"]) == ("none", "rule")


def test_lesson_without_medium_fields_uses_the_detector(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, None), video=False)
    assert {p["source"] for p in plan["lessons"][0]["places"] if p["place"] != "closing"} == {"detector"}


def test_from_course_lists_today_and_flags_two_media():
    plan = from_course(course_of(LESSON))
    three = place_of(plan, "c-01", 3)
    assert three["today"] == ["chart", "video"] and "today: 2 media" in three["warnings"]


def test_set_place_validates_and_marks_owner(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V), video=True)
    assert set_place(plan, "c-01", 2, "animation") == ["place 2: animation needs a style, one of bands, journey, data, story"]
    assert set_place(plan, "c-01", 9, "none") == ["c-01 has no place 9"]
    assert set_place(plan, "c-01", 1, "picture") == [] and place_of(plan, "c-01", 1)["source"] == "owner"


def test_set_video_moves_the_lessons_one_clip(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V_VIDEO_ON_3), video=True)
    assert set_place(plan, "c-01", 1, "video") == []
    assert (place_of(plan, "c-01", 1)["medium"], place_of(plan, "c-01", 3)["medium"]) == ("video", "none")
    plan["video"] = False
    assert set_place(plan, "c-01", 2, "video") == ["this course makes no video"]


def test_markdown_has_one_table_per_lesson_and_totals(tmp_path):
    md = render_md(build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V), video=True))
    assert "| Place | Heading | Medium | Style | Why | Warnings |" in md and "## Course totals" in md


def long_why(n, words):
    return (f"<section><h2>{n} — Why it breaks</h2><p>Why does this fail? The mistake is subtle. "
            + "word " * words + "</p></section>")


def test_from_course_keeps_one_video_place_per_lesson():
    html = ("<p>Intro.</p>" + long_why(1, 200) + long_why(2, 260)
            + '<div class="nerdit-video" data-nerdit-video="c-01-t9-video"></div>')
    plan = from_course(course_of(html))
    assert place_of(plan, "c-01", 2)["medium"] == "video"
    one = place_of(plan, "c-01", 1)
    assert one["medium"] == "check" and one["detector"] == "video"
    assert one["warnings"] == ["detector says video, but place 2 is the lesson's one video place"]


def test_from_course_proposes_no_video_when_the_course_has_none():
    plan = from_course(course_of("<p>Intro.</p>" + long_why(1, 200)))
    one = place_of(plan, "c-01", 1)
    assert plan["video"] is False and one["medium"] == "check"
    assert one["warnings"] == ["detector says video, but this course has no video"]


def test_build_without_manifests_proposes_no_video_in_a_no_video_run(tmp_path):
    html = long_why(1, 200) + long_why(2, 260)
    plan = build_plan(course_of("<p>" + "Why is this a mistake? " + "word " * 200 + "</p>" + html),
                      concepts_dir_with(tmp_path, None), video=False)
    assert [p["medium"] for p in plan["lessons"][0]["places"] if p["medium"] == "video"] == []


def test_from_course_opening_video_only_in_the_first_lesson():
    long_opening = "<p>Why does this fail? The mistake is subtle. " + "word " * 220 + "</p>"
    clip = '<div class="nerdit-video" data-nerdit-video="c-02-t1-video"></div>'
    course = {"id": "c", "lessons": [{"id": "c-01", "content": "<p>a</p>" + long_why(1, 50) + clip},
                                     {"id": "c-02", "content": long_opening + long_why(1, 50)}]}
    opening = place_of(from_course(course), "c-02", "opening")
    assert opening["medium"] == "check"
    assert opening["warnings"] == ["detector says video, but only lesson 1's opening holds the course intro clip"]


def test_set_updates_the_manifest_and_build_keeps_the_owner_pick(tmp_path):
    import subprocess, sys
    from pathlib import Path
    work = concepts_dir_with(tmp_path, V)
    course_path = work / "course.json"
    course_path.write_text(json.dumps(course_of(LESSON)), encoding="utf-8")
    script = str(Path(__file__).with_name("plan_media.py"))
    def run(*args):
        r = subprocess.run([sys.executable, script, *args], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0, r.stdout + r.stderr
    run("build", "--course", str(course_path), "--concepts-dir", str(work), "--out", str(work))
    run("set", "--plan", str(work / "media-plan.json"), "--lesson", "c-01", "--place", "1", "--medium", "chart")
    visuals = json.loads((work / "c-01.concepts.json").read_text(encoding="utf-8"))["visuals"]
    assert [(v["medium"], v.get("source")) for v in visuals if v["section"] == 1][-1] == ("chart", "owner")
    run("build", "--course", str(course_path), "--concepts-dir", str(work), "--out", str(work))
    one = place_of(json.loads((work / "media-plan.json").read_text(encoding="utf-8")), "c-01", 1)
    assert (one["medium"], one["source"]) == ("chart", "owner")
