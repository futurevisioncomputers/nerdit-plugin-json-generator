"""render_pictures.py: icon rows and range bars drawn from their spec, in course colours."""
import copy
import re
import sys
from pathlib import Path

import pytest

from render_pictures import drawn_blocks, label_lines, layout_problems, main, render_lesson, render_svg
from render_screens import render_lesson as render_screens_lesson
from test_pictures import BOTH_TEXT, ROLES, ROLES_TEXT, TIMES, TIMES_TEXT, block, lesson
import test_screens

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-lesson-illustrator" / "scripts"))
from svgcheck import HEX, check_svg  # noqa: E402

TRIO = {"id": "trio", "type": "icons", "alt": "Three tools", "caption": "Three tools you will use.",
        "items": [{"icon": "table", "label": "Excel"}, {"icon": "database", "label": "SQL"},
                  {"icon": "chart", "label": "Supply chain analyst"}]}
TRIO_TEXT = "Excel, SQL and the Supply chain analyst."
SIX = {"id": "six", "type": "icons", "alt": "Six tools", "caption": "Six tools.",
       "items": [{"icon": n, "label": n.title()} for n in ("table", "chart", "code", "file", "user", "mail")]}
SIX_TEXT = "Table, Chart, Code, File, User and Mail."


def drawn(spec, text):
    html, problems = render_lesson(lesson(text, spec))
    assert problems == []
    return html


def icon_positions(svg):
    return [tuple(map(float, m)) for m in re.findall(r'<g transform="translate\(([\d.]+) ([\d.]+)\)', svg)]


def text_items(svg):
    return re.findall(r"<text\b[^>]*>(.*?)</text>", svg)


def test_icon_row_draws_one_figure_after_the_spec():
    html = drawn(ROLES, ROLES_TEXT)
    figure = re.search(r'</script>(<div class="nerdit-figure"[^>]*>)', html)
    assert figure and 'data-visual="icon-row"' in figure.group(1) and 'data-picture="excel-roles"' in figure.group(1)
    assert 'data-picture-v="1"' in figure.group(1) and 'style="max-width:440px"' in figure.group(1)
    assert '<div class="nerdit-figure-caption">Four roles use it daily.</div></div>' in html
    assert len(drawn_blocks(html)) == 1


@pytest.mark.parametrize("spec", [ROLES, TIMES, TRIO, SIX])
def test_svg_passes_the_figure_contract(spec):
    svg = render_svg(spec)
    assert check_svg(svg, [], 0) == []
    assert 'viewBox="0 0 400 ' in svg and f'aria-label="{spec["alt"]}"' in svg


@pytest.mark.parametrize("spec", [ROLES, TIMES])
def test_tokens_only(spec):
    svg = render_svg(spec)
    assert HEX.search(svg) is None
    for value in re.findall(r'\b(?:fill|stroke)="([^"]*)"', svg):
        assert value == "none" or value.startswith("var(--"), value


def test_layouts():
    three, four, six = icon_positions(render_svg(TRIO)), icon_positions(render_svg(ROLES)), icon_positions(render_svg(SIX))
    assert len({x for x, _ in three}) == 3 and len({y for _, y in three}) == 1
    assert len({x for x, _ in four}) == 2 and len({y for _, y in four}) == 2
    assert len({x for x, _ in six}) == 2 and len({y for _, y in six}) == 3


def test_label_wraps_to_two_lines_and_never_cuts():
    svg = render_svg(TRIO)
    assert "Supply chain" in text_items(svg) and "analyst" in text_items(svg)
    assert label_lines("Supply chain analyst", 104) == ["Supply chain", "analyst"]


def test_overlong_word_fails():
    spec = copy.deepcopy(SIX)
    spec["items"][0]["label"] = "Supply-chain-analyst-lead"
    assert layout_problems(spec) == ["six: a word in 'Supply-chain-analyst-lead' is wider than its card"]
    html = lesson(SIX_TEXT + " Supply-chain-analyst-lead", spec)
    assert render_lesson(html) == (html, ["six: a word in 'Supply-chain-analyst-lead' is wider than its card"])


def test_three_line_label_fails():
    spec = copy.deepcopy(TRIO)
    spec["items"][2]["label"] = "Senior supply chain data analyst"
    assert layout_problems(spec) == ["trio: label 'Senior supply chain data analyst' needs more than two lines"]


def test_long_range_row_fails():
    spec = copy.deepcopy(TIMES)
    spec["items"][0].update(label="A label of thirty characters!", low=100000000, high=900000000)
    assert layout_problems(spec) == ["query-times: label 'A label of thirty characters!' and its numbers "
                                     "do not fit one line"]


def test_ranges_draw_only_spec_numbers():
    svg = render_svg(TIMES)
    numbers = {n for t in text_items(svg) for n in re.findall(r"\d+(?:\.\d+)?", t)}
    assert numbers == {"4", "9", "0.2", "0.8"}
    assert text_items(svg).count("seconds") == 1


def test_spot_bar_has_class_and_no_inline_orange():
    svg = render_svg(TIMES)
    assert svg.count('class="nerdit-spot"') == 1 and "var(--orange)" not in svg
    # The spot style (light fill, blue edge) would hollow out a bar, so it marks the row's track:
    # the whole row is highlighted and the bar stays solid navy.
    spot = re.search(r'<rect class="nerdit-spot"[^>]*>', svg).group(0)
    assert 'width="380"' in spot


def test_special_characters_are_escaped():
    spec = copy.deepcopy(ROLES)
    spec["items"][0]["label"] = "R&D"
    svg = render_svg(spec)
    assert ">R&amp;D<" in svg and ">R&D<" not in svg


def test_rendering_is_deterministic_and_replaces_old_drawing():
    once = drawn(ROLES, ROLES_TEXT)
    twice, problems = render_lesson(once)
    assert problems == [] and twice == once
    edited = once.replace("Four roles use it daily.", "Four roles use it every day.", 1)
    again, _ = render_lesson(edited)
    assert len(drawn_blocks(again)) == 1


def test_screens_and_pictures_keep_each_other():
    html = test_screens.lesson(test_screens.XL_TEXT + " " + BOTH_TEXT,
                               test_screens.block(test_screens.XL, grid="xl-staff"), block(ROLES), block(TIMES))
    html, problems = render_screens_lesson(html)
    assert problems == []
    html, problems = render_lesson(html)
    assert problems == []
    html, problems = render_screens_lesson(html)
    assert problems == []
    assert html.count('data-screen="xlookup-city" data-screen-v') == 1
    assert [pid for pid, *_ in drawn_blocks(html)] == ["excel-roles", "query-times"]


def test_cli_writes_nothing_when_one_lesson_is_broken(tmp_path):
    good, bad = tmp_path / "l1.html", tmp_path / "l2.html"
    good.write_text(lesson(ROLES_TEXT, ROLES), encoding="utf-8")
    bad.write_text(lesson(ROLES_TEXT, '<script type="application/json" class="nerdit-picture">{</script>'),
                   encoding="utf-8")
    for f in (good, bad):
        f.with_suffix(".quiz.json").write_text("{}", encoding="utf-8")
    before = good.read_text(encoding="utf-8"), bad.read_text(encoding="utf-8")
    assert main(["--dir", str(tmp_path)]) == 1
    assert (good.read_text(encoding="utf-8"), bad.read_text(encoding="utf-8")) == before
    bad.unlink()
    assert main(["--dir", str(tmp_path)]) == 0
    assert 'data-picture="excel-roles"' in good.read_text(encoding="utf-8")
    assert main(["--dir", str(tmp_path), "--id", "missing"]) == 2
