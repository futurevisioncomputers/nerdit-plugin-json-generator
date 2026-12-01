"""nerdit-picture specs (figures.md §19 icon row, §20 range bars): schema, icon list, sync rule."""
import copy
import json

from pictures import ICONS, number_text, read_pictures, validate_pictures

ROLES = {"id": "excel-roles", "type": "icons", "alt": "Four jobs that use Excel",
         "caption": "Four roles use it daily.",
         "items": [{"icon": "table", "label": "MIS executive"}, {"icon": "chart", "label": "Reporting analyst"},
                   {"icon": "briefcase", "label": "Business analyst"},
                   {"icon": "filter", "label": "Supply chain analyst"}]}
ROLES_TEXT = "MIS executive, Reporting analyst, Business analyst and Supply chain analyst all use Excel."
TIMES = {"id": "query-times", "type": "ranges", "unit": "seconds", "alt": "An index cuts lookup time",
         "caption": "With the index it takes under a second.",
         "items": [{"label": "No index", "low": 4, "high": 9},
                   {"label": "With index", "low": 0.2, "high": 0.8, "spot": True}]}
TIMES_TEXT = "No index: 4 to 9 seconds. With index: 0.2 to 0.8 seconds."
BOTH_TEXT = ROLES_TEXT + " " + TIMES_TEXT


def block(spec, cls="nerdit-picture"):
    return f'<script type="application/json" class="{cls}">{json.dumps(spec, ensure_ascii=False)}</script>'


def lesson(text, *blocks):
    return (f'<div class="nerdit-wrapper nerdit-simple"><section><h2>1 — Who uses it</h2><p>{text}</p>'
            f'{"".join(b if isinstance(b, str) else block(b) for b in blocks)}</section></div>')


def changed(spec, **edits):
    out = copy.deepcopy(spec)
    out.update(edits)
    return out


def test_valid_specs_pass():
    assert validate_pictures(lesson(BOTH_TEXT, ROLES, TIMES)) == []


def test_read_pictures_keeps_page_order_and_offset():
    html = lesson(BOTH_TEXT, ROLES, TIMES)
    specs = read_pictures(html)
    assert [s["id"] for s in specs] == ["excel-roles", "query-times"]
    assert html[:specs[0]["_offset"]].endswith("</script>")
    assert "_grid" not in specs[0]


def test_unknown_icon_fails():
    spec = copy.deepcopy(ROLES)
    spec["items"][0]["icon"] = "rocket"
    assert "excel-roles: icon 'rocket' is not in the icon list (figures.md §19)" in \
        validate_pictures(lesson(ROLES_TEXT, spec))


def test_two_items_is_too_few_for_icons():
    spec = changed(ROLES, items=ROLES["items"][:2])
    assert "excel-roles: icons need 3 to 6 items" in validate_pictures(lesson(ROLES_TEXT, spec))


def test_one_item_is_too_few_for_ranges():
    spec = changed(TIMES, items=TIMES["items"][:1])
    assert "query-times: ranges need 2 to 6 items" in validate_pictures(lesson(TIMES_TEXT, spec))


def test_unknown_type_fails():
    assert "excel-roles: type must be icons or ranges" in \
        validate_pictures(lesson(ROLES_TEXT, changed(ROLES, type="bars")))


def test_alt_and_caption_are_required_and_short():
    assert "excel-roles: needs alt" in validate_pictures(lesson(ROLES_TEXT, changed(ROLES, alt="")))
    assert "excel-roles: needs caption" in validate_pictures(lesson(ROLES_TEXT, changed(ROLES, caption=None)))
    assert "excel-roles: alt is longer than 90 characters" in \
        validate_pictures(lesson(ROLES_TEXT, changed(ROLES, alt="x" * 91)))
    assert "excel-roles: caption is longer than 140 characters" in \
        validate_pictures(lesson(ROLES_TEXT, changed(ROLES, caption="x" * 141)))


def test_id_must_be_a_slug():
    assert "Excel Roles: id must be a slug" in validate_pictures(lesson(ROLES_TEXT, changed(ROLES, id="Excel Roles")))
    spec = copy.deepcopy(ROLES)
    del spec["id"]
    assert "?: id must be a slug" in validate_pictures(lesson(ROLES_TEXT, spec))


def test_ranges_need_a_short_unit():
    assert "query-times: ranges need a unit of at most 16 characters" in \
        validate_pictures(lesson(TIMES_TEXT, changed(TIMES, unit="")))
    long_unit = "seconds per lookup run"
    assert "query-times: ranges need a unit of at most 16 characters" in \
        validate_pictures(lesson(TIMES_TEXT + " " + long_unit, changed(TIMES, unit=long_unit)))


def test_label_missing_from_text_fails():
    text = ROLES_TEXT.replace("Business analyst and ", "")
    assert "excel-roles: 'Business analyst' is not in the lesson" in validate_pictures(lesson(text, ROLES))


def test_label_match_ignores_case_but_not_plurals():
    assert validate_pictures(lesson(ROLES_TEXT.replace("Business analyst", "business analyst"), ROLES)) == []
    text = ROLES_TEXT.replace("Business analyst", "Business analysts")
    assert "excel-roles: 'Business analyst' is not in the lesson" in validate_pictures(lesson(text, ROLES))


def test_number_matches_whole_tokens_only():
    text = TIMES_TEXT.replace("4 to 9", "2024 to 9")
    assert "query-times: '4' is not in the lesson" in validate_pictures(lesson(text, TIMES))


