"""Labels that do not fit, as seen on live lessons on 2026-12-16."""
from svgcheck import check_svg
from svgfit import fit_problems

HEAD = '<svg viewBox="0 0 360 100" role="img" aria-label="x">'


def label(words, x, y=30, anchor="middle", extra=""):
    return f'<text class="nerdit-flow-text" x="{x}" y="{y}" text-anchor="{anchor}"{extra}>{words}</text>'


def rect(x, w):
    return f'<rect x="{x}" y="10" width="{w}" height="40"/>'


def test_a_label_wider_than_its_box_fails():
    svg = HEAD + rect(20, 100) + label("&quot;Notebook,1171&quot;", 70) + "</svg>"
    assert any("Notebook,1171" in p and "box" in p for p in fit_problems(svg))
    assert any("Notebook,1171" in p for p in check_svg(svg, [], 0))   # so the lesson gate sees it


def test_the_same_label_in_a_wide_enough_box_passes():
    assert fit_problems(HEAD + rect(20, 130) + label("&quot;Notebook,1171&quot;", 85) + "</svg>") == []


def test_a_name_and_value_that_collide_fail():
    svg = HEAD + rect(180, 170) + label("Best for:", 192, anchor="start") + label("Multi-step work", 338, anchor="end")
    assert any("run into each other" in p for p in fit_problems(svg + "</svg>"))


def test_a_name_and_value_with_room_pass():
    svg = HEAD + rect(180, 170) + label("Steps:", 192, anchor="start") + label("One reply", 338, anchor="end")
    assert fit_problems(svg + "</svg>") == []


def test_course_map_pointer_under_the_first_stage():
    assert any("cut off" in p for p in fit_problems(HEAD + label("▲ you are here", 36, 68) + "</svg>"))
    assert fit_problems(HEAD + label("▲ you are here", 4, 68, "start") + "</svg>") == []


def test_tspan_lines_are_measured_one_by_one():
    two = '<tspan x="70" y="26">Raw string</tspan><tspan x="70" dy="16">from a file</tspan>'
    assert fit_problems(HEAD + rect(20, 100) + label(two, 70) + "</svg>") == []


def test_moved_groups_and_broken_markup_are_left_alone():
    moved = HEAD + '<g transform="translate(100 0)">' + label("▲ you are here", 0) + "</g></svg>"
    assert fit_problems(moved) == [] and fit_problems(HEAD + "<text>") == []
