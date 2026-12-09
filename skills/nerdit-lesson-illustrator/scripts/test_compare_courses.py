"""compare_courses.py: an existing course changed only where the owner allowed it, and still fits one
Firestore document (the admin stores a whole course in one doc; Firestore caps a doc near 1 MiB)."""
import copy
import json
import subprocess
import sys
from pathlib import Path

from compare_courses import compare

BEFORE = {"id": "course-x-1", "title": "X", "description": "d", "lessons": [
    {"id": "a", "title": "A", "content": "<p>a</p>", "duration": "30 min", "questions": [{"q": "1"}]},
    {"id": "b", "title": "B", "content": "<p>b</p>", "duration": "30 min", "questions": [{"q": "2"}]}]}


def changed(edits: dict):
    after = copy.deepcopy(BEFORE)
    for (lid, key), value in edits.items():
        next(l for l in after["lessons"] if l["id"] == lid)[key] = value
    return after


def test_compare_only_allowed_lesson_changed_passes():
    after = changed({("a", "content"): "<p>a</p><div class=\"nerdit-motion\"></div>"})
    assert compare(BEFORE, after, {"a"}) == []


def test_compare_other_lesson_changed_fails():
    after = changed({("a", "content"): "<p>a2</p>", ("b", "title"): "B2"})
    problems = compare(BEFORE, after, {"a"})
    assert any("b" in p and "title" in p for p in problems), problems
    assert not any("lesson a" in p for p in problems), problems


def test_compare_questions_changed_fails():
    after = changed({("a", "questions"): [{"q": "changed"}]})
    assert any("questions" in p for p in compare(BEFORE, after, {"a"}))


def test_compare_lesson_order_and_course_fields():
    after = copy.deepcopy(BEFORE)
    after["lessons"].reverse()
    assert any("order" in p for p in compare(BEFORE, after, {"a", "b"}))
    after = copy.deepcopy(BEFORE)
    after["title"] = "Y"
    assert any("title" in p for p in compare(BEFORE, after, {"a"}))


def test_over_doc_limit_fails():
    after = changed({("a", "content"): "x" * 1_000_000})
    assert any("1,000,000" in p for p in compare(BEFORE, after, {"a"}))


def test_cli_exit_codes(tmp_path):
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps(BEFORE), encoding="utf-8")
    script = str(Path(__file__).with_name("compare_courses.py"))
    after.write_text(json.dumps(changed({("a", "content"): "<p>new</p>"})), encoding="utf-8")
    ok = subprocess.run([sys.executable, script, "--before", str(before), "--after", str(after), "--allow", "a"],
                        capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout + ok.stderr
    bad = subprocess.run([sys.executable, script, "--before", str(before), "--after", str(after), "--allow", "b"],
                         capture_output=True, text=True)
    assert bad.returncode == 1 and "lesson a" in bad.stdout
