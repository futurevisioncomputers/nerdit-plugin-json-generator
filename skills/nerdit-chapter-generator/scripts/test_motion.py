import copy
import json

import motion as mo
import pictures


def bands():
    return {"v": 1, "style": "bands", "label": "The course in two stages.", "title": "Python course map",
            "stages": [{"label": "Python basics", "note": "first scripts", "steps": [
                           {"label": "Run a script", "note": "print results", "icon": "terminal"}]},
                       {"label": "pandas analysis", "note": "tables of data", "steps": [
                           {"label": "Load data", "note": "read a file", "icon": "table",
                            "picture": {"type": "chip", "text": "DataFrame"}}]}]}


def journey():
    return {"v": 1, "style": "journey", "label": "A file travels through the interpreter.",
            "traveller": {"label": "sales_report.py", "icon": "file"},
            "stations": [{"label": "Your file", "note": "sales_report.py", "icon": "file", "badge": "saved"},
                         {"label": "Python interpreter", "note": "reads each line", "icon": "terminal", "badge": "reading"},
                         {"label": "Output", "note": "on your screen", "icon": "check", "badge": "Python is working"}]}


def data():
    return {"v": 1, "style": "data", "label": "Rows change as the data is cleaned.",
            "columns": ["city", "sales"], "rows": [["Surat", 1200], ["Vesu", None]],
            "steps": [{"caption": "The raw rows arrive.", "ops": [{"op": "highlight", "rows": [1]}]},
                      {"caption": "The blank is filled.", "ops": [{"op": "fill", "row": 1, "col": 1, "value": 850}]}]}


def story():
    return {"v": 1, "style": "story", "label": "Meera saves her script.",
            "cast": [{"id": "owner", "name": "Meera"}, {"id": "robot", "name": "Python"}],
            "panels": [{"who": "owner", "says": "I retype my report every day.", "props": [{"icon": "clock"}]},
                       {"who": "robot", "says": "Save it once and run it again tomorrow.",
                        "props": [{"picture": {"type": "code", "text": "print(2050)"}}]}]}


def test_valid_spec_each_style():
    for spec in (bands(), journey(), data(), story()):
        assert mo.validate_spec(spec) == [], spec["style"]


def test_unknown_style_icon_op_picture_cast_refused():
    s = bands()
    s["style"] = "spiral"
    assert any("spiral" in e for e in mo.validate_spec(s))
    s = journey()
    s["stations"][0]["icon"] = "unicorn"
    errors = mo.validate_spec(s)
    assert len(errors) == 1 and "unicorn" in errors[0]
    s = data()
    s["steps"][0]["ops"][0] = {"op": "explode", "rows": [0]}
    errors = mo.validate_spec(s)
    assert len(errors) == 1 and "explode" in errors[0]
    s = bands()
    s["stages"][1]["steps"][0]["picture"] = {"type": "hologram"}
    errors = mo.validate_spec(s)
    assert len(errors) == 1 and "hologram" in errors[0]
    s = story()
    s["cast"][0]["id"] = "dragon"
    assert any("dragon" in e for e in mo.validate_spec(s))


def test_counts():
    s = bands()
    s["stages"] = [copy.deepcopy(s["stages"][0]) for _ in range(5)]
    assert mo.validate_spec(s)
    s = journey()
    s["stations"] = [copy.deepcopy(s["stations"][0]) for _ in range(8)]
    assert mo.validate_spec(s)
    s = data()
    s["rows"] = [["Surat", 1200] for _ in range(9)]
    assert mo.validate_spec(s)
    s = story()
    s["panels"] = [copy.deepcopy(s["panels"][0]) for _ in range(5)]
    assert mo.validate_spec(s)


def test_loop_with_decision_inside_refused():
    s = journey()
    s["stations"][1].update({"test": "marks >= 80", "passes": False})
    s["loop"] = {"from": 0, "to": 2, "items": ["A", "B"]}
    assert any("loop" in e for e in mo.validate_spec(s))


