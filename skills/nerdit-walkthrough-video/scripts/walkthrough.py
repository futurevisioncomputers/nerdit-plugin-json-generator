"""Plan, validate, and export beginner-friendly NERDIT walkthrough videos.

Usage:
  python walkthrough.py scaffold --title "..." --software "..." --out <dir> [options]
  python walkthrough.py check --dir <dir> [--strict]
  python walkthrough.py export --dir <dir>

Stdlib only. Never modifies the plugin directory; all files are created inside <dir>.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import flowgraph as fg  # noqa: E402

REQUIRED_ORDER = ("intro", "requirements", "demonstration", "verification", "conclusion")
VALID_ACTIONS = {
    "download",
    "install",
    "configure",
    "navigate",
    "click",
    "select",
    "type",
    "scroll",
    "shortcut",
    "wait",
    "verify",
    "explain",
}
SETUP_ACTIONS = {"download", "install", "configure"}
VALID_CUES = {"highlight", "circle", "arrow", "callout", "zoom"}
VALID_RESOLUTIONS = {(1920, 1080), (1280, 720), (1080, 1920)}
DEFAULT_GOOGLE_VOICE = "hi-IN-Chirp3-HD-Achird"
DEFAULT_VOICES = {
    "en-IN": "en-IN-PrabhatNeural",
    "en-US": "en-US-AriaNeural",
    "hi": "hi-IN-MadhurNeural",
}

MAX_CAPTION_CHARS = 60
MAX_INSTRUCTION_CHARS = 90
MAX_CUES_PER_STEP = 2
MAX_PAUSE_SECONDS = 2.0
WORDS_PER_SECOND = 2.35

PLACEHOLDER_PATTERNS = (
    re.compile(r"\bTBD\b", re.I),
    re.compile(r"\bTODO\b", re.I),
    re.compile(r"\bFIXME\b", re.I),
    re.compile(r"\bplaceholder\b", re.I),
    re.compile(r"\bexample button\b", re.I),
    re.compile(r"\bsome menu\b", re.I),
    re.compile(r"\blorem ipsum\b", re.I),
    re.compile(r"\bXXX+\b"),
)

SECRET_PATTERNS = (
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bsk-[0-9A-Za-z]{20,}\b"),
    re.compile(r"\bghp_[0-9A-Za-z]{20,}\b"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return slug or "walkthrough"


def estimate_duration(narration: str, pause_after: float = 0.3) -> float:
    words = len((narration or "").split())
    spoken = max(2.2, words / WORDS_PER_SECOND) if words else 2.5
    return round(spoken + max(0.0, float(pause_after or 0.0)), 2)


def _format_srt_time(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def _wrap_caption(text: str, limit: int = 42) -> str:
    words = (text or "").strip().split()
    if not words:
        return ""
    lines, cur = [], words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= limit:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return "\n".join(lines[:2])


def iter_segments(plan: dict[str, Any]) -> list[dict[str, Any]]:
    """Return every segment in exact mandatory playback order."""
    out: list[dict[str, Any]] = []
    if isinstance(plan.get("intro"), dict):
        out.append({"id": "intro", "kind": "intro", **plan["intro"]})
    if isinstance(plan.get("requirements"), dict):
        out.append({"id": "requirements", "kind": "requirements", **plan["requirements"]})
    for idx, step in enumerate(plan.get("demonstration") or [], 1):
        if isinstance(step, dict):
            sid = step.get("id") or f"step-{idx:02d}"
            out.append({"id": sid, "kind": "demonstration", "stepNumber": idx, **step})
    if isinstance(plan.get("verification"), dict):
        out.append({"id": "verification", "kind": "verification", **plan["verification"]})
    if isinstance(plan.get("conclusion"), dict):
        out.append({"id": "conclusion", "kind": "conclusion", **plan["conclusion"]})
    return out


def _read_course_context(course_path: str | None, lesson_id: str | None, topic: int | None) -> dict[str, Any]:
    ctx: dict[str, Any] = {
        "courseId": "",
        "courseTitle": "",
        "lessonId": lesson_id or "",
        "topic": topic,
        "slotKey": f"{lesson_id}-t{topic}-video" if lesson_id and topic is not None else "",
    }
    if not course_path:
        return ctx
    p = Path(course_path)
    if not p.is_file():
        return ctx
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    ctx["courseId"] = data.get("id") or ""
    ctx["courseTitle"] = data.get("title") or data.get("name") or ""
    if lesson_id:
        for lesson in data.get("lessons") or []:
            if lesson.get("id") == lesson_id:
                ctx["lessonTitle"] = lesson.get("title") or ""
                break
    return ctx


def scaffold_plan(args: argparse.Namespace) -> Path:
    out_dir = Path(args.out).resolve()
    for sub in ("recordings", "audio", "overlays", "out"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)

    aspect = args.aspect
    if args.resolution:
        w, h = map(int, args.resolution.lower().split("x", 1))
    elif aspect == "9:16":
        w, h = 1080, 1920
    else:
        w, h = 1280, 720

    language = args.language
    voice_name = DEFAULT_GOOGLE_VOICE
    course_ctx = _read_course_context(args.course, args.lesson, args.topic)
    design_rec = fg.recommend_design(
        f"{args.title} {args.software} {course_ctx.get('lessonTitle', '')}",
        aspect=aspect,
    )

    demo_steps: list[dict[str, Any]] = []
    if args.requires_setup:
        demo_steps.append(
            {
                "id": "step-01-setup",
                "title": f"Download and Install {args.software}",
                "actionType": "install",
                "target": "Official installer / setup screen",
                "input": "",
                "narration": f"First, download {args.software} from its official website and complete the installation with the recommended beginner options.",
                "caption": f"Download and install {args.software}",
                "instruction": f"Open official site > Download > Install {args.software}",
                "expectedResult": f"{args.software} opens cleanly without errors.",
                "visualCues": [],
                "media": {"recording": "", "screenshot": "", "trimStart": 0, "trimEnd": None},
                "pauseAfter": 0.3,
                "verifiedUi": False,
            }
        )
    demo_steps.append(
        {
            "id": f"step-{len(demo_steps) + 1:02d}-main-task",
            "title": "Perform the Main Action",
            "actionType": "click",
            "target": "<Exact button, menu, or field name>",
            "input": "",
            "narration": "Describe exactly where to click, what to select or type, and why this step matters for the learner.",
            "caption": "Replace with short action caption",
            "instruction": "Replace with exact click / select / type path",
            "expectedResult": "Describe what changes on screen immediately after this action.",
            "visualCues": [],
            "media": {"recording": "", "screenshot": "", "trimStart": 0, "trimEnd": None},
            "pauseAfter": 0.3,
            "verifiedUi": False,
        }
    )

    plan: dict[str, Any] = {
        "version": 1,
        "title": args.title,
        "software": args.software,
        "slug": slugify(args.title),
        "audience": "Complete beginners",
        "language": language,
        "requiresSetup": bool(args.requires_setup),
        "verifiedUi": False,
        "reference": {
            "source": args.reference or "",
            "styleNotes": "Clean distraction-free screencast, smooth cursor movement, selective zoom-in, short synced captions",
            "pacing": "beginner",
            "zoomStyle": "smooth-subtle",
            "cursorStyle": "smooth-ring",
            "captionStyle": "bottom-bar",
        },
        "settings": {
            "aspect": aspect,
            "width": w,
            "height": h,
            "fps": 30,
            "sampleRate": 48000,
            "voiceEngine": "google",
            "voiceName": voice_name,
            "voiceFallbackEngine": "edge",
            "voiceFallbackName": DEFAULT_VOICES.get(language, "hi-IN-MadhurNeural"),
            "voiceRate": "0.95",
            "targetLufs": -16,
        },
        "contextAnalysis": {
            "software": args.software,
            "topic": args.title,
            "audience": "Complete beginners",
            "recommendedDesign": design_rec["design"],
            "reason": design_rec["reason"],
            "visualStrategy": design_rec["visual"],
            "usesAnimatedFlowgraph": design_rec["usesAnimatedFlowgraph"],
        },
        "courseContext": course_ctx,
        "intro": {
            "title": args.title,
            "bullets": [
                f"Work inside {args.software}",
                "Follow each step in the right order",
                "Verify the working final result",
            ],
            "narration": f"In this walkthrough, you will learn how to complete {args.title} inside {args.software}, step by step, and verify that it works.",
            "caption": args.title[:MAX_CAPTION_CHARS],
            "instruction": f"Goal: Complete {args.title}"[:MAX_INSTRUCTION_CHARS],
            "pauseAfter": 0.4,
        },
        "requirements": {
            "title": "Before You Start",
            "items": [
                f"Access to {args.software}",
                "Basic computer familiarity",
            ],
            "narration": f"Before we begin, check that you have access to {args.software} and a clean screen so you can follow each step easily.",
            "caption": f"Requirements: {args.software}"[:MAX_CAPTION_CHARS],
            "instruction": f"Check you have {args.software} ready before starting"[:MAX_INSTRUCTION_CHARS],
            "pauseAfter": 0.4,
        },
        "demonstration": demo_steps,
        "verification": {
            "title": "Verify It Works",
            "checkMethod": "Confirm the expected output or state on screen",
            "expectedResult": "Show the exact working result so the learner knows the task succeeded.",
            "narration": "Now let us verify our result. Check that the expected output appears cleanly with no errors.",
            "caption": "Verify the final working result",
            "instruction": "Confirm the expected result matches your screen",
            "media": {"recording": "", "screenshot": "", "trimStart": 0, "trimEnd": None},
            "pauseAfter": 0.4,
        },
        "conclusion": {
            "title": "Walkthrough Complete",
            "recap": [
                f"Completed {args.title} in {args.software}",
                "Verified the final result works",
            ],
            "nextStep": "Repeat the task once on your own to build confidence.",
            "narration": f"That completes this walkthrough on {args.title}. You followed every step in sequence and verified the final working result.",
            "caption": "Done! You completed the walkthrough",
            "instruction": "Recap complete — try the task once yourself",
            "pauseAfter": 0.5,
        },
    }

    plan_path = out_dir / "walkthrough.json"
    if plan_path.exists() and not args.force:
        raise SystemExit(f"ERROR: {plan_path} already exists (pass --force to overwrite)")
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return plan_path


def _check_secret_leak(raw: str, errors: list[str]) -> None:
    for pat in SECRET_PATTERNS:
        if pat.search(raw):
            errors.append("secret/API key pattern detected in walkthrough.json — remove it immediately")
            return


def _check_placeholders(text: str, where: str, warnings: list[str], errors: list[str], strict: bool) -> None:
    if not text:
        return
    if "<Exact " in text or text.startswith("Replace with "):
        msg = f"{where}: template placeholder text must be replaced with real verified instructions"
        (errors if strict else warnings).append(msg)
        return
    for pat in PLACEHOLDER_PATTERNS:
        if pat.search(text):
            msg = f"{where}: vague/placeholder wording matched ({pat.pattern})"
            (errors if strict else warnings).append(msg)
            return


def _check_cue(cue: Any, where: str, errors: list[str], warnings: list[str]) -> None:
    if not isinstance(cue, dict):
        errors.append(f"{where}: visual cue must be an object")
        return
    ctype = cue.get("type")
    if ctype not in VALID_CUES:
        errors.append(f"{where}: invalid visual cue type {ctype!r} (allowed: {sorted(VALID_CUES)})")
        return
    for coord in ("x", "y", "toX", "toY"):
        if coord in cue:
            val = cue[coord]
            if not isinstance(val, (int, float)) or not (0.0 <= float(val) <= 1.0):
                errors.append(f"{where}: cue {coord}={val!r} must be normalized between 0.0 and 1.0")
    for dim in ("w", "h", "r"):
        if dim in cue:
            val = cue[dim]
            if not isinstance(val, (int, float)) or not (0.0 < float(val) <= 1.0):
                errors.append(f"{where}: cue {dim}={val!r} must be between 0.0 and 1.0")
    if ctype == "zoom":
        scale = cue.get("scale", 1.3)
        if not isinstance(scale, (int, float)) or not (1.05 <= float(scale) <= 2.5):
            errors.append(f"{where}: zoom scale={scale!r} must be between 1.05 and 2.5")
    if ctype == "callout":
        txt = (cue.get("text") or "").strip()
        if not txt:
            errors.append(f"{where}: callout cue requires short 'text'")
        elif len(txt) > 48:
            warnings.append(f"{where}: callout text is {len(txt)} chars (keep <= 48 to avoid clutter)")


def _check_media_ref(media: Any, base_dir: Path, where: str, errors: list[str], warnings: list[str], strict: bool) -> None:
    if not isinstance(media, dict):
        return
    rec = (media.get("recording") or "").strip()
    shot = (media.get("screenshot") or "").strip()
    if rec:
        rp = base_dir / rec if not Path(rec).is_absolute() else Path(rec)
        if not rp.is_file():
            errors.append(f"{where}: recording file not found: {rec}")
    if shot:
        sp = base_dir / shot if not Path(shot).is_absolute() else Path(shot)
        if not sp.is_file():
            errors.append(f"{where}: screenshot file not found: {shot}")
    if not rec and not shot:
        msg = f"{where}: no real screen recording or screenshot attached yet"
        (errors if strict else warnings).append(msg)
    ts = media.get("trimStart", 0) or 0
    te = media.get("trimEnd")
    if ts < 0:
        errors.append(f"{where}: trimStart cannot be negative ({ts})")
    if te is not None and te <= ts:
        errors.append(f"{where}: trimEnd ({te}) must be greater than trimStart ({ts})")


def check_plan(work_dir: Path, strict: bool = False) -> tuple[list[str], list[str], dict[str, Any] | None]:
    errors: list[str] = []
    warnings: list[str] = []
    plan_path = work_dir / "walkthrough.json"
    if not plan_path.is_file():
        return [f"missing walkthrough.json in {work_dir}"], [], None

    raw = plan_path.read_text(encoding="utf-8-sig")
    _check_secret_leak(raw, errors)
    try:
        plan = json.loads(raw)
    except ValueError as exc:
        return [f"walkthrough.json is invalid JSON: {exc}"], [], None

    if not isinstance(plan, dict):
        return ["walkthrough.json root must be a JSON object"], [], None

    for key in ("title", "software"):
        if not (plan.get(key) or "").strip():
            errors.append(f"top-level '{key}' is required")

    # Enforce mandatory 5-part sequence order in JSON keys
    present = [k for k in plan.keys() if k in REQUIRED_ORDER]
    missing = [k for k in REQUIRED_ORDER if k not in plan]
    if missing:
        errors.append(f"missing required section(s): {', '.join(missing)}")
    elif tuple(present) != REQUIRED_ORDER:
        errors.append(
            f"sections must follow exact order {' -> '.join(REQUIRED_ORDER)}; got {' -> '.join(present)}"
        )

    # Consistent video/audio settings
    settings = plan.get("settings") or {}
    if not isinstance(settings, dict):
        errors.append("'settings' must be an object")
    else:
        w, h = settings.get("width"), settings.get("height")
        if (w, h) not in VALID_RESOLUTIONS:
            errors.append(f"settings resolution {w}x{h} not in allowed {sorted(VALID_RESOLUTIONS)}")
        fps = settings.get("fps")
        if fps not in (24, 25, 30, 60):
            errors.append(f"settings.fps={fps!r} must be 24, 25, 30, or 60")
        sr = settings.get("sampleRate")
        if sr not in (44100, 48000):
            errors.append(f"settings.sampleRate={sr!r} must be 44100 or 48000")

    # Intro / Requirements / Verification / Conclusion
    intro = plan.get("intro")
    if isinstance(intro, dict):
        if not (intro.get("narration") or "").strip():
            errors.append("intro.narration is required")
        if not intro.get("bullets"):
            warnings.append("intro.bullets is empty — add 2-4 crisp goals")

    req = plan.get("requirements")
    if isinstance(req, dict):
        if not (req.get("narration") or "").strip():
            errors.append("requirements.narration is required")
        if not req.get("items"):
            errors.append("requirements.items must list what the learner needs before starting")

    demo = plan.get("demonstration")
    seen_ids: set[str] = set()
    setup_found = False
    if not isinstance(demo, list) or len(demo) == 0:
        errors.append("demonstration must be a non-empty list of step-by-step actions")
    else:
        for i, step in enumerate(demo, 1):
            where = f"demonstration[{i}]"
            if not isinstance(step, dict):
                errors.append(f"{where}: step must be an object")
                continue
            sid = (step.get("id") or "").strip()
            if not sid:
                errors.append(f"{where}: 'id' is required")
            elif sid in seen_ids:
                errors.append(f"{where}: duplicate step id '{sid}'")
            seen_ids.add(sid)
            where = f"step '{sid or i}'"

            for field in ("title", "target", "narration", "caption", "instruction", "expectedResult"):
                val = (step.get(field) or "").strip()
                if not val:
                    errors.append(f"{where}: '{field}' is required")
                else:
                    _check_placeholders(val, f"{where}.{field}", warnings, errors, strict)

            action = step.get("actionType")
            if action not in VALID_ACTIONS:
                errors.append(f"{where}: invalid actionType {action!r} (allowed: {sorted(VALID_ACTIONS)})")
            if action in SETUP_ACTIONS:
                setup_found = True

            cap = (step.get("caption") or "").strip()
            if len(cap) > MAX_CAPTION_CHARS:
                errors.append(f"{where}: caption is {len(cap)} chars (max {MAX_CAPTION_CHARS})")
            instr = (step.get("instruction") or "").strip()
            if len(instr) > MAX_INSTRUCTION_CHARS:
                errors.append(f"{where}: instruction is {len(instr)} chars (max {MAX_INSTRUCTION_CHARS})")

            pause = float(step.get("pauseAfter", 0.3) or 0.0)
            if pause > MAX_PAUSE_SECONDS:
                errors.append(f"{where}: pauseAfter={pause}s exceeds max {MAX_PAUSE_SECONDS}s (avoid long pauses)")
            if pause < 0:
                errors.append(f"{where}: pauseAfter cannot be negative")

            cues = step.get("visualCues") or []
            if not isinstance(cues, list):
                errors.append(f"{where}: visualCues must be a list")
            else:
                if len(cues) > MAX_CUES_PER_STEP:
                    errors.append(
                        f"{where}: {len(cues)} visual cues exceed max {MAX_CUES_PER_STEP} (keep screen uncluttered)"
                    )
                for j, cue in enumerate(cues, 1):
                    _check_cue(cue, f"{where}.visualCues[{j}]", errors, warnings)

            has_fg = isinstance(step.get("flowgraph"), dict) and bool(step["flowgraph"].get("nodes"))
            if has_fg:
                fg_nodes = step["flowgraph"].get("nodes") or []
                if len(fg_nodes) < 2:
                    errors.append(f"{where}.flowgraph: needs at least 2 nodes to animate a flow")
            elif not step.get("verifiedUi"):
                msg = f"{where}: verifiedUi is false — confirm the real current software UI before publishing"
                (errors if strict else warnings).append(msg)

            if not has_fg:
                _check_media_ref(step.get("media"), work_dir, f"{where}.media", errors, warnings, strict)

    if plan.get("requiresSetup") and not setup_found:
        errors.append("requiresSetup is true, so demonstration must include a download, install, or configure step")

    ver = plan.get("verification")
    if isinstance(ver, dict):
        for field in ("checkMethod", "expectedResult", "narration"):
            val = (ver.get(field) or "").strip()
            if not val:
                errors.append(f"verification.{field} is required")
            else:
                _check_placeholders(val, f"verification.{field}", warnings, errors, strict)
        _check_media_ref(ver.get("media"), work_dir, "verification.media", errors, warnings, strict)

    concl = plan.get("conclusion")
    if isinstance(concl, dict):
        if not (concl.get("narration") or "").strip():
            errors.append("conclusion.narration is required")
        if not concl.get("recap"):
            errors.append("conclusion.recap must summarize what was completed")

    # Check caption/instruction lengths on bookend sections
    for sec in ("intro", "requirements", "verification", "conclusion"):
        block = plan.get(sec)
        if not isinstance(block, dict):
            continue
        cap = (block.get("caption") or "").strip()
        if len(cap) > MAX_CAPTION_CHARS:
            errors.append(f"{sec}.caption is {len(cap)} chars (max {MAX_CAPTION_CHARS})")
        instr = (block.get("instruction") or "").strip()
        if len(instr) > MAX_INSTRUCTION_CHARS:
            errors.append(f"{sec}.instruction is {len(instr)} chars (max {MAX_INSTRUCTION_CHARS})")
        pause = float(block.get("pauseAfter", 0.3) or 0.0)
        if pause > MAX_PAUSE_SECONDS:
            errors.append(f"{sec}.pauseAfter={pause}s exceeds max {MAX_PAUSE_SECONDS}s")

    return errors, warnings, plan


def _audio_durations(work_dir: Path) -> dict[str, float]:
    manifest = work_dir / "audio" / "manifest.json"
    if not manifest.is_file():
        return {}
    try:
        data = json.loads(manifest.read_text(encoding="utf-8-sig"))
    except ValueError:
        return {}
    return {k: float(v.get("duration", 0.0)) for k, v in (data.get("clips") or {}).items() if isinstance(v, dict)}


def export_deliverables(work_dir: Path, plan: dict[str, Any], errors: list[str], warnings: list[str]) -> dict[str, Path]:
    out_dir = work_dir / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    durations = _audio_durations(work_dir)
    segs = iter_segments(plan)

    # 1. voiceover.md
    vo_lines = [
        f"# Voiceover Script — {plan['title']}",
        "",
        f"- **Software:** {plan['software']}",
        f"- **Language:** {plan.get('language', 'en-IN')}",
        f"- **Audience:** {plan.get('audience', 'Complete beginners')}",
        "",
    ]
    for seg in segs:
        dur = durations.get(seg["id"]) or estimate_duration(seg.get("narration", ""), seg.get("pauseAfter", 0.3))
        heading = f"## {seg['kind'].title()}" + (f" — Step {seg['stepNumber']}: {seg['title']}" if seg["kind"] == "demonstration" else f": {seg.get('title', '')}")
        vo_lines.extend([
            heading,
            f"*Est. duration: {dur:.1f}s | Caption: `{seg.get('caption', '')}`*",
            "",
            seg.get("narration", "").strip(),
            "",
        ])
    vo_path = out_dir / "voiceover.md"
    vo_path.write_text("\n".join(vo_lines), encoding="utf-8")

    # 2. shot-list.md
    sl_lines = [
        f"# Screen Recording Shot List — {plan['title']}",
        "",
        f"- **Software:** {plan['software']}",
        f"- **Output:** {plan['settings']['width']}×{plan['settings']['height']} @ {plan['settings']['fps']} fps",
        f"- **Reference notes:** {(plan.get('reference') or {}).get('styleNotes', '')}",
        "",
        "| # | Segment | Action | Target | Input / Type | Visual Cues | Expected Result |",
        "|---|---|---|---|---|---|---|",
    ]
    for idx, seg in enumerate(segs, 1):
        cues = ", ".join(c.get("type", "") for c in (seg.get("visualCues") or [])) or "None"
        action = seg.get("actionType", seg["kind"])
        target = (seg.get("target") or seg.get("checkMethod") or "Card").replace("|", "\\|")
        inp = (seg.get("input") or "—").replace("|", "\\|")
        exp = (seg.get("expectedResult") or seg.get("instruction") or "—").replace("|", "\\|")
        sl_lines.append(f"| {idx} | `{seg['id']}` | {action} | {target} | {inp} | {cues} | {exp} |")
    sl_path = out_dir / "shot-list.md"
    sl_path.write_text("\n".join(sl_lines) + "\n", encoding="utf-8")

    # 3. captions.srt
    srt_lines: list[str] = []
    t = 0.0
    for idx, seg in enumerate(segs, 1):
        dur = durations.get(seg["id"])
        pause = float(seg.get("pauseAfter", 0.3) or 0.0)
        seg_len = dur if dur and dur > 0 else estimate_duration(seg.get("narration", ""), pause)
        spoken_end = t + max(1.0, seg_len - min(pause, seg_len * 0.25))
        cap_text = (seg.get("caption") or seg.get("title") or "").strip()
        srt_lines.extend([
            str(idx),
            f"{_format_srt_time(t)} --> {_format_srt_time(spoken_end)}",
            _wrap_caption(cap_text),
            "",
        ])
        t += seg_len
    srt_path = out_dir / "captions.srt"
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # 4. quality-report.md
    status = "PASS" if not errors else "FAIL"
    qr_lines = [
        f"# Quality Report — {plan['title']}",
        "",
        f"- **Automated Status:** {status}",
        f"- **Errors:** {len(errors)}",
        f"- **Warnings:** {len(warnings)}",
        f"- **Segments:** {len(segs)}",
        f"- **Estimated Total Runtime:** {t:.1f}s ({t / 60:.1f} min)",
        "",
    ]
    if errors:
        qr_lines.append("## Errors (Must Fix)")
        qr_lines.extend(f"- {e}" for e in errors)
        qr_lines.append("")
    if warnings:
        qr_lines.append("## Warnings (Review)")
        qr_lines.extend(f"- {w}" for w in warnings)
        qr_lines.append("")
    qr_lines.extend([
        "## Manual Pre-Publish Checks",
        "- [ ] Interface matches current real software version",
        "- [ ] Cursor movement smooth; zoom and callouts uncluttered",
        "- [ ] Voiceover natural, friendly, and synced with actions",
        "- [ ] Dead waiting time, typos, and notifications removed",
        "- [ ] Verification clearly shows the working final result",
        "",
    ])
    qr_path = out_dir / "quality-report.md"
    qr_path.write_text("\n".join(qr_lines), encoding="utf-8")

    return {"voiceover": vo_path, "shotList": sl_path, "captions": srt_path, "qualityReport": qr_path}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="NERDIT Walkthrough Video planner, checker, and exporter")
    sub = p.add_subparsers(dest="cmd", required=True)

    sc = sub.add_parser("scaffold", help="Create a new 5-part walkthrough plan folder")
    sc.add_argument("--title", required=True)
    sc.add_argument("--software", required=True)
    sc.add_argument("--out", required=True)
    sc.add_argument("--aspect", choices=("16:9", "9:16"), default="16:9")
    sc.add_argument("--resolution", default=None, help="e.g. 1920x1080, 1280x720, 1080x1920")
    sc.add_argument("--language", default="en-IN")
    sc.add_argument("--requires-setup", action="store_true")
    sc.add_argument("--reference", default="")
    sc.add_argument("--course", default=None)
    sc.add_argument("--lesson", default=None)
    sc.add_argument("--topic", type=int, default=None)
    sc.add_argument("--force", action="store_true")

    ck = sub.add_parser("check", help="Validate walkthrough.json against quality & accuracy rules")
    ck.add_argument("--dir", required=True)
    ck.add_argument("--strict", action="store_true")

    ex = sub.add_parser("export", help="Export voiceover.md, shot-list.md, captions.srt, quality-report.md")
    ex.add_argument("--dir", required=True)

    dc = sub.add_parser("decide", help="Read context and recommend the best walkthrough design & format")
    dc.add_argument("--text", required=True)
    dc.add_argument("--aspect", choices=("16:9", "9:16"), default="16:9")
    dc.add_argument("--has-live-web", action="store_true")
    dc.add_argument("--has-code", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.cmd == "decide":
        rec = fg.recommend_design(args.text, aspect=args.aspect, has_live_web=args.has_live_web, has_code=args.has_code)
        print(json.dumps(rec, indent=2))
        return 0
    if args.cmd == "scaffold":
        path = scaffold_plan(args)
        print(f"OK: created {path}")
        return 0

    work_dir = Path(args.dir).resolve()
    strict = bool(getattr(args, "strict", False))
    errors, warnings, plan = check_plan(work_dir, strict=strict)
    for w in warnings:
        print(f"WARN: {w}")
    for e in errors:
        print(f"ERROR: {e}")

    if args.cmd == "check":
        if errors:
            print(f"FAIL: {len(errors)} error(s), {len(warnings)} warning(s)")
            return 1
        print(f"PASS: walkthrough plan valid ({len(warnings)} warning(s))")
        return 0

    if args.cmd == "export":
        if plan is None:
            return 1
        outputs = export_deliverables(work_dir, plan, errors, warnings)
        for name, p in outputs.items():
            print(f"OK: {name} -> {p}")
        return 0 if not errors else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
