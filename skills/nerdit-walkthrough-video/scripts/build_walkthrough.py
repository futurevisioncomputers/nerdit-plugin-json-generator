"""Assemble a polished, distraction-free NERDIT walkthrough video MP4.

Renders clean NerdIT-styled Intro, Requirements, Verification, and Conclusion cards,
overlays selective visual cues (highlight, circle, arrow, callout, zoom) and short
synchronized captions over REAL recordings or screenshots, mixes voiceover narration,
normalizes audio loudness (-16 LUFS, 48 kHz stereo AAC), and writes H.264 MP4.

Usage:
  python build_walkthrough.py --dir <workdir> --stills
  python build_walkthrough.py --dir <workdir> [--no-burn-captions] [--out <file.mp4>]
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import mimetypes
import subprocess
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PLUGIN_ROOT = HERE.parents[2]
LOGO_PATH = PLUGIN_ROOT / "skills" / "nerdit-social-posts" / "assets" / "nerdit-logo.png"

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import flowgraph as fg  # noqa: E402
import walkthrough as wt  # noqa: E402


def get_ffmpeg() -> str:
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def _find_chromium() -> str | None:
    import glob
    import os
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if Path(p.chromium.executable_path).is_file():
            return None
    root = Path(
        os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        or Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    )
    found = sorted(
        glob.glob(str(root / "chromium-*" / "chrome-win*" / "chrome.exe"))
        + glob.glob(str(root / "chromium-*" / "chrome-linux*" / "chrome"))
    )
    if not found:
        raise SystemExit("ERROR: no Chromium found — run `python -m playwright install chromium`")
    return found[-1]


def _data_uri(path: Path) -> str:
    if not path.is_file():
        return ""
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    b64 = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _logo_uri() -> str:
    return _data_uri(LOGO_PATH)


def _base_css(w: int, h: int) -> str:
    return f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ width: {w}px; height: {h}px; overflow: hidden; font-family: 'Segoe UI', Inter, Arial, sans-serif; }}
    body {{ background: #061D29; color: #F8FAFC; position: relative; }}
    .card {{
      width: 100%; height: 100%; padding: {int(h * 0.08)}px {int(w * 0.07)}px;
      display: flex; flex-direction: column; justify-content: center; gap: 22px;
      background: radial-gradient(circle at 85% 18%, rgba(20,184,166,0.22), transparent 45%),
                  linear-gradient(135deg, #061D29 0%, #0B2C3B 100%);
    }}
    .brand-row {{ position: absolute; top: {int(h * 0.05)}px; left: {int(w * 0.07)}px; right: {int(w * 0.07)}px; display: flex; justify-content: space-between; align-items: center; }}
    .brand-row img {{ height: {max(28, int(h * 0.055))}px; object-fit: contain; }}
    .pill {{ display: inline-block; padding: 7px 16px; border-radius: 999px; font-size: {max(14, int(h * 0.022))}px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; background: rgba(20,184,166,0.18); color: #5EEAD4; border: 1.5px solid rgba(94,234,212,0.45); }}
    h1 {{ font-size: {max(34, int(h * 0.068))}px; line-height: 1.12; font-weight: 800; color: #FFFFFF; max-width: 92%; }}
    .sub {{ font-size: {max(18, int(h * 0.032))}px; color: #CBD5E1; max-width: 82%; line-height: 1.4; }}
    ul.items {{ list-style: none; display: flex; flex-direction: column; gap: 12px; margin-top: 8px; max-width: 86%; }}
    ul.items li {{ font-size: {max(18, int(h * 0.03))}px; color: #E2E8F0; background: rgba(255,255,255,0.06); border: 1px solid rgba(255,255,255,0.12); border-left: 4px solid #14B8A6; padding: 12px 18px; border-radius: 10px; }}
    .caption-bar {{
      position: absolute; left: 50%; bottom: {max(18, int(h * 0.038))}px; transform: translateX(-50%);
      max-width: 86%; background: rgba(6,29,41,0.92); color: #FFFFFF;
      border: 1.5px solid rgba(94,234,212,0.45); border-radius: 12px;
      padding: 10px 22px; font-size: {max(16, int(h * 0.028))}px; font-weight: 600; text-align: center;
      box-shadow: 0 10px 28px rgba(0,0,0,0.4);
    }}
    .step-badge {{
      position: absolute; top: 18px; left: 22px; background: rgba(6,29,41,0.9);
      border: 1.5px solid #14B8A6; color: #FFFFFF; padding: 8px 16px; border-radius: 10px;
      font-size: {max(14, int(h * 0.024))}px; font-weight: 700; display: flex; gap: 10px; align-items: center;
    }}
    .step-badge span {{ color: #5EEAD4; text-transform: uppercase; letter-spacing: 0.06em; }}
    """


