"""Animated explainer Reel & Lesson Video renderer (Playwright + Edge TTS + FFmpeg).

Replaces flaky/blocked Google Flow downloads for Trend Reels and lets any NERDIT course lesson
render a synchronized, stage-by-stage animated explainer MP4 (9:16 vertical Reel or 16:9 landscape
lesson clip) with zero external video-generation credits.

Voice and screen rule (owner; see voice_rule.py): a Reel (9:16) is voiced in clear Indian-accent English by Google
Chirp 3 HD en-IN-Chirp3-HD-Achird (Shaurya Creation: en-IN-Chirp3-HD-Aoede); a lesson clip (16:9) in Hinglish by
hi-IN-Chirp3-HD-Achird, reading a `say` line written fully in Devanagari. Everything on screen, captions included, is
English. edge-tts only as a reported fallback.

Modes:
  1) Trend Reel clip mode (feeds compose.py / transcript.py / trend_captions.py; English line, unchanged):
       python animated_reel.py --run <run_dir> [--voice en-IN-Chirp3-HD-Achird] [--write-transcript]
     Reads <run>/script.json (+ optional checked.json / explainer.json), writes:
       - <run>/clips/clip1.mp4   (1080x1920 animated top/hero explainer stage + narration + soft bed)
       - <run>/reel-cover.png    (1080x1920 crisp Peak-Beat-2 cover image)

  2) Standalone Lesson / Topic Explainer mode (self-contained with animated captions & end card):
       python animated_reel.py --explainer <explainer.json> --out <out.mp4> [--aspect 9:16|16:9] [--standalone]
     9:16 (Reel): the English voice reads `say` if given, else `narration`, which is also the caption.
     16:9 (lesson clip): the spec needs `say` (Devanagari Hinglish) for the clip, or for every scene; `narration` is
     the English caption.
     --legacy-voice remakes a clip made before the rule with its old voice and English narration.
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts
import imageio_ffmpeg
from playwright.sync_api import sync_playwright

import voice_rule

FF = imageio_ffmpeg.get_ffmpeg_exe()
LOGO_PATH = Path(__file__).resolve().parents[2] / "nerdit-social-posts" / "assets" / "nerdit-logo.png"

RUN_VOICE = voice_rule.REEL_VOICE   # trend-reel run mode: the English line Dev would have said
FPS = 30
LEAD_IN_SECONDS = 0.9
TRAIL_SECONDS = 2.6


def _aspect_dims(aspect: str) -> tuple[int, int]:
    return (1280, 720) if aspect == "16:9" else (1080, 1920)


def _logo_data_uri(custom_path: str | Path | None = None) -> str:
    p = Path(custom_path) if custom_path else LOGO_PATH
    if not p.exists():
        return ""
    b64 = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{b64}"


def _extract_first_metric(facts: list[str]) -> tuple[str, str]:
    joined = " ".join(facts)
    m_num = re.search(r"(\d[\d,]*(?:\.\d+)?%?)", joined)
    if m_num:
        return m_num.group(1), facts[0][:68] if facts else "Verified data"
    return "AI", facts[0][:68] if facts else "Key insight"


def build_explainer_spec_from_run(run: Path) -> dict:
    """Builds a grounded animated explainer spec strictly from script.json and checked.json."""
    script = json.loads((run / "script.json").read_text(encoding="utf-8"))
    custom = run / "explainer.json"
    if custom.exists():
        spec = json.loads(custom.read_text(encoding="utf-8"))
        spec.setdefault("narration", script.get("line", ""))
        return spec

    card = script.get("card") or {}
    facts = [str(f) for f in (card.get("facts") or []) if str(f).strip()]
    sources = [str(s) for s in (card.get("sources") or []) if str(s).strip()]
    course = script.get("course") or {}
    hook = (script.get("hooks") or [script.get("line", "")])[0]
    metric_val, metric_note = _extract_first_metric(facts)

    bars: list[dict] = []
    nums = re.findall(r"(\d[\d,]*(?:\.\d+)?)", " ".join(facts))
    for i, raw_n in enumerate(nums[:3]):
        try:
            val = float(raw_n.replace(",", ""))
        except ValueError:
            continue
        if val <= 0:
            continue
        label = f"Metric {i + 1}"
        if raw_n in " ".join(facts):
            idx = " ".join(facts).find(raw_n)
            snippet = " ".join(facts)[max(0, idx - 26): min(len(" ".join(facts)), idx + len(raw_n) + 28)].strip()
            label = snippet[:36]
        bars.append({"label": label, "value": val, "display": raw_n})

    stages = [
        {
            "tag": "SHIFT",
            "title": facts[0][:54] if facts else hook[:54],
            "note": f"Reported by {', '.join(sources)}" if sources else "Verified report",
        },
        {
            "tag": "IMPACT",
            "title": facts[1][:54] if len(facts) > 1 else f"Key figure: {metric_val}",
            "note": metric_note[:54],
        },
        {
            "tag": "LEARN NOW",
            "title": str(course.get("title") or "Build job-ready AI skills")[:54],
            "note": f"{course.get('lessons', '')} lessons · nerdit.in".strip(" ·"),
        },
    ]

    return {
        "badge": str(card.get("chip") or "NERDIT · ANIMATED EXPLAINER"),
        "headline": str(hook)[:96],
        "metric": {"value": metric_val, "label": metric_note[:68]},
        "stages": stages,
        "bars": bars,
        "sources": sources,
        "narration": str(script.get("line") or ""),
        "cta": {
            "title": str(course.get("title") or "Start learning on NerdIT"),
            "meta": f"{course.get('lessons', '')} lessons · nerdit.in".strip(" ·"),
        },
    }


def _windows_sapi_tts(text: str, out_path: Path) -> float:
    """Offline Windows System.Speech fallback when Edge TTS is unavailable."""
    wav_path = out_path.with_suffix(".wav")
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.SetOutputToWaveFile('{str(wav_path).replace(chr(39), chr(39)*2)}'); "
        f"$s.Speak('{text.replace(chr(39), chr(39)*2)}'); "
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, capture_output=True)
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(wav_path), str(out_path)], check=True, capture_output=True)
    return _probe_audio_duration(out_path)


def _approx_word_timings(text: str, dur: float) -> list[dict]:
    tokens = text.split()
    if not tokens:
        return []
    step = dur / len(tokens)
    return [{"w": tok, "s": round(i * step, 3), "e": round((i + 1) * step, 3)} for i, tok in enumerate(tokens)]


def _google_chirp_tts(text: str, mp3_out: Path, voice_name: str) -> float | None:
    """Google Cloud Text-to-Speech Chirp 3 HD at normal speed, with GOOGLE_TTS_API_KEY or the owner's gcloud sign-in."""
    import urllib.error
    import urllib.request
    for _name, auth in voice_rule.google_credentials():
        url, headers, body = voice_rule.google_request(auth, voice_name, text)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError):
            continue
        b64 = data.get("audioContent")
        if b64:
            mp3_out.write_bytes(base64.b64decode(b64))
            return _probe_audio_duration(mp3_out)
    return None


