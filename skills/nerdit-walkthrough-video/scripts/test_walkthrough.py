"""Unit tests for the nerdit-walkthrough-video skill scripts."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
SKILL_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import build_walkthrough as bw  # noqa: E402
import flowgraph as fg  # noqa: E402
import from_lesson as fl  # noqa: E402
import voice_walkthrough as vw  # noqa: E402
import walkthrough as wt  # noqa: E402


def _load_example() -> dict:
    path = SKILL_ROOT / "examples" / "walkthrough-plan.example.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _write_plan(tmp_path: Path, plan: dict) -> Path:
    (tmp_path / "walkthrough.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    return tmp_path


def test_example_plan_passes_check_and_warns_before_media(tmp_path: Path):
    _write_plan(tmp_path, _load_example())
    errors, warnings, plan = wt.check_plan(tmp_path, strict=False)
    assert errors == []
    assert plan is not None
    assert warnings  # unverified UI + missing real media warnings

    strict_errors, _, _ = wt.check_plan(tmp_path, strict=True)
    assert strict_errors  # strict mode enforces verifiedUi + real media


def test_strict_passes_with_verified_real_screenshots(tmp_path: Path):
    rec_dir = tmp_path / "recordings"
    rec_dir.mkdir()
    plan = _load_example()
    for step in plan["demonstration"]:
        shot = rec_dir / f"{step['id']}.png"
        shot.write_bytes(b"\x89PNG\r\n\x1a\n")
        step["media"]["screenshot"] = f"recordings/{shot.name}"
        step["verifiedUi"] = True
    vshot = rec_dir / "verification.png"
    vshot.write_bytes(b"\x89PNG\r\n\x1a\n")
    plan["verification"]["media"]["screenshot"] = "recordings/verification.png"
    _write_plan(tmp_path, plan)

    errors, warnings, _ = wt.check_plan(tmp_path, strict=True)
    assert errors == []
    assert warnings == []


def test_scaffold_creates_structure_and_course_slot(tmp_path: Path):
    course = tmp_path / "course.json"
    course.write_text(
        json.dumps(
            {
                "id": "py-101",
                "title": "Python Basics",
                "lessons": [{"id": "l01", "title": "Setup Python"}],
            }
        ),
        encoding="utf-8",
    )
    out = tmp_path / "wt-out"
    rc = wt.main(
        [
            "scaffold",
            "--title",
            "Install Python",
            "--software",
            "Python 3",
            "--out",
            str(out),
            "--requires-setup",
            "--aspect",
            "9:16",
            "--course",
            str(course),
            "--lesson",
            "l01",
            "--topic",
            "2",
        ]
    )
    assert rc == 0
    plan = json.loads((out / "walkthrough.json").read_text(encoding="utf-8"))
    assert list(k for k in plan if k in wt.REQUIRED_ORDER) == list(wt.REQUIRED_ORDER)
    assert plan["settings"]["width"] == 1080
    assert plan["settings"]["height"] == 1920
    assert plan["demonstration"][0]["actionType"] == "install"
    assert plan["courseContext"]["slotKey"] == "l01-t2-video"
    for sub in ("recordings", "audio", "overlays", "out"):
        assert (out / sub).is_dir()


def test_wrong_section_order_fails(tmp_path: Path):
    src = _load_example()
    reordered = {
        "title": src["title"],
        "software": src["software"],
        "settings": src["settings"],
        "requirements": src["requirements"],
        "intro": src["intro"],
        "demonstration": src["demonstration"],
        "verification": src["verification"],
        "conclusion": src["conclusion"],
    }
    _write_plan(tmp_path, reordered)
    errors, _, _ = wt.check_plan(tmp_path)
    assert any("exact order" in e for e in errors)


def test_requires_setup_without_setup_action_fails(tmp_path: Path):
    plan = _load_example()
    plan["requiresSetup"] = True
    for step in plan["demonstration"]:
        step["actionType"] = "click"
    _write_plan(tmp_path, plan)
    errors, _, _ = wt.check_plan(tmp_path)
    assert any("requiresSetup" in e for e in errors)


def test_visual_cue_limits_and_bounds(tmp_path: Path):
    plan = _load_example()
    plan["demonstration"][0]["visualCues"] = [
        {"type": "highlight", "x": 1.4, "y": 0.1, "w": 0.2, "h": 0.1},
        {"type": "circle", "x": 0.2, "y": 0.2, "r": 0.05},
        {"type": "zoom", "x": 0.2, "y": 0.2, "w": 0.3, "h": 0.3, "scale": 3.5},
    ]
    _write_plan(tmp_path, plan)
    errors, _, _ = wt.check_plan(tmp_path)
    assert any("exceed max 2" in e for e in errors)
    assert any("normalized between 0.0 and 1.0" in e for e in errors)
    assert any("zoom scale" in e for e in errors)


def test_caption_instruction_and_pause_limits(tmp_path: Path):
    plan = _load_example()
    step = plan["demonstration"][0]
    step["caption"] = "x" * 75
    step["instruction"] = "y" * 105
    step["pauseAfter"] = 4.5
    _write_plan(tmp_path, plan)
    errors, _, _ = wt.check_plan(tmp_path)
    assert any("caption is 75" in e for e in errors)
    assert any("instruction is 105" in e for e in errors)
    assert any("pauseAfter=4.5" in e for e in errors)


def test_secret_detection_fails(tmp_path: Path):
    plan = _load_example()
    plan["intro"]["narration"] = "Never paste AIzaSyD123456789012345678901234567890 here."
    _write_plan(tmp_path, plan)
    errors, _, _ = wt.check_plan(tmp_path)
    assert any("secret/API key" in e for e in errors)


def test_duplicate_step_ids_and_missing_media_fail(tmp_path: Path):
    plan = _load_example()
    plan["demonstration"][1]["id"] = plan["demonstration"][0]["id"]
    plan["demonstration"][0]["media"]["recording"] = "recordings/does-not-exist.mp4"
    _write_plan(tmp_path, plan)
    errors, _, _ = wt.check_plan(tmp_path)
    assert any("duplicate step id" in e for e in errors)
    assert any("recording file not found" in e for e in errors)


def test_export_uses_manifest_durations_for_srt(tmp_path: Path):
    plan = _load_example()
    _write_plan(tmp_path, plan)
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    (audio_dir / "manifest.json").write_text(
        json.dumps({"clips": {"intro": {"duration": 5.0}, "requirements": {"duration": 4.0}}}),
        encoding="utf-8",
    )
    errors, warnings, loaded = wt.check_plan(tmp_path)
    outputs = wt.export_deliverables(tmp_path, loaded, errors, warnings)
    for p in outputs.values():
        assert p.is_file()
    srt = outputs["captions"].read_text(encoding="utf-8")
    assert "00:00:00,000 -->" in srt
    assert "00:00:05,000 -->" in srt
    assert "Voiceover Script" in outputs["voiceover"].read_text(encoding="utf-8")
    assert "Screen Recording Shot List" in outputs["shotList"].read_text(encoding="utf-8")
    assert "Automated Status" in outputs["qualityReport"].read_text(encoding="utf-8")


def test_voice_cache_key_and_google_rate():
    k1 = vw.cache_key("Hello", "edge", "en-IN-PrabhatNeural", "+0%", 48000, 0.3)
    k2 = vw.cache_key("Hello", "edge", "en-IN-PrabhatNeural", "+0%", 48000, 0.3)
    k3 = vw.cache_key("Hello!", "edge", "en-IN-PrabhatNeural", "+0%", 48000, 0.3)
    assert k1 == k2
    assert k1 != k3
    assert vw._parse_google_rate("+10%") == pytest.approx(1.1)
    assert vw._parse_google_rate("-20%") == pytest.approx(0.8)
    assert vw._parse_google_rate("1.0") == pytest.approx(1.0)


def test_card_and_overlay_html_generation():
    plan = _load_example()
    intro_html = bw.render_card_html(plan, {"kind": "intro", **plan["intro"]}, 1280, 720, True)
    assert "INTRODUCTION" in intro_html
    assert "Run Your First Python Script" in intro_html or "What We Will Build" in intro_html
    assert intro_html.count("<img ") <= 1

    step = {**plan["demonstration"][1], "kind": "demonstration", "stepNumber": 2}
    ov_html = bw.render_overlay_html(step, 1280, 720, True, bg_uri="file:///tmp/shot.png")
    assert "Step 2" in ov_html
    assert "<circle " in ov_html
    assert "transform:scale(1.35)" in ov_html
    assert "Install Microsoft&#x27;s Python extension" in ov_html


def test_context_router_selects_design_by_context():
    r_web = fg.recommend_design("Open Swagger UI at /docs and test Execute button", has_live_web=True)
    assert r_web["design"] == "web-walkthrough"

    r_code = fg.recommend_design("Explain @app.get('/') route in main.py", has_code=True)
    assert r_code["design"] == "split-code-flow"
    assert r_code["usesAnimatedFlowgraph"] is True

    r_term = fg.recommend_design("Run python -m venv venv and pip install fastapi uvicorn")
    assert r_term["design"] == "terminal-flow"
    assert r_term["usesAnimatedFlowgraph"] is True

    r_flow = fg.recommend_design("Explain the request lifecycle and --reload loop")
    assert r_flow["design"] == "animated-flowgraph"
    assert r_flow["usesAnimatedFlowgraph"] is True

    r_reel = fg.recommend_design("Quick FastAPI tip", aspect="9:16")
    assert r_reel["design"] == "reel-micro-walkthrough"


def test_animated_flowgraph_html_has_bezier_packets_and_code_panel():
    seg = {
        "title": "How Uvicorn Reloads Your App",
        "stepNumber": 3,
        "caption": "Uvicorn serves your app and restarts on save",
        "flowgraph": {
            "nodes": [
                {"id": "code", "title": "main.py", "note": "Saved file", "role": "code", "icon": "code", "activeLines": [1, 3]},
                {"id": "srv", "title": "Uvicorn", "note": "127.0.0.1:8000", "role": "server", "icon": "server", "activeLines": [6, 7]},
            ],
            "edges": [
                {"from": "code", "to": "srv", "label": "loads"},
                {"from": "srv", "to": "code", "label": "--reload", "loop": True},
            ],
            "codePanel": {"title": "PYTHON", "code": "from fastapi import FastAPI\n\napp = FastAPI()\n\n\n@app.get('/')\ndef read_root():\n    return {'message': 'ok'}"},
        },
    }
    doc = fg.build_flowgraph_html(seg, 1280, 720, 8.0, burn_captions=True)
    assert "window.renderAt" in doc
    assert 'data-loop="1"' in doc
    assert "getPointAtLength" in doc
    assert "PYTHON" in doc
    assert "tk-dec" in doc
    assert "Step 3" in doc


def test_flowgraph_step_validates_without_screenshot_and_default_voice_is_google(tmp_path: Path):
    rc = wt.main(["scaffold", "--title", "FastAPI Flow", "--software", "FastAPI", "--out", str(tmp_path / "fg-wt")])
    assert rc == 0
    plan = json.loads((tmp_path / "fg-wt" / "walkthrough.json").read_text(encoding="utf-8"))
    assert plan["settings"]["voiceEngine"] == "google"
    assert plan["settings"]["voiceName"] == "hi-IN-Chirp3-HD-Achird"
    assert "contextAnalysis" in plan


def test_from_lesson_builds_valid_context_first_plan(tmp_path: Path):
    sample_html = """
    <div class="nerdit-wrapper nerdit-simple">
      <h1>🚀 Getting Started with FastAPI</h1>
      <div class="nerdit-info-box">Build and verify your first FastAPI web API locally.</div>
      <section>
        <h2>1 — Create Folder and Virtual Environment</h2>
        <p>Create a project folder and install fastapi and uvicorn inside a virtual environment.</p>
        <div class="nerdit-terminal"><span class="nerdit-cmd">mkdir my-api</span>
