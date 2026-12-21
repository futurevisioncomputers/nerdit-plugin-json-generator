"""Generate cached per-segment voiceover audio for a NERDIT walkthrough plan.

Usage:
  python voice_walkthrough.py --dir <workdir> [--engine edge|google] [--voice <name>] [--rate <rate>]

Outputs:
  <workdir>/audio/<segment-id>.wav        (48 kHz stereo PCM)
  <workdir>/audio/<segment-id>.key        (SHA-1 cache key)
  <workdir>/audio/manifest.json           (exact measured durations)
  <workdir>/out/captions.srt              (refreshed with real timestamps)

Keys: GOOGLE_TTS_API_KEY in environment only (never inside walkthrough.json).
"""
from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import walkthrough as wt  # noqa: E402


def get_ffmpeg() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        rate = w.getframerate() or 1
        return round(w.getnframes() / rate, 3)


def to_stereo_wav(ff: str, src: Path, dst: Path, sample_rate: int = 48000, pause_after: float = 0.0) -> None:
    cmd = [ff, "-y", "-loglevel", "error", "-i", str(src)]
    if pause_after and pause_after > 0:
        cmd += ["-af", f"apad=pad_dur={pause_after:.3f}"]
    cmd += ["-ar", str(sample_rate), "-ac", "2", "-c:a", "pcm_s16le", str(dst)]
    subprocess.run(cmd, check=True)


async def synth_edge(text: str, voice: str, rate: str, mp3_path: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate)
    await comm.save(str(mp3_path))


