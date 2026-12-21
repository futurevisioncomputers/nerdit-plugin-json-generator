"""Story video v3: vector/diagram/B-roll scenes, no quizzes, Google voice, Pexels B-roll (no network, no browser)."""
import array, base64, io, json, wave
from pathlib import Path

import pytest

import broll
import pronounce
import build_video
import render
import stage
import storyplan
import timeline
import voice

FIG = '<svg viewBox="0 0 10 10" role="img" aria-label="Three steps"><text>A</text></svg>'
VEC = ('<svg class="nerdit-anim" viewBox="0 0 480 360" role="img" aria-label="Enquiry flow">'
       '<g class="na-show" style="--d:0s"><rect x="10" y="10" width="100" height="40" fill="var(--bg-soft)"/>'
       '<text x="20" y="35">Enquiry</text></g>'
       '<g class="na-slide" style="--d:.8s"><text x="200" y="35">Demo 12</text></g></svg>')


def make_course(tmp_path: Path, n=5) -> Path:
    lessons = [{"id": f"l{i}", "title": f"Lesson {i}",
                "content": f"<p>Lesson {i}: an Enquiry leads to a Demo; 12 learners and 4 rows.</p>"
                f'<div class="nerdit-figure" data-nerdit-img="l{i}-visual-1">{FIG}</div>'} for i in range(1, n + 1)]
    path = tmp_path / "course.json"
    path.write_text(json.dumps({"id": "c", "title": "C", "lessons": lessons}), encoding="utf-8")
    return path


def filled_plan(tmp_path: Path) -> tuple[dict, Path, Path]:
    images, course = tmp_path / "images", make_course(tmp_path)
    plan = json.loads(storyplan.scaffold(images, course).read_text(encoding="utf-8"))
    plan["explain"] = False   # these fixtures test the other rules; the explain rules have their own tests
    plan["complement"] = False   # so do the complement rules (test_complement.py)
    plan["language"] = "hi"   # this fixture's narration is Hinglish
    plan["intro"].update(points=["one", "two"], narration="Hello, इस video का intro.")
    plan["recap"].update(points=["a", "b", "c"], narration="Summary: data एक recorded observation है.")
    for s in plan["scenes"]:
        s.update(narration="ये data का small scene है.", keyIdea="An enquiry is data.", terms=["data"])
        (images / "video" / "vectors" / s["vector"]).write_text(VEC, encoding="utf-8")
    plan["scenes"][0]["myth"] = {"wrong": "w", "right": "r", "narration": "Wrong idea, right idea."}
    return plan, images, course


def check(plan, images, course):
    return storyplan.check_plan(plan, images / "video", storyplan.lesson_figures(course, images),
                                storyplan.lesson_texts(course))


# ---- plan ----

def test_scaffold_starts_one_vector_scene_per_lesson(tmp_path):
    images, course = tmp_path / "images", make_course(tmp_path)
    plan = json.loads(storyplan.scaffold(images, course).read_text(encoding="utf-8"))
    assert plan["version"] == 3 and plan["voice"]["engine"] == "google"
    assert [(s["kind"], s["vector"], s["title"]) for s in plan["scenes"]][0] == ("vector", "l1-v1.svg", "Lesson 1")
    assert {"id": "l3-visual-1", "lessonId": "l3", "label": "Three steps"} in plan["availableFigures"]
    assert (images / "video" / "vectors").is_dir()
    with pytest.raises(SystemExit):
        storyplan.scaffold(images, course)


def test_filled_plan_passes(tmp_path):
    assert check(*filled_plan(tmp_path)) == []


