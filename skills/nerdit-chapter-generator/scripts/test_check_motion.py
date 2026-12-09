import json
import subprocess
import sys
from pathlib import Path

import check_motion as cm
import motion as mo

HERE = Path(__file__).resolve().parent

SECTION_1 = ('<h2>1 — Python and Its Interpreter</h2>\n'
             '<p>Save the line in a file called sales_report.py, then run the file.</p>\n'
             '<pre><code>print(1200 + 850)</code></pre>\n'
             '<div class="nerdit-output"><div class="nerdit-output-label">OUTPUT</div><pre>2050</pre></div>\n')
SECTION_2 = '<h2>2 — Showing Results with print()</h2>\n<p>Print a line of text for the report.</p>\n'


def journey(badge="Python is working"):
    return {"v": 1, "style": "journey", "label": "Your file goes into the interpreter.",
            "traveller": {"label": "sales_report.py", "icon": "file"},
            "stations": [{"label": "Your file", "note": "sales_report.py", "icon": "file", "badge": "saved"},
                         {"label": "Python interpreter", "note": "reads each line", "icon": "terminal",
                          "badge": "reading"},
                         {"label": "Output", "note": "on your screen", "icon": "screen", "badge": badge}]}


def story(says="Save it once and run it again tomorrow."):
    return {"v": 1, "style": "story", "label": "Meera saves her script.",
            "cast": [{"id": "owner", "name": "Meera"}, {"id": "robot", "name": "Python"}],
            "panels": [{"who": "owner", "says": "I retype my report every day.", "props": [{"icon": "clock"}]},
                       {"who": "robot", "says": says, "props": []}]}


def bands():
    return {"v": 1, "style": "bands", "label": "The course in two stages.", "title": "Course map",
            "stages": [{"label": "Python basics", "note": "first scripts",
                        "steps": [{"label": "Run a script", "note": "print results", "icon": "terminal"}]},
                       {"label": "pandas analysis", "note": "tables of data",
                        "steps": [{"label": "Load data", "note": "read a file", "icon": "table"}]}]}


def data(rows=(("Surat", 1200), ("Vesu", 850))):
    return {"v": 1, "style": "data", "label": "Sales rows are added up.", "columns": ["branch", "sales"],
            "rows": [list(r) for r in rows],
            "steps": [{"caption": "Two branches report sales.", "ops": [{"op": "highlight", "cols": [1]}]},
                      {"caption": "Python adds them up.", "ops": [{"op": "result", "columns": ["total"],
                                                                    "rows": [[2050]]}]}]}


def block(spec, vid, siblings=None, items=None, raw=None, read=False):
    style = spec["style"]
    if siblings is None:
        siblings = style in ("journey", "data")
    lis = "".join(f"<li>{i}</li>" for i in (items if items is not None else mo.fallback_items(spec)))
    out = (f'<p class="nerdit-visual-intro" data-nerdit-img="{vid}">Watch it happen.</p>\n'
           f'<div class="nerdit-motion" data-style="{style}" data-nerdit-img="{vid}">\n'
           f'  <script type="application/json" class="nerdit-motion-spec">{raw or json.dumps(spec)}</script>\n'
           f'  <ol class="nerdit-motion-fallback">{lis}</ol>\n'
           f'  <div class="nerdit-figure-caption">The interpreter reads the file.</div>\n</div>\n')
    if read:
        out += f'<ol class="nerdit-visual-read" data-nerdit-img="{vid}"><li>Follow the token.</li></ol>\n'
    if siblings:
        out += (f'<div class="nerdit-predict" data-nerdit-img="{vid}"><div class="nerdit-predict-head">Try It</div>'
                f'<p>What runs the file?</p></div>\n')
    return out


def lesson(*parts_before_s1, s1_extra="", loader=True, after=""):
    html = "".join(parts_before_s1) + SECTION_1 + s1_extra
    if loader and ("nerdit-motion" in html or "nerdit-motion" in after):
        html += cm.LOADER + "\n"
    return html + SECTION_2 + after


def test_clean_lesson_passes():
    assert cm.check_lesson(lesson(s1_extra=block(journey(), "py01-m1"))) == []


def test_no_motion_no_problems():
    assert cm.check_lesson(SECTION_1 + SECTION_2) == []


def test_story_after_first_section_fails():
    errors = cm.check_lesson(lesson(s1_extra=block(story(), "py01-m1")))
    assert any("story" in e and "before" in e for e in errors)


def test_story_before_first_section_passes():
    assert cm.check_lesson(lesson(block(story(), "py01-m0"))) == []


def test_two_stories_fail():
    errors = cm.check_lesson(lesson(block(story(), "py01-m0"), block(story(), "py01-m9")))
    assert any("one story" in e for e in errors)


