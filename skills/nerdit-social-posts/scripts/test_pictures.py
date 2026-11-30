"""Course pictures (owner 2026-11-28): one card picture and one blended picture per course, made in the Gemini app,
cut to 4:5 (the Gemini sparkle sits in the cut strip). The intro uses one style, the thumbnail the other, and the
first style flips course by course."""
import json
import os

import pytest
from PIL import Image

import pictures

RULES = "No people, no text, no letters, no numbers, no logos."


def course_dir(root, title="Maths for Data Science"):
    wd = root / "work"
    (wd / "images").mkdir(parents=True)
    (wd / "course-demo_output.json").write_text(json.dumps({"title": title, "slug": "maths-ds"}), encoding="utf-8")
    return wd


def download(folder, name, size=(1792, 2400), colour=(240, 240, 244), old=False):
    folder.mkdir(exist_ok=True)
    path = folder / name
    Image.new("RGB", size, colour).save(path)
    if old:
        os.utime(path, (1, 1))
    return path


def test_prompts_name_the_course_and_the_look_and_carry_the_rules(tmp_path):
    wd = course_dir(tmp_path)
    pictures.write_prompts(wd, "soft lilac and white")
    md = (wd / "images" / "pictures" / "prompts.md").read_text(encoding="utf-8")
    assert "Maths for Data Science" in md and "soft lilac and white" in md and "vertical 3:4" in md
    assert md.count(RULES) == 2
    assert "plain soft white on every side" in md          # the blended picture needs light edges


def test_the_first_style_flips_course_by_course_and_stays_for_a_course(tmp_path):
    a = course_dir(tmp_path / "a")
    b = course_dir(tmp_path / "b")
    first = pictures.write_prompts(a, "lilac")["intro_style"]
    assert pictures.write_prompts(a, "lilac")["intro_style"] == first      # the same course keeps its style
    assert pictures.write_prompts(b, "mint")["intro_style"] != first        # the next course flips


def test_take_cuts_the_newest_gemini_download_to_4_5(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    pictures.write_prompts(wd, "lilac")
    dl = tmp_path / "Downloads"
    monkeypatch.setattr(pictures, "DOWNLOADS", dl)
    download(dl, "Gemini_Generated_Image_old.png", old=True)
    download(dl, "Gemini_Generated_Image_new.png")
    out = pictures.take(wd, "card")
    assert out.name == "card.png" and Image.open(out).size == (1792, 2240)


def test_take_refuses_a_download_older_than_the_prompts(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    pictures.write_prompts(wd, "lilac")
    dl = tmp_path / "Downloads"
    monkeypatch.setattr(pictures, "DOWNLOADS", dl)
    download(dl, "Gemini_Generated_Image_old.png", old=True)
    with pytest.raises(SystemExit, match="no Gemini picture downloaded after the prompts"):
        pictures.take(wd, "card")


def test_take_refuses_a_landscape_picture(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    pictures.write_prompts(wd, "lilac")
    dl = tmp_path / "Downloads"
    monkeypatch.setattr(pictures, "DOWNLOADS", dl)
    download(dl, "Gemini_Generated_Image_wide.png", size=(1376, 768))
    with pytest.raises(SystemExit, match="landscape"):
        pictures.take(wd, "card")


def test_a_blended_picture_needs_light_edges(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    pictures.write_prompts(wd, "lilac")
    dl = tmp_path / "Downloads"
    monkeypatch.setattr(pictures, "DOWNLOADS", dl)
    download(dl, "Gemini_Generated_Image_dark.png", colour=(120, 110, 100))
    with pytest.raises(SystemExit, match="too dark"):
        pictures.take(wd, "blend")
    assert not (wd / "images" / "pictures" / "blend.png").exists()


def _ready(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    style = pictures.write_prompts(wd, "lilac")["intro_style"]
    dl = tmp_path / "Downloads"
    monkeypatch.setattr(pictures, "DOWNLOADS", dl)
    for i, kind in enumerate(("card", "blend")):
        download(dl, f"Gemini_Generated_Image_{kind}.png")
        os.utime(dl / f"Gemini_Generated_Image_{kind}.png", (2e9 + i, 2e9 + i))
        pictures.take(wd, kind)
    return wd, style


def test_intro_photos_go_on_the_cover_and_closing_pages(tmp_path, monkeypatch):
    wd, style = _ready(tmp_path, monkeypatch)
    photos = pictures.intro_photos(wd, [("hook", {}), ("learn", {}), ("cta", {})])
    assert set(photos) == {0, 2} and photos[0]["style"] == style and photos[0]["kind"] == "scene"
    assert photos[0]["file"] == f"{style}.png"


def test_the_thumbnail_takes_the_other_style(tmp_path, monkeypatch):
    wd, style = _ready(tmp_path, monkeypatch)
    photo = pictures.thumbnail_photo(wd)
    assert photo["style"] != style and photo["file"] == f"{photo['style']}.png"


def test_a_course_without_pictures_keeps_its_students(tmp_path):
    wd = course_dir(tmp_path)
    assert pictures.intro_photos(wd, [("hook", {})]) is None and pictures.thumbnail_photo(wd) is None


def test_render_intro_puts_the_course_picture_on_cover_and_closing(tmp_path, monkeypatch):
    import brand_studio.api as api
    import intro
    from conftest import write_workdir
    from source import load_source
    from test_intro import WORDS
    wd = write_workdir(tmp_path)
    data = pictures.write_prompts(wd, "lilac")
    Image.new("RGB", (800, 1000), (240, 240, 244)).save(pictures.folder(wd) / f"{data['intro_style']}.png")
    seen = {}
    monkeypatch.setattr(api, "render_set_to", lambda *a, **kw: (seen.update(kw), ([], []))[1])
    intro.render_intro({"id": "d01-intro", "kind": "intro", "intro": WORDS}, load_source(wd), tmp_path / "out",
                       tmp_path / "pack-plan.json")
    assert set(seen["photos"]) == {0, 5} and seen["photos"][0]["style"] == data["intro_style"]


def test_card_picture_alternates_the_styles_the_course_has(tmp_path):
    wd = course_dir(tmp_path)
    assert pictures.card_picture(wd, 0) is None
    pictures.folder(wd).mkdir(parents=True)
    Image.new("RGB", (900, 1125), (240, 240, 244)).save(pictures.folder(wd) / "blend.png")
    assert pictures.card_picture(wd, 0).name == pictures.card_picture(wd, 1).name == "blend.png"
    Image.new("RGB", (900, 1125), (240, 240, 244)).save(pictures.folder(wd) / "card.png")
    assert {pictures.card_picture(wd, 0).name, pictures.card_picture(wd, 1).name} == {"card.png", "blend.png"}