async def _tts_with_word_timings(text: str, mp3_out: Path, voice: str,
                                 caption: str | None = None) -> tuple[list[dict], float, str]:
    """Speaks `text` with Google Chirp 3 HD, then Edge TTS, then offline SAPI; returns (words, seconds, voice used).
    With `caption` (the English on-screen line when the spoken line differs from it) the caption words are timed over the speech."""
    hindi = voice_rule.is_hindi_voice(voice)
    v_clean = voice.split("google:", 1)[-1]
    if voice.startswith("google:") or voice_rule.is_chirp(v_clean) or os.environ.get("GOOGLE_TTS_API_KEY"):
        chirp_voice = v_clean if voice_rule.is_chirp(v_clean) else (voice_rule.LESSON_VOICE if hindi else voice_rule.REEL_VOICE)
        dur = _google_chirp_tts(text, mp3_out, chirp_voice)
        if dur:
            return _approx_word_timings(caption or text, dur), dur, chirp_voice
        if hindi or voice_rule.is_chirp(v_clean):
            print(f"FALLBACK: Google Chirp 3 HD could not be reached; using edge-tts {voice_rule.edge_fallback(voice)}. "
                  "Run `gcloud auth application-default login` or set GOOGLE_TTS_API_KEY, then render again.",
                  file=sys.stderr, flush=True)

    edge_voice = voice_rule.edge_fallback(voice) if voice_rule.is_chirp(v_clean) else v_clean
    attempts = [(edge_voice, "WordBoundary"), (edge_voice, "SentenceBoundary"),
                ("hi-IN-SwaraNeural" if hindi else "en-IN-NeerjaNeural", "SentenceBoundary")]
    for v_name, b_mode in attempts:
        try:
            communicate = edge_tts.Communicate(text, voice=v_name, rate="+2%", boundary=b_mode)
            words: list[dict] = []
            audio_chunks = bytearray()
            async for chunk in communicate.stream():
                ctype = chunk.get("type")
                if ctype == "audio":
                    audio_chunks.extend(chunk["data"])
                elif ctype == "WordBoundary":
                    offset_s = chunk.get("offset", 0) / 10_000_000.0
                    dur_s = max(0.08, chunk.get("duration", 0) / 10_000_000.0)
                    word_text = str(chunk.get("text") or "").strip()
                    if word_text:
                        words.append({"w": word_text, "s": offset_s, "e": offset_s + dur_s})
            if audio_chunks:
                mp3_out.write_bytes(bytes(audio_chunks))
                dur = _probe_audio_duration(mp3_out)
                if caption:
                    words = []
                return (words or _approx_word_timings(caption or text, dur)), dur, f"edge:{v_name}"
        except Exception:
            await asyncio.sleep(1.0)
            continue
    dur = _windows_sapi_tts(text, mp3_out)
    return _approx_word_timings(caption or text, dur), dur, "sapi"


