"""Owner rule, 2026-12-21: Chirp 3 HD Hindi voice reading Devanagari Hinglish; English-only screen."""
import json

import voice_rule as vr


def good_spec():
    return {"narration": "Save this for later", "say": "इसे सेव कर लो, बाद में काम आएगा।",
            "hook": "Python in 30 seconds", "footerLines": ["nerdit.in"]}


def test_default_voice_is_chirp_achird_and_shaurya_aoede():
    assert vr.DEFAULT_VOICE == "hi-IN-Chirp3-HD-Achird" and vr.SHAURYA_VOICE == "hi-IN-Chirp3-HD-Aoede"
    assert vr.GOOGLE_RATE == 1.0 and vr.EDGE_FALLBACK.startswith("hi-IN")


def test_a_good_spec_passes():
    assert vr.check_spec(good_spec(), vr.DEFAULT_VOICE) == []


def test_say_must_be_all_devanagari():
    spec = good_spec()
    spec["say"] = "इसे save कर लो"
    errs = vr.check_spec(spec, vr.DEFAULT_VOICE)
    assert len(errs) == 1 and "save" in errs[0] and "Devanagari" in errs[0]
    del spec["say"]
    assert "no spoken line" in vr.check_spec(spec, vr.DEFAULT_VOICE)[0]


def test_every_scene_needs_its_own_say():
    spec = {"scenes": [{"kind": "hook", "line1": "Excel trick", "say": "एक्सेल की ये ट्रिक देखो।"},
                       {"kind": "bento", "line1": "Three shortcuts"}]}
    errs = vr.check_spec(spec, vr.DEFAULT_VOICE)
    assert len(errs) == 1 and errs[0].startswith("scenes[2]")


def test_screen_text_is_english_only():
    spec = good_spec()
    spec["hook"] = "Save karo, kaam aayega"
    spec["footerLines"] = ["सेव करो"]
    errs = vr.check_spec(spec, vr.DEFAULT_VOICE)
    assert any("hook" in e and "karo" in e for e in errs)
    assert any("footerLines[0]" in e and "Hindi script" in e for e in errs)


def test_everyday_english_is_not_taken_for_hinglish():
    assert vr.hinglish_words("The car is on the mat, par for the course. Save this for later.") == []


def test_a_new_explainer_needs_the_hindi_chirp_voice():
    errs = vr.check_spec(good_spec(), "en-IN-PrabhatNeural")
    assert len(errs) == 1 and "Chirp 3 HD" in errs[0] and "--legacy-voice" in errs[0]


def test_music_only_reels_need_no_voice_line():
    assert vr.check_spec({"audioMode": "music", "hook": "Excel in 20s"}, vr.DEFAULT_VOICE) == []


def test_google_request_uses_key_or_token_and_normal_speed():
    url, headers, body = vr.google_request(("key", "k1"), vr.DEFAULT_VOICE, "नमस्ते")
    assert url.endswith("?key=k1") and "Authorization" not in headers
    data = json.loads(body)
    assert data["voice"] == {"languageCode": "hi-IN", "name": "hi-IN-Chirp3-HD-Achird"}
    assert "speakingRate" not in data["audioConfig"]
    url, headers, _ = vr.google_request(("token", "t1", "proj"), vr.DEFAULT_VOICE, "नमस्ते")
    assert "?key=" not in url and headers["Authorization"] == "Bearer t1" and headers["x-goog-user-project"] == "proj"


def test_credentials_come_from_the_key_first(monkeypatch):
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "abc")
    monkeypatch.setattr(vr.shutil, "which", lambda name: None)
    assert list(vr.google_credentials()) == [("GOOGLE_TTS_API_KEY", ("key", "abc"))]
