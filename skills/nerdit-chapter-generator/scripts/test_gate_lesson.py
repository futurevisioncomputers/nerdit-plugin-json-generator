import json

import pytest

from gate_lesson import gate

LESSON = """<div class="nerdit-wrapper nerdit-simple" style="counter-reset:practical-counter challenge-counter;">
<h1>Counting rows</h1>
<section><h2>1 — Count rows</h2>
<p>You count rows with one query.</p>
<div class="nerdit-figure" data-visual="value-table" style="max-width:440px"><table class="nerdit-vtable"><tr><td>3 rows</td><td>count 3</td></tr></table><div class="nerdit-figure-caption">Three rows give a count of 3.</div></div>
<h3 class="nerdit-runhead">SELECT 1 AS n <span class="why">— see one value come back</span></h3>
<p>The query returns the number one.</p>
<div class="nerdit-run"><div class="nerdit-in"><span class="nerdit-tag">You type</span><pre data-lang="sql"><code>SELECT 1 AS n;</code></pre></div><div class="nerdit-out"><span class="nerdit-tag">SQL shows</span><pre><code>+---+
| n |
+---+
| 1 |
+---+</code></pre></div></div>
<div class="nerdit-predict"><div class="nerdit-predict-head">🤔 Try It</div><p>What does SELECT 2 return?</p><details class="nerdit-predict-answer"><summary>Show answer</summary><p>It returns 2.</p></details></div>
</section></div>"""


def q(text):
    return {"text": text, "options": ["A", "B", "C", "D"], "correctOptionIndex": 0}


QUIZ = {"lessonQuestions": [q("What does SELECT 1 return?"), q("Which word names a column?"), q("What ends a statement?")],
        "assessmentQuestions": [q("Which query counts rows?"), q("What does AS do?"), q("Which result shows one row?")]}
CONCEPTS = {"teaches": ["SELECT", "AS", "result table", "column alias", "statement"], "uses": []}


def setup(tmp_path, html=LESSON):
    d = tmp_path / "w"
    d.mkdir()
    (d / "c-01.html").write_text(html, encoding="utf-8")
    (d / "c-01.quiz.json").write_text(json.dumps(QUIZ), encoding="utf-8")
    (d / "c-01.concepts.json").write_text(json.dumps(CONCEPTS), encoding="utf-8")
    inp = tmp_path / "course-c_input.json"
    inp.write_text(json.dumps([{"id": "c-01", "title": "Counting rows",
                                "description": "Count the rows in a table with one short query and read the answer."}]),
                   encoding="utf-8")
    return inp, d


def test_a_clean_lesson_passes(tmp_path):
    inp, d = setup(tmp_path)
    fails, _ = gate(inp, d, "c-01")
    assert fails == []


def _with_outline(inp, outline):
    lessons = json.loads(inp.read_text(encoding="utf-8"))
    lessons[0]["outline"] = outline
    inp.write_text(json.dumps(lessons), encoding="utf-8")


def test_gate_fails_an_outline_item_the_lesson_does_not_tag(tmp_path):
    inp, d = setup(tmp_path)
    _with_outline(inp, ["Count rows", "Name the result with `AS`"])
    fails, _ = gate(inp, d, "c-01")
    assert [f for f in fails if f.startswith("outline:")] and all("item" in f for f in fails if f.startswith("outline:"))


def test_gate_passes_when_every_outline_item_is_tagged(tmp_path):
    tagged = LESSON.replace("<h2>1 — Count rows</h2>", '<h2 data-outline="1">1 — Count rows</h2>').replace(
        '<h3 class="nerdit-runhead">', '<h3 class="nerdit-runhead" data-outline="2">')
    inp, d = setup(tmp_path, tagged)
    _with_outline(inp, ["Count rows", "Name the result with `AS`"])
    fails, _ = gate(inp, d, "c-01")
    assert fails == []