def synth_google(text: str, voice: str, rate: float, out_path: Path, api_key: str) -> None:
    lang = "-".join(voice.split("-")[:2]) if "-" in voice else "hi-IN"
    payload = {
        "input": {"text": text},
        "voice": {"languageCode": lang, "name": voice},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000, "speakingRate": rate},
    }
    req = urllib.request.Request(
        f"https://texttospeech.googleapis.com/v1/text:synthesize?key={api_key}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    out_path.write_bytes(base64.b64decode(body["audioContent"]))


def _parse_google_rate(rate_str: str) -> float:
    raw = str(rate_str or "1.0").strip()
    if raw.endswith("%"):
        try:
            return max(0.5, min(2.0, 1.0 + float(raw[:-1]) / 100.0))
        except ValueError:
            return 1.0
    try:
        return max(0.5, min(2.0, float(raw)))
    except ValueError:
        return 1.0


def cache_key(text: str, engine: str, voice: str, rate: str, sample_rate: int, pause_after: float) -> str:
    blob = json.dumps(
        {
            "text": text.strip(),
            "engine": engine,
            "voice": voice,
            "rate": rate,
            "sampleRate": sample_rate,
            "pauseAfter": round(float(pause_after or 0.0), 3),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()


def generate_voiceover(
    work_dir: Path,
    engine_override: str | None = None,
    voice_override: str | None = None,
    rate_override: str | None = None,
    only: set[str] | None = None,
) -> Path:
    errors, warnings, plan = wt.check_plan(work_dir, strict=False)
    for w in warnings:
        print(f"WARN: {w}")
    if errors or plan is None:
        for e in errors:
            print(f"ERROR: {e}")
        raise SystemExit(1)

    settings = plan.get("settings") or {}
    engine = engine_override or settings.get("voiceEngine") or "google"
    voice = voice_override or settings.get("voiceName") or wt.DEFAULT_GOOGLE_VOICE
    fallback_engine = settings.get("voiceFallbackEngine") or "edge"
    fallback_voice = settings.get("voiceFallbackName") or wt.DEFAULT_VOICES.get(plan.get("language", "hi"), "hi-IN-MadhurNeural")
    rate = rate_override or str(settings.get("voiceRate") or ("0.95" if engine == "google" else "+0%"))
    sample_rate = int(settings.get("sampleRate") or 48000)

    api_key = ""
    voice_note = f"primary: {engine}/{voice}"
    if engine == "google":
        api_key = os.environ.get("GOOGLE_TTS_API_KEY", "").strip()
        if not api_key:
            voice_note = f"fallback to {fallback_engine}/{fallback_voice}: GOOGLE_TTS_API_KEY missing"
            print(f"WARN: {voice_note}")
            engine = fallback_engine
            voice = fallback_voice
            rate = "+0%"

    ff = get_ffmpeg()
    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = audio_dir / "manifest.json"
    existing: dict[str, Any] = {}
    if manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8-sig")).get("clips") or {}
        except ValueError:
            existing = {}

    clips_meta: dict[str, Any] = {}
    for seg in wt.iter_segments(plan):
        sid = seg["id"]
        if only and sid not in only:
            if sid in existing:
                clips_meta[sid] = existing[sid]
            continue

        text = (seg.get("narration") or "").strip()
        pause = float(seg.get("pauseAfter", 0.3) or 0.0)
        key = cache_key(text, engine, voice, rate, sample_rate, pause)
        wav_path = audio_dir / f"{sid}.wav"
        key_path = audio_dir / f"{sid}.key"

        if wav_path.is_file() and key_path.is_file() and key_path.read_text(encoding="utf-8").strip() == key:
            dur = wav_duration(wav_path)
            used_engine, used_voice = engine, voice
            print(f"CACHE: {sid} ({dur:.2f}s)")
        else:
            used_engine, used_voice = engine, voice
            tmp_path = audio_dir / f"{sid}.tmp.{'mp3' if used_engine == 'edge' else 'wav'}"
            print(f"TTS [{used_engine}/{used_voice}]: {sid}")
            if used_engine == "google":
                try:
                    synth_google(text, used_voice, _parse_google_rate(rate), tmp_path, api_key)
                except Exception as exc:
                    voice_note = f"fallback to {fallback_engine}/{fallback_voice}: google tts error ({type(exc).__name__})"
                    print(f"WARN: {voice_note} on {sid}")
                    used_engine, used_voice = fallback_engine, fallback_voice
                    tmp_path = audio_dir / f"{sid}.tmp.mp3"
                    asyncio.run(synth_edge(text, used_voice, "+0%", tmp_path))
            elif used_engine == "edge":
                asyncio.run(synth_edge(text, used_voice, rate, tmp_path))
            else:
                raise SystemExit(f"ERROR: unsupported voice engine {used_engine!r}")
            to_stereo_wav(ff, tmp_path, wav_path, sample_rate=sample_rate, pause_after=pause)
            tmp_path.unlink(missing_ok=True)
            if used_engine == engine and used_voice == voice:
                key_path.write_text(key, encoding="utf-8")
            else:
                key_path.unlink(missing_ok=True)
            dur = wav_duration(wav_path)
            print(f"OK: {sid} -> {wav_path.name} ({dur:.2f}s)")

        clips_meta[sid] = {
            "file": f"audio/{wav_path.name}",
            "duration": dur,
            "pauseAfter": pause,
            "engine": used_engine,
            "voice": used_voice,
        }

    manifest = {
        "engine": engine,
        "voice": voice,
        "voiceNote": voice_note,
        "sampleRate": sample_rate,
        "clips": clips_meta,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    wt.export_deliverables(work_dir, plan, errors, warnings)
    print(f"OK: manifest written -> {manifest_path}")
    return manifest_path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate cached voiceover WAVs for a walkthrough plan")
    p.add_argument("--dir", required=True)
    p.add_argument("--engine", choices=("edge", "google"), default=None)
    p.add_argument("--voice", default=None)
    p.add_argument("--rate", default=None)
    p.add_argument("--only", default=None, help="Comma-separated segment IDs to regenerate")
    args = p.parse_args(argv)
    only = {x.strip() for x in args.only.split(",") if x.strip()} if args.only else None
    generate_voiceover(Path(args.dir).resolve(), args.engine, args.voice, args.rate, only)
    return 0


if __name__ == "__main__":
    sys.exit(main())
