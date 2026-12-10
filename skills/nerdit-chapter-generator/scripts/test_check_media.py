"""One medium per place: draft and final rules (check_media.py, spec §5.3)."""
import re

from check_media import draft_problems, final_problems, read_visuals, soft_warnings
from test_media import LESSON

NO_MOTION = re.sub(r'<div class="nerdit-motion".*?</script></div>', "", LESSON, flags=re.S)


def vis(section, medium, style=None, visual="diagram"):
    return {"section": section, "visual": visual, "illustration": None, "medium": medium, "style": style,
            "why": "test"}


V = [vis(0, "none"), vis(1, "picture", visual="value-table"), vis(2, "animation", "data"), vis(3, "chart")]


def test_two_media_in_one_place_fail():
    p = draft_problems(LESSON, read_visuals({"visuals": V}), video=True)
    assert "place 3: 2 media elements (chart, video); a place holds one" in p


def test_numbered_place_without_medium_fails():
    v = read_visuals({"visuals": [x for x in V if x["section"] != 2]})
    assert "place 2: no medium planned (add it to visuals in the concept manifest)" in draft_problems(LESSON, v, True)


def test_unknown_medium_and_missing_style_fail():
    v = read_visuals({"visuals": V + [{"section": 1, "medium": "gif"}]})   # last entry for a place wins
    assert "place 1: unknown medium gif" in draft_problems(LESSON, v, True)
    v = read_visuals({"visuals": [dict(x, style=None) if x["section"] == 2 else x for x in V]})
    assert "place 2: animation needs a style, one of bands, journey, data, story" in draft_problems(LESSON, v, True)


def test_element_against_plan_fails_but_missing_animation_is_draft_ok():
    v = read_visuals({"visuals": [dict(x, medium="none") if x["section"] == 1 else x for x in V]})
    assert "place 1: has a picture but the plan says none" in draft_problems(LESSON, v, True)
    assert not [p for p in draft_problems(NO_MOTION, read_visuals({"visuals": V}), True) if p.startswith("place 2")]


def test_two_video_places_fail_and_video_needs_a_video_run():
    v = read_visuals({"visuals": [dict(x, medium="video", style=None) for x in V if x["section"] in (1, 2)]})
    assert "2 video places; a lesson has at most one" in draft_problems(LESSON, v, True)
    assert "place 1: video, but this run makes no video (no VIDEO_PATH)" in draft_problems(LESSON, v, False)


def test_closing_holds_no_media_except_course_last_recap():
    html = LESSON.replace('<div class="nerdit-predict">',
                          '<div class="nerdit-video" data-nerdit-video="x"></div><div class="nerdit-predict">')
    planned = {"opening": "none", 1: "picture", 2: "animation", 3: "chart", "closing": "none"}
    assert "closing: has a video; the closing holds no media" in final_problems(html, planned, False, False)
    assert not [p for p in final_problems(html, dict(planned, closing="video"), False, True) if p.startswith("closing")]


def test_final_needs_every_planned_medium():
    planned = {"opening": "animation", 1: "picture", 2: "animation", 3: "chart", "closing": "none"}
    assert "place opening: planned animation is missing" in final_problems(LESSON, planned, False, False)


def test_soft_warnings():
    planned = {"opening": "animation", 1: "animation", 2: "video", 3: "animation", "closing": "none"}
    w = soft_warnings(planned, video=True)
    assert "3 animations in one lesson (more than 2)" in w
    assert "places opening and 1: two moving media side by side" in w
    assert "video run, but no video place: say why on the hardest section" in soft_warnings({1: "none", 2: "picture"}, True)


def test_no_medium_fields_means_no_plan():
    assert read_visuals({"visuals": [{"section": 1, "visual": "diagram", "illustration": None}]}) is None


def test_final_fails_a_place_still_marked_check():
    planned = {"opening": "none", 1: "picture", 2: "animation", 3: "check", "closing": "none"}
    assert "place 3: still check; decide it with plan_media.py set" in final_problems(LESSON, planned, False, False)
