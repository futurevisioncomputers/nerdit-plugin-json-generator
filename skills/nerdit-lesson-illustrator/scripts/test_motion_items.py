"""Motion items (kind "motion"): planned in the manifest, inserted as a nerdit-motion block, and able to
replace an old hand-drawn figure. Contract: nerdit-chapter-generator/references/motion.md."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-chapter-generator" / "scripts"))
import motion as mo  # noqa: E402
from check_motion import LOADER, check_lesson  # noqa: E402

import manifest as mf  # noqa: E402
from check_images import check  # noqa: E402
from insert_images import insert_lessons  # noqa: E402
from lessonhtml import AnchorNotFound, remove_figure  # noqa: E402

LID = "python-setup-and-first-script-01"
S1 = "1 · Python and Its Interpreter"
S2 = "2 · Showing Results with print()"
OLD_FIG = """    <div class="nerdit-figure">
      <svg viewBox="0 0 640 150" class="nerdit-flow-svg" role="img" aria-label="Your Python file goes into the Python interpreter, which produces output on your screen">
        <text class="nerdit-flow-text" x="100" y="66">Your file</text>
      </svg>
      <div class="nerdit-figure-caption">Your file goes in and output comes out.</div>
    </div>
"""
CONTENT = f"""<div class="nerdit-wrapper nerdit-simple">
<p>Meera retypes her sales report every day.</p>
<h2>{S1}</h2>
    <p>Python reads your file sales_report.py and runs each line.</p>

    <p>Think of the interpreter as a translator.</p>

{OLD_FIG}
    <p>Run it and the screen shows Python is working.</p>