def render_card_html(plan: dict[str, Any], seg: dict[str, Any], w: int, h: int, burn_captions: bool) -> str:
    kind = seg["kind"]
    logo = _logo_uri()
    logo_html = f'<img src="{logo}" alt="NerdIT">' if logo else "<strong>NERDIT.IN</strong>"
    labels = {
        "intro": "INTRODUCTION",
        "requirements": "REQUIREMENTS",
        "verification": "VERIFICATION",
        "conclusion": "COMPLETE",
    }
    items = seg.get("bullets") or seg.get("items") or seg.get("recap") or []
    items_html = "".join(f"<li>{html.escape(str(item))}</li>" for item in items[:5])
    sub_text = ""
    if kind == "intro":
        sub_text = f"Software: {plan['software']}"
    elif kind == "verification":
        sub_text = seg.get("expectedResult", "")
    elif kind == "conclusion":
        sub_text = seg.get("nextStep", "")
    cap_html = ""
    if burn_captions and seg.get("caption"):
        cap_html = f'<div class="caption-bar">{html.escape(seg["caption"])}</div>'

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_base_css(w, h)}</style></head>
    <body>
      <div class="card">
        <div class="brand-row">{logo_html}<div class="pill">{labels.get(kind, kind.upper())}</div></div>
        <h1>{html.escape(str(seg.get('title') or plan['title']))}</h1>
        {f'<div class="sub">{html.escape(str(sub_text))}</div>' if sub_text else ''}
        {f'<ul class="items">{items_html}</ul>' if items_html else ''}
      </div>
      {cap_html}
    </body></html>"""


def _cue_svg(cue: dict[str, Any], w: int, h: int) -> str:
    ctype = cue.get("type")
    if ctype == "highlight":
        x, y = cue.get("x", 0.2) * w, cue.get("y", 0.2) * h
        cw, ch = cue.get("w", 0.2) * w, cue.get("h", 0.1) * h
        lbl = html.escape(str(cue.get("label") or ""))
        tag = (
            f'<rect x="{x}" y="{max(4, y - 30)}" width="{max(90, len(lbl) * 9 + 20)}" height="26" rx="6" fill="#061D29" stroke="#14B8A6" stroke-width="1.5"/>'
            f'<text x="{x + 10}" y="{max(22, y - 12)}" fill="#5EEAD4" font-size="14" font-weight="700" font-family="Segoe UI, Arial, sans-serif">{lbl}</text>'
            if lbl
            else ""
        )
        return (
            f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="8" '
            f'fill="rgba(20,184,166,0.12)" stroke="#14B8A6" stroke-width="4"/>{tag}'
        )
    if ctype == "circle":
        cx, cy = cue.get("x", 0.5) * w, cue.get("y", 0.5) * h
        r = cue.get("r", 0.05) * min(w, h)
        return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="rgba(20,184,166,0.14)" stroke="#14B8A6" stroke-width="4"/>'
    if ctype == "arrow":
        x1, y1 = cue.get("x", 0.3) * w, cue.get("y", 0.3) * h
        x2, y2 = cue.get("toX", 0.5) * w, cue.get("toY", 0.5) * h
        return (
            f'<defs><marker id="wtArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
            f'<path d="M 0 0 L 10 5 L 0 10 z" fill="#14B8A6"/></marker></defs>'
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#14B8A6" stroke-width="5" marker-end="url(#wtArrow)"/>'
        )
    if ctype == "callout":
        x, y = cue.get("x", 0.25) * w, cue.get("y", 0.2) * h
        txt = html.escape(str(cue.get("text") or ""))
        bw = max(140, len(txt) * 9 + 30)
        return (
            f'<rect x="{x}" y="{y}" width="{bw}" height="42" rx="10" fill="#061D29" stroke="#5EEAD4" stroke-width="2"/>'
            f'<text x="{x + 15}" y="{y + 27}" fill="#FFFFFF" font-size="17" font-weight="700" font-family="Segoe UI, Arial, sans-serif">{txt}</text>'
        )
    return ""


def render_overlay_html(
    seg: dict[str, Any],
    w: int,
    h: int,
    burn_captions: bool,
    bg_uri: str = "",
) -> str:
    cues = seg.get("visualCues") or []
    zoom = next((c for c in cues if c.get("type") == "zoom"), None)
    bg_style = "background: transparent;" if not bg_uri else "background: #0B1922;"
    img_style = f"width:{w}px;height:{h}px;object-fit:contain;display:block;"
    if zoom:
        zx = (zoom.get("x", 0.5) + zoom.get("w", 0.0) / 2) * 100
        zy = (zoom.get("y", 0.5) + zoom.get("h", 0.0) / 2) * 100
        scale = float(zoom.get("scale", 1.3))
        img_style += f"transform-origin:{zx:.1f}% {zy:.1f}%;transform:scale({scale:.2f});"

    svg_parts = "".join(_cue_svg(c, w, h) for c in cues if c.get("type") != "zoom")
    bg_tag = f'<img src="{bg_uri}" style="{img_style}">' if bg_uri else ""
    step_num = seg.get("stepNumber")
    badge = ""
    if step_num:
        badge = f'<div class="step-badge"><span>Step {step_num}</span>{html.escape(str(seg.get("title", "")))}</div>'
    cap_html = (
        f'<div class="caption-bar">{html.escape(str(seg.get("caption", "")))}</div>'
        if burn_captions and seg.get("caption")
        else ""
    )
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{_base_css(w, h)}
    body {{ {bg_style} }}
    svg.cues {{ position:absolute; inset:0; width:{w}px; height:{h}px; pointer-events:none; }}
    </style></head>
    <body>{bg_tag}<svg class="cues" viewBox="0 0 {w} {h}">{svg_parts}</svg>{badge}{cap_html}</body></html>"""


