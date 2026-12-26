import copy
import json
from pathlib import Path

import reel_check

HERE = Path(__file__).resolve().parent
GOOD = json.loads((HERE.parent / "examples" / "reel-brief.example.json").read_text(encoding="utf-8"))


def errs(**change):
    brief = copy.deepcopy(GOOD)
    brief.update(change)
    return " | ".join(reel_check.check(brief))


def test_example_passes():
    assert reel_check.check(copy.deepcopy(GOOD)) == []


def test_unknown_brand():
    assert "unknown brand" in errs(brand="acme")


def test_long_shot_and_quiz_length():
    shots = copy.deepcopy(GOOD["shots"])
    shots[-1]["end"] = 25
    out = errs(shots=shots, ask={"text": "Got it right? Comment", "start": 23})
    assert "held 10 s" in out and "quiz reel runs 25 s" in out


def test_gap_between_shots():
    shots = copy.deepcopy(GOOD["shots"])
    shots[1]["start"] = 4
    assert "shot 2 starts at 4" in errs(shots=shots)


def test_hook_rules():
    out = errs(hook={"text": "one two three four five six seven eight nine", "at": 1, "box": [65, 900, 1015, 1000]})
    assert "9 words" in out and "from 0 s" in out and "hook zone" in out


def test_intro_first_shot():
    shots = copy.deepcopy(GOOD["shots"])
    shots[0]["what"] = "logo animation"
    assert "intro" in errs(shots=shots)


def test_text_outside_safe_and_bottom_right():
    shots = copy.deepcopy(GOOD["shots"])
    shots[1]["text"] = [{"words": "A", "box": [65, 1300, 500, 1400]}, {"words": "B", "box": [600, 1100, 1000, 1240]}]
    out = errs(shots=shots)
    assert "leaves the text-safe area" in out and "bottom-right" in out


def test_ask_rules():
    assert "no ask" in errs(ask=None)
    assert "2 asks" in errs(ask=[GOOD["ask"], GOOD["ask"]])
    assert "last 3 s" in errs(ask={"text": "Comment below", "start": 2})
    assert "likes" in errs(ask={"text": "Like this post", "start": 15})
    assert "file_ready" in errs(ask={"text": "Comment NOTES", "start": 15})
    assert errs(ask={"text": "Comment NOTES", "start": 15}, file_ready=True) == ""


def test_banned_words_and_end_card():
    out = errs(caption="100% FREE course, guaranteed job! Who is joining?")
    assert "'100% free'" in out and "'guaranteed job'" in out
    shots = copy.deepcopy(GOOD["shots"])
    shots[-1]["text"] = [{"words": "Bye", "box": [65, 640, 1015, 820]}]
    assert "VISIT NERDIT.IN" in errs(shots=shots)


def test_shaurya_price_needs_owner():
    out = errs(brand="shaurya", caption="Only Rs 799 today. Which colour?")
    assert "Price? Comment below" in out
    assert "price" not in errs(brand="shaurya", caption="Only Rs 799 today. Which colour?", price_confirmed=True)


def test_english_only_on_screen_and_captions_hinglish_voice_allowed():
    # Hinglish spoken voice in shots passes, while Hinglish/Devanagari on screen, end cards, or captions is refused.
    assert "English only" in errs(caption="Aapka favourite kaunsa hai?")
    shots = copy.deepcopy(GOOD["shots"])
    shots[0]["text"] = [{"words": "Ye galti mat karo", "box": [65, 300, 1015, 520]}]
    assert "English only" in errs(shots=shots)
    shots2 = copy.deepcopy(GOOD["shots"])
    shots2[-1]["text"] = [{"words": "VISIT NERDIT.IN abhi", "box": [65, 640, 1015, 820]}]
    assert "English only" in errs(brand="futurevision", shots=shots2)


def test_futurevision_address_last_frame_only():
    from brandrules import brand
    line = brand("futurevision")["address_line"]
    shots = copy.deepcopy(GOOD["shots"])
    shots[0]["text"].append({"words": line, "box": [65, 600, 1015, 700]})
    assert "last frame only" in errs(brand="futurevision", shots=shots)


def test_caption_hashtags_footage():
    out = errs(caption="See https://nerdit.in now", hashtags=["python"], own_footage=False)
    assert "web link" in out and "no question" in out and "1 hashtags" in out and "starts with #" in out
    assert "own_footage" in out


def test_cli_exit_codes(tmp_path, capsys):
    good = HERE.parent / "examples" / "reel-brief.example.json"
    assert reel_check.main(["x", str(good)]) == 0
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(dict(GOOD, hashtags=[])), encoding="utf-8")
    assert reel_check.main(["x", str(bad)]) == 1
    assert "FIX:" in capsys.readouterr().out


def test_brand_studio_name_for_shaurya_works():
    assert "unknown brand" not in errs(brand="shaurya-creation")
    assert "price appears" in errs(brand="shaurya-creation", caption="Only Rs 799 today. Which colour?")


def test_dev_is_allowed_for_nerdit_with_the_ai_label():
    assert "ai_label" in errs(ai_presenter="Dev")
    assert errs(ai_presenter="Dev", ai_label=True) == ""
    assert "not allowed for Future Vision" in errs(brand="futurevision", ai_presenter="Dev", ai_label=True)
    assert "not allowed" in errs(ai_presenter="Priya", ai_label=True)