<h2>{S2}</h2>
<p>The line print(1200 + 850) shows 2050.</p>
<p>Labels make a result readable.</p>
<div class="nerdit-predict"><p>What prints?</p></div>
</div>"""
COURSE = {"id": "course-python-1", "title": "Python", "lessons": [
    {"id": LID, "title": "Setting Up Python", "content": CONTENT, "duration": "40 min", "questions": [{"q": 1}]}]}

JOURNEY = {"v": 1, "style": "journey", "label": "Your file goes into the Python interpreter, which shows the output.",
           "traveller": {"label": "sales_report.py", "icon": "file"},
           "stations": [{"label": "Your file", "note": "sales_report.py", "icon": "file", "badge": "saved"},
                        {"label": "Python interpreter", "note": "reads each line", "icon": "terminal", "badge": "reading"},
                        {"label": "Output", "note": "on your screen", "icon": "screen", "badge": "Python is working"}]}
STORY = {"v": 1, "style": "story", "label": "Meera stops retyping her report and saves a script.",
         "cast": [{"id": "owner", "name": "Meera"}, {"id": "robot", "name": "Python"}],
         "panels": [{"who": "owner", "says": "I retype my sales report every day.", "props": [{"icon": "clock"}]},
                    {"who": "robot", "says": "Save it once as sales_report.py.", "props": [{"stamp": "SAVED"}]}]}
BANDS = {"v": 1, "style": "bands", "label": "The lesson in two stages.", "title": "This lesson",
         "stages": [{"label": "Set up", "note": "check Python", "steps": [{"label": "Run a file", "note": "the interpreter reads it", "icon": "terminal"}]},
                    {"label": "Show results", "note": "print", "steps": [{"label": "Print a sum", "note": "Python works it out", "icon": "bolt"}]}]}

TEACH = {"question": "What happens to the file?", "objective": "See the file go through the interpreter.",
         "takeaway": "The interpreter reads the file.", "misconception": "The file runs by itself.",
         "intro": "Follow the file from your editor to the screen.",
         "caption": "You write the file. The interpreter reads it and shows the result."}
CHECK = {"checkQuestion": {"question": "Who reads the file?", "answer": "The interpreter.",
                           "reasoning": "It is the middle station."}}
READ = {"explanation": ["The file is saved.", "The interpreter reads it.", "The output appears."], **CHECK}


def item(spec, position, section=1, heading=S1, **extra):
    # A motion visual steps through the process itself: journey and data add only a check question.
    it = {"lessonId": LID, "section": section, "heading": heading, "position": position, "kind": "motion",
          "style": spec["style"], "spec": spec, **TEACH}
    if spec["style"] in ("journey", "data"):
        it.update(CHECK)
    it.update(extra)
    return it


def journey_item():
    return item(JOURNEY, "replace-figure", replaces="Your Python file goes into the Python interpreter")


def planned(*items, course=COURSE):
    m = mf.new_manifest(course, "export.json")
    errors = mf.add_slots_v2(m, course, {"items": list(items)})
    return m, errors


def inserted(*items):
    course = copy.deepcopy(COURSE)
    m, errors = planned(*items, course=course)
    assert errors == []
    assert insert_lessons(course, m) == []
    return course, m


def test_motion_item_validates_spec():
    bad = copy.deepcopy(JOURNEY)
    bad["stations"] = bad["stations"][:1]
    m, errors = planned(item(bad, "replace-figure", replaces="Your Python file goes into the Python interpreter"))
    expected = mo.validate_spec(bad)
    assert expected and m["images"] == []
    for problem in expected:
        assert any(problem in e for e in errors), errors


def test_motion_item_with_reading_steps_is_refused():
    m, errors = planned(dict(journey_item(), explanation=READ["explanation"]))
    assert m["images"] == []
    assert any("no explanation" in e for e in errors), errors


def test_motion_not_counted_as_animated():
    diagram = {"lessonId": LID, "section": 2, "heading": S2, "position": "before-practice", "kind": "diagram",
               "animated": True, "labels": ["2050"], "sourceRefs": ["print(1200 + 850)"],
               "alt": "A sum becomes 2050.", **TEACH, **READ}
    m, errors = planned(item(STORY, "before-section"), item(BANDS, "before-section"), journey_item(),
                        diagram, dict(diagram, section=1, heading=S1, position="after-explanation", labels=["sales_report.py"],
                                      anchor="Python reads your file sales_report.py and runs each line."))
    assert errors == []
    assert [s["kind"] for s in m["images"]] == ["motion"] * 3 + ["diagram"] * 2
    assert all(s["status"] == "passed" for s in m["images"] if s["kind"] == "motion")
    assert "motion" not in mf.render_prompts(m)


def test_insert_journey_with_siblings_and_loader():
    course, m = inserted(journey_item())
    content = course["lessons"][0]["content"]
    vid = m["images"][0]["id"]
    assert vid == f"{LID}-motion1"
    for cls in ("nerdit-visual-intro", "nerdit-motion", "nerdit-predict"):
        assert f'class="{cls}" data-nerdit-img="{vid}"' in content or \
            f'class="{cls}" data-style="journey" data-nerdit-img="{vid}"' in content, cls
    assert "nerdit-visual-read" not in content
    assert content.count(LOADER) == 1
    assert content.index(LOADER) > content.index(f'<div class="nerdit-predict" data-nerdit-img="{vid}"')
    for line in mo.fallback_items(JOURNEY):
        assert f"<li>{line}</li>" in content
    assert check_lesson(content) == []
    assert m["images"][0]["status"] == "inserted"
    assert check(course, m, Path("."))[0] == []


def test_insert_story_before_first_section_without_predict():
    course, m = inserted(item(STORY, "before-section"))
    content = course["lessons"][0]["content"]
    vid = m["images"][0]["id"]
    assert content.index(f'data-nerdit-img="{vid}"') < content.index("<h2>")
    assert f'class="nerdit-predict" data-nerdit-img="{vid}"' not in content
    assert f'class="nerdit-visual-read" data-nerdit-img="{vid}"' not in content
    assert check_lesson(content) == []
    assert check(course, m, Path("."))[0] == []


def test_replaces_removes_old_figure():
    course, m = inserted(journey_item())
    content = course["lessons"][0]["content"]
    assert "Your Python file goes into the Python interpreter" not in content
    assert "nerdit-flow-svg" not in content
    at = content.index('class="nerdit-visual-intro"')
    assert content.index("Think of the interpreter") < at < content.index("Run it and the screen")


def test_replaces_missing_or_ambiguous_errors():
    with pytest.raises(AnchorNotFound):
        remove_figure(CONTENT, 1, S1, "A figure that is not there")
    with pytest.raises(AnchorNotFound):
        remove_figure(CONTENT, 2, S2, "Your Python file goes into")  # the figure is in section 1
    twice = CONTENT.replace(OLD_FIG, OLD_FIG + OLD_FIG)
    with pytest.raises(AnchorNotFound):
        remove_figure(twice, 1, S1, "Your Python file goes into")
    gone = remove_figure(CONTENT, 1, S1, "Your Python file goes into")
    assert "nerdit-flow-svg" not in gone and "Think of the interpreter" in gone
    m, errors = planned(item(JOURNEY, "replace-figure", replaces="No such figure"))
    assert m["images"] == [] and any("No such figure" in e for e in errors), errors
    m, errors = planned(item(JOURNEY, "replace-figure"))
    assert any("replaces" in e for e in errors), errors


def test_reapply_is_idempotent():
    first, m = inserted(item(STORY, "before-section"), item(BANDS, "before-section"), journey_item())
    again = copy.deepcopy(COURSE)
    for s in m["images"]:
        s["status"] = "passed"
    assert insert_lessons(again, m) == []
    assert again == first
    content = first["lessons"][0]["content"]
    assert content.count(LOADER) == 1
    assert content.index(f"{LID}-motion1") < content.index(f"{LID}-motion2") < content.index("<h2>")
    assert check_lesson(content) == []


def test_insert_refuses_a_section_changed_since_planning():
    course = copy.deepcopy(COURSE)
    m, errors = planned(journey_item(), course=course)
    assert errors == []
    course["lessons"][0]["content"] = CONTENT.replace("runs each line", "runs every line")
    errors = insert_lessons(course, m)
    assert any("changed since planning" in e for e in errors), errors
    assert "nerdit-motion" not in course["lessons"][0]["content"]
