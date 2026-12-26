import copy
import json
from pathlib import Path

import cover_check

HERE = Path(__file__).resolve().parent
GOOD = json.loads((HERE.parent / "examples" / "cover-brief.example.json").read_text(encoding="utf-8"))


def errs(**change):
    brief = copy.deepcopy(GOOD)
    brief.update(change)
    return " | ".join(cover_check.check(brief))


def test_example_passes():
    assert cover_check.check(copy.deepcopy(GOOD)) == []


def test_size_and_kind():
    assert "use 1080 x 1920" in errs(width=1080, height=1350)
    assert "kind must be" in errs(kind="poster")


def test_word_count_per_brand():
    assert "Future Vision" in errs(words="Excel")
    assert "NERDIT uses 2 to 3" in errs(brand="nerdit", words="Four fast Excel tricks")


def test_english_only_cover():
    assert "English only" in errs(words="Excel ki 3 tricks")
    assert "English only" in errs(words="एक्सेल की तीन ट्रिक")


def test_boxes_inside_grid_crop():
    boxes = copy.deepcopy(GOOD["boxes"])
    boxes[1]["box"] = [65, 1600, 1015, 1800]
    assert "grid crop" in errs(boxes=boxes)


def test_one_logo_headline_and_face():
    boxes = [b for b in GOOD["boxes"] if b["role"] == "tag"]
    out = errs(boxes=boxes)
    assert "0 logos" in out and "no headline" in out and "no face" in out


def test_no_price_link_phone_or_banned():
    boxes = copy.deepcopy(GOOD["boxes"])
    boxes[2]["words"] = "Rs 499 only, call 9876543210, www.example.com"
    out = errs(boxes=boxes, words="Free course today now")
    assert "no price" in out and "web address" in out and "'free course'" in out


def test_youtube_thumbnail():
    yt = {"brand": "nerdit", "kind": "youtube", "width": 1280, "height": 720, "words": "Python in 1 hour now",
          "own_footage": True,
          "boxes": [{"role": "face", "box": [800, 100, 1280, 720]},
                    {"role": "headline", "words": "Python in 1 hour now", "box": [40, 400, 1150, 700]},
                    {"role": "logo", "box": [40, 40, 140, 140]}]}
    out = " | ".join(cover_check.check(yt))
    assert "5 thumbnail words" in out and "time stamp corner" in out
    yt["words"] = "Python in 1 hour"
    yt["boxes"][1]["box"] = [40, 400, 760, 600]
    assert cover_check.check(yt) == []


def test_own_footage():
    assert "own_footage" in errs(own_footage=False)
