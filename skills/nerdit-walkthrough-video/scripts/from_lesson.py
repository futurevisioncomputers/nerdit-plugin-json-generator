"""Generate a context-first walkthrough video plan (with animated flowgraphs) from any new NERDIT lesson.

Reads a lesson's real HTML (standalone `<id>.html` or inside `course-<chapter>_output.json`),
analyzes each section's context to pick the right visual design/format (`terminal-flow`,
`split-code-flow`, `animated-flowgraph`, `web-walkthrough`, `comparison-matrix`, or
`software-screencast`), emits a valid 5-part `walkthrough.json` using the latest 30 fps
animated flowgraph engine (never old static 2-box flowgraphs) and default Hinglish voice
`google/hi-IN-Chirp3-HD-Achird` (Edge TTS fallback), and optionally voices & renders it.

Usage:
  python from_lesson.py --html <lesson.html> --out <workdir> [options]
  python from_lesson.py --course <course_output.json> --lesson <lessonId> --out <workdir> [options]
"""
from __future__ import annotations

import argparse
import html as htmllib
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import flowgraph as fg  # noqa: E402
import walkthrough as wt  # noqa: E402

TAG_RE = re.compile(r"<[^>]+>")
H1_RE = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.S | re.I)
INFO_BOX_RE = re.compile(r'<div[^>]*class="[^"]*\bnerdit-info-box\b[^"]*"[^>]*>(.*?)</div>', re.S | re.I)
SECTION_RE = re.compile(r"<section\b[^>]*>(.*?)</section>", re.S | re.I)
H2_NUM_RE = re.compile(r"<h2\b[^>]*>\s*(\d+)\s*[—–-]\s*(.*?)</h2>", re.S | re.I)
TERM_RE = re.compile(r'<div[^>]*class="[^"]*\bnerdit-terminal\b[^"]*"[^>]*>(.*?)</div>', re.S | re.I)
PRE_CODE_RE = re.compile(r'<pre\b([^>]*)>\s*<code\b[^>]*>(.*?)</code>\s*</pre>', re.S | re.I)
OUT_RE = re.compile(r'<div[^>]*class="[^"]*\bnerdit-out\b[^"]*"[^>]*>(.*?)</div>', re.S | re.I)
SCREEN_SPEC_RE = re.compile(r'<script[^>]*class="[^"]*\bnerdit-screen\b[^"]*"[^>]*>(.*?)</script>', re.S | re.I)
P_RE = re.compile(r"<p\b[^>]*>(.*?)</p>", re.S | re.I)
EMOJI_LEAD_RE = re.compile(r"^[\W_]+")
LANG_ATTR_RE = re.compile(r'\bdata-lang="([^"]+)"', re.I)


def _strip_html(raw: str) -> str:
    txt = htmllib.unescape(TAG_RE.sub(" ", raw or ""))
    return re.sub(r"\s+", " ", txt).strip()


def _clean_title(raw: str) -> str:
    t = _strip_html(raw)
    t = re.sub(r"^[^\w]+", "", t).strip()
    return t or "Lesson Walkthrough"


def _clip(text: str, limit: int) -> str:
    t = re.sub(r"\s+", " ", (text or "").strip())
    if len(t) <= limit:
        return t
    cut = t.rfind(" ", 0, limit - 1)
    return (t[:cut] if cut > 12 else t[: limit - 1]).rstrip(" ,.;:") + "…"


def _detect_software(text: str) -> str:
    t = (text or "").lower()
    found: list[str] = []
    checks = (
        ("fastapi", "FastAPI"),
        ("uvicorn", "Uvicorn"),
        ("swagger", "Swagger UI"),
        ("flask", "Flask"),
        ("django", "Django"),
        ("pandas", "Pandas"),
        ("numpy", "NumPy"),
        ("matplotlib", "Matplotlib"),
        ("seaborn", "Seaborn"),
        ("excel", "Microsoft Excel"),
        ("power bi", "Power BI"),
        ("sql", "SQL"),
        ("python", "Python"),
        ("vs code", "VS Code"),
        ("git", "Git"),
    )
    for needle, label in checks:
        if needle in t and label not in found:
            found.append(label)
    return ", ".join(found[:3]) if found else "Software Environment"


