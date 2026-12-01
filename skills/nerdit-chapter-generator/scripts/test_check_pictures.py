"""check_pictures.py: the gate's picture check (figures.md §19–20), new courses only."""
import json

from check_pictures import check_lesson, main
from render_pictures import render_lesson
from test_pictures import BOTH_TEXT, ROLES, ROLES_TEXT, TIMES, block, lesson

NEW_ONLY = ("excel-roles: pictures are for new courses only (owner 2026-12-01); "
            "pass --new-course for a new course")


def rendered(text=BOTH_TEXT, *specs):
    html, problems = render_lesson(lesson(text, *(specs or (ROLES, TIMES))))
    assert problems == []
    return html


def test_clean_rendered_lesson_passes_for_a_new_course():
    assert check_lesson(rendered(), new_course=True) == ([], [])


def test_pictures_fail_without_new_course():
    fails, _ = check_lesson(rendered(ROLES_TEXT, ROLES))
    assert fails == [NEW_ONLY]


def test_a_lesson_without_pictures_passes_either_way():
    html = lesson(ROLES_TEXT)
    assert check_lesson(html) == ([], []) and check_lesson(html, new_course=True) == ([], [])


def test_spec_problems_are_reported():
    fails, _ = check_lesson(lesson(ROLES_TEXT.replace("Business analyst and ", ""), ROLES), new_course=True)
    assert "excel-roles: 'Business analyst' is not in the lesson" in fails


def test_layout_problems_are_reported():
    spec = json.loads(json.dumps(ROLES))
    spec["items"][0]["label"] = "Supercalifragilisticexpialidocious"
    fails, _ = check_lesson(lesson(ROLES_TEXT + " Supercalifragilisticexpialidocious", spec), new_course=True)
    assert fails == ["excel-roles: a word in 'Supercalifragilisticexpialidocious' is wider than its card"]


def test_missing_drawing_fails():
    fails, _ = check_lesson(lesson(ROLES_TEXT, ROLES), new_course=True)
    assert fails == ["excel-roles: no drawn picture; run render_pictures.py"]


def test_stale_drawing_fails():
    html = rendered(ROLES_TEXT, ROLES).replace('"caption": "Four roles use it daily."',
                                               '"caption": "Four roles use it every day."')
    fails, _ = check_lesson(html, new_course=True)
    assert fails == ["excel-roles: drawn picture is out of date; run render_pictures.py"]


def test_older_renderer_fails():
    html = rendered(ROLES_TEXT, ROLES).replace('data-picture-v="1"', 'data-picture-v="0"')
    fails, _ = check_lesson(html, new_course=True)
    assert fails == ["excel-roles: drawn by an older renderer; run render_pictures.py"]


def test_moved_drawing_fails():
    html = rendered(ROLES_TEXT, ROLES).replace("</script>", "</script><p>Between.</p>", 1)
    fails, _ = check_lesson(html, new_course=True)
    assert fails == ["excel-roles: the drawing is not right after its spec; run render_pictures.py"]


def test_orphan_and_double_drawings_fail():
    html = rendered(ROLES_TEXT, ROLES)
    start = html.index('<div class="nerdit-figure"')
    end = html.index("</div></div>", start) + len("</div></div>")
    figure = html[start:end]
    orphan = html.replace(block(ROLES), "")
    assert check_lesson(orphan, new_course=True)[0] == [
        "excel-roles: a drawn picture has no spec; run render_pictures.py"]
    double = html.replace(figure, figure + figure)
    assert "excel-roles: the picture is drawn twice; run render_pictures.py" in check_lesson(double, new_course=True)[0]


def test_cli_checks_every_lesson(tmp_path, capsys):
    course = {"lessons": [{"id": "l1", "content": rendered(ROLES_TEXT, ROLES)}]}
    path = tmp_path / "course.json"
    path.write_text(json.dumps(course), encoding="utf-8")
    assert main(["--course", str(path), "--new-course"]) == 0
    assert "OK: 0 picture failure(s) in 1 lesson(s)" in capsys.readouterr().out
    assert main(["--course", str(path)]) == 1
    assert f"l1: FAIL {NEW_ONLY}" in capsys.readouterr().out


def test_the_writer_gate_accepts_a_valid_picture_not_drawn_yet():
    html = lesson(ROLES_TEXT, ROLES)
    assert check_lesson(html, new_course=True, need_drawing=False) == ([], [])
    assert check_lesson(html, new_course=True) == (["excel-roles: no drawn picture; run render_pictures.py"], [])
    stale = rendered(ROLES_TEXT, ROLES).replace('"caption": "Four roles use it daily."',
                                                '"caption": "Four roles use it every day."')
    assert check_lesson(stale, new_course=True, need_drawing=False)[0] == [
        "excel-roles: drawn picture is out of date; run render_pictures.py"]


def test_a_list_id_gives_a_line_not_a_crash():
    spec = json.loads(json.dumps(ROLES))
    spec["id"] = {"x": 1}
    fails, _ = check_lesson(lesson(ROLES_TEXT, spec), new_course=True)
    assert "?: id must be a slug" in fails