def test_wrong_output_and_banned_phrase_fail(tmp_path):
    bad = LESSON.replace("| 1 |", "| 2 |").replace("You count rows", "You delve into rows")
    inp, d = setup(tmp_path, bad)
    fails, _ = gate(inp, d, "c-01")
    assert any(f.startswith("sql:") for f in fails)
    assert any(f.startswith("voice:") for f in fails)


def test_refresh_guard_runs_when_before_dir_is_given(tmp_path):
    inp, d = setup(tmp_path)
    before = tmp_path / "before"
    before.mkdir()
    for f in d.iterdir():
        (before / f.name).write_bytes(f.read_bytes())
    (d / "c-01.html").write_text(LESSON.replace("You count rows with one query.", "Rows get counted."),
                                 encoding="utf-8")
    fails, _ = gate(inp, d, "c-01", before_dir=before, modes={"figures"})
    assert any(f.startswith("refresh:") for f in fails)


def test_missing_lesson_file_raises(tmp_path):
    inp, d = setup(tmp_path)
    (d / "c-01.quiz.json").unlink()
    with pytest.raises(FileNotFoundError):
        gate(inp, d, "c-01")


def test_refresh_does_not_fail_on_a_banned_phrase_it_inherited(tmp_path):
    old = LESSON.replace("You count rows with one query.", "You count rows with one robust query.")
    inp, d = setup(tmp_path, old)
    before = tmp_path / "before"
    before.mkdir()
    for f in d.iterdir():
        (before / f.name).write_bytes(f.read_bytes())
    fails, warns = gate(inp, d, "c-01", before_dir=before, modes={"figures"})
    assert not any(f.startswith("voice:") for f in fails)
    assert any("robust" in w for w in warns)


from pyodide_engine import engine_available  # noqa: E402

PY_RUN = ('<div class="nerdit-run"><div class="nerdit-in"><span class="nerdit-tag">You type</span>'
          '<pre data-lang="python"><code>print(2 + 2)</code></pre></div><div class="nerdit-out">'
          '<span class="nerdit-tag">Python shows</span><pre><code>4</code></pre></div></div>')
SQL_RUN = LESSON[LESSON.index('<div class="nerdit-run">'):LESSON.index('<div class="nerdit-predict">')]
PY_LESSON = LESSON.replace(SQL_RUN, PY_RUN).replace("SELECT 1 AS n <span", "print(2 + 2) <span")


@pytest.mark.skipif(not engine_available()[0], reason=engine_available()[1])
def test_gate_runs_python_checks(tmp_path):
    inp, d = setup(tmp_path, PY_LESSON)
    assert not [f for f in gate(inp, d, "c-01")[0] if f.startswith("python:")]
    (d / "c-01.html").write_text(PY_LESSON.replace("<code>4</code>", "<code>5</code>"), encoding="utf-8")
    assert any(f.startswith("python:") and "'5'" in f for f in gate(inp, d, "c-01")[0])


def test_gate_fails_when_engine_missing_for_python_lessons(tmp_path, monkeypatch):
    monkeypatch.setenv("NERDIT_PYODIDE_DIR", str(tmp_path))
    inp, d = setup(tmp_path, PY_LESSON)
    assert "python: engine missing (tools/pyodide/README.md)" in gate(inp, d, "c-01")[0]
    sql_dir = tmp_path / "sql"
    sql_dir.mkdir()
    inp, d = setup(sql_dir)  # an SQL lesson does not need the engine
    assert not [f for f in gate(inp, d, "c-01")[0] if f.startswith("python:")]


def test_gate_reports_stale_screen(tmp_path):
    from render_screens import render_lesson
    from test_screens import ADS, ADS_TEXT, block
    with_screen = LESSON.replace("<p>You count rows with one query.</p>",
                                 f"<p>You count rows with one query.</p><p>{ADS_TEXT}</p>{block(ADS)}")
    drawn, problems = render_lesson(with_screen)
    assert problems == []
    stale = drawn.replace('"goal": "Start a sales campaign"', '"goal": "Begin a sales campaign"')
    inp, d = setup(tmp_path, stale)
    fails, _ = gate(inp, d, "c-01")
    assert "screen: ads-new: drawn screen is out of date; run render_screens.py" in fails