def test_quizzes_are_refused(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    plan["scenes"][1]["quiz"] = {"question": "q?"}
    assert any("the video has no quizzes" in e for e in check(plan, images, course))


def test_vector_rules():
    assert storyplan.check_vector(VEC, "Enquiry Demo 12") == []
    still = VEC.replace(' class="nerdit-anim"', "").replace("na-show", "x").replace("na-slide", "y")
    errors = storyplan.check_vector(still, "Enquiry Demo 12")
    assert any("nerdit-anim" in e for e in errors) and any("no moving part" in e for e in errors)
    tall = VEC.replace('viewBox="0 0 480 360"', 'viewBox="0 0 360 600"')
    assert any("4:3" in e for e in storyplan.check_vector(tall, "Enquiry Demo 12"))
    assert storyplan.check_vector(VEC, "Enquiry Demo") == ["draws numbers or names the lesson does not contain: 12"]
    bad = VEC.replace('fill="var(--bg-soft)"', 'fill="#ff0000"').replace("</svg>", "<style>x{}</style></svg>")
    errors = storyplan.check_vector(bad, "Enquiry Demo 12")
    assert any("hex colour" in e for e in errors) and any("<style>" in e for e in errors)


def test_missing_vector_file_and_diagram_and_broll_rules(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    plan["scenes"][0]["vector"] = "nope.svg"
    plan["scenes"][1] = {**plan["scenes"][1], "kind": "diagram", "figure": "l2-visual-1"}
    plan["scenes"][2] = {**plan["scenes"][2], "kind": "broll", "query": "", "focus": [{"x": 0.5, "y": 0.5}]}
    errors = check(plan, images, course)
    assert any("write the vector to video/vectors/nope.svg" in e for e in errors)
    assert not any("scene 2" in e for e in errors)
    assert any("broll needs a search query" in e for e in errors) and any("no camera focus" in e for e in errors)


def test_broll_is_kept_to_a_minority(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    for s, q in zip(plan["scenes"][:2], ("classroom", "office")):
        s.update(kind="broll", query=q, focus=[])
    assert any("are B-roll" in e for e in check(plan, images, course))


# A whole course is many topic clips: the cap is per clip, not per plan.
def test_scene_cap_is_per_topic_clip_not_per_plan(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    plan["scenes"] = plan["scenes"] + [dict(plan["scenes"][0]) for _ in range(61)]
    assert not any(e.startswith("plan has") for e in check(plan, images, course))
    part = {"heading": "Routes", "tables": [], "runs": [], "terms": []}
    clip = [{"lessonId": "l1", "topic": 1, "kind": "vector", "narration": "word " * 30}] * 9
    errors = storyplan.check_coverage({"scenes": clip}, {"l1": {1: part}})
    assert errors == ["l1 section 1 (Routes): 9 scenes; one clip uses at most 8"], errors
    assert storyplan.check_coverage({"scenes": clip[:8]}, {"l1": {1: part}}) == []


def test_check_catches_bad_scenes(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    s = plan["scenes"]
    s[0]["narration"] = ""
    s[2]["terms"] = ["model"]
    s[3]["focus"] = [{"x": 1.4, "y": 0.5, "at": "बारिश"}]
    s[4]["keyIdea"] = "x" * 120
    plan["intro"]["points"] = ["only one"]
    errors = check(plan, images, course)
    for needle in ("scene 1: narration is empty", "term 'model' is never spoken", "focus x and y", "focus 'at'",
                   "keyIdea is 120 chars", "intro: give 2-4 points"):
        assert any(needle in e for e in errors), needle


def test_numbers_and_english_share(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    plan["scenes"][0]["narration"] = "12 learners में से 87 present थे, यही data है."
    assert check(plan, images, course) == ["scene 1: number 87 is not in the lesson text"]
    plan["scenes"][0]["narration"] = "हर सुबह कोई दरवाज़े पर खड़ा होकर लिखता है कि कौन आया, यही data है."
    assert any("7% English words" in e for e in check(plan, images, course))


def test_old_plans_are_refused(tmp_path):
    assert storyplan.check_plan({"version": 2}, tmp_path) == ["plan.version must be 3; delete plan.json and scaffold again"]


# ---- voice ----

def write_plan(tmp_path):
    plan, images, _ = filled_plan(tmp_path)
    (images / "video" / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    return plan, images


def test_clips_follow_speaking_order_without_quizzes(tmp_path):
    plan, _, _ = filled_plan(tmp_path)
    plan["scenes"][1]["quiz"] = {"narrationQ": "x", "narrationA": "y"}
    ids = [c["id"] for c in voice.clips(plan)]
    assert ids[:4] == ["intro", "s1", "s1-myth", "s2"] and ids[-1] == "recap"
    assert not any(i.endswith(("-q", "-a")) for i in ids)


def silent_wav(seconds=1.0, rate=24000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(2 * int(rate * seconds)))
    return buf.getvalue()


def test_google_engine_uses_the_key_from_the_environment(tmp_path, monkeypatch):
    plan, images = write_plan(tmp_path)
    monkeypatch.setattr(voice, "ffmpeg", lambda: "ff")
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "k123")
    calls, bodies = [], []

    def fake_request(path, body, key):
        bodies.append((path, body, key))
        return {"audioContent": base64.b64encode(silent_wav(2.0)).decode()}

    def runner(cmd, **kw):
        calls.append(cmd)
        Path(cmd[-1]).write_bytes(silent_wav(2.0))

    google = lambda text, name, rate, wav, key: voice.google_clip(text, name, rate, wav, key, request=fake_request)
    voice.run(images, None, None, None, runner=runner, google=google)
    path, body, key = bodies[0]
    assert (path, key) == ("text:synthesize", "k123")
    assert body["voice"] == {"languageCode": "hi-IN", "name": "hi-IN-Chirp3-HD-Achird"}
    assert body["audioConfig"]["speakingRate"] == 0.9
    # Owner rule, 2026-12-21: a new plan's voice reads every word in Devanagari, one Indian accent.
    assert body["audioConfig"]["audioEncoding"] == "LINEAR16" and body["input"]["text"] == "हेलो, इस वीडियो का इंट्रो."
    words = json.loads((images / "video" / "audio" / "intro.words.json").read_text(encoding="utf-8"))
    assert [w["w"] for w in words] == ["Hello", "इस", "video", "का", "intro"]
    assert len(calls) >= len(voice.clips(plan))   # one Google call per sentence


def test_google_engine_needs_a_key(tmp_path, monkeypatch):
    _, images = write_plan(tmp_path)
    monkeypatch.setattr(voice, "ffmpeg", lambda: "ff")
    monkeypatch.delenv("GOOGLE_TTS_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="GOOGLE_TTS_API_KEY"):
        voice.run(images, "google", None, None, runner=lambda *a, **k: None)


def test_edge_engine_keeps_word_timings(tmp_path, monkeypatch):
    plan, images = write_plan(tmp_path)
    monkeypatch.setattr(voice, "ffmpeg", lambda: "ff")

    async def fake_edge(text, name, rate, mp3):
        return [{"t": 0.1, "d": 0.3, "w": text.split()[0]}]

    calls = []
    voice.run(images, "edge", None, None, runner=lambda cmd, **kw: calls.append(cmd), edge=fake_edge)
    assert len(calls) >= len(voice.clips(plan))   # one Google call per sentence


def test_edge_speaks_code_words_respelled(tmp_path, monkeypatch):
    plan, images = write_plan(tmp_path)
    plan["scenes"][0]["narration"] = "json.dumps dict को JSON text बनाता है।"
    (images / "video" / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(voice, "ffmpeg", lambda: "ff")
    sent = []

    async def fake_edge(text, name, rate, mp3):
        sent.append(text)
        return []

    voice.run(images, "edge", None, None, runner=lambda cmd, **kw: None, edge=fake_edge)
    assert "Jason dot dumps dictionary को Jason text बनाता है।" in sent


def test_spoken_respells_code_words():
    say = pronounce.spoken
    assert say("Python dict और json.loads") == "Python dictionary और Jason dot loads"
    assert say("max_tokens, request_id, __init__, main.py, print()") == \
        "max tokens, request I D, double underscore init double underscore, main dot P Y, print"
    assert say("HTTPException, LLM_API_KEY, CONNECT_TIMEOUT") == "H T T P Exception, L L M A P I key, connect timeout"
    assert say("SSE, PRICES, DONE, Kabir, A loop repeats steps.") == "S S E, prices, done, Kabir, A loop repeats steps."
    assert say("httpx2 AsyncClient") == "H T T P X two a-sync Client"
    assert say("इस video में 12 rows हैं।") == "इस video में twelve rows हैं।"


# A Hindi voice reads digits in Hindi ("बारह"); the owner wants every number said in English.
def test_spoken_says_every_number_in_english():
    say = pronounce.spoken
    assert say("2000 messages, 2,000 rows, 1980 drafts") ==         "two thousand messages, two thousand rows, one thousand nine hundred eighty drafts"
    assert say("connect timeout 2.0 s, read 10.0 s, 0.5 s") ==         "connect timeout two point zero s, read ten point zero s, zero point five s"
    assert say("429, 502 और 504 errors") == "four hundred twenty-nine, five hundred two और five hundred four errors"
    assert say("M7 पर 14.0 s, M12 को 3.0 s") == "M seven पर fourteen point zero s, M twelve को three point zero s"
    assert say("30% English, 1,23,456 rows") == "thirty percent English, one hundred twenty-three thousand four hundred fifty-six rows"
    assert say("0 errors, 100 calls, 1000000 tokens") == "zero errors, one hundred calls, one million tokens"


def test_key_term_found_when_spoken_respelled():
    words = [{"t": 0.2, "w": "Jason"}, {"t": 0.6, "w": "dot"}, {"t": 0.9, "w": "dumps"}, {"t": 1.4, "w": "dictionary"}]
    assert timeline.first_spoken(words, "json.dumps", 1.0) == 1.2
    assert timeline.first_spoken(words, "dict", 1.0) == 2.4


def test_clone_engine_cleans_refs_then_calls_the_venv_once(tmp_path, monkeypatch):
    plan, images = write_plan(tmp_path)
    monkeypatch.setattr(voice, "ffmpeg", lambda: "ff")
    calls = []
    voice.run(images, "clone", "venv/python.exe", Path("ref.wav"),
              runner=lambda cmd, **kw: calls.append((cmd, kw.get("env", {}).get("COQUI_TOS_AGREED"))))
    assert calls[0][0][-1].endswith("ref1-%02d.wav")
    assert calls[1][0][0] == "venv/python.exe" and calls[1][1] == "1"
    assert len(calls) == 2 + len(voice.clips(plan))


def test_estimated_words_fill_the_clip():
    words = voice.estimate_words("एक दो तीन चार", 2.0)
    assert [w["w"] for w in words] == ["एक", "दो", "तीन", "चार"]
    assert words[0]["t"] == 0.15 and words[-1]["t"] + words[-1]["d"] < 2.0


def test_chunks_keep_every_word_within_the_clone_limit():
    text = "पहला sentence है. " + ", ".join(["records बहुत सारे हैं"] * 12) + ". आखिरी।"
    parts = voice.chunks(text)
    assert all(len(p) <= voice.CLONE_LIMIT for p in parts) and " ".join(parts).split() == text.split()


def test_prepare_refs_cleans_and_splits_every_recording(tmp_path):
    rec = tmp_path / "rec"
    rec.mkdir()
    for name in ("a.m4a", "b.wav", "notes.txt"):
        (rec / name).write_bytes(b"x")
    calls = []
    voice.prepare_refs(rec, tmp_path / "out", "ff", runner=lambda cmd, **kw: calls.append(cmd))
    assert [c[5] for c in calls] == [str(rec / "a.m4a"), str(rec / "b.wav")]


# ---- B-roll ----

class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_broll_picks_a_landscape_mp4_and_records_credit(tmp_path):
    plan, images = write_plan(tmp_path)
    plan["scenes"][2].update(kind="broll", query="students in classroom", focus=[])
    (images / "video" / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    videos = {"videos": [
        {"duration": 3, "video_files": [{"file_type": "video/mp4", "width": 1280, "link": "https://v/short"}]},
        {"duration": 12, "url": "https://pexels.com/v/1", "user": {"name": "Asha"},
         "video_files": [{"file_type": "video/mp4", "width": 3840, "link": "https://v/4k"},
                         {"file_type": "video/mp4", "width": 1920, "link": "https://v/fhd"},
                         {"file_type": "video/mp4", "width": 1280, "link": "https://v/hd"}]}]}
    seen = []

    def opener(req, timeout):
        seen.append((req.full_url, req.headers.get("Authorization")))
        return FakeResponse(json.dumps(videos).encode() if "api.pexels.com" in req.full_url else b"MP4")

    assert broll.fetch(images, opener=opener, key="pk") == ["s3"]
    assert "query=students+in+classroom" in seen[0][0] and seen[0][1] == "pk" and seen[1][0] == "https://v/hd"
    assert (images / "video" / "broll" / "s3.mp4").read_bytes() == b"MP4"
    credits = json.loads((images / "video" / "broll" / "credits.json").read_text(encoding="utf-8"))
    assert credits["s3"]["by"] == "Asha" and credits["s3"]["page"] == "https://pexels.com/v/1"
    assert broll.fetch(images, opener=opener, key="pk") == []      # cached until the query changes


def test_broll_overlay_fills_the_box_only_during_its_window():
    cmd = build_video.broll_command("ff", Path("v.mp4"), [{"scene": 3, "start": 40.0, "end": 52.5}],
                                    [Path("s3.mp4")], Path("o.mp4"))
    graph = cmd[cmd.index("-filter_complex") + 1]
    assert "scale=472:348:force_original_aspect_ratio=increase,crop=472:348" in graph
    assert "overlay=32:146:enable='between(t,40.0,52.5)'" in graph and "setpts=PTS-STARTPTS+40.0/TB" in graph
    assert cmd[cmd.index("-stream_loop") + 1] == "-1"


# ---- timeline, stage, render, build ----

def build_tl(tmp_path):
    plan, _, _ = filled_plan(tmp_path)
    plan["scenes"][0]["focus"] = [{"x": 0.2, "y": 0.3, "zoom": 1.5, "at": "data"}]
    plan["scenes"][2].update(kind="broll", query="classroom", focus=[])
    clips = {c["id"]: {"dur": 2.0, "words": [{"t": 0.1, "d": 0.3, "w": c["text"].split()[0]},
                                             {"t": 1.0, "d": 0.3, "w": "data"}]} for c in voice.clips(plan)}
    return plan, timeline.build(plan, clips)


def test_timeline_orders_cards_scenes_and_myths(tmp_path):
    plan, tl = build_tl(tmp_path)
    kinds = [(s["kind"], s.get("scene")) for s in tl["segments"]]
    assert kinds[:4] == [("intro", None), ("scene", 1), ("myth", 1), ("scene", 2)] and kinds[-1] == ("recap", None)
    assert all(a["end"] == b["start"] for a, b in zip(tl["segments"], tl["segments"][1:]))
    assert not any(s["kind"] == "quiz" for s in tl["segments"])
    s3 = next(s for s in tl["segments"] if s.get("scene") == 3)
    assert tl["broll"] == [{"scene": 3, "start": s3["start"], "end": s3["end"]}]
    scene = tl["segments"][1]
    assert scene["focus"][0]["t"] == pytest.approx(scene["start"] + timeline.PAD_IN + 1.0 - timeline.MOVE / 2)


def test_stage_draws_vectors_and_leaves_broll_windows_empty(tmp_path):
    plan, tl = build_tl(tmp_path)
    plan["scenes"][1]["keyIdea"] = "a </script> b"
    svgs = [VEC, VEC, None, VEC, VEC]
    page = stage.build_stage(plan, tl, svgs, "/*lesson css*/")
    data = json.loads(page.split("window.DATA = ")[1].split(";</script>")[0].replace("<\\/", "</"))
    assert [("srcdoc" in s) for s in data["scenes"]] == [True, True, False, True, True]
    assert "a <\\/script> b" in page and "/*lesson css*/" in page and "quiz" not in page.lower()
    assert "BUILD = 0.8" in page


def test_description_lists_chapters():
    text = timeline.description({"course": "C", "intro": {"points": ["p"]}}, [(0.0, "Introduction"), (75.2, "Two")])
    assert "0:00 Introduction\n1:15 Two" in text and "- p" in text


def test_frame_ranges_and_encode():
    assert render.frame_ranges(10, 3) == [(0, 4), (4, 8), (8, 10)]
    assert "scale=out_range=tv,format=yuv420p" in render.encode_command("ff", 25, Path("o.mp4"))


def test_mix_places_each_clip_at_its_time(tmp_path):
    with wave.open(str(tmp_path / "a.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(build_video.RATE)
        w.writeframes(array.array("h", [1000] * 2400).tobytes())
    out = build_video.mix(tmp_path, [{"clip": "a", "at": 0.5}], 1.0, tmp_path / "mix.wav")
    with wave.open(str(out)) as w:
        samples = array.array("h", w.readframes(w.getnframes()))
    assert samples[11999] == 0 and samples[12000] == 1000 and samples[14400] == 0


def test_mux_adds_music_only_when_given():
    plain = build_video.mux_command("ff", Path("v.mp4"), Path("n.wav"), Path("o.mp4"))
    music = build_video.mux_command("ff", Path("v.mp4"), Path("n.wav"), Path("o.mp4"), Path("m.mp3"))
    assert "amix" not in " ".join(plain) and any("amix=inputs=2" in a for a in music)


def test_one_clip_per_topic_plus_intro_and_recap(tmp_path):
    plan, tl = build_tl(tmp_path)
    for s in plan["scenes"]:
        s["topic"] = 1
    plan["scenes"][1].update(lessonId="l1", topic=1)    # two scenes in l1 topic 1: one clip
    plan["scenes"][2].update(lessonId="l1", topic=2)    # same lesson, next topic: its own clip
    clips = build_video.topic_clips(plan, tl, {"l1": "Lesson One"}, {"l1": {2: "Counting"}})
    assert [c["key"] for c in clips] == ["l1-intro-video", "l1-t1-video", "l1-t2-video", "l4-t1-video",
                                         "l5-t1-video", "l5-recap-video"]
    assert clips[0]["start"] == 0.0 and clips[-1]["end"] == tl["duration"]
    assert all(a["end"] <= b["start"] for a, b in zip(clips, clips[1:]))
    assert clips[2]["title"] == "Counting" and clips[1]["title"] == storyplan.title_case(plan["scenes"][0]["title"])
    assert clips[2]["file"] == "clip-03-l1-t2.mp4" and clips[0]["title"] == "Lesson One: Introduction"
    cmd = build_video.cut_command("ff", Path("story.mp4"), clips[1], Path("c.mp4"))
    assert cmd[cmd.index("-ss") + 1] == f"{clips[1]['start']:.3f}" and "+faststart" in cmd


def test_topics_are_checked():
    scenes = [{"lessonId": "l1", "topic": 1, "narration": "x"}, {"lessonId": "l1", "topic": 2, "narration": "As we saw, y"},
              {"lessonId": "l1", "topic": 1, "narration": "z"}, {"lessonId": "l1", "narration": "q"},
              {"lessonId": "l1", "topic": 9, "narration": "w"}]
    errors = storyplan.check_topics(scenes, {"l1": {1: "A", 2: "B"}})
    assert any("scene 2" in e and "refers back" in e for e in errors)
    assert any("scene 3" in e and "together" in e for e in errors)
    assert any("scene 4" in e and "topic must be" in e for e in errors)
    assert any("scene 5" in e and "no section 9" in e for e in errors)
    assert len(errors) == 4


def test_lesson_topics_read_numbered_sections(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"lessons": [{"id": "l1", "content": "<h2>1 — 🔍 From a worry</h2><h2>📌 Cheat</h2>"}]}),
                    encoding="utf-8")
    assert storyplan.lesson_topics(path) == {"l1": {1: "From a worry"}}


def test_place_video_puts_each_clip_where_it_belongs():
    import place_video
    course = {"lessons": [
        {"id": "l1", "content": '<div class="nerdit-wrapper"><p>intro</p><section><h2>1 — A</h2><p>a</p></section>'
                                '<section><h2>2 — B</h2></section><section><h2>📌 Quick cheat sheet</h2></section></div>'},
        {"id": "l2", "content": '<div class="nerdit-wrapper"><p>x</p></div>'}]}
    clips = [{"key": "l1-intro-video", "place": "intro", "lessonId": "l1", "topic": None, "title": "Intro"},
             {"key": "l1-t1-video", "place": "topic", "lessonId": "l1", "topic": 1, "title": 'Rates & "counts"'},
             {"key": "l1-t2-video", "place": "topic", "lessonId": "l1", "topic": 2, "title": "B"},
             {"key": "l1-recap-video", "place": "recap", "lessonId": "l1", "topic": None, "title": "Recap"},
             {"key": "l2-t1-video", "place": "topic", "lessonId": "l2", "topic": 1, "title": "C"}]
    course, added = place_video.add_slots(course, clips)
    assert added == [c["key"] for c in clips]
    c1 = course["lessons"][0]["content"]
    at = {c["key"]: c1.find(f'data-nerdit-video="{c["key"]}"') for c in clips[:4]}
    assert c1.index("<p>intro</p>") < at["l1-intro-video"] < c1.index("1 — A")
    assert c1.index("<p>a</p>") < at["l1-t1-video"] < c1.index("2 — B") < at["l1-t2-video"] < at["l1-recap-video"]
    assert at["l1-recap-video"] < c1.index("📌")
    assert 'data-title="Rates &amp; &quot;counts&quot;"></div>' in c1
    assert course["lessons"][1]["content"].endswith('data-nerdit-video="l2-t1-video" data-title="C"></div>\n</div>')
    assert place_video.add_slots(course, clips)[1] == []


def test_place_video_marks_each_slot_with_its_part_of_the_course_video():
    """One upload of story.mp4 fills every slot: the admin pastes one link, each slot plays start..end."""
    import place_video
    course = {"lessons": [{"id": "l1", "content": '<div class="nerdit-wrapper"><section><h2>1 — A</h2></section>'
                           '<div class="nerdit-video" data-nerdit-video="l1-t2-video" data-title="Old"></div></div>'}]}
    clips = [{"key": "l1-t1-video", "place": "topic", "lessonId": "l1", "topic": 1, "title": "A",
              "start": 29.82, "end": 102.12},
             {"key": "l1-t2-video", "place": "topic", "lessonId": "l1", "topic": 2, "title": "Old",
              "start": 102.12, "end": 180.5}]
    course, added = place_video.add_slots(course, clips)
    content = course["lessons"][0]["content"]
    assert added == ["l1-t1-video"]
    assert 'data-nerdit-video="l1-t1-video" data-title="A" data-start="29" data-end="103"></div>' in content
    # A slot placed before times existed gets them on the next run, and stays one slot.
    assert 'data-nerdit-video="l1-t2-video" data-title="Old" data-start="102" data-end="181"></div>' in content
    assert content.count('data-nerdit-video="l1-t2-video"') == 1
    assert place_video.add_slots(course, clips) == (course, [])


def test_lesson_css_loads_the_site_stylesheets():
    assert ".nerdit-anim.na-play .na-show" in stage.lesson_css()


# ---- "Now practise" card (practice files plan §5b) ----

PRACTICE_LESSON = (
    '<h2>Overview</h2><script type="application/json" class="nerdit-files-spec">'
    '{"python": "3.12", "files": [{"name": "L01-practice-starter.py", "from": {"practice": "starters"}},'
    ' {"name": "L01-practice-starter.ipynb", "from": {"practice": "starters"}}]}</script>'
    '<section><h2>1 — Read rows</h2><p>Text.</p><div class="nerdit-predict"><pre data-lang="python"><code>print(1)'
    '</code></pre></div></section>'
    '<section><h2>2 — No practice here</h2><p>Text.</p></section>'
    '<section><h2>Practice</h2><div class="nerdit-practical">'
    '<div class="nerdit-task">Task 1: One.<details class="nerdit-solution"><pre data-lang="python"><code>print(1)'
    '</code></pre></details></div>'
    '<div class="nerdit-task">Task 2: Two.<details class="nerdit-solution"><pre data-lang="python"><code>print(2)'
    '</code></pre></details></div></div></section>')


def practice_course(tmp_path):
    path = tmp_path / "course.json"
    path.write_text(json.dumps({"id": "c", "title": "C", "lessons": [
        {"id": "l1", "title": "Lesson 1", "content": PRACTICE_LESSON}]}), encoding="utf-8")
    return path


def test_lesson_practice_reads_try_its_starter_and_tasks(tmp_path):
    info = storyplan.lesson_practice(practice_course(tmp_path))["l1"]
    assert info == {"tryits": {1: 1, 2: 0}, "starter": "L01-practice-starter.ipynb", "tasks": 2}


def test_scaffold_adds_one_practise_entry_per_topic(tmp_path):
    images = tmp_path / "images"
    plan = json.loads(storyplan.scaffold(images, practice_course(tmp_path)).read_text(encoding="utf-8"))
    assert plan["practise"] == [{"lessonId": "l1", "topic": 1, "tryIt": "", "task": None, "question": ""},
                                {"lessonId": "l1", "topic": 2, "tryIt": "", "task": None, "question": ""}]


def test_check_practise_rules(tmp_path):
    practice = storyplan.lesson_practice(practice_course(tmp_path))
    covered = {("l1", 1), ("l1", 2)}
    good = {"practise": [{"lessonId": "l1", "topic": 1, "tryIt": "predict what print(1) shows", "task": 2}]}
    errors = storyplan.check_practise(good, practice, covered)
    assert errors == ["l1 section 2: no practise card; add a practise entry naming its Try It"]
    bad = {"practise": [{"lessonId": "l1", "topic": 1, "tryIt": "", "task": 3},
                        {"lessonId": "l1", "topic": 2, "tryIt": "fill the blank", "task": None}]}
    text = "\n".join(storyplan.check_practise(bad, practice, covered))
    assert "tryIt is empty" in text and "task 3" in text and "has no Try It" in text and "starter has tasks 1-2" in text


def test_practise_card_names_the_starter_file_and_task(tmp_path):
    practice = storyplan.lesson_practice(practice_course(tmp_path))
    plan = {"practise": [{"lessonId": "l1", "topic": 1, "tryIt": "predict what print(1) shows", "task": 2}]}
    assert storyplan.practise_cards(plan, practice) == {
        ("l1", 1): {"tryIt": "Try It: predict what print(1) shows", "pack": "Pack: L01-practice-starter.ipynb, Task 2"}}


def test_timeline_ends_each_topic_with_its_card_and_the_clip_keeps_it():
    plan = {"intro": {"points": ["a"]}, "recap": {"points": ["b"]},
            "scenes": [{"kind": "vector", "lessonId": "l1", "topic": 1, "title": "One"},
                       {"kind": "vector", "lessonId": "l1", "topic": 1, "title": "One"},
                       {"kind": "vector", "lessonId": "l1", "topic": 2, "title": "Two"}]}
    clips = {k: {"dur": 2.0, "words": []} for k in ("intro", "s1", "s2", "s3", "recap")}
    cards = {("l1", 1): {"tryIt": "Try It: x", "pack": None}}
    tl = timeline.build(plan, clips, cards)
    cardsegs = [s for s in tl["segments"] if s["kind"] == "practise"]
    assert len(cardsegs) == 1 and cardsegs[0]["scene"] == 2 and cardsegs[0]["card"]["tryIt"] == "Try It: x"
    scene2 = next(s for s in tl["segments"] if s["kind"] == "scene" and s["scene"] == 2)
    scene3 = next(s for s in tl["segments"] if s["kind"] == "scene" and s["scene"] == 3)
    assert cardsegs[0]["start"] == scene2["end"] and scene3["start"] == cardsegs[0]["end"]
    assert cardsegs[0]["end"] - cardsegs[0]["start"] == timeline.CARD
    topic1 = next(c for c in build_video.topic_clips(plan, tl, {}, {}) if c["topic"] == 1)
    assert topic1["end"] == cardsegs[0]["end"]


def test_stage_draws_the_practise_card():
    plan = {"intro": {"title": "T", "points": ["a"]}, "recap": {"points": ["b"]},
            "scenes": [{"kind": "vector", "lessonId": "l1", "topic": 1, "title": "One", "keyIdea": "k"}]}
    clips = {k: {"dur": 2.0, "words": []} for k in ("intro", "s1", "recap")}
    tl = timeline.build(plan, clips, {("l1", 1): {"tryIt": "Try It: x", "pack": "Pack: L01-practice-starter.ipynb, Task 1"}})
    page = stage.build_stage(plan, tl, ["<svg></svg>"], "")
    assert "Now practise" in page and "Pack: L01-practice-starter.ipynb, Task 1" in page


# ffmpeg reads concat-list entries relative to the list file, so a relative --images-dir made
# images/video/parts/parts/v00.mp4 and the build failed. The list holds absolute paths.
def test_concat_listing_holds_absolute_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    parts_dir = Path("images/video/parts")
    parts_dir.mkdir(parents=True)
    listing = render.concat_listing([str(parts_dir / "v00.mp4"), str(parts_dir / "v01.mp4")], parts_dir)
    lines = listing.read_text(encoding="utf-8").splitlines()
    assert lines == [f"file '{(tmp_path / parts_dir / n).as_posix()}'" for n in ("v00.mp4", "v01.mp4")]


# Owner, 2026-10-26: videos in mostly English with a natural Indian-English voice. A plan's
# language sets its English floor: "hi" (Hinglish) 30%, "en-IN" (mostly English) 80%.
def test_english_floor_follows_the_plan_language(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    plan["scenes"][0]["narration"] = "यह data है, हर row एक learner की record दिखाती है।"
    plan["language"] = "hi"
    assert not any("English words" in e for e in check(plan, images, course))
    plan["language"] = "en-IN"
    assert any("at least 80%" in e for e in check(plan, images, course))


def test_new_plans_are_hinglish_with_the_google_hindi_voice(tmp_path):
    images, course = tmp_path / "images", make_course(tmp_path)
    plan = json.loads(storyplan.scaffold(images, course).read_text(encoding="utf-8"))
    assert plan["language"] == "hi"
    assert plan["voice"] == {"engine": "google", "name": "hi-IN-Chirp3-HD-Achird", "rate": 0.9, "spelling": "devanagari"}


def test_new_plans_need_a_devanagari_spelling_for_every_english_word(tmp_path):
    """Owner rule, 2026-12-21: the Hindi voice never reads Latin letters, so an English word with no
    Devanagari spelling is an error in a new plan, and a plan made before the rule is left alone."""
    plan = {"voice": {"engine": "google", "name": "hi-IN-Chirp3-HD-Achird", "rate": 0.9, "spelling": "devanagari"},
            "intro": {"narration": "यह Python का zorblax है।"}, "scenes": [], "recap": {"narration": ""}}
    errors = storyplan.voice_rule_errors(plan)
    assert len(errors) == 1 and "zorblax" in errors[0] and "Python" not in errors[0]
    plan["voice"]["name"] = "hi-IN-SwaraNeural"
    assert any("Chirp 3 HD" in e for e in storyplan.voice_rule_errors(plan))
    del plan["voice"]["spelling"]
    assert storyplan.voice_rule_errors(plan) == []


# Code in backticks is read the way a teacher says it; the screen keeps the real code.
def test_code_in_backticks_is_spoken_like_a_teacher_reads_it():
    say = pronounce.spoken
    assert say('`@app.get("/products/1")` registers it.') == "app dot get decorator slash products slash one registers it."
    assert say('`response.json["name"]` gives Notebook.') == "response dot Jason, name gives Notebook."
    assert say("`products.get(product_id)` looks it up.") == "products dot get product I D looks it up."
    assert say("`if pid == 2:` then") == "if pid is equal to two then"
    assert say('`name = request.args.get("name", "")`') == "name equals request dot args dot get name"
    assert say("`return {\"id\": 1}`") == "return I D one"
    assert say('`"/products/<int:pid>"`') == "slash products slash integer pid"
    # A comparison has spaces round it; a route's <name> never does.
    assert say("`if body[field] < 0:`") == "if body, field is less than zero"
    assert say("`page > 1`") == "page is greater than one"
    assert say("`1 <= page <= maximum`") == "one is at most page is at most maximum"
    assert say("`(page - 1) * per_page`") == "page minus one times per page"


# ---- lesson parts written by the lesson writer (video plan in the writer, 2026-10-28) ----
import hashlib  # noqa: E402

LESSON_HTML = ('<h1>Counts</h1><section><h2>1 — Counts</h2><p>An Enquiry leads to a Demo; 12 learners.</p>'
               '<div class="nerdit-tryit">Try It</div></section>'
               '<section><h2>2 — Rates</h2><p>A rate is a count per week; 4 rows.</p>'
               '<div class="nerdit-tryit">Try It</div></section>')
NARR = ("ये data का पहला scene है, और यहाँ Enquiry से Demo तक का पूरा flow देखें. "
        "हर step एक record बनाता है, और count हमेशा उसी data से आता है. "
        "हर week की count अलग होती है, और model उसी pattern को ध्यान से पढ़ता है. "
        "Rate का मतलब है एक fixed time में कितने events होते हैं, जैसे एक week में admissions. "
        "Count कभी negative नहीं होता, इसलिए हम एक simple straight line पर भरोसा नहीं करते. "
        "Data जैसा है, model को उसी shape को follow करना चाहिए, तभी answer सही आता है.")


def lesson_part(topics=(1, 2), html=LESSON_HTML, lid="c-01"):
    scenes = []
    for t in topics:
        for k in range(1, 4):
            scenes.append({"kind": "vector", "lessonId": lid, "topic": t, "title": f"{t} — part",
                           "vector": f"{lid}-t{t}-v{k}.svg", "narration": NARR, "keyIdea": "Counts come from data.",
                           "terms": ["data"], "focus": [], "myth": None,
                           "purpose": "Shows how a count grows from records"})
    clips = [{"topic": t, "objective": f"Topic {t} of {lid}: see why a count comes from records",
              "pageHas": "The definition of a count and one worked example",
              "adds": "An animated flow of records turning into a weekly count", "format": "process"} for t in topics]
    return {"lessonId": lid, "htmlSha256": hashlib.sha256(html.encode("utf-8")).hexdigest(), "language": "hi",
            "scenes": scenes, "clips": clips,
            "practise": [{"topic": t, "tryIt": "count one week", "task": None,
                          "question": "Why does the weekly count change?"} for t in topics],
            "skipTopics": []}


def vectors(tmp_path, part):
    d = tmp_path / "video-vectors"
    d.mkdir(exist_ok=True)
    for s in part["scenes"]:
        if s.get("vector"):
            (d / s["vector"]).write_text(VEC, encoding="utf-8")
    return d


def lesson_check(tmp_path, part, html=LESSON_HTML):
    return storyplan.lesson_video_problems(part, html, "c-01", "Counts", vectors(tmp_path, part))


def test_a_good_lesson_video_part_passes(tmp_path):
    assert lesson_check(tmp_path, lesson_part()) == []


def test_a_topic_the_lesson_does_not_have_fails(tmp_path):
    part = lesson_part()
    part["scenes"][0]["topic"] = 3
    assert any("3" in e for e in lesson_check(tmp_path, part))


def test_a_number_not_in_the_lesson_fails(tmp_path):
    part = lesson_part()
    part["scenes"][0]["narration"] = NARR + " कुल 9999 rows हैं."
    assert any("9999" in e for e in lesson_check(tmp_path, part))


def test_a_stale_html_hash_fails(tmp_path):
    part = lesson_part()
    part["htmlSha256"] = "0" * 64
    assert any("rewrite it" in e for e in lesson_check(tmp_path, part))


def test_skip_topic_without_try_it_passes(tmp_path):
    html = LESSON_HTML.replace('<div class="nerdit-tryit">Try It</div></section><section><h2>2', '</section><section><h2>2')
    part = lesson_part(topics=(2,), html=html)
    part["skipTopics"] = [{"topic": 1, "reason": "the overview needs no clip"}]
    assert lesson_check(tmp_path, part, html) == []


def test_check_lesson_cli_exit_codes(tmp_path):
    part = lesson_part()
    vecs = vectors(tmp_path, part)
    (tmp_path / "c-01.html").write_text(LESSON_HTML, encoding="utf-8")
    (tmp_path / "c-01.video.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
    args = ["check-lesson", "--video", str(tmp_path / "c-01.video.json"), "--html", str(tmp_path / "c-01.html"),
            "--lesson-id", "c-01", "--title", "Counts", "--vectors", str(vecs)]
    assert storyplan.main(args) == 0
    part["htmlSha256"] = "0" * 64
    (tmp_path / "c-01.video.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
    assert storyplan.main(args) == 1


def merge_setup(tmp_path, lids=("c-01", "c-02")):
    work = tmp_path / "work"
    work.mkdir()
    lessons = []
    for lid in lids:
        part = lesson_part(lid=lid)
        (work / f"{lid}.html").write_text(LESSON_HTML, encoding="utf-8")
        (work / f"{lid}.video.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
        vectors(work, part)
        lessons.append({"id": lid, "title": "Counts", "content": LESSON_HTML})
    course = tmp_path / "course.json"
    course.write_text(json.dumps({"title": "C", "lessons": lessons}), encoding="utf-8")
    return tmp_path / "images", course, work


def test_merge_fills_every_lesson_from_its_part(tmp_path):
    images, course, work = merge_setup(tmp_path)
    plan = json.loads(storyplan.merge(images, course, work).read_text(encoding="utf-8"))
    want = lesson_part(lid="c-01")["scenes"] + lesson_part(lid="c-02")["scenes"]
    assert plan["scenes"] == want
    assert (images / "video" / "vectors" / "c-02-t2-v3.svg").is_file()
    errors = storyplan.check_plan(plan, images / "video", storyplan.lesson_figures(course, images),
                                  storyplan.lesson_texts(course), storyplan.lesson_topics(course),
                                  storyplan.lesson_parts(course), storyplan.lesson_practice(course))
    assert errors and all(e.startswith(("intro", "recap")) for e in errors), errors


def test_merge_fails_on_a_missing_part(tmp_path):
    images, course, work = merge_setup(tmp_path)
    (work / "c-02.video.json").unlink()
    with pytest.raises(SystemExit, match="c-02"):
        storyplan.merge(images, course, work)


def test_merge_fails_on_a_stale_part(tmp_path):
    images, course, work = merge_setup(tmp_path)
    (work / "c-01.html").write_text(LESSON_HTML + "<p>edited</p>", encoding="utf-8")
    with pytest.raises(SystemExit, match="rewrite it"):
        storyplan.merge(images, course, work)
    assert not (images / "video" / "plan.json").exists()


def test_merge_fails_on_duplicate_vector_names(tmp_path):
    images, course, work = merge_setup(tmp_path)
    part = json.loads((work / "c-02.video.json").read_text(encoding="utf-8"))
    part["scenes"][0]["vector"] = "c-01-t1-v1.svg"
    (work / "c-02.video.json").write_text(json.dumps(part, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit, match="c-01-t1-v1.svg"):
        storyplan.merge(images, course, work)


def test_merge_refuses_to_overwrite_an_existing_plan(tmp_path):
    images, course, work = merge_setup(tmp_path)
    storyplan.merge(images, course, work)
    with pytest.raises(SystemExit, match="already exists"):
        storyplan.merge(images, course, work)


# Owner, 2026-11-03: everything printed on screen is English; only the narration is Hinglish.
def test_screen_text_must_be_english(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    plan["intro"]["points"][0] = "Flask app object बनाना"
    plan["recap"]["points"][0] = "Route से URL जोड़ना"
    plan["scenes"][0]["keyIdea"] = "Route का मतलब"
    plan["scenes"][1]["myth"] = {"wrong": "debug हमेशा on", "right": "Turn debug off", "narration": "x"}
    errors = check(plan, images, course)
    for needle in ("intro point", "recap point", "scene 1: keyIdea", "scene 2: myth.wrong"):
        assert any(needle in e and "English" in e for e in errors), (needle, errors)


def test_english_screen_text_passes(tmp_path):
    plan, images, course = filled_plan(tmp_path)
    assert not any("English" in e and "screen" in e for e in check(plan, images, course))


def test_dunder_word_comes_from_the_lexicon():
    from pronounce import spoken
    assert spoken("`Flask(__name__)`", {}) == "Flask dunder name"
    assert spoken("`Flask(__name__)`", {"dunder": "डंडर"}) == "Flask डंडर name"
    tpl = {"dunder": "double underscore {} double underscore"}
    assert spoken("`Flask(__name__)`", tpl) == "Flask double underscore name double underscore"
    assert spoken("`__init__.py`", tpl) == "double underscore init double underscore dot py"


def test_a_decorator_is_named_once():
    from pronounce import spoken
    assert spoken('two `@app.route` decorator lines') == "two app dot route decorator lines"
    assert spoken('First `@app.route("/")` line') == "First app dot route decorator slash line"


SVG_STEPS = ('<svg viewBox="0 0 480 360" class="nerdit-anim">'
             '<g class="na-show" style="--d:0.3s"><rect/><text>GET: ask for a page</text></g>'
             '<g class="na-draw" style="--d:0.9s"><path d="M1 1"/></g>'
             '<g class="na-show" style="--d:1.4s"><text>POST: send data</text></g>'
             '<g class="na-show" style="--d:2s"><text>@app.route</text></g></svg>')


def test_svg_parts_lists_animated_groups_with_their_labels():
    from build_video import svg_parts
    assert svg_parts(SVG_STEPS) == ["GET: ask for a page", None, "POST: send data", "@app.route"]


def test_each_part_appears_when_the_narration_names_it():
    from build_video import svg_parts
    from timeline import part_cues
    from voice import estimate_words
    text = "Browser दो job माँगता है। GET page माँगता है। POST data भेजता है, और `@app.route` उसे जोड़ता है।"
    words = estimate_words(text, 10.0)
    cues = part_cues(svg_parts(SVG_STEPS), words, 1.0)
    at = {w["w"]: round(1.0 + w["t"], 3) for w in words}
    assert cues[0] == {"t": at["GET"], "named": True}
    assert cues[2]["t"] == at["POST"] and cues[1] == {"t": round(at["POST"] - 0.35, 3), "named": False}
    assert cues[3]["t"] == at["`@app.route`"]           # a code label matches the code span, not a plain word
    assert part_cues(svg_parts(SVG_STEPS), estimate_words("POST पहले, फिर GET", 5.0), 0) is None   # out of order


def test_sentences_split_only_at_an_end_mark_and_a_space():
    from voice import sentences
    assert sentences("`app.url_map` में 2.0 है। अब देखिए! Done.") == ["`app.url_map` में 2.0 है।", "अब देखिए!", "Done."]


def test_a_new_plan_explains_long_code_instead_of_reading_it(tmp_path):
    from storyplan import unnamed_parts
    long_line = '`print(sorted(r.rule for r in app.url_map.iter_rules()))`'
    plan = {"explain": True, "scenes": [{"kind": "code", "narration": f"पहले `@app.route(\"/home\")`, फिर {long_line}।"}]}
    errors = unnamed_parts(plan, tmp_path)
    assert len(errors) == 1 and "say what the line does" in errors[0]
    assert unnamed_parts(dict(plan, explain=False), tmp_path) == []   # older plans keep working


def test_thumbnail_page_puts_the_photo_beside_the_course_and_topic(tmp_path):
    from build_video import thumbnail_html
    photo = tmp_path / "presenter.jpg"
    photo.write_bytes(b"x")
    page = thumbnail_html(photo, "Flask Web Development", "GET & POST Methods", "Flask HTTP Methods")
    assert photo.resolve().as_uri() in page and "Flask Web Development" in page
    assert "GET &amp; POST Methods" in page and "Flask HTTP Methods" in page    # escaped
    assert "window.renderAt" in page and "window.ready" in page                # render.stills can open it


def _fake_google(tmp_path, monkeypatch):
    monkeypatch.setattr(voice, "ffmpeg", lambda: "ff")
    monkeypatch.setenv("GOOGLE_TTS_API_KEY", "k")
    calls = []

    def runner(cmd, **kw):
        Path(cmd[-1]).write_bytes(silent_wav(1.0))

    def google(text, name, rate, wav, key):
        calls.append(text)
        Path(wav).write_bytes(silent_wav(1.0))
    return calls, runner, google


def test_unchanged_clips_are_not_recorded_again(tmp_path, monkeypatch):
    plan, images = write_plan(tmp_path)
    calls, runner, google = _fake_google(tmp_path, monkeypatch)
    voice.run(images, None, None, None, runner=runner, google=google)
    first = len(calls)
    voice.run(images, None, None, None, runner=runner, google=google)
    assert first > 0 and len(calls) == first                          # second run: nothing paid for
    plan["scenes"][0]["narration"] += " एक और sentence."
    (images / "video" / "plan.json").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")
    voice.run(images, None, None, None, runner=runner, google=google)
    assert first < len(calls) <= first + 3                             # only the changed scene again


def test_only_records_one_lesson_or_topic(tmp_path, monkeypatch):
    plan, images = write_plan(tmp_path)
    lesson = plan["scenes"][0]["lessonId"]
    picked = voice.selected(plan, f"{lesson}:{plan['scenes'][0].get('topic', 1)}")
    assert "s1" in picked and "intro" not in picked
    with pytest.raises(SystemExit):
        voice.selected(plan, "no-such-lesson")
    calls, runner, google = _fake_google(tmp_path, monkeypatch)
    voice.run(images, None, None, None, runner=runner, google=google, only=lesson)
    assert not (images / "video" / "audio" / "intro.wav").exists()
    assert (images / "video" / "audio" / "s1.wav").exists()


def test_lesson_part_skeleton_and_stamp(tmp_path):
    html = ('<div class="nerdit-wrapper nerdit-simple"><h2>1 — Read a File</h2><p>Read it.</p>'
            '<h2>2 — Save a File</h2><p>Save it.</p></div>')
    part = storyplan.lesson_part_skeleton(html, "files-10", "Files")
    assert part["lessonId"] == "files-10" and part["htmlSha256"] == storyplan.html_sha256(html)
    assert [s["topic"] for s in part["scenes"]] == [1, 2] and part["scenes"][0]["narration"] == ""
    assert [c["topic"] for c in part["clips"]] == [1, 2] and part["skipTopics"] == []
    assert all("lessonId" not in p for p in part["practise"])
    h, v = tmp_path / "files-10.html", tmp_path / "files-10.video.json"
    h.write_bytes(html.replace("</p>", "</p>\r\n").encode("utf-8"))   # a CRLF file: hashed as Python reads it
    assert storyplan.main(["part", "--video", str(v), "--html", str(h), "--lesson-id", "files-10"]) == 0
    with pytest.raises(SystemExit):
        storyplan.main(["part", "--video", str(v), "--html", str(h), "--lesson-id", "files-10"])
    h.write_text(html + "<p>More.</p>", encoding="utf-8")
    assert storyplan.main(["stamp", "--video", str(v), "--html", str(h)]) == 0
    stamped = json.loads(v.read_text(encoding="utf-8"))["htmlSha256"]
    assert stamped == storyplan.html_sha256(h.read_text(encoding="utf-8"))


def test_vector_hex_check_ignores_marker_ids():
    assert not storyplan.HEX.search('<marker id="faded-arrow"/><path marker-end="url(#faded-arrow)"/>')
    assert storyplan.HEX.search('<rect fill="#fade00"/>')


def test_plain_keeps_superscripts_and_subscripts():
    import storyplan
    assert " ".join(storyplan.plain("<p>2<sup>3</sup> = 8, v<sub>1</sub></p>").split()) == "2³ = 8, v₁"


def test_maths_labels_are_named_by_plain_words_not_code_spans():
    # Maths course 2026-11-26: "(20, 3)" and "2 + 1 = 3" are maths, not code; f(x) is a maths function.
    from timeline import is_code_label, part_cues
    from voice import estimate_words
    assert not is_code_label("Result (3, 3)") and not is_code_label("Horizontal 2 + 1 = 3")
    assert not is_code_label("f(x) = 2x + 1") and not is_code_label("2(2, 1) = (4, 2)")
    assert is_code_label("@app.route") and is_code_label("print(read_root())") and is_code_label('len(x)')
    labels = ["Horizontal 2 + 1 = 3", "Vertical 1 + 2 = 3", "Result (3, 3)"]
    text = "Horizontal lane में 2 और 1. Vertical lane में 1 और 2. Final result (3, 3) है."
    assert part_cues(labels, estimate_words(text, 9.0), 0) is not None


def test_spoken_reads_maths_signs_fractions_and_terms():
    # Maths course 2026-11-26: the Hindi voice dropped the sign of -2 and read 1/2 as "one two".
    say = pronounce.spoken
    assert say("Start -3 से, x = -2, (-2) squared") == "Start minus three से, x equals minus two, (minus two) squared"
    assert say("1/2 + 1/4 = 3/4, 6 / 2 = 3, (1 + 3)/2") == "one by two plus one by four equals three by four, six by two equals three, (one plus three) by two"
    assert say("5 - 3 = 2, x - 1 और B - A") == "five minus three equals two, x minus one और B minus A"
    assert say("Error-free API - fast") == "Error-free A P I - fast"      # a prose dash stays a dash
    assert say("2x + 1, 2u, 0a और 1st step") == "two x plus one, two u, zero a और 1st step"


def test_voice_cache_keys_on_what_is_spoken():
    import voice
    plain = voice.spoken_key("x = -2", lambda s: s, {}, "google")
    assert plain != voice.spoken_key("x = -2", pronounce.spoken, {}, "google")
    assert plain == voice.spoken_key("x = -2", lambda s: s, {}, "google")


def test_spoken_reads_capital_letter_terms():
    assert pronounce.spoken("doubled 2A, E = 2I") == "doubled two A, E equals two I"


def test_maths_words_are_said_in_english():
    # Owner 2026-11-27: the voice said "जोड़" for +; maths words (plus, add, subtract, power...) are English only.
    assert pronounce.spoken("2 + 2 = 4, 2 × 3, √9 = 3") == "two plus two equals four, two times three, square root of nine equals three"
    import storyplan
    errors = []
    storyplan._check_text("scene 1", "Horizontal lane में 2 और 1 जोड़िए, फिर result बराबर 3 है, और direction उलट जाती है.", errors, 0.0)
    assert any("English" in e and "जोड़िए" in e and "बराबर" in e and "उलट" in e for e in errors)
    ok = []
    storyplan._check_text("scene 1", "Horizontal lane में 2 और 1 add कीजिए; इसका उपयोग हर vector पर होता है.", ok, 0.0)
    assert ok == []          # उपयोग (use) is not योग (sum)


def test_split_screen_code_editor_and_chart_scenes(tmp_path):
    """Sample-matched UI: code snippets, progressive codeSteps highlights, chart scenes, and dark recap/practise."""
    plan, images, course = filled_plan(tmp_path)
    charts_dir = images / "video" / "charts"
    charts_dir.mkdir(parents=True, exist_ok=True)
    # 1x1 PNG stub
    from PIL import Image
    Image.new("RGB", (400, 300), (255, 255, 255)).save(charts_dir / "orders.png")

    plan["editorTitle"] = "SEABORN PYTHON"
    plan["courseLabel"] = "ROOHANI RANG"
    plan["scenes"][0].update(
        code="import seaborn as sns\ndf = sns.load_dataset('tips')\nprint(df)",
        codeSteps=[{"lines": [2], "at": "data"}],
        visualLabel="VISUAL MODEL",
    )
    plan["scenes"][1].update(
        kind="chart",
        image="orders.png",
        code="import seaborn as sns\nsns.lineplot(x='day', y='total', data=df)\nplt.title('Orders')",
        highlight=["line:2-3"],
        narration="ये data का chart है जिसमें day और total दिखते हैं.",
    )
    assert storyplan.check_plan(plan, images / "video", storyplan.lesson_figures(course, images),
                                storyplan.lesson_texts(course)) == []

    clips = {c["id"]: {"dur": 4.0, "words": [{"t": 0.2, "d": 0.3, "w": c["text"].split()[0]},
                                             {"t": 1.2, "d": 0.3, "w": "data"}]} for c in voice.clips(plan)}
    tl = timeline.build(plan, clips, {("l1", 1): {"tryIt": "Try It: plot trend", "pack": "Pack: L01, Task 1",
                                                  "question": "Which column goes on the x-axis?"}})
    s1 = next(s for s in tl["segments"] if s["kind"] == "scene" and s["scene"] == 1)
    s2 = next(s for s in tl["segments"] if s["kind"] == "scene" and s["scene"] == 2)
    assert s1["codeSteps"] == [{"lines": [2], "t": s1["start"] + timeline.PAD_IN + 1.2}]
    assert s2["codeSteps"] == [{"lines": [2, 3], "t": s2["start"] + timeline.PAD_IN}]

    meta = build_video.scene_meta(plan, images / "video", {}, None, course)
    svgs = build_video.scene_svgs(plan, images / "video", {}, None)
    assert meta[1]["imageUri"].startswith("data:image/png;base64,")
    assert meta[1]["visualLabel"] == "CHART OUTPUT"
    html = stage.build_stage(plan, tl, svgs, "", meta=meta)
    for marker in ("ROOHANI RANG", "SEABORN PYTHON", "VISUAL MODEL", "CHART OUTPUT",
                   "Course Recap", "Now practise", "hl-box", "dark-corner"):
        assert marker in html, marker


def test_lessonparts_supports_line_ranges_and_output_svg():
    import lessonparts
    run = {"code": "a = 1\nb = 2\nprint(a + b)", "output": "3", "outLabel": "Python shows"}
    assert lessonparts.highlight_problems("code", run, ["line:1-2"]) == []
    assert lessonparts.highlight_problems("code", run, ["line:2-5"]) != []
    out = lessonparts.output_svg(run)
    assert "<svg" in out and "PYTHON SHOWS" in out and ">3<" in out
