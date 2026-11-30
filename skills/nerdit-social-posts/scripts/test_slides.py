import json
from pathlib import Path

import pytest

from conftest import write_workdir
from slides import card_spec, default_slides, question_fits
from source import load_source

ITEM = {"id": "d03-carousel", "lessonId": "demo-01", "topic": 1, "clipKey": "demo-01-t1-video", "format": "carousel"}
VECTOR = '<svg class="nerdit-anim" viewBox="0 0 480 360" role="img" aria-label="A folder holds a venv"><g class="na-show"><text>venv</text></g></svg>'


@pytest.fixture
def src(tmp_path):
    return load_source(write_workdir(tmp_path))


def test_default_carousel_has_5_to_8_slides_in_order(src):
    kinds = [s["kind"] for s in default_slides(src, ITEM)]
    assert kinds[0] == "cover" and kinds[-1] == "cta" and 5 <= len(kinds) <= 8
    assert kinds.index("quiz") + 1 == kinds.index("answer")
    assert kinds.count("idea") >= 2


def test_quiz_and_answer_come_from_the_lesson(src):
    slides = {s["kind"]: s for s in default_slides(src, ITEM)}
    assert slides["quiz"]["question"] == "Which command makes a venv?"
    assert slides["answer"]["answer"] == "python -m venv .venv"


def test_long_question_is_skipped():
    assert not question_fits({"text": "x " * 90, "options": ["a", "b", "c", "d"], "correctOptionIndex": 0})
    assert question_fits({"text": "Which command makes a venv?", "options": ["a", "b", "c", "d"], "correctOptionIndex": 0})


def test_a_four_line_question_fits_but_a_three_line_option_does_not():
    question = "Your .env file holds APP_NAME and main.py calls load_dotenv() first. What does os.getenv return?"
    assert question_fits({"text": question, "options": ["The value", "None", "An error", "The file name"], "correctOptionIndex": 0})
    assert not question_fits({"text": "Short?", "options": ["word " * 20, "b", "c", "d"], "correctOptionIndex": 0})


def test_default_cover_hook_falls_back_when_the_key_idea_is_too_long(tmp_path):
    wd = write_workdir(tmp_path)
    plan_path = wd / "images" / "video" / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    plan["scenes"][0]["keyIdea"] = "A missing required field fails; a missing optional field takes its default value instead"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    cover = default_slides(load_source(wd), ITEM)[0]
    assert cover["hook"] == "Topic 1"


def test_no_fitting_question_drops_quiz_and_answer_but_keeps_five_slides(tmp_path):
    wd = write_workdir(tmp_path)
    path = wd / "course-demo_output.json"
    course = json.loads(path.read_text(encoding="utf-8"))
    course["lessons"][0]["questions"][0]["text"] = "word " * 40
    path.write_text(json.dumps(course), encoding="utf-8")
    kinds = [s["kind"] for s in default_slides(load_source(wd), ITEM)]
    assert "quiz" not in kinds and "answer" not in kinds and len(kinds) >= 5


def test_diagram_uses_the_topic_scene_vector_before_lesson_figures(tmp_path):
    wd = write_workdir(tmp_path)
    (wd / "images" / "video" / "vectors").mkdir()
    (wd / "images" / "video" / "vectors" / "demo-01-t1.svg").write_text(VECTOR, encoding="utf-8")
    diagram = next(s for s in default_slides(load_source(wd), ITEM) if s["kind"] == "diagram")
    assert "A folder holds a venv" in diagram["svg"] and diagram["label"] == "A folder holds a venv"


def test_diagram_falls_back_to_a_lesson_figure(src):
    diagram = next(s for s in default_slides(src, ITEM) if s["kind"] == "diagram")
    assert "Two folders" in diagram["svg"]


def test_card_spec_has_lesson_title_topics_and_a_picture(src):
    card = card_spec(src, {**ITEM, "format": "story"})
    assert card["title"] == "Getting Started" and card["course"] == "Demo Course"
    assert card["topics"] == ["Make a Project Folder", "Install FastAPI"]
    assert "svg" in card["picture"]


def test_feed_card_prefers_the_video_thumbnail_when_there_is_one(tmp_path):
    from PIL import Image
    wd = write_workdir(tmp_path)
    Image.new("RGB", (1280, 720), "white").save(wd / "images" / "video" / "thumbnail.jpg")
    card = card_spec(load_source(wd), {**ITEM, "format": "feed"})
    assert card["picture"]["img"].endswith("thumbnail.jpg")


def test_quiz_prefers_a_question_about_the_carousels_topic(tmp_path):
    wd = write_workdir(tmp_path)
    path = wd / "course-demo_output.json"
    course = json.loads(path.read_text(encoding="utf-8"))
    course["lessons"][0]["questions"].append(
        {"id": "q2", "text": "Where should the project folder keep its packages?",
         "options": ["Inside its venv", "In global Python", "In the home folder", "Nowhere"], "correctOptionIndex": 0})
    path.write_text(json.dumps(course), encoding="utf-8")
    quiz = next(s for s in default_slides(load_source(wd), ITEM) if s["kind"] == "quiz")
    assert quiz["question"] == "Where should the project folder keep its packages?"


