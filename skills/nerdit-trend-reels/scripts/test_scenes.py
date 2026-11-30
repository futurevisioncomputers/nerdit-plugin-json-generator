"""Trend Reel scenes (phase 4, owner 2026-11-30): up to 2 Veo scenes of 3 s cover Dev's picture between the hook and
the course ask while his voice keeps playing."""
import json
import os
import subprocess
import time
from datetime import date

import imageio_ffmpeg
import pytest

import scenes
from compose import compose
from runs import new_run, ready, record_check, record_reel

FF = imageio_ffmpeg.get_ffmpeg_exe()
RULES = "No people, no text, no letters, no numbers, no logos."
PROMPT = ("Vertical 9:16 video, slow push-in on a bright modern office desk at sunrise: a laptop showing a soft abstract "
          "chart glow, a notebook with hand-drawn arrows, a small plant, calm daylight. " + RULES)


def scene(at, seconds=3, prompt=PROMPT):
    return {"prompt": prompt, "ratio": "9:16", "seconds": seconds, "at": at}


def mp4(path, w, h, seconds, rate=24):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"testsrc2=size={w}x{h}:rate={rate}:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
    return path


def test_two_scenes_between_the_hook_and_the_course_ask_pass():
    assert scenes.plan_errors([scene(3.5), scene(7.0)], 15.0) == []


def test_a_scene_may_not_cover_the_hook_or_the_course_ask():
    assert scenes.plan_errors([scene(2.0)], 15.0) == ["scene 1 starts at 2.0 s; Dev keeps the hook on camera until 3.0 s"]
    assert scenes.plan_errors([scene(8.0)], 15.0) == [
        "scene 1 ends at 11.0 s; the course ask starts at 10.5 s (Dev on camera)"]


def test_scenes_may_not_overlap_and_at_most_two():
    assert scenes.plan_errors([scene(3.5), scene(5.0)], 15.0) == ["scene 2 starts before scene 1 ends (6.5 s)"]
    assert scenes.plan_errors([scene(3.2), scene(6.4), scene(9.6, 1)], 30.0)[0] == "at most 2 scenes, not 3"


def test_the_prompt_rules_come_from_social_craft():
    errors = scenes.plan_errors([scene(3.5, prompt=PROMPT.replace("a small plant", "a crowd of workers"))], 15.0)
    assert errors == ["scene 1: no people in a scene: workers, crowd"]


def test_check_records_the_verdict_and_ready_needs_it(tmp_path):
    run = new_run("daily", "x", date(2026, 11, 30))
    (run / "reel.mp4").write_bytes(b"reel")
    (run / "ideas.json").write_text(json.dumps({"chosen": 0}))
    for section in ("checked", "script", "transcript", "captions"):
        record_check(run, section, [])
    record_reel(run)
    assert ready(run) == []
    (run / "script.json").write_text(json.dumps({"line": " ".join(["word"] * 30)}))   # about 13.5 s planned
    (run / "scenes.json").write_text(json.dumps({"scenes": [scene(3.0), scene(6.0)]}))   # ask at 13.5 - 4.5 = 9.0 s
    assert ready(run) == ["scenes check missing"]
    assert scenes.check(run) == []
    assert ready(run) == []
    (run / "scenes.json").write_text(json.dumps({"scenes": [scene(3.5)]}))
    assert ready(run) == ["scenes check is stale (scenes.json changed); run it again"]


def test_take_copies_a_fresh_portrait_scene_and_refuses_the_dev_take(tmp_path):
    run = new_run("daily", "x", date(2026, 11, 30))
    dl = tmp_path / "Downloads"
    dev = mp4(dl / "dev.mp4", 360, 640, 4)
    (run / "clips").mkdir(exist_ok=True)
    (run / "clips" / "clip1.mp4").write_bytes(dev.read_bytes())
    with pytest.raises(SystemExit, match="Dev's take"):
        scenes.take(run, 1, downloads=dl)
    wide = mp4(dl / "wide.mp4", 640, 360, 3)
    with pytest.raises(SystemExit, match="9:16"):
        scenes.take(run, 1, downloads=dl)
    wide.unlink()
    os.utime(dev, (time.time() - 10, time.time() - 10))
    mp4(dl / "scene.mp4", 360, 640, 3)
    out = scenes.take(run, 1, downloads=dl)
    assert out == run / "scenes" / "scene1.mp4" and out.exists()


def test_compose_lays_the_scene_over_dev_and_keeps_his_voice(tmp_path):
    run = new_run("daily", "x", date(2026, 11, 30))
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=blue:s=720x1280:r=24:d=8", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=8", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a",
                    "aac", str(run / "clips" / "clip1.mp4")], check=True)      # Dev: plain blue
    (run / "scenes").mkdir()
    subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=720x1280:r=24:d=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(run / "scenes" / "scene1.mp4")], check=True)
    (run / "transcript.json").write_text(json.dumps([{"w": "Learn", "s": 0.2, "e": 0.6}, {"w": "now.", "s": 0.7, "e": 1.0}]))
    (run / "script.json").write_text(json.dumps({
        "kind": "daily", "line": "Learn now. Link in bio.",
        "card": {"chip": "AI & JOBS", "facts": ["A fact"], "sources": ["A", "B"]},
        "course": {"id": "x", "title": "Course", "lessons": 12, "url": "https://nerdit.in/course/x/preview"}}))
    (run / "scenes.json").write_text(json.dumps({"scenes": [scene(3.0)]}))
    reel = compose(run)
    err = subprocess.run([FF, "-hide_banner", "-i", str(reel)], capture_output=True, text=True).stderr
    assert "1080x1920" in err and "Audio:" in err and "Duration: 00:00:0" in err

    def pixel(t):     # top-left corner, clear of the news card and captions
        from PIL import Image
        frame = run / f"f{t}.png"
        subprocess.run([FF, "-y", "-loglevel", "error", "-ss", str(t), "-i", str(reel), "-frames:v", "1", str(frame)], check=True)
        return Image.open(frame).convert("RGB").getpixel((40, 300))

    red = lambda p: p[0] > 180 and p[1] < 80 and p[2] < 80   # noqa: E731
    assert not red(pixel(1.0)) and red(pixel(4.0)) and not red(pixel(6.5))   # scene only from 3.0 to 6.0 s


def test_compose_refuses_a_missing_scene_file(tmp_path):
    run = new_run("daily", "x", date(2026, 11, 30))
    mp4(run / "clips" / "clip1.mp4", 720, 1280, 8)
    (run / "scenes.json").write_text(json.dumps({"scenes": [scene(3.0)]}))
    (run / "transcript.json").write_text("[]")
    (run / "script.json").write_text(json.dumps({"line": "x", "card": {"chip": "c", "facts": ["f"], "sources": ["a"]},
                                                 "course": {"title": "C", "lessons": 1}}))
    with pytest.raises(SystemExit, match="scene1.mp4 is missing"):
        compose(run)


def test_drop_removes_the_scenes_so_the_reel_is_dev_only(tmp_path):
    run = new_run("daily", "x", date(2026, 11, 30))
    (run / "scenes").mkdir()
    (run / "scenes" / "scene1.mp4").write_bytes(b"x")
    (run / "scenes.json").write_text(json.dumps({"scenes": [scene(3.0)]}))
    record_check(run, "scenes", [])
    scenes.drop(run)
    assert not (run / "scenes.json").exists() and not (run / "scenes").exists()
    assert "scenes" not in json.loads((run / "checks.json").read_text())
    assert scenes.inputs(run) == []