def _render_png(page: Any, markup: str, out_path: Path, transparent: bool = False) -> None:
    page.set_content(markup, wait_until="load")
    page.screenshot(path=str(out_path), omit_background=transparent)


def _encode_still_clip(
    ff: str,
    image_path: Path,
    audio_path: Path | None,
    duration: float,
    w: int,
    h: int,
    fps: int,
    sample_rate: int,
    out_mp4: Path,
) -> None:
    cmd = [ff, "-y", "-loglevel", "error", "-loop", "1", "-framerate", str(fps), "-i", str(image_path)]
    if audio_path and audio_path.is_file():
        cmd += ["-i", str(audio_path), "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate={sample_rate}", "-t", f"{duration:.3f}"]
    cmd += [
        "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(fps),
        "-c:a", "aac", "-b:a", "160k", "-ar", str(sample_rate), "-ac", "2",
        "-movflags", "+faststart", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def _encode_recording_clip(
    ff: str,
    recording_path: Path,
    overlay_png: Path,
    audio_path: Path | None,
    duration: float,
    trim_start: float,
    trim_end: float | None,
    w: int,
    h: int,
    fps: int,
    sample_rate: int,
    out_mp4: Path,
    zoom: dict[str, Any] | None = None,
) -> None:
    cmd = [ff, "-y", "-loglevel", "error"]
    if trim_start and trim_start > 0:
        cmd += ["-ss", f"{trim_start:.3f}"]
    cmd += ["-i", str(recording_path), "-i", str(overlay_png)]
    if audio_path and audio_path.is_file():
        cmd += ["-i", str(audio_path)]
    else:
        cmd += ["-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate={sample_rate}"]

    end_dur = duration
    if trim_end is not None and trim_end > trim_start:
        end_dur = min(duration, trim_end - trim_start) if audio_path else (trim_end - trim_start)

    base_chain = (
        f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,"
    )
    if zoom:
        scale = max(1.05, min(2.5, float(zoom.get("scale", 1.3))))
        cw = max(2, int(round(w / scale)) // 2 * 2)
        ch = max(2, int(round(h / scale)) // 2 * 2)
        cx = (float(zoom.get("x", 0.5)) + float(zoom.get("w", 0.0)) / 2.0) * w
        cy = (float(zoom.get("y", 0.5)) + float(zoom.get("h", 0.0)) / 2.0) * h
        ox = max(0, min(w - cw, int(round(cx - cw / 2))))
        oy = max(0, min(h - ch, int(round(cy - ch / 2))))
        base_chain += f"crop={cw}:{ch}:{ox}:{oy},scale={w}:{h},"
    fc = (
        f"{base_chain}fps={fps},setpts=PTS-STARTPTS[base];"
        f"[base][1:v]overlay=0:0,format=yuv420p[v]"
    )
    cmd += [
        "-filter_complex", fc,
        "-map", "[v]", "-map", "2:a",
        "-t", f"{end_dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(fps),
        "-c:a", "aac", "-b:a", "160k", "-ar", str(sample_rate), "-ac", "2",
        "-movflags", "+faststart", str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def build_walkthrough(
    work_dir: Path,
    stills_only: bool = False,
    burn_captions: bool = True,
    out_file: Path | None = None,
) -> Path:
    errors, warnings, plan = wt.check_plan(work_dir, strict=False)
    for w_msg in warnings:
        print(f"WARN: {w_msg}")
    if errors or plan is None:
        for e in errors:
            print(f"ERROR: {e}")
        raise SystemExit(1)

    settings = plan["settings"]
    w, h = int(settings["width"]), int(settings["height"])
    fps = int(settings["fps"])
    sr = int(settings["sampleRate"])
    target_lufs = float(settings.get("targetLufs", -16))

    manifest_path = work_dir / "audio" / "manifest.json"
    audio_map: dict[str, Any] = {}
    if manifest_path.is_file():
        audio_map = json.loads(manifest_path.read_text(encoding="utf-8-sig")).get("clips") or {}

    out_dir = work_dir / "out"
    stills_dir = out_dir / "stills"
    parts_dir = out_dir / "parts"
    stills_dir.mkdir(parents=True, exist_ok=True)
    parts_dir.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    exe = _find_chromium()
    ff = get_ffmpeg() if not stills_only else ""
    segs = wt.iter_segments(plan)
    rendered_parts: list[Path] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=exe) if exe else p.chromium.launch()

        for seg in segs:
            page = browser.new_page(viewport={"width": w, "height": h})
            try:
                sid = seg["id"]
                kind = seg["kind"]
                media = seg.get("media") or {}
                rec_rel = (media.get("recording") or "").strip()
                shot_rel = (media.get("screenshot") or "").strip()
                rec_path = (work_dir / rec_rel) if rec_rel and not Path(rec_rel).is_absolute() else (Path(rec_rel) if rec_rel else None)
                shot_path = (work_dir / shot_rel) if shot_rel and not Path(shot_rel).is_absolute() else (Path(shot_rel) if shot_rel else None)

                frame_png = stills_dir / f"{sid}.png"
                overlay_png = stills_dir / f"{sid}.overlay.png"
                has_rec = bool(rec_path and rec_path.is_file())
                has_shot = bool(shot_path and shot_path.is_file())
                has_fg = isinstance(seg.get("flowgraph"), dict) and bool(seg["flowgraph"].get("nodes"))
                audio_info = audio_map.get(sid) or {}
                audio_path = (work_dir / audio_info["file"]) if audio_info.get("file") else None
                duration = float(audio_info.get("duration") or wt.estimate_duration(seg.get("narration", ""), seg.get("pauseAfter", 0.3)))

                if has_fg:
                    markup = fg.build_flowgraph_html(seg, w, h, duration, burn_captions=burn_captions)
                    mid_png = stills_dir / f"{sid}.mid.png"
                    fg.render_flowgraph_stills(page, markup, duration, frame_png, mid_png=mid_png)
                    mode = "flowgraph"
                elif kind in ("intro", "requirements", "conclusion") or (kind == "verification" and not has_rec and not has_shot):
                    markup = render_card_html(plan, seg, w, h, burn_captions)
                    _render_png(page, markup, frame_png, transparent=False)
                    mode = "card"
                elif has_rec:
                    markup = render_overlay_html(seg, w, h, burn_captions, bg_uri="")
                    _render_png(page, markup, overlay_png, transparent=True)
                    _render_png(page, markup, frame_png, transparent=False)
                    mode = "recording"
                elif has_shot:
                    assert shot_path is not None
                    markup = render_overlay_html(seg, w, h, burn_captions, bg_uri=_data_uri(shot_path))
                    _render_png(page, markup, frame_png, transparent=False)
                    mode = "screenshot"
                else:
                    markup = render_card_html(plan, seg, w, h, burn_captions)
                    _render_png(page, markup, frame_png, transparent=False)
                    print(f"WARN: {sid} has no recording/screenshot; rendered preview card placeholder")
                    mode = "card"

                print(f"STILL [{mode}]: {frame_png.name}")
                if stills_only:
                    continue

                part_mp4 = parts_dir / f"{sid}.mp4"

                if mode == "flowgraph":
                    fg.render_flowgraph_mp4(page, ff, markup, duration, audio_path, w, h, fps, sr, part_mp4)
                elif mode == "recording" and rec_path is not None:
                    zoom_cue = next((c for c in (seg.get("visualCues") or []) if c.get("type") == "zoom"), None)
                    _encode_recording_clip(
                        ff,
                        rec_path,
                        overlay_png,
                        audio_path,
                        duration,
                        float(media.get("trimStart", 0) or 0),
                        media.get("trimEnd"),
                        w,
                        h,
                        fps,
                        sr,
                        part_mp4,
                        zoom=zoom_cue,
                    )
                else:
                    _encode_still_clip(ff, frame_png, audio_path, duration, w, h, fps, sr, part_mp4)
                rendered_parts.append(part_mp4)
                print(f"CLIP: {part_mp4.name} ({duration:.2f}s)")
            finally:
                page.close()

        browser.close()

    if stills_only:
        print(f"OK: stills written to {stills_dir}")
        return stills_dir

    concat_txt = parts_dir / "concat.txt"
    concat_txt.write_text(
        "".join(f"file '{p.resolve().as_posix()}'\n" for p in rendered_parts),
        encoding="utf-8",
    )
    final_mp4 = out_file.resolve() if out_file else (out_dir / "walkthrough.mp4")
    cmd = [
        ff, "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "copy",
        "-af", f"loudnorm=I={target_lufs:.1f}:TP=-1.5:LRA=11",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(sr), "-ac", "2",
        "-movflags", "+faststart",
        str(final_mp4),
    ]
    subprocess.run(cmd, check=True)
    wt.export_deliverables(work_dir, plan, errors, warnings)
    print(f"OK: final walkthrough -> {final_mp4}")
    return final_mp4


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build a NERDIT walkthrough MP4 (or preview stills)")
    p.add_argument("--dir", required=True)
    p.add_argument("--stills", action="store_true", help="Render preview PNGs only")
    p.add_argument("--no-burn-captions", action="store_true")
    p.add_argument("--out", default=None)
    args = p.parse_args(argv)
    build_walkthrough(
        Path(args.dir).resolve(),
        stills_only=args.stills,
        burn_captions=not args.no_burn_captions,
        out_file=Path(args.out) if args.out else None,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