def test_gate_fails_an_svg_number_the_lesson_never_states_even_without_a_world(tmp_path):
    figure = ('<div class="nerdit-figure" data-visual="diagram" style="max-width:440px">'
              '<svg viewBox="0 0 300 60" role="img" aria-label="Row counts"><text x="10" y="30">3 rows</text>'
              '<text x="10" y="50">₹4,000</text></svg><div class="nerdit-figure-caption">Counts.</div></div>')
    with_figure = LESSON.replace("<p>You count rows with one query.</p>",
                                 "<p>You count rows with one query.</p>" + figure)
    inp, d = setup(tmp_path, with_figure)
    fails, _ = gate(inp, d, "c-01")
    assert "labels: figure svg 1: draws 4,000, which the lesson and its seed never state" in fails
    assert not any("draws 3," in f for f in fails)


# The gate runs every per-lesson accuracy check (plan checks a, c, f, g, h and prose-code).

def with_quiz(tmp_path, html, quiz):
    inp, d = setup(tmp_path, html)
    (d / "c-01.quiz.json").write_text(json.dumps(quiz), encoding="utf-8")
    return inp, d


def test_gate_fails_prose_naming_code_the_page_lacks(tmp_path):
    bad = LESSON.replace("<p>You count rows with one query.</p>",
                         "<p>You count rows with <code>COUNT(id)</code> in one query.</p>")
    inp, d = setup(tmp_path, bad)
    fails, _ = gate(inp, d, "c-01")
    assert any(f.startswith("prose-code:") and "COUNT(id)" in f for f in fails), fails


def test_gate_fails_a_wrongly_marked_quiz_answer(tmp_path):
    quiz = json.loads(json.dumps(QUIZ))
    quiz["lessonQuestions"][0] = {"text": "What does `SELECT 1 AS n;` return?", "options": ["0", "1", "2", "3"],
                                  "correctOptionIndex": 0}
    inp, d = with_quiz(tmp_path, LESSON.replace("<section>", '<script type="text/plain" id="s1">'
                                                "CREATE TABLE t (a INT);</script><section>", 1), quiz)
    fails, _ = gate(inp, d, "c-01")
    assert any(f.startswith("quiz:") and "option 2" in f for f in fails), fails


def test_gate_fails_deprecated_code_and_bad_file_names(tmp_path):
    spec = ('<script type="application/json" class="nerdit-files-spec">'
            '{"python": "3.12", "files": [{"name": "L02-S1-Wrong.csv", "from": {"json": []}}]}</script>')
    bad = LESSON.replace("<h1>Counting rows</h1>", "<h1>Counting rows</h1>" + spec).replace(
        "<p>The query returns the number one.</p>",
        '<p>The query returns the number one.</p><pre data-lang="python"><code>from datetime import datetime\n'
        'stamp = datetime.utcnow()</code></pre>')
    inp, d = setup(tmp_path, bad)
    fails, _ = gate(inp, d, "c-01")
    assert any(f.startswith("modern:") and "utcnow" in f for f in fails), fails
    assert any(f.startswith("files:") and "L01-" in f for f in fails), fails


def test_gate_fails_a_python_answer_with_no_output(tmp_path, monkeypatch):
    import gate_lesson
    monkeypatch.setattr(gate_lesson, "engine_available", lambda: (True, ""))
    monkeypatch.setattr(gate_lesson, "has_python", lambda html: True)
    monkeypatch.setattr(gate_lesson, "check_python", lambda html: {
        "mismatch": [], "tryit_fail": [], "offline": [], "answer_fail": ["practice task 1: shows no output"]})
    inp, d = setup(tmp_path)
    fails, _ = gate(inp, d, "c-01")
    assert "python: practice task 1: shows no output" in fails