def _extract_terminal_lines(section_html: str) -> list[dict[str, str]]:
    lines: list[dict[str, str]] = []
    for m in TERM_RE.finditer(section_html):
        block = htmllib.unescape(m.group(1))
        for raw_line in block.splitlines():
            clean = _strip_html(raw_line)
            if not clean or clean.startswith("#"):
                continue
            is_cmd = "nerdit-cmd" in raw_line or clean.startswith("$ ")
            text = re.sub(r"^\$\s*", "", clean)
            kind = "cmd" if is_cmd else ("ok" if "Successfully" in text or "running on" in text else "out")
            lines.append({"kind": kind, "text": text})
    if not lines:
        for m in PRE_CODE_RE.finditer(section_html):
            lang_m = LANG_ATTR_RE.search(m.group(1))
            if lang_m and lang_m.group(1).lower() in ("bash", "sh", "shell", "powershell", "cmd"):
                for raw_line in htmllib.unescape(m.group(2)).splitlines():
                    clean = raw_line.strip()
                    if clean and not clean.startswith("#"):
                        lines.append({"kind": "cmd", "text": clean})
    return lines[:8]


def _extract_code_blocks(section_html: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    # Strip output and fill-in-the-blank blocks so only real source code is extracted
    cleaned = OUT_RE.sub(" ", section_html)
    for m in PRE_CODE_RE.finditer(cleaned):
        lang_m = LANG_ATTR_RE.search(m.group(1))
        if not lang_m:
            continue
        lang = lang_m.group(1).lower().strip()
        if lang in ("bash", "sh", "shell", "powershell", "cmd"):
            continue
        raw_inner = m.group(2)
        if "<input" in raw_inner.lower():
            continue
        code = htmllib.unescape(raw_inner).strip()
        if code:
            blocks.append((lang, code))
    return blocks


def _extract_output_text(section_html: str) -> str:
    for m in OUT_RE.finditer(section_html):
        txt = _strip_html(m.group(1))
        txt = re.sub(r"^(Terminal shows|Python shows|Output)\s*", "", txt, flags=re.I).strip()
        if txt:
            return _clip(txt, 140)
    return ""


def _extract_screen_specs(section_html: str) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    for m in SCREEN_SPEC_RE.finditer(section_html):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                specs.append(data)
        except ValueError:
            continue
    return specs


def _build_terminal_flowgraph(title: str, term_lines: list[dict[str, str]]) -> dict[str, Any]:
    cmds = [l for l in term_lines if l["kind"] == "cmd"] or term_lines
    chosen = cmds[:4]
    roles = ("setup", "code", "server", "output")
    icons = ("folder", "lock", "terminal", "check")
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    total_lines = len(term_lines)
    for i, item in enumerate(chosen):
        cmd_text = item["text"]
        label = cmd_text.split()[0] if cmd_text.split() else f"Step {i + 1}"
        if "mkdir" in cmd_text:
            label = "Project Folder"
        elif "venv" in cmd_text:
            label = "Virtual Env"
        elif "activate" in cmd_text:
            label = "Activate Env"
        elif "pip install" in cmd_text:
            label = "Install Packages"
        elif "uvicorn" in cmd_text:
            label = "Start Server"
        elif "pip freeze" in cmd_text:
            label = "Freeze Deps"

        # Estimate how many terminal lines are visible up to this node
        up_to = min(total_lines, max(1, round((i + 1) * total_lines / max(1, len(chosen)))))
        nodes.append(
            {
                "id": f"t{i + 1}",
                "title": _clip(label, 22),
                "note": _clip(cmd_text, 30),
                "role": roles[i % len(roles)],
                "icon": icons[i % len(icons)],
                "terminalUpTo": up_to,
            }
        )
        if i > 0:
            edges.append({"from": f"t{i}", "to": f"t{i + 1}", "label": "next" if i < len(chosen) - 1 else "ready"})

    if len(nodes) < 2:
        nodes.append(
            {
                "id": "t_ok",
                "title": "Verified Output",
                "note": "Command completes cleanly",
                "role": "output",
                "icon": "check",
                "terminalUpTo": total_lines,
            }
        )
        edges.append({"from": nodes[0]["id"], "to": "t_ok", "label": "runs"})

    return {
        "title": _clip(title, 44),
        "subtitle": "Command-by-command animated setup flow",
        "badge": "TERMINAL FLOW",
        "nodes": nodes,
        "edges": edges,
        "terminalPanel": {
            "title": "TERMINAL",
            "lines": term_lines,
        },
    }


def _build_code_flowgraph(title: str, lang: str, code: str) -> dict[str, Any]:
    raw_lines = [ln for ln in code.splitlines() if ln.strip()][:10]
    display_code = "\n".join(raw_lines)
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    roles = ("setup", "code", "docs", "output")
    icons = ("file", "layers", "bolt", "check")

    groups: list[tuple[str, str, list[int]]] = []
    for idx, ln in enumerate(raw_lines, 1):
        s = ln.strip()
        if s.startswith(("from ", "import ")):
            groups.append(("Import", s, [idx]))
        elif "= FastAPI" in s or "= Flask" in s or "= APIRouter" in s:
            groups.append(("Create App", s, [idx]))
        elif s.startswith("@"):
            groups.append(("Route Decorator", s, [idx]))
        elif s.startswith("def ") or s.startswith("async def "):
            groups.append(("Handler", s, [idx]))
        elif s.startswith("return "):
            groups.append(("Return Output", s, [idx]))
        elif s.startswith("print("):
            groups.append(("Verify Output", s, [idx]))
        elif len(groups) < 4:
            groups.append(("Execute Line", s, [idx]))

    picked = groups[:4]
    if len(picked) < 2:
        picked = [
            ("Code Input", raw_lines[0] if raw_lines else "code", [1]),
            ("Result", raw_lines[-1] if raw_lines else "output", [max(1, len(raw_lines))]),
        ]

    for i, (ntitle, nnote, lines_idx) in enumerate(picked):
        nodes.append(
            {
                "id": f"c{i + 1}",
                "title": _clip(ntitle, 20),
                "note": _clip(nnote, 30),
                "role": roles[i % len(roles)],
                "icon": icons[i % len(icons)],
                "activeLines": lines_idx,
            }
        )
        if i > 0:
            edges.append({"from": f"c{i}", "to": f"c{i + 1}", "label": "flows" if i < len(picked) - 1 else "result"})

    return {
        "title": _clip(title, 44),
        "subtitle": "Code lines synced with the live execution flow",
        "badge": "SPLIT CODE FLOW",
        "nodes": nodes,
        "edges": edges,
        "codePanel": {
            "title": lang.upper(),
            "code": display_code,
        },
    }


def _build_concept_flowgraph(title: str, prose: str, has_loop: bool = False) -> dict[str, Any]:
    parts = [p.strip() for p in re.split(r"[.;]\s+", prose) if p.strip()][:3]
    roles = ("code", "server", "client", "output")
    icons = ("code", "server", "globe", "spark")

    nodes: list[dict[str, Any]] = []
    if has_loop:
        nodes = [
            {"id": "n1", "title": "Source File", "note": "Your saved code", "role": "code", "icon": "code"},
            {"id": "n2", "title": "Runtime Server", "note": "Loads & watches edits", "role": "server", "icon": "server"},
            {"id": "n3", "title": "Client Request", "note": "Opens URL / endpoint", "role": "client", "icon": "globe"},
            {"id": "n4", "title": "Live Response", "note": "Updated output shown", "role": "output", "icon": "spark"},
        ]
    else:
        for i in range(max(2, len(parts))):
            snippet = parts[i] if i < len(parts) else "Final verified state"
            nodes.append(
                {
                    "id": f"n{i + 1}",
                    "title": f"Stage {i + 1}",
                    "note": _clip(snippet, 34),
                    "role": roles[i % len(roles)],
                    "icon": icons[i % len(icons)],
                }
            )

    edges = [
        {"from": nodes[i]["id"], "to": nodes[i + 1]["id"], "label": "next"}
        for i in range(len(nodes) - 1)
    ]
    if has_loop and len(nodes) >= 2:
        edges.append({"from": nodes[1]["id"], "to": nodes[0]["id"], "label": "auto-reload loop", "loop": True})

    return {
        "title": _clip(title, 44),
        "subtitle": "Latest animated flowgraph replacing static boxes",
        "badge": "ANIMATED FLOWGRAPH",
        "nodes": nodes,
        "edges": edges,
    }


def _narration_for_step(title: str, design: str, expected: str, language: str, software: str) -> str:
    if language == "hi":
        if design == "terminal-flow":
            return f"अब {title} देखते हैं। Terminal में ये commands क्रम से चलाएं, जैसा flowgraph में दिख रहा है। Expected result है: {_clip(expected, 110)}।"
        if design == "split-code-flow":
            return f"अब {title} समझते हैं। Left side का animated flowgraph और right side का {software} code साथ में देखें कि हर line कैसे काम करती है।"
        if design == "web-walkthrough":
            return f"अब browser में {title} खोलते हैं। Real interface पर बताए गए buttons follow करें ताकि आप output खुद live verify कर सकें।"
        if design == "comparison-matrix":
            return f"अब {title} में दोनों options की तुलना करते हैं। अपने system के हिसाब से सही option चुनकर आगे बढ़ें।"
        return f"इस animated flowgraph से {title} का पूरा flow देखें। हर stage को ध्यान से follow करें और अंत में expected result confirm करें।"

    if design == "terminal-flow":
        return f"Next, let us complete {title}. Run each command in sequence as highlighted in the flowgraph. Expect: {_clip(expected, 110)}."
    if design == "split-code-flow":
        return f"Now let us walk through {title}. Follow the animated flowgraph on the left alongside the highlighted code lines on the right."
    if design == "web-walkthrough":
        return f"Now open the live web interface for {title}. Follow the highlighted controls to verify the real output directly."
    return f"Watch the animated flowgraph for {title} to see how each stage connects in sequence."


def _parse_media_plan_videos(media_plan_path: Path | None, lesson_id: str) -> set[int] | None:
    if not media_plan_path or not media_plan_path.is_file():
        return None
    data = json.loads(media_plan_path.read_text(encoding="utf-8-sig"))
    for lesson in data.get("lessons") or []:
        if lesson.get("lessonId") == lesson_id:
            places = {
                int(p["place"])
                for p in (lesson.get("places") or [])
                if p.get("medium") == "video" and isinstance(p.get("place"), int)
            }
            return places
    return None


def build_plan_from_html(
    lesson_html: str,
    lesson_id: str,
    course_id: str = "",
    course_title: str = "",
    aspect: str = "16:9",
    language: str = "hi",
    voice_engine: str = "google",
    voice_name: str | None = None,
    media_plan_videos: set[int] | None = None,
    max_steps: int = 6,
) -> dict[str, Any]:
    h1_m = H1_RE.search(lesson_html)
    title = _clean_title(h1_m.group(1)) if h1_m else lesson_id.replace("-", " ").title()
    info_m = INFO_BOX_RE.search(lesson_html)
    overview = _strip_html(info_m.group(1)) if info_m else f"Step-by-step walkthrough of {title}."
    software = _detect_software(lesson_html)

    w, h = (1080, 1920) if aspect == "9:16" else (1280, 720)
    resolved_voice = voice_name or (wt.DEFAULT_GOOGLE_VOICE if voice_engine == "google" else wt.DEFAULT_VOICES.get(language, "hi-IN-MadhurNeural"))

    sections = SECTION_RE.findall(lesson_html)
    demo_steps: list[dict[str, Any]] = []
    chosen_modes: list[str] = []
    requires_setup = False
    last_output = ""
    first_topic: int | None = None

    for sec_html in sections:
        hm = H2_NUM_RE.search(sec_html)
        if not hm:
            continue
        topic_num = int(hm.group(1))
        if media_plan_videos is not None and topic_num not in media_plan_videos:
            continue
        if first_topic is None:
            first_topic = topic_num

        sec_title = _clean_title(hm.group(2))
        term_lines = _extract_terminal_lines(sec_html)
        code_blocks = _extract_code_blocks(sec_html)
        screen_specs = _extract_screen_specs(sec_html)
        out_text = _extract_output_text(sec_html)
        if out_text:
            last_output = out_text
        prose = " ".join(_strip_html(p) for p in P_RE.findall(sec_html)[:3])

        has_live_web = bool(
            screen_specs and any("swagger" in json.dumps(sp).lower() or "/docs" in json.dumps(sp).lower() for sp in screen_specs)
        )
        has_code = bool(code_blocks)
        context_text = f"{sec_title} {prose} {' '.join(l['text'] for l in term_lines[:3])}"
        rec = fg.recommend_design(context_text, aspect=aspect, has_live_web=has_live_web, has_code=has_code)
        design = rec["design"]
        if aspect == "16:9":
            if has_live_web:
                design = "web-walkthrough"
            elif has_code and (not term_lines or len(term_lines) <= 2 or any(k in sec_title.lower() for k in ("app", "route", "code", "write", "function", "query", "api"))):
                design = "split-code-flow"
            elif term_lines and not has_code:
                design = "terminal-flow"
            elif design == "terminal-flow" and not term_lines:
                design = "split-code-flow" if has_code else "animated-flowgraph"
            elif has_code and design in ("software-screencast", "animated-flowgraph"):
                design = "split-code-flow"
        chosen_modes.append(design)

        has_setup_signal = any(k in context_text.lower() for k in ("install", "venv", "download", "setup", "mkdir", "pip "))
        if has_setup_signal:
            requires_setup = True
        action_type = "install" if has_setup_signal else (
            "navigate" if design == "web-walkthrough" else (
                "type" if design == "split-code-flow" else "explain"
            )
        )

        expected = out_text or f"{sec_title} completes cleanly with the expected result on screen."
        step: dict[str, Any] = {
            "id": f"step-{len(demo_steps) + 1:02d}-{wt.slugify(sec_title)[:28]}",
            "title": _clip(sec_title, 48),
            "topic": topic_num,
            "actionType": action_type,
            "designMode": design,
            "target": _clip(sec_title, 60),
            "input": _clip(term_lines[0]["text"], 80) if term_lines else "",
            "narration": _narration_for_step(sec_title, design, expected, language, software),
            "caption": _clip(sec_title, wt.MAX_CAPTION_CHARS),
            "instruction": _clip(f"Follow: {sec_title}", wt.MAX_INSTRUCTION_CHARS),
            "expectedResult": _clip(expected, 140),
            "visualCues": [],
            "media": {"recording": "", "screenshot": "", "trimStart": 0, "trimEnd": None},
            "pauseAfter": 0.35,
            "verifiedUi": design in ("terminal-flow", "split-code-flow", "animated-flowgraph", "reel-micro-walkthrough"),
        }

        if design == "terminal-flow" and term_lines:
            step["flowgraph"] = _build_terminal_flowgraph(sec_title, term_lines)
        elif design == "split-code-flow" and code_blocks:
            lang, code = code_blocks[0]
            step["flowgraph"] = _build_code_flowgraph(sec_title, lang, code)
        elif design in ("animated-flowgraph", "reel-micro-walkthrough"):
            has_loop = any(k in context_text.lower() for k in ("reload", "loop", "retry", "watch", "refresh"))
            step["flowgraph"] = _build_concept_flowgraph(sec_title, prose, has_loop=has_loop)

        demo_steps.append(step)
        if len(demo_steps) >= max_steps:
            break

    if not demo_steps:
        demo_steps.append(
            {
                "id": "step-01-overview-flow",
                "title": _clip(title, 48),
                "actionType": "explain",
                "designMode": "animated-flowgraph",
                "target": title,
                "input": "",
                "narration": _narration_for_step(title, "animated-flowgraph", overview, language, software),
                "caption": _clip(title, wt.MAX_CAPTION_CHARS),
                "instruction": _clip(f"Overview flow for {title}", wt.MAX_INSTRUCTION_CHARS),
                "expectedResult": _clip(overview, 140),
                "flowgraph": _build_concept_flowgraph(title, overview),
                "visualCues": [],
                "media": {"recording": "", "screenshot": "", "trimStart": 0, "trimEnd": None},
                "pauseAfter": 0.35,
                "verifiedUi": True,
            }
        )
        chosen_modes.append("animated-flowgraph")

    unique_modes = list(dict.fromkeys(chosen_modes))
    intro_narration = (
        f"नमस्ते! इस walkthrough में हम {title} को step by step समझेंगे और verify करेंगे।"
        if language == "hi"
        else f"Welcome! In this walkthrough, we will complete {title} step by step and verify the result."
    )
    req_narration = (
        f"शुरू करने से पहले check करें कि आपके पास {software} और clean working setup तैयार है।"
        if language == "hi"
        else f"Before starting, make sure you have {software} and a clean working environment ready."
    )
    ver_narration = (
        f"अब final result verify करते हैं। Screen पर expected output आना चाहिए: {_clip(last_output or 'no errors', 100)}।"
        if language == "hi"
        else f"Now let us verify the final result. Confirm you see: {_clip(last_output or 'clean output with no errors', 100)}."
    )
    concl_narration = (
        f"बधाई हो! आपने {title} पूरा किया और हर step को animated flowgraph व live check से समझा।"
        if language == "hi"
        else f"Great work! You completed {title} and verified every step with the expected working result."
    )

    return {
        "version": 1,
        "title": title,
        "software": software,
        "slug": wt.slugify(lesson_id or title),
        "audience": "Complete beginners",
        "language": language,
        "requiresSetup": requires_setup,
        "verifiedUi": all(s.get("verifiedUi") for s in demo_steps),
        "reference": {
            "source": lesson_id,
            "styleNotes": "Context-first selection using latest 30 fps animated flowgraphs (never old static 2-box flowgraphs) and real captures for web/UI steps",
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
            "voiceEngine": voice_engine,
            "voiceName": resolved_voice,
            "voiceFallbackEngine": "edge",
            "voiceFallbackName": wt.DEFAULT_VOICES.get(language, "hi-IN-MadhurNeural"),
            "voiceRate": "0.95" if voice_engine == "google" else "+0%",
            "targetLufs": -16,
        },
        "contextAnalysis": {
            "sourceLesson": lesson_id,
            "designDecision": " + ".join(unique_modes),
            "usesAnimatedFlowgraph": any(
                m in ("animated-flowgraph", "split-code-flow", "terminal-flow", "reel-micro-walkthrough")
                for m in unique_modes
            ),
            "reason": "Automatically selected per section from real lesson HTML context (commands, code, web specs, and flow concepts).",
        },
        "courseContext": {
            "courseId": course_id,
            "courseTitle": course_title,
            "lessonId": lesson_id,
            "topic": first_topic,
            "slotKey": f"{lesson_id}-t{first_topic}-video" if first_topic is not None else "",
        },
        "intro": {
            "title": _clip(title, 60),
            "bullets": [_clip(s["title"], 64) for s in demo_steps[:4]],
            "narration": intro_narration,
            "caption": _clip(title, wt.MAX_CAPTION_CHARS),
            "instruction": _clip(f"Goal: Complete {title}", wt.MAX_INSTRUCTION_CHARS),
            "pauseAfter": 0.4,
        },
        "requirements": {
            "title": "Before You Start",
            "items": [
                f"{software} ready on your computer",
                "Clean workspace / terminal window",
                "Basic familiarity with running steps in order",
            ],
            "narration": req_narration,
            "caption": _clip(f"Requirements: {software}", wt.MAX_CAPTION_CHARS),
            "instruction": _clip(f"Confirm {software} is ready before Step 1", wt.MAX_INSTRUCTION_CHARS),
            "pauseAfter": 0.4,
        },
        "demonstration": demo_steps,
        "verification": {
            "title": "Verify It Works",
            "checkMethod": "Confirm the final expected output matches the lesson result",
            "expectedResult": _clip(last_output or "Expected result shown cleanly with no errors.", 140),
            "narration": ver_narration,
            "caption": "Verify the final working result",
            "instruction": _clip(f"Expected: {last_output or 'No errors'}", wt.MAX_INSTRUCTION_CHARS),
            "media": {"recording": "", "screenshot": "", "trimStart": 0, "trimEnd": None},
            "pauseAfter": 0.4,
        },
        "conclusion": {
            "title": "Walkthrough Complete",
            "recap": [_clip(s["title"], 64) for s in demo_steps[:4]],
            "nextStep": "Repeat the task once on your own and try changing one input value.",
            "narration": concl_narration,
            "caption": "Done! Walkthrough verified and complete",
            "instruction": "Recap complete — try the task once yourself",
            "pauseAfter": 0.5,
        },
    }


def _load_lesson_source(args: argparse.Namespace) -> tuple[str, str, str, str]:
    if args.html:
        p = Path(args.html).resolve()
        if not p.is_file():
            raise SystemExit(f"ERROR: HTML file not found: {p}")
        return p.read_text(encoding="utf-8-sig"), p.stem, "", ""
    if args.course and args.lesson:
        cp = Path(args.course).resolve()
        if not cp.is_file():
            raise SystemExit(f"ERROR: course JSON not found: {cp}")
        data = json.loads(cp.read_text(encoding="utf-8-sig"))
        for lesson in data.get("lessons") or []:
            if lesson.get("id") == args.lesson:
                return str(lesson.get("content") or ""), args.lesson, str(data.get("id") or ""), str(data.get("title") or "")
        raise SystemExit(f"ERROR: lesson {args.lesson!r} not found in {cp}")
    raise SystemExit("ERROR: pass either --html <lesson.html> or --course <course.json> --lesson <lessonId>")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Generate a context-first animated-flowgraph walkthrough from a new NERDIT lesson")
    p.add_argument("--html", default=None)
    p.add_argument("--course", default=None)
    p.add_argument("--lesson", default=None)
    p.add_argument("--out", required=True)
    p.add_argument("--media-plan", default=None)
    p.add_argument("--aspect", choices=("16:9", "9:16"), default="16:9")
    p.add_argument("--language", default="hi")
    p.add_argument("--voice-engine", choices=("google", "edge"), default="google")
    p.add_argument("--voice", default=None)
    p.add_argument("--max-steps", type=int, default=6)
    p.add_argument("--voice-now", action="store_true", help="Also generate voiceover WAVs")
    p.add_argument("--stills", action="store_true", help="Also render preview PNG stills")
    p.add_argument("--build", action="store_true", help="Also generate voiceover and render final MP4")
    p.add_argument("--force", action="store_true")
    args = p.parse_args(argv)

    html_text, lesson_id, course_id, course_title = _load_lesson_source(args)
    out_dir = Path(args.out).resolve()
    for sub in ("recordings", "audio", "overlays", "out"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    plan_path = out_dir / "walkthrough.json"
    if plan_path.exists() and not args.force:
        raise SystemExit(f"ERROR: {plan_path} already exists (pass --force to overwrite)")

    mp_videos = _parse_media_plan_videos(Path(args.media_plan).resolve() if args.media_plan else None, lesson_id)
    plan = build_plan_from_html(
        html_text,
        lesson_id=lesson_id,
        course_id=course_id,
        course_title=course_title,
        aspect=args.aspect,
        language=args.language,
        voice_engine=args.voice_engine,
        voice_name=args.voice,
        media_plan_videos=mp_videos,
        max_steps=args.max_steps,
    )
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    errors, warnings, checked = wt.check_plan(out_dir, strict=False)
    for w in warnings:
        print(f"WARN: {w}")
    for e in errors:
        print(f"ERROR: {e}")
    if errors or checked is None:
        return 1

    wt.export_deliverables(out_dir, checked, errors, warnings)
    print(f"OK: generated {plan_path} | modes: {plan['contextAnalysis']['designDecision']}")

    if args.voice_now or args.build:
        import voice_walkthrough as vw

        vw.generate_voiceover(out_dir)
    if args.stills:
        import build_walkthrough as bw

        bw.build_walkthrough(out_dir, stills_only=True)
    if args.build:
        import build_walkthrough as bw

        bw.build_walkthrough(out_dir, stills_only=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
