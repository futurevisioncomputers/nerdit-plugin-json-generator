import json
from pathlib import Path

import pytest

import animated_reel
from animated_reel import _aspect_dims, _auto_scene_narration, _render_kinetic_reel_html, _render_stage_html, build_explainer_spec_from_run
from upload_pending import build_upload_payload


def test_aspect_dims_supports_reel_and_lesson_video():
    assert _aspect_dims("9:16") == (1080, 1920)
    assert _aspect_dims("16:9") == (1280, 720)


def test_kinetic_reel_renders_rotating_scenes_without_voice_narration():
    spec = {
        "audioMode": "music",
        "footerLines": ["3 SURAT CENTRES · VESU · CITYLIGHT · PAL", "FUTUREVISIONCOMPUTERS.COM"],
        "scenes": [
            {"kind": "hook", "theme": "cobalt", "kicker": "AI", "line1": "PROMPTS?", "highlight": "GO BEYOND.", "subline": "Agents call APIs.", "cardText": "Prompt -> Tool -> Verify"},
            {"kind": "workflow", "theme": "cream", "kicker": "LOOP", "line1": "AGENT", "highlight": "LOOP", "codeLines": ["step = plan()"], "steps": [{"title": "Plan", "note": "Python"}]},
            {"kind": "bento", "theme": "obsidian", "kicker": "SKILLS", "line1": "4 CORE", "highlight": "SKILLS", "items": [{"title": "Python", "desc": "Logic"}]},
            {"kind": "cta", "theme": "emerald", "kicker": "JOIN", "line1": "BUILD", "highlight": "AGENTS", "pills": ["Live Labs"]},
        ],
    }
    html_src = _render_kinetic_reel_html(spec, 16.0, 1080, 1920)
    assert "theme-cobalt" in html_src and "theme-cream" in html_src and "theme-obsidian" in html_src and "theme-emerald" in html_src
    assert "FUTUREVISIONCOMPUTERS.COM" in html_src
    assert "seg-bars" in html_src
    auto_line = _auto_scene_narration(spec["scenes"][0], spec)
    assert "PROMPTS?" in auto_line and "Agents call APIs" in auto_line


def test_build_explainer_spec_from_run_grounds_numbers_from_script(tmp_path: Path):
    (tmp_path / "script.json").write_text(
        json.dumps(
            {
                "hooks": ["Firms hired 159,000 fewer junior workers."],
                "line": "Firms hired 159,000 fewer junior workers. Learn AI skills now.",
                "card": {
                    "chip": "AI & JOBS · 10 DEC 2026",
                    "facts": ["Employers hired 159,000 fewer 22 to 24 year olds, costing $11 billion"],
                    "sources": ["CNBC", "CBS News"],
                },
                "course": {"id": "c1", "title": "Generative AI Foundation", "lessons": 13, "url": "https://nerdit.in/c1"},
            }
        ),
        encoding="utf-8",
    )
    spec = build_explainer_spec_from_run(tmp_path)
    assert spec["metric"]["value"] == "159,000"
    assert len(spec["stages"]) == 3
    assert spec["sources"] == ["CNBC", "CBS News"]
    assert "Generative AI Foundation" in spec["stages"][2]["title"]

    html_compose = _render_stage_html(spec, 18.0, 1080, 1920, standalone=False, words=[])
    assert "window.__setT" in html_compose
    assert "DURATION - 4.8" in html_compose

    html_lesson = _render_stage_html(spec, 18.0, 1280, 720, standalone=True, words=[{"w": "AI", "s": 1.0, "e": 1.4}])
    assert "width: 1280px; height: 720px;" in html_lesson


def test_build_upload_payload_refuses_unready_run_and_keeps_pending_fields(tmp_path: Path):
    run = tmp_path / "2026-12-14-daily-test"
    run.mkdir()
    with pytest.raises(RuntimeError, match="not ready"):
        build_upload_payload(run, targets=["brand_studio", "nerdit_admin"])


def spoken_by(monkeypatch, tmp_path, spec, **options):
    """The (text, voice, caption) the renderer sends to the voice service, without a browser or the network."""
    calls = []

    async def fake_tts(text, mp3_out, voice, caption=None):
        calls.append((text, voice, caption))
        raise RuntimeError("stop after the voice")
    monkeypatch.setattr(animated_reel, "_tts_with_word_timings", fake_tts)
    with pytest.raises(RuntimeError, match="stop after the voice"):
        animated_reel.render_animated_explainer(spec, tmp_path / "o.mp4", **options)
    return calls[0]


def test_a_reel_speaks_its_english_line_and_a_lesson_clip_its_hinglish_line(monkeypatch, tmp_path):
    english, hinglish = "Save this for later", "इसे सेव कर लो।"
    assert spoken_by(monkeypatch, tmp_path, {"narration": english}, aspect="9:16") == (
        english, "en-IN-Chirp3-HD-Achird", None)
    assert spoken_by(monkeypatch, tmp_path, {"narration": english, "say": "Save it now."}, aspect="9:16") == (
        "Save it now.", "en-IN-Chirp3-HD-Achird", english)
    assert spoken_by(monkeypatch, tmp_path, {"narration": english, "say": hinglish}, aspect="16:9") == (
        hinglish, "hi-IN-Chirp3-HD-Achird", english)


def test_a_reel_in_hinglish_is_refused(tmp_path):
    with pytest.raises(ValueError, match="en-IN-Chirp3-HD-Achird"):
        animated_reel.render_animated_explainer({"narration": "Save this"}, tmp_path / "o.mp4", aspect="9:16",
                                                voice="hi-IN-Chirp3-HD-Achird")