# --run-dir: offline examples and practice answers run in real Python inside the gate.
OFFLINE_RUN = PY_RUN.replace('<div class="nerdit-run">', '<div class="nerdit-run" data-run="offline">')
TASK = ('<div class="nerdit-task">Task 1: count again.<details class="nerdit-solution"><summary>Solution</summary>'
        '<pre data-lang="python"><code>print(client)</code></pre></details></div>')


def test_gate_runs_offline_examples_and_practice_answers_with_a_run_dir(tmp_path):
    import sys
    html = LESSON.replace(SQL_RUN, OFFLINE_RUN).replace("</section></div>", TASK + "</section></div>")
    inp, d = setup(tmp_path, html)
    assert not [f for f in gate(inp, d, "c-01")[0] if f.startswith("run:")]            # off by default
    py = f"{sys.version_info.major}.{sys.version_info.minor}"
    fails = [f for f in gate(inp, d, "c-01", run_dir=tmp_path / "gate-run", requirements="", pythons=(py,))[0]
             if f.startswith("run:")]
    assert fails == ["run: practice answers: run after every example on the page, in page order, they stop "
                     "with \"NameError: name 'client' is not defined\"; make each answer build what it needs"]
    (d / "c-01.html").write_text(html.replace("print(client)", "print(2 + 3)").replace("<code>4</code>", "<code>5</code>"),
                                 encoding="utf-8")
    fails = [f for f in gate(inp, d, "c-01", run_dir=tmp_path / "gate-run", requirements="", pythons=(py,))[0]
             if f.startswith("run:")]
    assert len(fails) == 1 and "example 1" in fails[0] and "Python prints '4'" in fails[0]


def _with_program(walk=""):
    from test_check_python_outputs import program_line
    prog = program_line("x1 = 1\nx2 = 2", None, "", file="tiny.py") + walk
    return LESSON.replace("</section></div>", prog + "</section></div>")


def test_gate_fails_a_program_without_a_full_walk_for_a_new_course(tmp_path):
    inp, d = setup(tmp_path, _with_program())
    fails, warns = gate(inp, d, "c-01", new_course=True)
    assert any(f.startswith("walk:") for f in fails)
    fails, warns = gate(inp, d, "c-01")
    assert not any(f.startswith("walk:") for f in fails) and any(w.startswith("walk:") for w in warns)


def test_gate_runs_the_program_rules(tmp_path):
    big = _with_program().replace("x1 = 1\nx2 = 2", "\n".join(f"x{i} = {i}" for i in range(81)))
    inp, d = setup(tmp_path, big)
    fails, _ = gate(inp, d, "c-01")
    assert any("verify:" in f and "80" in f for f in fails)


def _video_part(d, html=LESSON):
    import hashlib
    part = {"lessonId": "c-01", "htmlSha256": hashlib.sha256(html.encode("utf-8")).hexdigest(), "language": "hi",
            "scenes": [], "practise": [], "skipTopics": [{"topic": 1, "reason": "the query is shown on the page"}]}
    (d / "c-01.video.json").write_text(json.dumps(part), encoding="utf-8")


def test_gate_with_video_needs_the_lessons_video_part(tmp_path):
    inp, d = setup(tmp_path)
    fails, _ = gate(inp, d, "c-01", video=True)
    assert any(f.startswith("video:") and "c-01.video.json" in f for f in fails)


def test_gate_with_video_accepts_a_valid_part_and_ignores_it_without_the_flag(tmp_path):
    inp, d = setup(tmp_path)
    _video_part(d)
    fails, _ = gate(inp, d, "c-01", video=True)
    assert not any(f.startswith("video:") for f in fails), fails
    (d / "c-01.video.json").unlink()
    fails, _ = gate(inp, d, "c-01")
    assert not any(f.startswith("video:") for f in fails)