def _probe_audio_duration(media_path: Path) -> float:
    res = subprocess.run(
        [FF, "-hide_banner", "-i", str(media_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 12.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _build_mixed_audio(voice_mp3: Path, total_seconds: float, out_wav: Path, lead_in: float) -> None:
    """Delays narration by lead_in and mixes a subtle warm lo-fi synth chord bed underneath."""
    delay_ms = int(round(lead_in * 1000))
    # Subtle warm C-minor-7 / F ambient drone at low gain (-28 dB) so narration remains crisp for Whisper.
    bed_expr = (
        f"sine=f=130.81:d={total_seconds:.3f},volume=0.014[s1];"
        f"sine=f=196.00:d={total_seconds:.3f},volume=0.010[s2];"
        f"sine=f=261.63:d={total_seconds:.3f},volume=0.008[s3];"
        "[s1][s2][s3]amix=inputs=3:duration=first,lowpass=f=420,afade=t=in:st=0:d=0.6,"
        f"afade=t=out:st={max(0.2, total_seconds - 0.8):.3f}:d=0.8[bed];"
        f"[0:a]adelay={delay_ms}|{delay_ms},apad=whole_dur={total_seconds:.3f},volume=1.35[vox];"
        "[vox][bed]amix=inputs=2:duration=first:normalize=0[out]"
    )
    subprocess.run(
        [
            FF,
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(voice_mp3),
            "-filter_complex",
            bed_expr,
            "-map",
            "[out]",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(out_wav),
        ],
        check=True,
        capture_output=True,
    )


def _build_music_audio(total_seconds: float, out_wav: Path, music_path: str | None = None) -> None:
    """Builds high-energy instrumental / music audio (-14 LUFS, 48kHz stereo) with no spoken narration."""
    mp = Path(music_path) if music_path else None
    if mp and mp.exists():
        af = (
            f"afade=t=in:st=0:d=0.35,afade=t=out:st={max(0.2, total_seconds - 0.7):.3f}:d=0.7,"
            "loudnorm=I=-14:TP=-1.5:LRA=7,aformat=channel_layouts=stereo"
        )
        subprocess.run(
            [FF, "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(mp), "-t", f"{total_seconds:.3f}",
             "-vn", "-af", af, "-ar", "48000", "-ac", "2", str(out_wav)],
            check=True,
            capture_output=True,
        )
        return

    # Dynamic 124 BPM progressive chord-driven electronic instrumental (kick + warm Am-F-C-G chords, no voice)
    beat = 60.0 / 124.0
    sub_kick = f"0.34*sin(2*PI*(52+65*exp(-18*mod(t,{beat:.4f})))*mod(t,{beat:.4f}))*exp(-9*mod(t,{beat:.4f}))"
    # 4-bar harmonic pulse cycling Am (220/261.6/329.6), F (174.6/220/261.6), C (261.6/329.6/392), G (196/246.9/293.7)
    chord_a = f"if(lt(mod(t,8),2),220,if(lt(mod(t,8),4),174.61,if(lt(mod(t,8),6),261.63,196.00)))"
    chord_b = f"if(lt(mod(t,8),2),261.63,if(lt(mod(t,8),4),220.00,if(lt(mod(t,8),6),329.63,246.94)))"
    chord_c = f"if(lt(mod(t,8),2),329.63,if(lt(mod(t,8),4),261.63,if(lt(mod(t,8),6),392.00,293.66)))"
    pluck = f"(0.28+0.72*exp(-5*mod(t,{beat/2:.4f})))"
    arp = f"({pluck})*(0.11*sin(2*PI*{chord_a}*t)+0.09*sin(2*PI*{chord_b}*t)+0.07*sin(2*PI*{chord_c}*t))"
    expr = f"{sub_kick}+{arp}"
    af = (
        f"lowpass=f=2800,afade=t=in:st=0:d=0.25,afade=t=out:st={max(0.2, total_seconds - 0.7):.3f}:d=0.7,"
        "loudnorm=I=-14:TP=-1.5:LRA=7,aformat=channel_layouts=stereo"
    )
    subprocess.run(
        [FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i",
         f"aevalsrc='{expr}':s=48000:d={total_seconds:.3f}", "-af", af, "-ar", "48000", "-ac", "2", str(out_wav)],
        check=True,
        capture_output=True,
    )


def _auto_scene_narration(scene: dict, spec: dict) -> str:
    """Derives clear spoken explanation for a kinetic scene if explicit narration wasn't passed."""
    if str(scene.get("narration") or "").strip():
        return str(scene["narration"]).strip()
    kind = scene.get("kind") or ""
    if kind == "hook":
        return f"{scene.get('line1', '')} {scene.get('highlight', '')}. {scene.get('subline', '')}".strip()
    if kind == "workflow":
        steps = ". ".join(str(s.get("title") or "") for s in (scene.get("steps") or []) if s.get("title"))
        return f"{scene.get('line1', '')} {scene.get('highlight', '')}. {steps}.".strip()
    if kind == "bento":
        items = ", ".join(str(it.get("title") or "") for it in (scene.get("items") or []) if it.get("title"))
        return f"{scene.get('line1', '')} {scene.get('highlight', '')}: {items}.".strip()
    pills = ", ".join(str(p) for p in (scene.get("pills") or [])[:2])
    site = ((spec.get("footerLines") or [])[-1] if spec.get("footerLines") else "our website")
    return f"{scene.get('line1', '')} {scene.get('highlight', '')}. {pills}. Explore more at {site}.".strip()


def _build_scenes_voice_music_audio(
    scene_clips: list[tuple[Path, float]],
    total_seconds: float,
    out_wav: Path,
    music_path: str | None = None,
) -> None:
    """Places each scene's Chirp 3 HD voiceover at its scene start and mixes under a sidechain-ducked groove bed."""
    music_wav = out_wav.with_name("music_bed.wav")
    _build_music_audio(total_seconds, music_wav, music_path)

    cmd = [FF, "-y", "-loglevel", "error", "-i", str(music_wav)]
    fc: list[str] = []
    v_labels: list[str] = []
    for idx, (clip_path, start_s) in enumerate(scene_clips):
        cmd += ["-i", str(clip_path)]
        delay_ms = max(0, int(round(start_s * 1000)))
        in_idx = idx + 1
        fc.append(f"[{in_idx}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={delay_ms}|{delay_ms}[v{idx}]")
        v_labels.append(f"[v{idx}]")

    fc.append(f"{''.join(v_labels)}amix=inputs={len(v_labels)}:duration=longest:normalize=0,apad=whole_dur={total_seconds:.3f},volume=1.55[vox_raw]")
    fc.append("[vox_raw]asplit=2[vox][key]")
    fc.append("[0:a]volume=0.28[bed]")
    fc.append("[bed][key]sidechaincompress=threshold=0.02:ratio=7:attack=25:release=380[duck]")
    fc.append("[vox][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=7[out]")
    subprocess.run(cmd + ["-filter_complex", ";".join(fc), "-map", "[out]", "-ar", "48000", "-ac", "2", str(out_wav)], check=True, capture_output=True)


def _file_data_uri(path_str: str | None) -> str:
    if not path_str:
        return ""
    p = Path(path_str)
    if not p.exists():
        return ""
    ext = p.suffix.lower().lstrip(".") or "png"
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    return f"data:{mime};base64,{base64.b64encode(p.read_bytes()).decode('ascii')}"


def _render_kinetic_reel_html(
    spec: dict,
    duration: float,
    width: int,
    height: int,
    scene_starts: list[float] | None = None,
    scene_durations: list[float] | None = None,
    words: list[dict] | None = None,
) -> str:
    """Renders a vibrant 4-scene kinetic Reel (rotating palettes, cutouts, synced voice captions)."""
    scenes = list(spec.get("scenes") or [])
    if len(scenes) < 2:
        raise ValueError("kinetic reel requires at least 2 scenes")
    n = len(scenes)
    durs = scene_durations if (scene_durations and len(scene_durations) == n) else [duration / n] * n
    starts = scene_starts if (scene_starts and len(scene_starts) == n) else [sum(durs[:i]) for i in range(n)]
    logo_dark = _file_data_uri(spec.get("logoDarkPath") or spec.get("logoPath")) or _logo_data_uri(spec.get("logoPath"))
    logo_light = _file_data_uri(spec.get("logoLightPath") or spec.get("logoPath")) or logo_dark
    cutout_1 = _file_data_uri(spec.get("cutoutPath"))
    cutout_2 = _file_data_uri(spec.get("cutout2Path")) or cutout_1
    footer_lines = [str(x) for x in (spec.get("footerLines") or []) if str(x).strip()]
    scenes_json = json.dumps(scenes, ensure_ascii=False).replace("</", "<\\/")
    footer_json = json.dumps(footer_lines, ensure_ascii=False).replace("</", "<\\/")
    starts_json = json.dumps(starts)
    durs_json = json.dumps(durs)
    words_json = json.dumps(words or [], ensure_ascii=False).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {width}px; height: {height}px; overflow: hidden;
    font-family: 'Segoe UI', 'Inter', system-ui, sans-serif;
    position: relative; background: #09090b;
  }}
  .scene {{
    position: absolute; inset: 0;
    padding: 58px 54px 48px;
    display: none; flex-direction: column;
    overflow: hidden;
  }}
  .scene.show {{ display: flex; }}

  /* Scene themes: high-contrast variety across cuts */
  .theme-cobalt {{
    background: radial-gradient(circle at 80% 18%, rgba(139,92,246,0.52), transparent 46%),
                radial-gradient(circle at 18% 72%, rgba(37,99,235,0.48), transparent 50%),
                linear-gradient(155deg, #091332 0%, #142B6F 55%, #2E1065 100%);
    color: #ffffff;
  }}
  .theme-cream {{
    background: linear-gradient(165deg, #FAF5ED 0%, #F5E9D6 100%);
    color: #0B132B;
  }}
  .theme-obsidian {{
    background-color: #09090B;
    background-image: radial-gradient(rgba(163,230,53,0.16) 1.5px, transparent 1.5px);
    background-size: 28px 28px;
    color: #FAFAFA;
  }}
  .theme-emerald {{
    background: radial-gradient(circle at 85% 22%, rgba(16,185,129,0.42), transparent 48%),
                linear-gradient(160deg, #042F2E 0%, #0B1F3A 56%, #064E3B 100%);
    color: #ffffff;
  }}

  .hdr {{
    display: flex; align-items: center; justify-content: space-between; z-index: 3; margin-bottom: 24px;
  }}
  .kicker {{
    display: inline-flex; align-items: center; gap: 10px;
    padding: 10px 22px; border-radius: 9999px;
    font-size: 22px; font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase;
  }}
  .theme-cobalt .kicker {{ background: rgba(190,242,100,0.16); border: 2px solid #BEF264; color: #BEF264; }}
  .theme-cream .kicker {{ background: #F97316; color: #ffffff; }}
  .theme-obsidian .kicker {{ background: #A3E635; color: #09090B; }}
  .theme-emerald .kicker {{ background: rgba(45,212,191,0.18); border: 2px solid #2DD4BF; color: #5EEAD4; }}

  .logo-single img {{ height: 48px; width: auto; display: block; }}

  .big-title {{
    font-size: 80px; line-height: 1.04; font-weight: 900; letter-spacing: -0.025em;
    z-index: 3; text-transform: uppercase;
  }}
  .hl-lime {{
    display: inline-block; background: #BEF264; color: #091332;
    padding: 4px 18px; border-radius: 14px; margin-top: 8px;
  }}
  .hl-orange {{
    display: inline-block; background: #F97316; color: #ffffff;
    padding: 4px 18px; border-radius: 14px; margin-top: 8px;
  }}
  .sub-pill {{
    margin-top: 22px; display: inline-block; padding: 16px 24px; border-radius: 18px;
    font-size: 29px; font-weight: 800; z-index: 3; max-width: 96%;
  }}
  .theme-cobalt .sub-pill {{ background: rgba(9,19,50,0.78); border: 2px solid rgba(56,189,248,0.45); color: #E0F2FE; }}
  .theme-cream .sub-pill {{ background: #0B132B; color: #FAF5ED; }}
  .theme-obsidian .sub-pill {{ background: #18181B; border: 2px solid #3F3F46; color: #D4D4D8; }}
  .theme-emerald .sub-pill {{ background: rgba(6,78,59,0.72); border: 2px solid #2DD4BF; color: #CCFBF1; }}

  .cutout-wrap {{
    position: relative; flex: 1; display: flex; align-items: flex-end; justify-content: flex-end;
    margin-top: 8px; z-index: 2;
  }}
  .cutout-wrap img {{
    max-height: 980px; max-width: 820px; width: auto; object-fit: contain;
    filter: drop-shadow(0 24px 48px rgba(0,0,0,0.45));
  }}
  .float-card {{
    position: absolute; left: 0; top: 180px; z-index: 4;
    background: rgba(15,23,42,0.94); border: 2.5px solid #38BDF8; border-radius: 24px;
    padding: 26px 28px; width: 490px; box-shadow: 0 22px 44px rgba(0,0,0,0.45);
  }}
  .float-card .fc-lbl {{ font-size: 22px; font-weight: 800; color: #38BDF8; letter-spacing: 0.05em; }}
  .float-card .fc-txt {{ font-size: 32px; font-weight: 800; color: #fff; margin-top: 10px; line-height: 1.25; }}

  /* Scene 2: Workflow Terminal + Animated Pipeline */
  .term {{
    margin-top: 32px; background: #0A1628; border-radius: 28px; padding: 36px 34px;
    box-shadow: 0 24px 48px rgba(11,19,43,0.28); border: 2px solid #1E293B;
  }}
  .term-dots {{ display: flex; gap: 10px; margin-bottom: 22px; align-items: center; }}
  .td {{ width: 14px; height: 14px; border-radius: 999px; }}
  .code-line {{
    font-family: 'Cascadia Mono', 'Consolas', monospace;
    font-size: 32px; font-weight: 700; padding: 18px 20px; border-radius: 16px;
    color: #94A3B8; margin-bottom: 12px; border: 2px solid transparent;
  }}
  .code-line.on {{
    background: rgba(249,115,22,0.18); border-color: #F97316; color: #FFFFFF;
  }}
  .flow-col {{
    margin-top: 32px; display: flex; flex-direction: column; gap: 22px; flex: 1; justify-content: center;
  }}
  .flow-step {{
    display: flex; align-items: center; gap: 22px; padding: 28px 28px; border-radius: 24px;
    background: #FFFFFF; border: 2.5px solid #E2E8F0; opacity: 0.35;
  }}
  .flow-step.on {{
    opacity: 1; border-color: #F97316; box-shadow: 0 12px 28px rgba(249,115,22,0.18);
  }}
  .flow-num {{
    width: 60px; height: 60px; border-radius: 18px; background: #0B132B; color: #fff;
    display: flex; align-items: center; justify-content: center; font-size: 28px; font-weight: 900; flex-shrink: 0;
  }}
  .flow-step.on .flow-num {{ background: #F97316; }}
  .flow-t {{ font-size: 33px; font-weight: 900; color: #0B132B; }}
  .flow-d {{ font-size: 25px; font-weight: 600; color: #475569; margin-top: 4px; }}

  /* Scene 3: 2x2 Bento Grid */
  .bento {{
    margin-top: 42px; display: grid; grid-template-columns: 1fr 1fr; gap: 26px;
    flex: 1; align-content: center;
  }}
  .bcard {{
    background: #141418; border: 2.5px solid #27272A; border-radius: 30px;
    padding: 46px 32px; display: flex; flex-direction: column; justify-content: center; gap: 22px;
    min-height: 440px; opacity: 0.15; transform: scale(0.92);
  }}
  .bcard.on {{
    opacity: 1; transform: scale(1); border-color: #A3E635;
    box-shadow: 0 0 34px rgba(163,230,53,0.16);
  }}
  .b-badge {{
    width: 74px; height: 74px; border-radius: 22px; background: #A3E635; color: #09090B;
    display: flex; align-items: center; justify-content: center; font-size: 30px; font-weight: 900;
  }}
  .b-title {{ font-size: 40px; font-weight: 900; color: #FFFFFF; line-height: 1.12; }}
  .b-desc {{ font-size: 27px; font-weight: 600; color: #A1A1AA; margin-top: 12px; line-height: 1.32; }}

  /* Scene 4: CTA + Stacked Centres + Website */
  .cta-grid {{
    display: flex; gap: 20px; align-items: flex-end; justify-content: space-between; flex: 1; margin-top: 18px;
  }}
  .pill-col {{
    width: 540px; flex-shrink: 0; display: flex; flex-direction: column; gap: 20px; padding-bottom: 24px; z-index: 4;
  }}
  .feat-pill {{
    background: rgba(6,78,59,0.88); border: 2px solid #2DD4BF; border-radius: 22px;
    padding: 24px 26px; font-size: 28px; font-weight: 800; color: #F0FDFA;
  }}
  .cta-cutout {{
    flex: 1; display: flex; justify-content: flex-end; align-items: flex-end; overflow: hidden; z-index: 2;
  }}
  .cta-cutout img {{ max-height: 820px; max-width: 420px; width: auto; object-fit: contain; filter: drop-shadow(0 20px 36px rgba(0,0,0,0.45)); }}
  .footer-stack {{
    display: flex; flex-direction: column; gap: 12px; margin-top: 12px; z-index: 4;
  }}
  .f-centres {{
    width: 100%; text-align: center; padding: 16px 22px; border-radius: 999px;
    background: rgba(15,23,42,0.88); border: 2px solid #2DD4BF;
    font-size: 23px; font-weight: 800; letter-spacing: 0.04em; color: #E2E8F0;
  }}
  .f-cta {{
    width: 100%; text-align: center; padding: 22px; border-radius: 999px;
    background: #6EE7B7; color: #052E16;
    font-size: 32px; font-weight: 900; letter-spacing: 0.02em;
    box-shadow: 0 14px 34px rgba(110,231,183,0.34);
  }}

  /* Segmented bottom progress bar */
  .seg-bars {{
    position: absolute; left: 32px; right: 32px; bottom: 14px; z-index: 10;
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px;
  }}
  .seg {{ height: 7px; border-radius: 999px; background: rgba(255,255,255,0.26); overflow: hidden; }}
  .seg-fill {{ height: 100%; width: 0%; background: #A3E635; }}
  .kcap-wrap {{
    position: absolute; left: 40px; right: 40px; bottom: 44px; z-index: 9;
    display: none; justify-content: center; pointer-events: none;
  }}
  .kcap-wrap.cta-pos {{ bottom: 205px; }}
  .kcap-pill {{
    background: rgba(11,19,43,0.92); border: 2px solid #A3E635; color: #FFFFFF;
    border-radius: 22px; padding: 14px 28px; font-size: 42px; font-weight: 900;
    box-shadow: 0 12px 30px rgba(0,0,0,0.45); text-align: center;
  }}
  .kcap-hi {{ color: #BEF264; }}
</style>
</head>
<body>
  <div id="stage"></div>
  <div class="kcap-wrap" id="kcapWrap"><div class="kcap-pill" id="kcapPill"></div></div>
  <div class="seg-bars" id="segBars"></div>

<script>
const SCENES = {scenes_json};
const FOOTER = {footer_json};
const DURATION = {duration:.4f};
const STARTS = {starts_json};
const DURS = {durs_json};
const WORDS = {words_json};
const LOGO_DARK = {json.dumps(logo_dark)};
const LOGO_LIGHT = {json.dumps(logo_light)};
const CUTOUT_1 = {json.dumps(cutout_1)};
const CUTOUT_2 = {json.dumps(cutout_2)};

const stage = document.getElementById('stage');
const segBars = document.getElementById('segBars');

function esc(s) {{ return String(s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;'); }}

SCENES.forEach((sc, idx) => {{
  const seg = document.createElement('div');
  seg.className = 'seg';
  seg.innerHTML = `<div class="seg-fill" id="sf_${{idx}}"></div>`;
  segBars.appendChild(seg);

  const div = document.createElement('div');
  const theme = sc.theme || ['cobalt','cream','obsidian','emerald'][idx % 4];
  div.className = `scene theme-${{theme}}`;
  div.id = `sc_${{idx}}`;
  const logoSrc = (theme === 'cream') ? LOGO_LIGHT : LOGO_DARK;
  const logoHtml = logoSrc ? `<div class="logo-single"><img src="${{logoSrc}}" alt="Brand Logo" /></div>` : '';

  let bodyHtml = '';
  if (sc.kind === 'hook') {{
    bodyHtml = `
      <div class="big-title">${{esc(sc.line1)}}<br/><span class="hl-lime">${{esc(sc.highlight)}}</span></div>
      <div class="sub-pill">${{esc(sc.subline)}}</div>
      <div class="cutout-wrap">
        <div class="float-card" id="hookCard">
          <div class="fc-lbl">${{esc(sc.cardLabel || 'REAL AGENT WORKFLOW')}}</div>
          <div class="fc-txt">${{esc(sc.cardText)}}</div>
        </div>
        ${{CUTOUT_1 ? `<img id="cut1" src="${{CUTOUT_1}}" alt="" />` : ''}}
      </div>
    `;
  }} else if (sc.kind === 'workflow') {{
    const codeRows = (sc.codeLines || []).map((ln, i) => `<div class="code-line" id="cl_${{i}}">${{esc(ln)}}</div>`).join('');
    const stepsHtml = (sc.steps || []).map((st, i) => `
      <div class="flow-step" id="fs_${{i}}">
        <div class="flow-num">0${{i+1}}</div>
        <div><div class="flow-t">${{esc(st.title)}}</div><div class="flow-d">${{esc(st.note)}}</div></div>
      </div>`).join('');
    bodyHtml = `
      <div class="big-title" style="font-size:66px">${{esc(sc.line1)}} <span class="hl-orange">${{esc(sc.highlight)}}</span></div>
      <div class="term">
        <div class="term-dots"><span class="td" style="background:#ef4444"></span><span class="td" style="background:#f59e0b"></span><span class="td" style="background:#22c55e"></span><span style="color:#64748b;font-size:20px;font-weight:800;margin-left:8px;">agent_loop.py</span></div>
        ${{codeRows}}
      </div>
      <div class="flow-col">${{stepsHtml}}</div>
    `;
  }} else if (sc.kind === 'bento') {{
    const cardsHtml = (sc.items || []).slice(0, 4).map((it, i) => `
      <div class="bcard" id="bc_${{i}}">
        <div class="b-badge">0${{i+1}}</div>
        <div><div class="b-title">${{esc(it.title)}}</div><div class="b-desc">${{esc(it.desc)}}</div></div>
      </div>`).join('');
    bodyHtml = `
      <div class="big-title" style="font-size:70px">${{esc(sc.line1)}}<br/><span style="color:#A3E635">${{esc(sc.highlight)}}</span></div>
      <div class="bento">${{cardsHtml}}</div>
    `;
  }} else {{
    const pillsHtml = (sc.pills || []).map((p, i) => `<div class="feat-pill" id="fp_${{i}}">${{esc(p)}}</div>`).join('');
    bodyHtml = `
      <div class="big-title" style="font-size:72px">${{esc(sc.line1)}}<br/><span style="color:#6EE7B7">${{esc(sc.highlight)}}</span></div>
      <div class="cta-grid">
        <div class="pill-col">${{pillsHtml}}</div>
        ${{CUTOUT_2 ? `<div class="cta-cutout"><img id="cut2" src="${{CUTOUT_2}}" alt="" /></div>` : ''}}
      </div>
      <div class="footer-stack">
        ${{FOOTER[0] ? `<div class="f-centres">${{esc(FOOTER[0])}}</div>` : ''}}
        ${{FOOTER[1] ? `<div class="f-cta">${{esc(FOOTER[1])}}</div>` : ''}}
      </div>
    `;
  }}

  div.innerHTML = `
    <div class="hdr">
      <div class="kicker">${{esc(sc.kicker || '')}}</div>
      ${{logoHtml}}
    </div>
    ${{bodyHtml}}
  `;
  stage.appendChild(div);
}});

window.__setT = function(t) {{
  let idx = 0;
  for (let i = 0; i < STARTS.length; i++) {{
    if (t >= STARTS[i]) idx = i;
  }}
  const localT = Math.max(0, t - STARTS[idx]);
  const p = Math.max(0, Math.min(1, localT / Math.max(0.2, DURS[idx])));

  SCENES.forEach((_, i) => {{
    const el = document.getElementById(`sc_${{i}}`);
    el.classList.toggle('show', i === idx);
    const fill = document.getElementById(`sf_${{i}}`);
    fill.style.width = i < idx ? '100%' : (i === idx ? `${{(p * 100).toFixed(1)}}%` : '0%');
  }});

  if (idx === 0) {{
    const c1 = document.getElementById('cut1');
    if (c1) c1.style.transform = `translateY(${{Math.max(0, 1 - p * 3.5) * 45}}px) scale(${{(1.0 + 0.04 * p).toFixed(4)}})`;
    const hc = document.getElementById('hookCard');
    if (hc) hc.style.transform = `translateX(${{Math.max(0, 1 - p * 3.0) * -40}}px)`;
  }} else if (idx === 1) {{
    const step = Math.min(2, Math.floor(p * 3.2));
    [0, 1, 2].forEach(k => {{
      const cl = document.getElementById(`cl_${{k}}`);
      if (cl) cl.classList.toggle('on', k === step);
      const fs = document.getElementById(`fs_${{k}}`);
      if (fs) fs.classList.toggle('on', k <= step);
    }});
  }} else if (idx === 2) {{
    [0, 1, 2, 3].forEach(k => {{
      const bc = document.getElementById(`bc_${{k}}`);
      if (bc) bc.classList.toggle('on', p >= k * 0.18);
    }});
  }} else if (idx === 3) {{
    const c2 = document.getElementById('cut2');
    if (c2) c2.style.transform = `translateY(${{Math.max(0, 1 - p * 3.0) * 35}}px)`;
  }}

  const capWrap = document.getElementById('kcapWrap');
  const capPill = document.getElementById('kcapPill');
  if (WORDS.length) {{
    const wIdx = WORDS.findIndex(w => t >= w.s && t <= w.e + 0.22);
    if (wIdx >= 0) {{
      const startW = Math.floor(wIdx / 3) * 3;
      const chunk = WORDS.slice(startW, startW + 3);
      capWrap.style.display = 'flex';
      capWrap.classList.toggle('cta-pos', idx === SCENES.length - 1 && FOOTER.length > 0);
      capPill.innerHTML = chunk.map(w => {{
        const hi = /\\d/.test(w.w) || /^(ai|python|api|apis|agent|agents|tools|surat)$/i.test(w.w.replace(/[^a-z0-9]/gi, ''));
        const safe = w.w.replace(/</g, '&lt;');
        return hi ? `<span class="kcap-hi">${{safe}}</span>` : safe;
      }}).join(' ');
    }} else {{
      capWrap.style.display = 'none';
    }}
  }}
}};
</script>
</body>
</html>"""


def _render_stage_html(spec: dict, duration: float, width: int, height: int, standalone: bool, words: list[dict]) -> str:
    """Returns a deterministic HTML5/SVG animated explainer page controlled via window.__setT(t)."""
    logo_uri = _logo_data_uri(spec.get("logoPath"))
    logo_transparent = bool(spec.get("logoTransparent"))
    footer_lines = [str(x) for x in (spec.get("footerLines") or []) if str(x).strip()]
    spec_json = json.dumps(spec, ensure_ascii=False).replace("</", "<\\/")
    words_json = json.dumps(words, ensure_ascii=False).replace("</", "<\\/")
    is_landscape = width > height

    # In Trend Reel clip mode (9:16 + standalone=False), compose.py renders news cards at y>=1020 and captions at y=1620.
    # In standalone mode, keep room cleanly at the bottom for captions + optional stacked brand footer.
    stage_max_h = 840 if (not standalone and not is_landscape) else (height - (340 if footer_lines else 210))
    badge = html.escape(str(spec.get("badge") or "NERDIT · EXPLAINER"))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{
    width: {width}px; height: {height}px; overflow: hidden;
    font-family: 'Segoe UI', 'Inter', system-ui, sans-serif;
    background: #061826;
    color: #f8fafc;
    position: relative;
  }}
  .bg-grid {{
    position: absolute; inset: 0;
    background-image:
      radial-gradient(circle at 18% 18%, rgba(14,116,144,0.34), transparent 45%),
      radial-gradient(circle at 82% 28%, rgba(249,115,22,0.22), transparent 44%),
      linear-gradient(to right, rgba(148,163,184,0.06) 1px, transparent 1px),
      linear-gradient(to bottom, rgba(148,163,184,0.06) 1px, transparent 1px);
    background-size: 100% 100%, 100% 100%, 54px 54px, 54px 54px;
  }}
  .orb {{
    position: absolute; border-radius: 9999px; filter: blur(44px); opacity: 0.28;
    background: #14b8a6; width: 320px; height: 320px; top: 80px; left: -60px;
  }}
  .orb2 {{
    position: absolute; border-radius: 9999px; filter: blur(50px); opacity: 0.22;
    background: #f97316; width: 280px; height: 280px; top: 440px; right: -40px;
  }}
  .frame {{
    position: relative; z-index: 2;
    width: 100%; height: {stage_max_h}px;
    padding: { '34px 48px' if is_landscape else '48px 54px 20px' };
    display: flex; flex-direction: column; gap: { '20px' if is_landscape else '26px' };
  }}
  .topbar {{
    display: flex; align-items: center; justify-content: space-between;
  }}
  .badge-pill {{
    display: inline-flex; align-items: center; gap: 12px;
    background: rgba(14,116,144,0.26); border: 1.5px solid rgba(45,212,191,0.45);
    color: #5eead4; border-radius: 9999px;
    padding: 10px 22px; font-size: { '22px' if is_landscape else '26px' };
    font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase;
  }}
  .dot {{
    width: 12px; height: 12px; border-radius: 9999px; background: #f97316;
    box-shadow: 0 0 12px #f97316;
  }}
  .logo-box {{
    background: {'transparent' if logo_transparent else 'rgba(255,255,255,0.95)'};
    padding: {'0' if logo_transparent else '8px 18px'}; border-radius: 14px;
    display: flex; align-items: center;
  }}
  .logo-box img {{ height: { '38px' if is_landscape else '48px' }; width: auto; display: block; }}
  .progress-track {{
    width: 100%; height: 6px; border-radius: 999px; background: rgba(255,255,255,0.12); overflow: hidden;
  }}
  .progress-fill {{
    height: 100%; width: 0%; border-radius: 999px;
    background: linear-gradient(90deg, #14b8a6, #f97316);
  }}
  .stage {{
    flex: 1; display: grid;
    grid-template-columns: { '1.05fr 1fr' if is_landscape else '1fr' };
    gap: 24px; align-items: stretch;
  }}
  .card {{
    background: rgba(10,34,57,0.84);
    border: 1.5px solid rgba(56,189,248,0.24);
    border-radius: 28px;
    padding: { '26px 28px' if is_landscape else '28px 34px' };
    box-shadow: 0 18px 46px rgba(2,6,23,0.45);
    display: flex; flex-direction: column; justify-content: center; gap: { '16px' if is_landscape else '22px' };
  }}
  .headline {{
    font-size: { '34px' if is_landscape else '42px' };
    line-height: 1.18; font-weight: 800; color: #ffffff;
  }}
  .metric-row {{
    display: flex; align-items: center; gap: 22px; margin-top: 14px;
    background: rgba(15,23,42,0.68); border: 1px solid rgba(249,115,22,0.38);
    border-radius: 22px; padding: 16px 22px;
  }}
  .metric-val {{
    font-size: { '46px' if is_landscape else '58px' }; font-weight: 900; color: #fb923c;
    letter-spacing: -0.02em; line-height: 1;
  }}
  .metric-lbl {{
    font-size: { '21px' if is_landscape else '24px' }; color: #cbd5e1; font-weight: 600;
  }}
  .nodes {{
    display: flex; flex-direction: column; gap: 12px;
  }}
  .node {{
    display: flex; align-items: center; gap: 16px;
    padding: 14px 18px; border-radius: 20px;
    background: rgba(15,23,42,0.62); border: 1.5px solid rgba(148,163,184,0.2);
    opacity: 0.25; transform: translateY(14px) scale(0.98);
  }}
  .node.active {{
    border-color: #2dd4bf; background: rgba(13,148,136,0.22);
    box-shadow: 0 0 24px rgba(45,212,191,0.22);
  }}
  .node-tag {{
    min-width: 112px; text-align: center;
    font-size: 18px; font-weight: 800; letter-spacing: 0.04em;
    background: #0e7490; color: #fff; border-radius: 12px; padding: 8px 10px;
  }}
  .node.active .node-tag {{ background: #f97316; }}
  .node-title {{ font-size: { '22px' if is_landscape else '26px' }; font-weight: 800; color: #f8fafc; }}
  .node-note {{ font-size: { '18px' if is_landscape else '21px' }; color: #94a3b8; margin-top: 2px; }}
  .bars {{
    display: flex; flex-direction: column; gap: 12px; margin-top: 10px;
  }}
  .bar-lbl {{ display: flex; justify-content: space-between; font-size: 20px; font-weight: 700; color: #e2e8f0; margin-bottom: 6px; }}
  .bar-track {{ height: 14px; border-radius: 999px; background: rgba(255,255,255,0.12); overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; background: linear-gradient(90deg, #2dd4bf, #38bdf8); width: 0%; }}
  .caption-bar {{
    position: absolute; left: 48px; right: 48px; bottom: { '210px' if footer_lines else '52px' }; z-index: 4;
    display: {'flex' if standalone else 'none'}; justify-content: center;
  }}
  .caption-pill {{
    background: rgba(255,255,255,0.95); color: #0B1F3A; border-radius: 26px;
    padding: 16px 32px; font-size: { '38px' if is_landscape else '54px' }; font-weight: 800;
    box-shadow: 0 12px 32px rgba(2,6,23,0.45);
  }}
  .cap-hi {{ color: #f97316; }}
  .footer-bar {{
    position: absolute; left: 54px; right: 54px; bottom: 38px; z-index: 3;
    display: flex; flex-direction: column; align-items: center; gap: 10px;
  }}
  .footer-pill {{
    width: 100%; text-align: center; border-radius: 18px; padding: 12px 20px;
    font-size: 22px; font-weight: 800; letter-spacing: 0.04em;
    background: rgba(10,34,57,0.92); border: 1.5px solid rgba(45,212,191,0.35); color: #cbd5e1;
  }}
  .footer-cta {{
    width: 100%; text-align: center; border-radius: 18px; padding: 14px 20px;
    font-size: 28px; font-weight: 900; letter-spacing: 0.02em;
    background: linear-gradient(90deg, #0d9488, #0e7490); color: #ffffff;
    box-shadow: 0 10px 26px rgba(13,148,136,0.35);
  }}
</style>
</head>
<body>
  <div class="bg-grid"></div>
  <div class="orb" id="orb1"></div>
  <div class="orb2" id="orb2"></div>
  <div class="frame">
    <div class="topbar">
      <div class="badge-pill"><span class="dot"></span><span>{badge}</span></div>
      {f'<div class="logo-box" id="topLogo"><img src="{logo_uri}" alt="NerdIT" /></div>' if logo_uri else ''}
    </div>
    <div class="progress-track"><div class="progress-fill" id="prog"></div></div>
    <div class="stage">
      <div class="card" id="heroCard">
        <div class="headline" id="headlineEl"></div>
        <div class="metric-row" id="metricRow">
          <div>
            <div class="metric-val" id="metricVal">0</div>
            <div class="metric-lbl" id="metricLbl"></div>
          </div>
          <svg width="110" height="110" viewBox="0 0 110 110" style="margin-left:auto;flex-shrink:0">
            <circle cx="55" cy="55" r="44" stroke="rgba(255,255,255,0.14)" stroke-width="10" fill="none"/>
            <circle id="ring" cx="55" cy="55" r="44" stroke="#2dd4bf" stroke-width="10" stroke-linecap="round"
              fill="none" stroke-dasharray="276.46" stroke-dashoffset="276.46" transform="rotate(-90 55 55)"/>
          </svg>
        </div>
        <div class="bars" id="barsWrap"></div>
      </div>
      <div class="card">
        <div style="font-size:20px;font-weight:800;letter-spacing:0.06em;color:#5eead4;text-transform:uppercase;margin-bottom:10px;">
          Animated Breakdown
        </div>
        <div class="nodes" id="nodesWrap"></div>
      </div>
    </div>
  </div>
  <div class="caption-bar" id="capBar"><div class="caption-pill" id="capPill"></div></div>
  {''.join([f'<div class="footer-bar"><div class="footer-pill">{html.escape(footer_lines[0])}</div>' + (f'<div class="footer-cta">{html.escape(footer_lines[1])}</div>' if len(footer_lines) > 1 else '') + '</div>']) if footer_lines else ''}

<script>
const SPEC = {spec_json};
const WORDS = {words_json};
const DURATION = {duration:.4f};

document.getElementById('headlineEl').textContent = SPEC.headline || '';
document.getElementById('metricLbl').textContent = (SPEC.metric && SPEC.metric.label) || '';

const stages = Array.isArray(SPEC.stages) ? SPEC.stages.slice(0, 3) : [];
const nodesWrap = document.getElementById('nodesWrap');
stages.forEach((st, idx) => {{
  const el = document.createElement('div');
  el.className = 'node';
  el.id = 'node_' + idx;
  el.innerHTML = `<div class="node-tag">${{(st.tag || ('STEP ' + (idx+1))).replace(/</g,'&lt;')}}</div>
    <div><div class="node-title">${{(st.title || '').replace(/</g,'&lt;')}}</div>
    <div class="node-note">${{(st.note || '').replace(/</g,'&lt;')}}</div></div>`;
  nodesWrap.appendChild(el);
}});

const bars = Array.isArray(SPEC.bars) ? SPEC.bars.slice(0, 2) : [];
const barsWrap = document.getElementById('barsWrap');
const maxBar = Math.max(1, ...bars.map(b => Number(b.value) || 0));
bars.forEach((b, idx) => {{
  const row = document.createElement('div');
  row.innerHTML = `<div class="bar-lbl"><span>${{(b.label || '').replace(/</g,'&lt;')}}</span>
    <span>${{(b.display || b.value || '').toString().replace(/</g,'&lt;')}}</span></div>
    <div class="bar-track"><div class="bar-fill" id="bar_${{idx}}"></div></div>`;
  barsWrap.appendChild(row);
}});

function easeOut(x) {{
  const c = Math.max(0, Math.min(1, x));
  return 1 - Math.pow(1 - c, 3);
}}

function formatMetric(rawTarget, p) {{
  const s = String(rawTarget || '0');
  const m = s.match(/^([\\d,]+)(.*)$/);
  if (!m) return s;
  const target = parseInt(m[1].replace(/,/g, ''), 10);
  if (!Number.isFinite(target)) return s;
  const cur = Math.round(target * easeOut(p));
  return cur.toLocaleString('en-US') + (m[2] || '');
}}

window.__setT = function(t) {{
  const pct = Math.max(0, Math.min(1, t / Math.max(0.1, DURATION)));
  document.getElementById('prog').style.width = (pct * 100).toFixed(2) + '%';

  // Gentle ambient orb drift
  document.getElementById('orb1').style.transform = `translate(${{Math.sin(t * 0.9) * 28}}px, ${{Math.cos(t * 0.7) * 22}}px)`;
  document.getElementById('orb2').style.transform = `translate(${{Math.cos(t * 0.8) * 24}}px, ${{Math.sin(t * 0.6) * 24}}px)`;

  // Hide top logo during end-card window in compose mode so the brand logo appears strictly once per frame
  const topLogo = document.getElementById('topLogo');
  if (topLogo && !{'true' if standalone else 'false'}) {{
    topLogo.style.opacity = (t >= Math.max(0.5, DURATION - 4.8)) ? '0' : '1';
  }}

  // Metric counter & SVG progress ring (completes by 22% of timeline)
  const mp = easeOut(pct / 0.22);
  document.getElementById('metricVal').textContent = formatMetric((SPEC.metric && SPEC.metric.value) || '0', mp);
  document.getElementById('ring').style.strokeDashoffset = (276.46 * (1 - mp * 0.86)).toFixed(2);

  // Comparison bars (grow smoothly from 20% to 55%)
  const bp = easeOut((pct - 0.18) / 0.35);
  bars.forEach((b, idx) => {{
    const el = document.getElementById('bar_' + idx);
    if (el) el.style.width = ((Number(b.value) / maxBar) * 100 * bp).toFixed(2) + '%';
  }});

  // Sequential 3-node reveal & active spotlight
  const windows = [[0.06, 0.36], [0.34, 0.70], [0.68, 1.0]];
  stages.forEach((_, idx) => {{
    const el = document.getElementById('node_' + idx);
    if (!el) return;
    const appear = easeOut((pct - windows[idx][0] + 0.04) / 0.14);
    el.style.opacity = (0.22 + 0.78 * appear).toFixed(3);
    el.style.transform = `translateY(${{(1 - appear) * 14}}px) scale(${{0.97 + 0.03 * appear}})`;
    const isAct = pct >= windows[idx][0] && pct <= windows[idx][1];
    el.classList.toggle('active', isAct);
  }});

  // Standalone bottom word captions (3 words max per window)
  if ({'true' if standalone else 'false'} && WORDS.length) {{
    const curIdx = WORDS.findIndex(w => t >= w.s && t <= w.e + 0.25);
    const bar = document.getElementById('capBar');
    const pill = document.getElementById('capPill');
    if (curIdx >= 0) {{
      const startIdx = Math.floor(curIdx / 3) * 3;
      const chunk = WORDS.slice(startIdx, startIdx + 3);
      bar.style.display = 'flex';
      pill.innerHTML = chunk.map(w => {{
        const hi = /\\d/.test(w.w) || /^(ai|nerdit|free|skills)$/i.test(w.w.replace(/[^a-z0-9]/gi, ''));
        const safe = w.w.replace(/</g, '&lt;');
        return hi ? `<span class="cap-hi">${{safe}}</span>` : safe;
      }}).join(' ');
    }} else {{
      bar.style.display = 'none';
    }}
  }}
}};
</script>
</body>
</html>"""


def _launch_browser(pw):
    """Launches system Chrome, Edge, or cached Chromium without requiring Playwright re-download."""
    import glob
    for ch in ("chrome", "msedge", None):
        try:
            return pw.chromium.launch(headless=True, channel=ch) if ch else pw.chromium.launch(headless=True)
        except Exception:
            continue
    root = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or (Path.home() / "AppData" / "Local" / "ms-playwright"))
    for pattern in ("chromium-*/chrome-win*/chrome.exe", "chromium_headless_shell-*/chrome-win*/chrome-headless-shell.exe"):
        hits = sorted(glob.glob(str(root / pattern)))
        if hits:
            return pw.chromium.launch(headless=True, executable_path=hits[-1])
    return pw.chromium.launch(headless=True)


def render_animated_explainer(
    spec: dict,
    out_mp4: Path,
    cover_png: Path | None = None,
    aspect: str = "9:16",
    voice: str | None = None,
    standalone: bool = False,
    legacy_voice: bool = False,
    lead_in: float = LEAD_IN_SECONDS,
    trail_seconds: float = TRAIL_SECONDS,
    write_transcript_path: Path | None = None,
) -> dict:
    """Renders an animated HTML5/SVG explainer video (kinetic Reel or narrated lesson clip) cleanly to MP4."""
    has_scenes = bool(spec.get("scenes"))
    # Always include spoken voiceover narration by default so Reels actively explain their topic.
    audio_mode = str(spec.get("audioMode") or "voice").lower()
    narration = str(spec.get("narration") or "").strip()
    if audio_mode == "voice" and not has_scenes and not narration:
        raise ValueError("explainer spec must include narration text when audioMode is 'voice'")
    # Owner rule: a Reel speaks English, a lesson clip reads Devanagari `say` lines; English-only screen in both.
    voice = voice or voice_rule.default_voice(aspect)
    if not legacy_voice:
        problems = voice_rule.check_spec(spec, voice, reel=voice_rule.is_reel(aspect))
        if problems:
            raise ValueError("voice and screen rule (owner; see voice_rule.py):\n- " + "\n- ".join(problems))

    def spoken_and_caption(say, english: str) -> tuple[str, str | None]:
        say = "" if legacy_voice else str(say or "").strip()
        return (say, english) if say and say != english else (english, None)

    voices_used: set[str] = set()
    width, height = _aspect_dims(aspect)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="nerdit-anim-") as tmp:
        tmp_dir = Path(tmp)
        voice_mp3 = tmp_dir / "voice.mp3"
        mixed_wav = tmp_dir / "mixed.wav"
        html_path = tmp_dir / "stage.html"

        scene_starts: list[float] | None = None
        scene_durations: list[float] | None = None
        if audio_mode == "music":
            words = []
            total_seconds = float(spec.get("durationSeconds") or 16.0)
            _build_music_audio(total_seconds, mixed_wav, spec.get("musicPath"))
        elif has_scenes:
            scenes = list(spec.get("scenes") or [])
            words = []
            scene_clips: list[tuple[Path, float]] = []
            scene_starts = []
            scene_durations = []
            cursor = 0.25
            for idx, sc in enumerate(scenes):
                sc_text = _auto_scene_narration(sc, spec)
                sc_mp3 = tmp_dir / f"scene_{idx}.mp3"
                spoken, caption = spoken_and_caption(sc.get("say"), sc_text)
                sc_words, sc_speech, used = asyncio.run(_tts_with_word_timings(spoken, sc_mp3, voice, caption))
                voices_used.add(used)
                sc_start = cursor
                sc_dur = max(3.6, sc_speech + 0.55)
                scene_starts.append(round(sc_start, 3))
                scene_durations.append(round(sc_dur, 3))
                scene_clips.append((sc_mp3, sc_start))
                for w in sc_words:
                    words.append({"w": w["w"], "s": round(w["s"] + sc_start, 3), "e": round(w["e"] + sc_start, 3)})
                cursor += sc_dur
            total_seconds = round(cursor + 0.45, 3)
            _build_scenes_voice_music_audio(scene_clips, total_seconds, mixed_wav, spec.get("musicPath"))
        else:
            spoken, caption = spoken_and_caption(spec.get("say"), narration)
            words_raw, speech_dur, used = asyncio.run(_tts_with_word_timings(spoken, voice_mp3, voice, caption))
            voices_used.add(used)
            words = [{"w": w["w"], "s": round(w["s"] + lead_in, 3), "e": round(w["e"] + lead_in, 3)} for w in words_raw]
            total_seconds = max(12.0, lead_in + speech_dur + trail_seconds)
            _build_mixed_audio(voice_mp3, total_seconds, mixed_wav, lead_in)

        html_src = (
            _render_kinetic_reel_html(spec, total_seconds, width, height, scene_starts=scene_starts, scene_durations=scene_durations, words=words)
            if has_scenes
            else _render_stage_html(spec, total_seconds, width, height, standalone, words)
        )
        html_path.write_text(html_src, encoding="utf-8")

        total_frames = int(round(total_seconds * FPS))
        cover_frame_idx = min(total_frames - 1, max(1, int(round(2.0 * FPS if has_scenes else total_frames * 0.56))))

        ff_cmd = [
            FF,
            "-y",
            "-loglevel",
            "error",
            "-f",
            "image2pipe",
            "-vcodec",
            "mjpeg",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-i",
            str(mixed_wav),
            "-vf",
            "scale=out_range=tv,format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-colorspace",
            "bt709",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        proc = subprocess.Popen(ff_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert proc.stdin is not None

        try:
            with sync_playwright() as p:
                browser = _launch_browser(p)
                page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
                page.goto(html_path.as_uri(), wait_until="load")
                page.wait_for_timeout(150)
                for idx in range(total_frames):
                    t = idx / FPS
                    page.evaluate(f"window.__setT({t:.4f})")
                    if cover_png and idx == cover_frame_idx:
                        Path(cover_png).parent.mkdir(parents=True, exist_ok=True)
                        Path(cover_png).write_bytes(page.screenshot(type="png"))
                    proc.stdin.write(page.screenshot(type="jpeg", quality=92))
                browser.close()
        finally:
            proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg encode failed (exit {rc}): {stderr}")

        if write_transcript_path:
            Path(write_transcript_path).write_text(json.dumps(words, indent=1), encoding="utf-8")

    return {
        "ok": True,
        "video": str(out_mp4),
        "cover": str(cover_png) if cover_png else "",
        "duration": round(total_seconds, 2),
        "words": len(words),
        "aspect": aspect,
        "voices": sorted(voices_used),
        "fallbackVoice": any(not v.startswith(("hi-IN-Chirp3", "en-IN-Chirp3")) for v in voices_used),
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Render animated explainer MP4 for Trend Reels or Course Lessons.")
    ap.add_argument("--run", help="Trend Reel run folder (reads script.json, outputs clips/clip1.mp4 + reel-cover.png)")
    ap.add_argument("--explainer", help="Standalone explainer JSON file (for course lessons or custom topics)")
    ap.add_argument("--out", help="Output MP4 path (when using --explainer)")
    ap.add_argument("--cover", help="Optional cover PNG output path")
    ap.add_argument("--aspect", choices=("9:16", "16:9"), default="9:16")
    ap.add_argument("--voice", default=None,
                    help=f"9:16 Reel: {voice_rule.REEL_VOICE} (Shaurya Creation: {voice_rule.SHAURYA_REEL_VOICE}); "
                         f"16:9 lesson clip: {voice_rule.LESSON_VOICE}")
    ap.add_argument("--legacy-voice", action="store_true",
                    help="remake a clip made before the voice rule with its old voice and English narration")
    ap.add_argument("--standalone", action="store_true", help="Render captions & full canvas (lesson explainers)")
    ap.add_argument("--write-transcript", action="store_true", help="Write TTS word timings to <run>/transcript.json")
    args = ap.parse_args(argv)

    if args.run:
        run_dir = Path(args.run)
        spec = build_explainer_spec_from_run(run_dir)
        out_mp4 = run_dir / "clips" / "clip1.mp4"
        cover_png = Path(args.cover) if args.cover else (run_dir / "reel-cover.png")
        tx_path = (run_dir / "transcript.json") if args.write_transcript else None
        res = render_animated_explainer(
            spec,
            out_mp4=out_mp4,
            cover_png=cover_png,
            aspect=args.aspect,
            voice=args.voice or RUN_VOICE,
            standalone=args.standalone,
            legacy_voice=True,   # trend reels keep their English line (see SKILL.md)
            write_transcript_path=tx_path,
        )
        print(json.dumps(res, indent=1))
        return 0

    if args.explainer and args.out:
        spec = json.loads(Path(args.explainer).read_text(encoding="utf-8"))
        out_mp4 = Path(args.out)
        cover_png = Path(args.cover) if args.cover else out_mp4.with_suffix(".png")
        res = render_animated_explainer(
            spec,
            out_mp4=out_mp4,
            cover_png=cover_png,
            aspect=args.aspect,
            voice=args.voice,
            standalone=True,
            legacy_voice=args.legacy_voice,
        )
        print(json.dumps(res, indent=1))
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