<span class="nerdit-cmd">python -m venv venv</span>
<span class="nerdit-cmd">pip install fastapi uvicorn</span>
Successfully installed fastapi uvicorn</div>
      </section>
      <section>
        <h2>2 — Write Your First App</h2>
        <p>Create main.py and register a GET route on /.</p>
        <pre data-lang="python"><code>from fastapi import FastAPI
app = FastAPI()
@app.get("/")
def read_root():
    return {"message": "Hello"}</code></pre>
        <div class="nerdit-out"><span class="nerdit-tag">Python shows</span><pre><code>{'message': 'Hello'}</code></pre></div>
      </section>
      <section>
        <h2>3 — Run Uvicorn with Auto Reload</h2>
        <p>Uvicorn serves your app and --reload restarts automatically whenever you save a change.</p>
      </section>
    </div>
    """
    html_file = tmp_path / "fastapi-demo-01.html"
    html_file.write_text(sample_html, encoding="utf-8")
    out_dir = tmp_path / "wt"

    rc = fl.main(["--html", str(html_file), "--out", str(out_dir)])
    assert rc == 0

    plan = json.loads((out_dir / "walkthrough.json").read_text(encoding="utf-8"))
    assert plan["settings"]["voiceEngine"] == "google"
    assert plan["settings"]["voiceName"] == "hi-IN-Chirp3-HD-Achird"
    assert plan["contextAnalysis"]["usesAnimatedFlowgraph"] is True
    modes = [s["designMode"] for s in plan["demonstration"]]
    assert modes[0] == "terminal-flow"
    assert modes[1] == "split-code-flow"
    assert modes[2] == "animated-flowgraph"
    # Verify animated flowgraphs are generated (not old static SVGs)
    assert "terminalPanel" in plan["demonstration"][0]["flowgraph"]
    assert "codePanel" in plan["demonstration"][1]["flowgraph"]
    assert any(e.get("loop") for e in plan["demonstration"][2]["flowgraph"]["edges"])

    errors, _, _ = wt.check_plan(out_dir, strict=False)
    assert errors == []


def test_from_lesson_respects_media_plan_video_filter(tmp_path: Path):
    sample_html = """
    <div class="nerdit-wrapper">
      <h1>Sample Course</h1>
      <section><h2>1 — Setup</h2><div class="nerdit-terminal"><span class="nerdit-cmd">pip install demo</span></div></section>
      <section><h2>2 — Request Flow</h2><p>Trace request and response through the server loop.</p></section>
    </div>
    """
    html_file = tmp_path / "demo-01.html"
    html_file.write_text(sample_html, encoding="utf-8")
    mp_file = tmp_path / "media-plan.json"
    mp_file.write_text(
        json.dumps({"lessons": [{"lessonId": "demo-01", "places": [{"place": 1, "medium": "none"}, {"place": 2, "medium": "video"}]}]}),
        encoding="utf-8",
    )
    out_dir = tmp_path / "wt-mp"
    rc = fl.main(["--html", str(html_file), "--media-plan", str(mp_file), "--out", str(out_dir)])
    assert rc == 0
    plan = json.loads((out_dir / "walkthrough.json").read_text(encoding="utf-8"))
    assert len(plan["demonstration"]) == 1
    assert plan["demonstration"][0]["topic"] == 2
    assert plan["courseContext"]["slotKey"] == "demo-01-t2-video"