def test_float_with_zero_fraction_matches_integer_text():
    spec = copy.deepcopy(TIMES)
    spec["items"][0]["low"] = 4.0
    assert number_text(4.0) == "4"
    assert number_text(0.8) == "0.8"
    assert number_text(1500000) == "1500000"
    assert validate_pictures(lesson(TIMES_TEXT, spec)) == []


def test_indian_grouping_does_not_match_plain_digits():
    spec = copy.deepcopy(TIMES)
    spec["items"][0].update(low=400000, high=900000)
    text = "No index: 4,00,000 to 9,00,000 seconds. With index: 0.2 to 0.8 seconds."
    assert "query-times: '400000' is not in the lesson" in validate_pictures(lesson(text, spec))


def test_low_not_below_high_fails():
    spec = copy.deepcopy(TIMES)
    spec["items"][0].update(low=9, high=9)
    assert "query-times: low must be below high for 'No index'" in validate_pictures(lesson(TIMES_TEXT, spec))


def test_negative_number_fails():
    spec = copy.deepcopy(TIMES)
    spec["items"][0]["low"] = -4
    assert "query-times: numbers must be 0 or more" in validate_pictures(lesson(TIMES_TEXT + " -4", spec))


def test_numbers_must_be_numbers():
    spec = copy.deepcopy(TIMES)
    spec["items"][0]["low"] = "4"
    assert "query-times: low and high must be numbers for 'No index'" in validate_pictures(lesson(TIMES_TEXT, spec))
    spec["items"][0]["low"] = True
    assert "query-times: low and high must be numbers for 'No index'" in validate_pictures(lesson(TIMES_TEXT, spec))


def test_two_spots_fail():
    spec = copy.deepcopy(TIMES)
    spec["items"][0]["spot"] = True
    assert "query-times: only one item may be the spot" in validate_pictures(lesson(TIMES_TEXT, spec))


def test_invalid_json_is_reported():
    html = lesson(ROLES_TEXT, '<script type="application/json" class="nerdit-picture">{"id": </script>')
    problems = validate_pictures(html)
    assert len(problems) == 1 and problems[0].startswith("a nerdit-picture block is not valid JSON")


def test_special_characters_match():
    spec = copy.deepcopy(ROLES)
    spec["items"][0]["label"] = "R&D"
    text = ROLES_TEXT.replace("MIS executive", "R&amp;D")
    assert validate_pictures(lesson(text, spec)) == []


def test_duplicate_id_with_a_screen_fails():
    screen = block({"id": "excel-roles", "app": "Excel"}, cls="nerdit-screen")
    problems = validate_pictures(lesson(ROLES_TEXT, ROLES, screen))
    assert "excel-roles: duplicate id; every screen, scene and picture needs its own" in problems


def test_drawing_does_not_vouch_for_its_spec():
    text = ROLES_TEXT.replace("Business analyst and ", "")
    drawing = ('<div class="nerdit-figure" data-visual="icon-row" data-picture="excel-roles">'
               '<svg><text>Business analyst</text></svg></div>')
    assert "excel-roles: 'Business analyst' is not in the lesson" in \
        validate_pictures(lesson(text, ROLES, drawing))


def test_icon_list_is_the_article_ten_plus_eight():
    assert sorted(ICONS) == sorted(["table", "chart", "bolt", "check", "book", "code", "briefcase", "clock",
                                    "target", "filter", "database", "file", "user", "cloud", "terminal",
                                    "globe", "lock", "mail"])
    assert all("fill=" not in markup and "stroke=" not in markup for markup in ICONS.values())


def test_number_does_not_match_inside_a_decimal_or_grouping():
    spec = copy.deepcopy(TIMES)
    spec["items"][1].update(low=2, high=8)
    assert "query-times: '2' is not in the lesson" in validate_pictures(lesson(TIMES_TEXT, spec))
    spec = copy.deepcopy(TIMES)
    spec["items"][0]["low"] = 4
    text = TIMES_TEXT.replace("4 to 9", "4.5 to 9 or 4,00,000")
    assert "query-times: '4' is not in the lesson" in validate_pictures(lesson(text, spec))


def test_symbol_units_and_labels_match():
    pct = {"id": "pass-rates", "type": "ranges", "unit": "%", "alt": "Pass rates", "caption": "Pass rates rose.",
           "items": [{"label": "Before", "low": 40, "high": 55}, {"label": "After", "low": 80, "high": 90}]}
    assert validate_pictures(lesson("Before: 40 to 55%. After: 80 to 90%.", pct)) == []
    rupee = changed(pct, unit="₹ lakh")
    assert validate_pictures(lesson("Before: 40 to 55 ₹ lakh. After: 80 to 90 ₹ lakh.", rupee)) == []
    spec = copy.deepcopy(ROLES)
    spec["items"][0]["label"] = "C#"
    assert validate_pictures(lesson(ROLES_TEXT.replace("MIS executive", "C# developer"), spec)) == []


def test_wrong_types_give_lines_not_crashes():
    spec = copy.deepcopy(ROLES)
    spec["items"][0]["icon"] = ["table"]
    assert "excel-roles: icon '['table']' is not in the icon list (figures.md §19)" in \
        validate_pictures(lesson(ROLES_TEXT, spec))
    assert "?: id must be a slug" in validate_pictures(lesson(ROLES_TEXT, changed(ROLES, id=["x"])))
