"""Animated explainer Reel & Lesson Video renderer (Playwright + Edge TTS + FFmpeg).

Replaces flaky/blocked Google Flow downloads for Trend Reels and lets any NERDIT course lesson
render a synchronized, stage-by-stage animated explainer MP4 (9:16 vertical Reel or 16:9 landscape
lesson clip) with zero external video-generation credits.

Modes:
  1) Trend Reel clip mode (feeds compose.py / transcript.py / trend_captions.py):
       python animated_reel.py --run <run_dir> [--voice en-IN-PrabhatNeural] [--write-transcript]
     Reads <run>/script.json (+ optional checked.json / explainer.json), writes:
       - <run>/clips/clip1.mp4   (1080x1920 animated top/hero explainer stage + narration + soft bed)
       - <run>/reel-cover.png    (1080x1920 crisp Peak-Beat-2 cover image)

  2) Standalone Lesson / Topic Explainer mode (self-contained with animated captions & end card):
       python animated_reel.py --explainer <explainer.json> --out <out.mp4> [--aspect 9:16|16:9] [--standalone]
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

FF = imageio_ffmpeg.get_ffmpeg_exe()
LOGO_PATH = Path(__file__).resolve().parents[2] / "nerdit-social-posts" / "assets" / "nerdit-logo.png"

DEFAULT_VOICE = "en-IN-PrabhatNeural"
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


async def _tts_with_word_timings(text: str, mp3_out: Path, voice: str) -> tuple[list[dict], float]:
    """Synthesizes speech via Edge TTS (with retry and offline SAPI fallback) and captures word offsets."""
    attempts = [(voice, "WordBoundary"), (voice, "SentenceBoundary"), ("en-IN-NeerjaNeural", "SentenceBoundary")]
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
                return (words or _approx_word_timings(text, dur)), dur
        except Exception:
            await asyncio.sleep(1.0)
            continue
    dur = _windows_sapi_tts(text, mp3_out)
    return _approx_word_timings(text, dur), dur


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
    voice: str = DEFAULT_VOICE,
    standalone: bool = False,
    lead_in: float = LEAD_IN_SECONDS,
    trail_seconds: float = TRAIL_SECONDS,
    write_transcript_path: Path | None = None,
) -> dict:
    """Renders an animated HTML5/SVG explainer video + TTS narration + cover PNG cleanly to MP4."""
    narration = str(spec.get("narration") or "").strip()
    if not narration:
        raise ValueError("explainer spec must include narration text")
    width, height = _aspect_dims(aspect)
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="nerdit-anim-") as tmp:
        tmp_dir = Path(tmp)
        voice_mp3 = tmp_dir / "voice.mp3"
        mixed_wav = tmp_dir / "mixed.wav"
        html_path = tmp_dir / "stage.html"

        words_raw, speech_dur = asyncio.run(_tts_with_word_timings(narration, voice_mp3, voice))
        words = [{"w": w["w"], "s": round(w["s"] + lead_in, 3), "e": round(w["e"] + lead_in, 3)} for w in words_raw]
        total_seconds = max(12.0, lead_in + speech_dur + trail_seconds)

        _build_mixed_audio(voice_mp3, total_seconds, mixed_wav, lead_in)
        html_path.write_text(
            _render_stage_html(spec, total_seconds, width, height, standalone, words),
            encoding="utf-8",
        )

        total_frames = int(round(total_seconds * FPS))
        cover_frame_idx = min(total_frames - 1, max(1, int(round(total_frames * 0.56))))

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
            "160k",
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
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Render animated explainer MP4 for Trend Reels or Course Lessons.")
    ap.add_argument("--run", help="Trend Reel run folder (reads script.json, outputs clips/clip1.mp4 + reel-cover.png)")
    ap.add_argument("--explainer", help="Standalone explainer JSON file (for course lessons or custom topics)")
    ap.add_argument("--out", help="Output MP4 path (when using --explainer)")
    ap.add_argument("--cover", help="Optional cover PNG output path")
    ap.add_argument("--aspect", choices=("9:16", "16:9"), default="9:16")
    ap.add_argument("--voice", default=DEFAULT_VOICE)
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
            voice=args.voice,
            standalone=args.standalone,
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
        )
        print(json.dumps(res, indent=1))
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