def test_an_off_topic_question_is_left_out(tmp_path):
    wd = write_workdir(tmp_path)
    path = wd / "course-demo_output.json"
    course = json.loads(path.read_text(encoding="utf-8"))
    course["lessons"][0]["questions"] = [{"id": "q9", "text": "Which HTTP verb reads data?",
                                          "options": ["GET", "POST", "PUT", "DELETE"], "correctOptionIndex": 0}]
    path.write_text(json.dumps(course), encoding="utf-8")
    assert "quiz" not in [s["kind"] for s in default_slides(load_source(wd), ITEM)]


def test_a_question_without_a_valid_answer_index_is_never_used(tmp_path):
    wd = write_workdir(tmp_path)
    path = wd / "course-demo_output.json"
    course = json.loads(path.read_text(encoding="utf-8"))
    del course["lessons"][0]["questions"][0]["correctOptionIndex"]
    path.write_text(json.dumps(course), encoding="utf-8")
    assert "quiz" not in [s["kind"] for s in default_slides(load_source(wd), ITEM)]


def test_card_spec_without_video_uses_a_lesson_figure(tmp_path):
    import shutil
    from conftest import write_workdir
    wd = write_workdir(tmp_path)
    shutil.rmtree(wd / "images" / "video")
    src = load_source(wd)
    for fmt in ("story", "feed"):
        card = card_spec(src, {**ITEM, "format": fmt})
        assert card["picture"] and "svg" in card["picture"]


def test_without_video_key_ideas_come_from_the_lessons_own_sentences(tmp_path):
    # final review I4: no scenes means no key ideas; the carousel must still teach something
    import shutil
    from conftest import write_workdir
    wd = write_workdir(tmp_path)
    shutil.rmtree(wd / "images" / "video")
    slides = default_slides(load_source(wd), {**ITEM, "format": "carousel", "lessonId": "demo-01", "topic": 1})
    ideas = [s["text"] for s in slides if s["kind"] == "idea"]
    assert ideas and "Each project gets its own venv." in ideas


def test_pinterest_media_keeps_the_cover_drops_the_closing_slide_and_never_splits_a_pair():
    from slides import pinterest_media
    assert pinterest_media(["cover", "idea", "idea", "diagram", "quiz", "answer", "cta"]) == [0, 1, 2, 3]
    assert pinterest_media(["cover", "idea", "quiz", "answer", "cta"]) == [0, 1, 2, 3]
    assert pinterest_media(["hook", "questions", "learn", "project", "skills", "cta"]) == [0, 1, 2, 3, 4]
    assert pinterest_media(["cover", "predict-q", "predict-a", "wrong", "right", "cta"]) == [0, 1, 2, 3, 4]
    assert pinterest_media(["cover", "idea", "idea", "idea", "predict-q", "predict-a", "cta"]) == [0, 1, 2, 3]


def _with_pictures(tmp_path):
    from PIL import Image
    wd = write_workdir(tmp_path)
    Image.new("RGB", (1280, 720), "white").save(wd / "images" / "video" / "thumbnail.jpg")
    (wd / "images" / "pictures").mkdir(parents=True)
    for style in ("card", "blend"):
        Image.new("RGB", (900, 1125), (236, 238, 244)).save(wd / "images" / "pictures" / f"{style}.png")
    return load_source(wd)


def test_feed_card_takes_the_course_picture_before_the_thumbnail_and_alternates_its_style(tmp_path):
    src = _with_pictures(tmp_path)
    first = card_spec(src, {**ITEM, "format": "feed"}, turn=0)["picture"]["img"]
    second = card_spec(src, {**ITEM, "format": "feed"}, turn=1)["picture"]["img"]
    assert {Path(first).name, Path(second).name} == {"card.png", "blend.png"}


def test_story_card_alternates_the_course_picture_and_the_lesson_diagram(tmp_path):
    src = _with_pictures(tmp_path)
    assert card_spec(src, {**ITEM, "format": "story"}, turn=0)["picture"]["img"].endswith(".png")
    assert "svg" in card_spec(src, {**ITEM, "format": "story"}, turn=1)["picture"]


def test_story_card_without_a_diagram_takes_the_course_picture_every_day(tmp_path, monkeypatch):
    import slides
    src = _with_pictures(tmp_path)
    monkeypatch.setattr(slides, "topic_picture", lambda s, i: None)
    for turn in (0, 1):
        assert card_spec(src, {**ITEM, "format": "story"}, turn=turn)["picture"]["img"].endswith(".png")


def test_story_cards_with_a_diagram_still_alternate_the_picture_styles(tmp_path):
    src = _with_pictures(tmp_path)
    names = {Path(card_spec(src, {**ITEM, "format": "story"}, turn=t)["picture"]["img"]).name for t in (0, 2)}
    assert names == {"card.png", "blend.png"}


def test_picture_turn_counts_only_the_packs_picture_cards_of_the_same_format():
    from build_pack import picture_turn
    plan = {"items": [{"id": "d01-feed", "format": "feed"}, {"id": "d01-story", "format": "story", "card": {"kind": "cheat"}},
                      {"id": "d02-story", "format": "story"}, {"id": "d03-feed", "format": "feed"}, {"id": "d03-story", "format": "story"}]}
    assert [picture_turn(plan, {"id": i, "format": f}) for i, f in
            (("d01-feed", "feed"), ("d03-feed", "feed"), ("d02-story", "story"), ("d03-story", "story"))] == [0, 1, 0, 1]