def test_gate_counts_setup_shown_in_an_earlier_lesson_on_disk(tmp_path):
    from test_check_python_outputs import program_line
    server = 'from flask import Flask\napp = Flask(__name__)\nif __name__ == "__main__":\n    app.run()'
    html = LESSON.replace("</section></div>", program_line(server, None, file="hi.py", offline=False)
                          + '<div class="nerdit-terminal"><span class="nerdit-cmd">python hi.py</span></div>'
                          + "</section></div>")
    inp, d = setup(tmp_path, html)
    lessons = json.loads(inp.read_text(encoding="utf-8"))
    fails, _ = gate(inp, d, "c-01", new_course=True)
    assert any("pip install" in f for f in fails)
    setup_page = LESSON.replace("</section></div>", '<div class="nerdit-terminal"><span class="nerdit-cmd">'
                                "pip install flask</span></div></section></div>")
    (d / "c-00.html").write_text(setup_page, encoding="utf-8")
    inp.write_text(json.dumps([{"id": "c-00", "title": "Setup", "description": "Install it."}] + lessons),
                   encoding="utf-8")
    fails, _ = gate(inp, d, "c-01", new_course=True)
    assert not any("pip install" in f for f in fails)


def test_gate_checks_pictures_for_new_courses_only(tmp_path):
    from render_pictures import render_lesson
    from test_pictures import ROLES, ROLES_TEXT, block
    with_picture = LESSON.replace("<p>You count rows with one query.</p>",
                                  f"<p>You count rows with one query.</p><p>{ROLES_TEXT}</p>{block(ROLES)}")
    drawn, problems = render_lesson(with_picture)
    assert problems == []
    inp, d = setup(tmp_path, drawn)
    fails, _ = gate(inp, d, "c-01", new_course=True)
    assert fails == []
    fails, _ = gate(inp, d, "c-01")
    assert ("picture: excel-roles: pictures are for new courses only (owner 2026-12-01); "
            "pass --new-course for a new course") in fails


def test_gate_accepts_a_picture_the_writer_has_not_drawn_yet(tmp_path):
    from test_pictures import ROLES, ROLES_TEXT, block
    undrawn = LESSON.replace("<p>You count rows with one query.</p>",
                             f"<p>You count rows with one query.</p><p>{ROLES_TEXT}</p>{block(ROLES)}")
    inp, d = setup(tmp_path, undrawn)
    fails, _ = gate(inp, d, "c-01", new_course=True)
    assert fails == []


def test_gate_without_medium_fields_adds_no_media_messages(tmp_path):
    inp, d = setup(tmp_path)
    fails, warns = gate(inp, d, "c-01")
    assert not [m for m in fails + warns if m.startswith("media:")]


def test_gate_fails_a_place_with_two_media(tmp_path):
    html = LESSON.replace("</section>", '<div class="nerdit-video" data-nerdit-video="c-01-t1-video"></div></section>')
    inp, d = setup(tmp_path, html)
    concepts = dict(CONCEPTS, visuals=[{"section": 1, "visual": "value-table", "illustration": None,
                                        "medium": "picture", "style": None, "why": "one table"}])
    (d / "c-01.concepts.json").write_text(json.dumps(concepts), encoding="utf-8")
    fails, _ = gate(inp, d, "c-01")
    assert "media: place 1: 2 media elements (picture, video); a place holds one" in fails


def test_refresh_run_skips_the_media_check(tmp_path):
    html = LESSON.replace("</section>", '<div class="nerdit-video" data-nerdit-video="c-01-t1-video"></div></section>')
    inp, d = setup(tmp_path, html)
    concepts = dict(CONCEPTS, visuals=[{"section": 1, "visual": "value-table", "illustration": None,
                                        "medium": "picture", "style": None, "why": "one table"}])
    (d / "c-01.concepts.json").write_text(json.dumps(concepts), encoding="utf-8")
    before = tmp_path / "before"
    before.mkdir()
    for f in d.iterdir():
        (before / f.name).write_bytes(f.read_bytes())
    fails, warns = gate(inp, d, "c-01", before_dir=before, modes={"figures"})
    assert not [m for m in fails + warns if m.startswith("media:")]