def test_two_loops_refused():
    s = journey()
    s["loop"] = [{"from": 0, "to": 1, "items": ["A"]}, {"from": 1, "to": 2, "items": ["B"]}]
    assert any("loop" in e for e in mo.validate_spec(s))


def test_decision_chain_valid():
    s = journey()
    s["stations"] = [{"label": "marks >= 80", "note": "72 is lower", "icon": "decision", "badge": "72",
                      "test": "marks >= 80", "passes": False},
                     {"label": "marks >= 60", "note": "72 is enough", "icon": "decision", "badge": "72",
                      "test": "marks >= 60", "passes": True, "result": "B"},
                     {"label": "else", "note": "anything lower", "icon": "decision", "badge": "72",
                      "test": "else", "passes": True, "result": "F"}]
    assert mo.validate_spec(s) == []
    s["stations"][1].pop("result")
    assert any("result" in e for e in mo.validate_spec(s))


def test_icons_file_has_picture_icons():
    icons = mo.load_icons()
    assert set(pictures.ICONS) <= set(icons)
    assert len(icons) == len(set(icons))


def test_fallback_items():
    assert mo.fallback_items(journey()) == ["Your file: sales_report.py", "Python interpreter: reads each line",
                                            "Output: on your screen"]
    assert mo.fallback_items(bands()) == ["Python basics: Run a script", "pandas analysis: Load data"]
    assert mo.fallback_items(data()) == ["The raw rows arrive.", "The blank is filled."]
    assert mo.fallback_items(story()) == ["Meera: I retype my report every day.",
                                          "Python: Save it once and run it again tomorrow."]


def block(spec_text: str, items: list[str], vid: str) -> str:
    lis = "".join(f"<li>{i}</li>" for i in items)
    return (f'<div class="nerdit-motion" data-style="journey" data-nerdit-img="{vid}">\n'
            f'  <script type="application/json" class="nerdit-motion-spec">{spec_text}</script>\n'
            f'  <ol class="nerdit-motion-fallback">{lis}</ol>\n'
            f'  <div class="nerdit-figure-caption">Caption.</div>\n</div>')


def test_read_motions_parses_and_flags_bad_json():
    good = json.dumps(journey())
    html = ("<p>intro</p>" + block(good, mo.fallback_items(journey()), "py01-m1")
            + "<p>between</p>" + block(good[:-5], ["x"], "py01-m2") + "<p>end</p>")
    found = mo.read_motions(html)
    assert [m.id for m in found] == ["py01-m1", "py01-m2"]
    assert found[0].error is None and found[0].spec["style"] == "journey"
    assert found[0].fallback == mo.fallback_items(journey())
    assert html[found[0].start:found[0].end].startswith('<div class="nerdit-motion"')
    assert html[found[0].start:found[0].end].endswith("</div>")
    assert found[1].spec is None and found[1].error


def test_strict_items():
    items = mo.strict_items(data())
    assert "Surat" in items and "1200" in items and "850" in items
    assert "print(2050)" in mo.strict_items(story())
    assert "sales_report.py" in mo.strict_items(journey())
    assert "Python interpreter" not in mo.strict_items(journey())


def test_loose_texts():
    kinds = {k for k, _ in mo.loose_texts(story())}
    assert kinds == {"says"}
    assert ("caption", "The raw rows arrive.") in mo.loose_texts(data())
    assert ("badge", "Python is working") in mo.loose_texts(journey())


def test_engine_icons_match_list():
    import re
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "references" / "nerdit-motion.js").read_text(encoding="utf-8")
    body = re.search(r"var ICONS = \{(.*?)\n\s*\};", src, re.S)
    assert body, "engine has no ICONS table"
    names = re.findall(r"^\s*([a-z]+):\s*'", body.group(1), re.M)
    assert names == mo.load_icons()
