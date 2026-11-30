"""Course Reel openers (phase 3, owner 2026-11-30): 4 s Veo scenes from the course's world, made in Flow, shown in the
Reel's video box for the first 4 s while the clip's narration plays from second 0."""
import json
import os
import subprocess
from pathlib import Path

import pytest

import openers
from conftest import synthetic_mp4
from reel import probe, reel_command
from scene_check import scene_errors


def course_dir(root):
    wd = root / "work"
    (wd / "images").mkdir(parents=True)
    (wd / "course-demo_output.json").write_text(json.dumps({"title": "Maths for Data Science"}), encoding="utf-8")
    return wd


def test_prompts_are_16_9_scenes_that_pass_the_scene_rules(tmp_path):
    wd = course_dir(tmp_path)
    data = openers.write_prompts(wd, "soft lilac and white", "graph paper with hand-drawn curves and arrows")
    assert len(data["prompts"]) == 3 and data["prompts_at"] > 0
    for i, prompt in enumerate(data["prompts"], 1):
        assert "graph paper" in prompt and "lilac" in prompt
        assert scene_errors(prompt, f"opener {i}", "16:9", openers.OPENER_SECONDS) == []
    assert "## opener 1" in (openers.folder(wd) / "prompts.md").read_text(encoding="utf-8")


def test_a_world_that_breaks_the_scene_rules_is_refused(tmp_path):
    with pytest.raises(SystemExit, match="no people"):
        openers.write_prompts(course_dir(tmp_path), "lilac", "a student solving equations")


def test_take_copies_the_newest_flow_download_made_after_the_prompts(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    openers.write_prompts(wd, "lilac", "graph paper with hand-drawn curves")
    dl = tmp_path / "Downloads"
    dl.mkdir()
    monkeypatch.setattr(openers, "DOWNLOADS", dl)
    old = synthetic_mp4(dl / "old.mp4", 640, 360, 4)
    os.utime(old, (1, 1))
    with pytest.raises(SystemExit, match="no Flow video downloaded"):
        openers.take(wd, 1)
    synthetic_mp4(dl / "fresh.mp4", 640, 360, 4)
    out = openers.take(wd, 1)
    assert out.name == "opener-1.mp4" and out.exists()
    with pytest.raises(SystemExit, match="already taken"):
        openers.take(wd, 2)


def test_take_refuses_a_portrait_or_too_short_video(tmp_path, monkeypatch):
    wd = course_dir(tmp_path)
    openers.write_prompts(wd, "lilac", "graph paper with hand-drawn curves")
    dl = tmp_path / "Downloads"
    dl.mkdir()
    monkeypatch.setattr(openers, "DOWNLOADS", dl)
    synthetic_mp4(dl / "tall.mp4", 360, 640, 4)
    with pytest.raises(SystemExit, match="16:9"):
        openers.take(wd, 1)
    (dl / "tall.mp4").unlink()
    synthetic_mp4(dl / "short.mp4", 640, 360, 2)
    with pytest.raises(SystemExit, match="at least 3 s"):
        openers.take(wd, 1)


def test_openers_rotate_across_the_packs_reels(tmp_path):
    wd = course_dir(tmp_path)
    plan = {"items": [{"id": "d01-reel", "format": "reel"}, {"id": "d01-story", "format": "story"},
                      {"id": "d02-reel", "format": "reel"}, {"id": "d03-reel", "format": "reel"}]}
    assert openers.opener_for(wd, plan, plan["items"][0]) is None
    openers.folder(wd).mkdir(parents=True)
    for n in (1, 2):
        (openers.folder(wd) / f"opener-{n}.mp4").write_bytes(b"x")
    names = [openers.opener_for(wd, plan, plan["items"][i]).name for i in (0, 2, 3)]
    assert names == ["opener-1.mp4", "opener-2.mp4", "opener-1.mp4"]
    assert openers.opener_for(wd, plan, plan["items"][1]) is None


def test_reel_command_shows_the_opener_in_the_video_box_and_keeps_the_clip_voice():
    cmd = reel_command("ffmpeg", Path("c.mp4"), Path("b.png"), Path("f.png"), [(Path("q.png"), 1.0, 2.0)],
                       Path("cta.png"), 20.0, Path("o.mp4"), opener=Path("op.mp4"), opener_seconds=4.0)
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert cmd[cmd.index("op.mp4") - 3:cmd.index("op.mp4")] == ["-t", "4.000", "-i"]
    assert "[5:v]setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709,scale=1000:562:force_original_aspect_ratio=increase,crop=1000:562" in graph  # back, clip, front, 1 cue, cta
    assert "fade=t=out:st=3.600:d=0.4:alpha=1" in graph and "eof_action=pass" in graph
    assert "[5:a]" not in graph and "[1:a]" in graph


def test_reel_with_an_opener_keeps_its_length_and_audio(tmp_path):
    import imageio_ffmpeg
    from PIL import Image
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    clip = synthetic_mp4(tmp_path / "c.mp4", 1280, 720, 5)
    opener = synthetic_mp4(tmp_path / "op.mp4", 640, 360, 4)
    Image.new("RGB", (1080, 1920), "#f4f0fb").save(tmp_path / "b.png")
    for name in ("f.png", "cta.png"):
        Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)).save(tmp_path / name)
    out = tmp_path / "o.mp4"
    subprocess.run(reel_command(ff, clip, tmp_path / "b.png", tmp_path / "f.png", [], tmp_path / "cta.png", 5.0, out,
                                opener=opener, opener_seconds=4.0), check=True)
    info = probe(out)
    assert info["size"] == (1080, 1920) and info["audio"] and 4.9 <= info["seconds"] <= 5.1