def test_two_bands_fail():
    errors = cm.check_lesson(lesson(block(bands(), "py01-m0"), block(bands(), "py01-m9")))
    assert any("one bands" in e for e in errors)


def test_number_not_in_lesson_fails():
    errors = cm.check_lesson(lesson(s1_extra=block(journey(badge="3 lines skipped"), "py01-m1")))
    assert len(errors) == 1 and "'3'" in errors[0]


def test_number_in_lesson_passes():
    assert cm.check_lesson(lesson(s1_extra=block(journey(badge="2050"), "py01-m1"))) == []


def test_comma_number_matches_digit_run():
    assert cm.check_lesson(lesson(s1_extra=block(journey(badge="1,200 first"), "py01-m1"))) == []


def test_data_row_not_in_lesson_fails():
    errors = cm.check_lesson(lesson(s1_extra=block(data(rows=(("Pune", 900), ("Vesu", 850))), "py01-m1")))
    assert any("'Pune'" in e for e in errors) and any("'900'" in e for e in errors)


def test_long_bubble_fails():
    long = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen"
    errors = cm.check_lesson(lesson(block(story(says=long), "py01-m0")))
    assert any("16 words" in e for e in errors)


def test_hex_colour_fails():
    html = lesson(s1_extra=block(journey(), "py01-m1").replace('class="nerdit-figure-caption"',
                                                                'class="nerdit-figure-caption" style="color:#2563eb"'))
    assert any("hex" in e for e in cm.check_lesson(html))


def test_raw_tag_in_spec_fails():
    spec = journey()
    raw = json.dumps(spec).replace("reads each line", "reads <b>each</b> line")
    errors = cm.check_lesson(lesson(s1_extra=block(spec, "py01-m1", raw=raw)))
    assert any("\\u003c" in e for e in errors)


def test_fallback_mismatch_fails():
    errors = cm.check_lesson(lesson(s1_extra=block(journey(), "py01-m1", items=["Your file", "Output"])))
    assert any("fallback" in e for e in errors)


def test_loader_missing_or_twice_fails():
    errors = cm.check_lesson(lesson(s1_extra=block(journey(), "py01-m1"), loader=False))
    assert any("loader" in e for e in errors)
    twice = lesson(s1_extra=block(journey(), "py01-m1")) + cm.LOADER
    assert any("loader" in e for e in cm.check_lesson(twice))


def test_loader_before_first_block_fails():
    html = cm.LOADER + "\n" + SECTION_1 + block(journey(), "py01-m1") + SECTION_2
    assert any("loader" in e for e in cm.check_lesson(html))


def test_spec_over_4096_bytes_fails():
    spec = journey()
    raw = json.dumps(spec) + " " * 4100
    errors = cm.check_lesson(lesson(s1_extra=block(spec, "py01-m1", raw=raw)))
    assert any("4096" in e for e in errors)


def test_siblings():
    errors = cm.check_lesson(lesson(s1_extra=block(journey(), "py01-m1", siblings=False)))
    assert any("check question" in e for e in errors)
    errors = cm.check_lesson(lesson(block(story(), "py01-m0", siblings=True)))
    assert any("check question" in e for e in errors)


def test_motion_visual_carries_no_reading_steps():
    # The animation steps through the process itself; a numbered list under it repeats it.
    for spec, vid in ((journey(), "py01-m1"), (story(), "py01-m0")):
        errors = cm.check_lesson(lesson(s1_extra=block(spec, vid, read=True)))
        assert any("no reading steps" in e for e in errors), errors


def test_style_attribute_must_match_spec():
    html = lesson(s1_extra=block(journey(), "py01-m1").replace('data-style="journey"', 'data-style="data"'))
    assert any("data-style" in e for e in cm.check_lesson(html))


def test_invalid_spec_reported():
    spec = journey()
    spec["stations"][0]["icon"] = "unicorn"
    errors = cm.check_lesson(lesson(s1_extra=block(spec, "py01-m1")))
    assert any("unicorn" in e for e in errors)


def test_cli_course_file(tmp_path):
    course = {"id": "c", "lessons": [
        {"id": "good", "content": lesson(s1_extra=block(journey(), "py01-m1"))},
        {"id": "bad", "content": lesson(s1_extra=block(journey(badge="3 lines skipped"), "py02-m1"))}]}
    path = tmp_path / "course.json"
    path.write_text(json.dumps(course), encoding="utf-8")
    run = subprocess.run([sys.executable, str(HERE / "check_motion.py"), "--course", str(path)],
                         capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 1
    lines = [ln for ln in run.stdout.splitlines() if ln.strip()]
    assert len(lines) == 1 and lines[0].startswith("bad: ")
    ok = subprocess.run([sys.executable, str(HERE / "check_motion.py"), "--course", str(path), "--lesson", "good"],
                        capture_output=True, text=True, encoding="utf-8")
    assert ok.returncode == 0 and ok.stdout.strip() == ""
