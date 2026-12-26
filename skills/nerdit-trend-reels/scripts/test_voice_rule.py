"""Owner rule: Reels in clear Indian-accent English (2026-12-26), lesson clips in Hinglish; English-only screen."""
import json

import voice_rule as vr


def good_spec():
    return {"narration": "Save this for later", "say": "इसे सेव कर लो, बाद में काम आएगा।",
            "hook": "Python in 30 seconds", "footerLines": ["nerdit.in"]}


def test_a_reel_is_english_and_a_lesson_clip_is_hinglish():
    assert vr.default_voice("9:16") == "en-IN-Chirp3-HD-Achird" and vr.SHAURYA_REEL_VOICE == "en-IN-Chirp3-HD-Aoede"
    assert vr.default_voice("16:9") == "hi-IN-Chirp3-HD-Achird"
    assert vr.GOOGLE_RATE == 1.0
    assert vr.edge_fallback(vr.REEL_VOICE).startswith("en-IN") and vr.edge_fallback(vr.LESSON_VOICE).startswith("hi-IN")


def test_a_reel_speaks_english():
    spec = {"narration": "Save this for later", "hook": "Python in 30 seconds"}
    assert vr.check_spec(spec, vr.REEL_VOICE, reel=True) == []
    assert vr.check_spec(dict(spec, say="Save this. You will need it later."), vr.REEL_VOICE, reel=True) == []
    for say, what in (("इसे सेव कर लो।", "Hindi script"), ("Isko save karo", "karo")):
        errs = vr.check_spec(dict(spec, say=say), vr.REEL_VOICE, reel=True)
        assert len(errs) == 1 and "spoken in English" in errs[0] and what in errs[0]
    scenes = {"scenes": [{"line1": "Excel trick"}, {"line1": "Three shortcuts", "say": "ये देखो"}]}
    errs = vr.check_spec(scenes, vr.REEL_VOICE, reel=True)
    assert len(errs) == 1 and errs[0].startswith("scenes[2]")


def test_a_reel_refuses_the_hinglish_voice_and_an_edge_voice():
    for voice in (vr.LESSON_VOICE, "en-IN-PrabhatNeural"):
        errs = vr.check_spec({"narration": "Save this for later"}, voice, reel=True)
        assert len(errs) == 1 and "en-IN-Chirp3-HD-Achird" in errs[0] and "--legacy-voice" in errs[0]


def test_a_good_spec_passes():
    assert vr.check_spec(good_spec(), vr.LESSON_VOICE, reel=False) == []


def test_say_must_be_all_devanagari():
    spec = good_spec()
    spec["say"] = "इसे save कर लो"
    errs = vr.check_spec(spec, vr.LESSON_VOICE, reel=False)
    assert len(errs) == 1 and "save" in errs[0] and "Devanagari" in errs[0]
    del spec["say"]
    assert "no spoken line" in vr.check_spec(spec, vr.LESSON_VOICE, reel=False)[0]


def test_every_scene_needs_its_own_say():
    spec = {"scenes": [{"kind": "hook", "line1": "Excel trick", "say": "एक्सेल की ये ट्रिक देखो।"},
                       {"kind": "bento", "line1": "Three shortcuts"}]}
    errs = vr.check_spec(spec, vr.LESSON_VOICE, reel=False)
    assert len(errs) == 1 and errs[0].startswith("scenes[2]")


def test_screen_text_is_english_only():
    spec = good_spec()
    spec["hook"] = "Save karo, kaam aayega"
    spec["footerLines"] = ["सेव करो"]
    errs = vr.check_spec(spec, vr.LESSON_VOICE, reel=False)
    assert any("hook" in e and "karo" in e for e in errs)
    assert any("footerLines[0]" in e and "Hindi script" in e for e in errs)


def test_everyday_english_is_not_taken_for_hinglish():
    assert vr.hinglish_words("The car is on the mat, par for the course. Save this for later.") == []


def test_a_new_lesson_clip_needs_the_hindi_chirp_voice():
    errs = vr.check_spec(good_spec(), "en-IN-PrabhatNeural", reel=False)
    assert len(errs) == 1 and "Chirp 3 HD" in errs[0] and "--legacy-voice" in errs[0]


def test_music_only_reels_need_no_voice_line():
    assert vr.check_spec({"audioMode": "music", "hook": "Excel in 20s"}, vr.REEL_VOICE, reel=True) == []


def test_google_request_uses_key_or_token_and_normal_speed():
    url, headers, body = vr.google_request(("key", "k1"), vr.LESSON_VOICE, "नमस्ते")
    assert url.endswith("?key=k1") and "Authorization" not in headers
    data = json.loads(body)
    assert data["voice"] == {"languageCode": "hi-IN", "name": "hi-IN-Chirp3-HD-Achird"}
    assert "speakingRate" not in data["audioConfig"]
    url, headers, _ = vr.google_request(("token", "t1", "proj"), vr.LESSON_VOICE, "नमस्ते")
    assert "?key=" not in url and headers["Authorization"] == "Bearer t1" and headers["x-goog-user-project"] == "proj"


def test_credentials_come_from_the_key_first(monkeypatch):
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "abc")
    monkeypatch.setattr(vr.shutil, "which", lambda name: None)
    assert list(vr.google_credentials()) == [("GOOGLE_TTS_API_KEY", ("key", "abc"))]
