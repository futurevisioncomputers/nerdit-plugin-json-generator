from verify_course import Report, verify_structure


def lesson(svg_width: int, inside_output: bool = False) -> dict:
    svg = (f'<svg viewBox="0 0 {svg_width} 200" role="img" aria-label="A figure">'
           '<text fill="var(--nb)">label</text></svg>')
    if inside_output:
        body = (f'<div class="nerdit-run"><div class="nerdit-out"><div class="nerdit-figure">{svg}'
                '<div class="nerdit-figure-caption">Chart output.</div></div></div></div>')
    else:
        body = f'<div class="nerdit-figure">{svg}<div class="nerdit-figure-caption">Cap.</div></div>'
    return {"lessons": [{"id": "x", "content": f'<div class="nerdit-wrapper nerdit-simple">{body}</div>'}]}


def failures(out: dict, contract: str = "v10") -> list[str]:
    rep = Report()
    verify_structure(rep, out, contract)
    return rep.failures


def test_v10_refuses_a_figure_too_wide_to_read_on_a_phone():
    assert any("svg 1 viewBox is 640 wide" in f for f in failures(lesson(640)))
    assert not any("viewBox is" in f for f in failures(lesson(360)))


def test_phone_width_rule_skips_v9_and_run_output_charts():
    assert not any("viewBox is" in f for f in failures(lesson(640), "v9"))
    assert not any("viewBox is" in f for f in failures(lesson(640, inside_output=True)))


def test_outline_items_are_checked_per_lesson():
    from verify_course import Report, verify_outline
    inp = [{"id": "a-01", "outline": ["Routes", "Path parameters"]}, {"id": "a-02"}]
    out = {"lessons": [{"id": "a-01", "content": '<h2 data-outline="1">1 — Routes</h2>'},
                       {"id": "a-02", "content": "<h2>1 — Anything</h2>"}]}
    rep = Report()
    verify_outline(rep, out, inp)
    assert len(rep.failures) == 1 and rep.failures[0].startswith("a-01: outline: outline item 2")


def test_v11_checks_code_accuracy_across_the_course():
    from verify_course import Report, verify_code_accuracy
    spec = ('<script type="application/json" class="nerdit-files-spec">'
            '{"python": "3.12", "files": [{"name": "%s", "from": {"json": []}}]}</script>')
    lessons = [
        {"id": "a-01", "content": spec % "L01-S1-x.csv" + '<p>Run <code>go_now()</code>.</p>'
                                  '<pre data-lang="python"><code>go_now()</code></pre>'},
        {"id": "a-02", "content": spec % "L01-S1-x.csv" + '<p>Call <code>missing_fn()</code>.</p>'
                                  '<pre data-lang="python"><code>t = datetime.utcnow()</code></pre>'},
    ]
    rep = Report()
    verify_code_accuracy(rep, {"lessons": lessons})
    text = "\n".join(rep.failures)
    assert "a-02" in text and "missing_fn()" in text and "utcnow" in text
    assert "must start with L02-" in text and "used twice" in text
    assert not any(f.startswith("a-01") for f in rep.failures), rep.failures


def test_verify_schema_checks_optional_diagnostic_quiz_fields():
    from verify_course import verify_schema
    inp = [{"id": "l1", "title": "One", "description": "d"}]
    good_q = {
        "id": "lesson-1-l1-q1-1",
        "text": "Q?",
        "options": ["A", "B", "C", "D"],
        "correctOptionIndex": 0,
        "cognitiveType": "debug",
        "distractorFeedback": ["Right.", "Wrong B.", "Wrong C.", "Wrong D."],
    }
    bad_q = {
        "id": "lesson-1-l1-q2-1",
        "text": "Q2?",
        "options": ["A", "B", "C", "D"],
        "correctOptionIndex": 0,
        "cognitiveType": "unknown",
        "distractorFeedback": ["Only two", "items"],
    }
    plain_q = {"id": "lesson-1-l1-q3-1", "text": "Q3?", "options": ["A", "B", "C", "D"], "correctOptionIndex": 2}
    assess_qs = [
        {"id": f"assessment-1-l1-q{i}-1", "text": f"AQ{i}?", "options": ["A", "B", "C", "D"], "correctOptionIndex": 0}
        for i in (1, 2, 3)
    ]
    out = {
        "id": "course-x-1",
        "title": "Demo",
        "description": "d",
        "category": "Development",
        "difficulty": "Beginner",
        "instructor": "Future vision",
        "hasExam": True,
        "duration": "8m",
        "createdAt": "2026-01-01T00:00:00Z",
        "updatedAt": "2026-01-01T00:00:00Z",
        "lessonIds": ["l1"],
        "lessons": [{"id": "l1", "title": "One", "content": '<div class="nerdit-wrapper">x</div>',
                     "duration": "8m", "questions": [good_q, bad_q, plain_q]}],
        "assessment": {"passingScore": 70, "examQuestionCount": 20, "questions": assess_qs},
    }
    rep = Report()
    verify_schema(rep, out, inp)
    joined = "\n".join(rep.failures)
    assert "cognitiveType valid" in joined
    assert "distractorFeedback must be 4 non-empty strings" in joined
    assert "lesson-1-l1-q1-1" not in joined
    assert "lesson-1-l1-q3-1" not in joined


def test_verify_structure_validates_nerdit_tests_blocks():
    good_html = (
        '<div class="nerdit-wrapper nerdit-simple"><section><h2>1 — Filter</h2>'
        '<div class="nerdit-tryit" data-lang="python">'
        '<textarea class="nerdit-tryit-editor">print(1)</textarea>'
        '<script type="application/json" class="nerdit-tests">'
        '{"hints": ["Check filter"], "tests": [{"label": "Sums paid", "assert": "True"}]}'
        '</script></div></section></div>'
    )
    bad_html = (
        '<div class="nerdit-wrapper nerdit-simple">'
        '<script type="application/json" class="nerdit-tests">{"tests": []}</script>'
        '</div>'
    )
    assert not any("nerdit-tests" in f for f in failures({"lessons": [{"id": "l1", "content": good_html}]}))
    bad_failures = "\n".join(failures({"lessons": [{"id": "l2", "content": bad_html}]}))
    assert "must sit inside .nerdit-tryit" in bad_failures
    assert "non-empty tests list" in bad_failures


def test_a_motion_block_counts_as_the_lessons_visual():
    # references/motion.md: a motion visual may replace a lesson's only figure (Lesson 1 pilot, 2026-12-09).
    block = ('<div class="nerdit-motion" data-style="journey" data-nerdit-img="x-motion1">'
             '<script type="application/json" class="nerdit-motion-spec">{"v":1}</script>'
             '<ol class="nerdit-motion-fallback"><li>a</li></ol>'
             '<div class="nerdit-figure-caption">Cap.</div></div>')
    bare = {"lessons": [{"id": "x", "content": '<div class="nerdit-wrapper nerdit-simple"><p>Text.</p></div>'}]}
    moving = {"lessons": [{"id": "x", "content": f'<div class="nerdit-wrapper nerdit-simple">{block}</div>'}]}
    assert any("no nerdit-figure" in f for f in failures(bare))
    assert not any("no nerdit-figure" in f for f in failures(moving))
    assert not any("no nerdit-figure" in f for f in failures(moving, "v11"))
