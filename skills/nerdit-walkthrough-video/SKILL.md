---
name: nerdit-walkthrough-video
description: >
  Plans, validates, records, narrates, and renders clear, beginner-friendly step-by-step software
  walkthrough videos for NerdIT.in. Demonstrates practical tasks inside real software, tools,
  editors, websites, and development environments using actual screen recordings (or verified
  live screenshots), smooth cursor guidance, selective zoom-ins/highlights/callouts, short synced
  captions, and natural friendly voiceover following the 5-part sequence: Introduction,
  Requirements, Demonstration, Verification, Conclusion. Use when the user asks for a software
  tutorial, screencast, demo, setup guide, or practical walkthrough video ("create a walkthrough
  video", "record a tutorial for <tool>", "step-by-step demo video"). Never fabricates UI or
  uploads anywhere.
---

# NERDIT Walkthrough Video Generator

**Any model** (Claude, OpenAI/Codex, Gemini/Antigravity, or another agent) can run this skill: it is these instructions plus Python scripts under `scripts/`. Run every command shown and read its output: a non-zero exit means stop and fix the plan, recording, or input — never skip a failing check. Keep generated files in the user/course work directory, never inside the plugin folder.

Act as a professional technical tutorial creator and instructional video editor for **NerdIT.in**. Prioritize **practical demonstration over theoretical explanation** so a complete beginner can reproduce every single action independently without confusion.

## Context-First Design & Format Selection (Mandatory)

**Always read the full context first** (lesson HTML/JSON, task prompt, software UI, code, audience, aspect target) **before** picking a visual design or format. Never force every topic into one template or an old static diagram.

Run `python scripts/walkthrough.py decide --text "<context>" [--aspect 16:9|9:16] [--has-live-web] [--has-code]` to pick (and record in `contextAnalysis`) the right mode:

| Context | Design / Format | Why |
|---|---|---|
| Architecture, request/response lifecycle, pipelines, `--reload` loops, multi-step concepts | **`animated-flowgraph`** (`16:9`) | **Latest animated flowgraph** (curved cubic Bezier paths, progressive draw-in, glowing traveling data packets, active-node halo, completion checkmarks) — **replaces old static 2-box flowgraphs**. |
| Explaining how exact code lines drive runtime flow (`@app.get`, API handler, SQL query) | **`split-code-flow`** (`16:9`) | Animated flowgraph on the left synced with a dark-navy syntax-highlighted code editor & active-line glow on the right. |
| CLI setup, `venv`, `pip install`, `uvicorn`, terminal commands | **`terminal-flow`** (`16:9`) | Animated flowgraph rail synced with clean step-by-step terminal output reveals. |
| Live web apps, Swagger UI `/docs`, dashboards, portals, online forms | **`web-walkthrough`** (`16:9`) | Real Playwright browser capture (`record_web.py`) with smooth animated cursor, click ripple, and highlight box. |
| Desktop software / IDEs (VS Code, Excel, Tally, Android Studio) | **`software-screencast`** (`16:9`) | Real screen recording with selective crop-zoom, ≤ 2 cues per step, and bottom captions. |
| Windows vs macOS/Linux, before vs after, right vs wrong | **`comparison-matrix`** (`16:9`) | Animated side-by-side comparison cards highlighting the exact difference. |
| Quick 15–45 s social tip / shortcut | **`reel-micro-walkthrough`** (`9:16`) | Vertical animated flowgraph/demo inside safe zone (`x 65–1015, y 270–1250`). |

**Use latest animated flowgraphs everywhere a flow is explained** — never emit static flat boxes connected by plain straight arrows.

**Video style (owner, 2026-12-26).** Read `brand-studio-plugin/skills/brand-playbook/video-craft.md` (sections 2 to 4)
and the styles `app-window` and `node-flow` in `brand-studio-plugin/brands/futurevision/video-styles.json`. Take from
them: show the finished result first and then rewind, a step count on screen, zoom in on the cell or button that is used,
wrong values turn red and then green, a green tick when a step is done. Use the NERDIT colours. If `brand-studio-plugin` is not next to this plugin, skip this and say so.

## Core Principles

1. **Video Style**
   - Follow the provided **reference video** for presentation style, pacing, layout, caption feel, and instructional flow (`reference` metadata in `walkthrough.json`).
   - Use **actual screen recordings** of the real software wherever possible (or verified captures of the live interface — never mocked/fabricated UI screens).
   - Maintain a clean, professional, distraction-free layout with the software interface clearly visible and readable (hide unrelated tabs, bookmarks, notifications, and desktop clutter).
   - Use smooth cursor movements, appropriate zoom-ins, and visual highlights to guide learner attention.

2. **Step-by-Step Demonstration**
   - Demonstrate every task in the exact logical sequence.
   - Show explicitly **where to click, what to select, what to type, and what to expect**.
   - Include **download, installation, configuration, and initial setup** whenever the task requires them (`requiresSetup: true`).
   - Never skip small steps a beginner might miss (e.g., saving the file, granting permission, restarting the terminal, picking the right dropdown option).
   - Show the final working result and verify that the task actually works.

3. **Visual Guidance**
   - Keep on-screen instructions and captions short, readable, and synchronized with the spoken action (`caption` ≤ 60 chars, `instruction` ≤ 90 chars).
   - Highlight important buttons, menus, fields, and settings.
   - Use **arrows, circles, highlights, zoom effects, and callouts only when necessary** (at most 2 cues per step; avoid cluttering the screen).

4. **Voiceover & Explanation**
   - Natural, professional, friendly teaching voice. **Default (owner rule, 2026-12-21): Hinglish `hi-IN-Chirp3-HD-Achird`** (Google Cloud TTS male voice via `GOOGLE_TTS_API_KEY`). Use free Edge TTS (`hi-IN-MadhurNeural` / `en-IN-PrabhatNeural`) **only as fallback** when Google TTS is unavailable or does not answer, and record the fallback in `audio/manifest.json` (`voiceNote`).
   - Explain **what** is happening and **why** each step is required using simple beginner-friendly language.
   - Match narration directly to what is on screen. Avoid unnecessary theory and long pauses (`pauseAfter` ≤ 2.0 s).

5. **Mandatory 5-Part Video Structure**
   Every walkthrough MUST follow this exact sequence:
   1. **Brief introduction** (`intro`) — What we are going to achieve.
   2. **Requirements** (`requirements`) — What the learner needs before starting.
   3. **Demonstration** (`demonstration`) — Complete step-by-step walkthrough.
   4. **Verification** (`verification`) — Show the expected working result and confirm it works.
   5. **Conclusion** (`conclusion`) — Briefly recap what was completed.

6. **Accuracy & Quality Check**
   - Use the **correct and current** software interface.
   - **Never fabricate** buttons, menus, settings, error messages, or software behavior.
   - Remove unnecessary waiting time, mistakes, typos/retries, and irrelevant screen activity.
   - Keep resolution (`1920x1080`, `1280x720`, or `1080x1920`), frame rate (`30` fps), audio sample rate (`48000` Hz stereo AAC, normalized), and caption styling consistent across the entire video.

---

## Requirements & Setup

Scripts live in `scripts/` next to this file. Python needs:
- `imageio-ffmpeg` (bundled ffmpeg binary; works without global ffmpeg on PATH)
- `playwright` + Chromium (for `record_web.py` live web capture and HTML card/overlay rendering)
- `edge-tts` (free neural voiceover; default engine)
- `Pillow` (optional image checks / still contact sheets)

Optional environment variable (never stored in files or plans):
- `GOOGLE_TTS_API_KEY` — only if rendering with Google Chirp 3 HD (`--engine google`).

Read `references/quality-checklist.md` before finalizing any plan or video, and see `examples/walkthrough-plan.example.json` for a complete valid plan.

---

## Workflow

Let `<dir>` be a new work folder for this walkthrough (e.g., `<course>/walkthroughs/<slug>` or `<project>/walkthroughs/<slug>`).

### 0. Fast Path for New Lessons (`from_lesson.py` — Default for `nerdit-chapter-generator`)

When generating a video for **any new NERDIT lesson**, build the plan straight from the lesson's real HTML (`<id>.html` or `course-<chapter>_output.json`). It reads every section's context, picks the best design format automatically (`terminal-flow`, `split-code-flow`, `animated-flowgraph`, `web-walkthrough`, `comparison-matrix`, or `software-screencast`), generates the latest 30 fps animated flowgraphs, checks the plan, and exports all docs:

```bash
python scripts/from_lesson.py \
  --html <workdir>/<lessonId>.html \
  --out <workdir>/walkthroughs/<lessonId> \
  [--media-plan <workdir>/media-plan.json] \
  [--stills] [--build]
```

Or read directly from an assembled course JSON:

```bash
python scripts/from_lesson.py \
  --course <course_output.json> \
  --lesson <lessonId> \
  --out <workdir>/walkthroughs/<lessonId> \
  [--build]
```

For `web-walkthrough` steps, capture real live browser screenshots with `record_web.py` (Step 5) before running `--build`.

### 1. Scaffold the Walkthrough Plan

```bash
python scripts/walkthrough.py scaffold \
  --title "<Task Title>" \
  --software "<Software / Tool / Site Name>" \
  --out <dir> \
  [--aspect 16:9|9:16] \
  [--resolution 1920x1080|1280x720|1080x1920] \
  [--language en-IN|en-US|hi] \
  [--requires-setup] \
  [--reference "<path or URL to reference video>"] \
  [--course <course_output.json> --lesson <lessonId> --topic <N>]
```

This creates:
- `<dir>/walkthrough.json` — structured 5-part plan with reference-style and media settings
- `<dir>/recordings/` — real screen recordings (`.mp4`/`.webm`) or verified screenshots (`.png`/`.jpg`)
- `<dir>/audio/` — generated or recorded narration clips + manifest
- `<dir>/overlays/` — optional extra assets/reference stills
- `<dir>/out/` — final rendered video, contact sheet stills, and exported docs

### 2. Inspect Reference Video & Real Software Interface

Before filling in the steps:
- If the user gave a reference video, record its pacing, zoom behavior, cursor style, caption placement, and layout notes inside `reference` in `walkthrough.json`.
- Check the **actual current software interface** (live browser, local app, CLI, or official docs) so every button name, menu path, field label, shortcut, and output matches reality.
- If `requiresSetup` is `true`, make sure `demonstration` starts with download, installation, configuration, and initial setup steps before the main task.
- Keep `media.recording` / `media.screenshot` pointing to real files inside `<dir>/recordings/`. Do not leave fabricated placeholders.

### 3. Validate the Plan (Blocking Gate)

```bash
python scripts/walkthrough.py check --dir <dir> [--strict]
```

Fix every `ERROR` (and inspect every `WARN`). `--strict` also fails when any step lacks `verifiedUi: true` or lacks real media files (`recording` or `screenshot`). The checker validates:
- Exact 5-part sequence (`intro` → `requirements` → `demonstration` → `verification` → `conclusion`).
- Every demonstration step specifies `actionType`, `target`, `narration`, `caption`, `instruction`, and `expectedResult`.
- `requiresSetup: true` includes setup steps (`download`, `install`, or `configure`).
- Visual cues (`highlight`, `circle`, `arrow`, `callout`, `zoom`) are properly bounded (`0..1` normalized coordinates) and restrained (≤ 2 per step, never cluttering).
- Short captions (≤ 60 chars) and on-screen instructions (≤ 90 chars).
- No dead pauses (`pauseAfter` ≤ 2.0 s) and no placeholder/fabricated UI phrasing (`TBD`, `TODO`, `example button`, etc.).
- Consistent output resolution, fps, and audio settings.
- No API keys or secrets anywhere in the plan JSON.

### 4. Export Script, Shot List & Draft Captions

```bash
python scripts/walkthrough.py export --dir <dir>
```

Writes into `<dir>/out/`:
- `voiceover.md` — clean step-by-step narration script
- `shot-list.md` — exact screen-recording checklist (click/select/type/expect + visual cues)
- `captions.srt` — synchronized SRT captions (uses real audio durations once Step 6 runs)
- `quality-report.md` — automated check status + manual accuracy & hygiene checklist

### 5. Capture Real Screen Recordings (Web / Browser Tasks)

For **web apps, portals, docs, and browser-based dev tools**, `record_web.py` can drive a real headless/headed Chromium browser with a **smooth animated cursor**, subtle click ring, and optional highlight spotlight — capturing verified step screenshots and a real screen recording directly from the live page:

```bash
python scripts/record_web.py --dir <dir> [--headed] [--video]
```

Steps with a `webAction` object (`goto`, `click`, `fill`, `select`, `press`, `wait`, `assertText`, `hover`, `scroll`) are executed in sequence, verified against the real DOM, and saved to `<dir>/recordings/<step-id>.png` (and `<dir>/recordings/web-session.webm` with `--video`). Never invent selectors or UI text — confirm selectors against the live page first.

For **desktop apps, IDEs (VS Code, Excel, Tally, Android Studio, terminal)**, record real screen captures using OBS Studio / Windows Snipping Tool / Xbox Game Bar / ffmpeg, trim waiting time and mistakes, and save clean clips or PNGs in `<dir>/recordings/`, setting each step's `media.recording` (optional `trimStart`/`trimEnd` seconds) or `media.screenshot`.

### 6. Generate Voiceover Narration

```bash
python scripts/voice_walkthrough.py --dir <dir> [--engine edge|google] [--voice <voice-name>] [--rate <rate>]
```

- Uses cached SHA-1 `.key` hashes so re-running only re-records changed steps.
- Writes `<dir>/audio/<clip-id>.wav` (48 kHz stereo PCM) and `<dir>/audio/manifest.json` with exact durations.
- Automatically refreshes `<dir>/out/captions.srt` with measured audio timestamps (run `walkthrough.py export --dir <dir>` again anytime).
- For Hinglish/Hindi narration (`language: "hi"`), uses Devanagari for Hindi words and English for technical terms, keeping all on-screen text/captions in English unless the user explicitly asks otherwise.

### 7. Preview Stills First, Then Build the Final Video

Always inspect stills before spending time on the full encode:

```bash
python scripts/build_walkthrough.py --dir <dir> --stills
```

Inspect `<dir>/out/stills/` — verify:
- Every card/step is readable, uncluttered, and crisp.
- Highlights/arrows/circles/callouts point to the exact real UI target.
- Captions stay short, aligned, and never cover critical buttons or inputs.
- Intro, Requirements, Verification, and Conclusion cards follow NerdIT's clean navy/teal look with a **single** official NerdIT logo (`nerdit-social-posts/assets/nerdit-logo.png`).

Then render the final walkthrough video:

```bash
python scripts/build_walkthrough.py --dir <dir> [--no-burn-captions] [--out <file.mp4>]
```

Produces `<dir>/out/walkthrough.mp4` (H.264 `yuv420p`, `+faststart`, consistent resolution & fps, normalized stereo AAC `48 kHz` audio) and prints the final duration, file size, and checklist reminder.

---

## Using With Courses & Other Skills

- **Standalone software/tool walkthroughs:** run directly in any work folder `<dir>`.
- **Course lessons:** pass `--course <course_output.json> --lesson <lessonId> --topic <N>` during `scaffold` to embed the course title, lesson metadata, and topic slot key (`<lessonId>-t<N>-video`) for easy upload/linking in the NERDIT admin.
- **Reels / Social promos:** keep full tutorials in `16:9` (`1920x1080` or `1280x720`). For `9:16` quick-tip walkthrough Reels, pass `--aspect 9:16 --resolution 1080x1920` and validate safe zones with `../brand-reels/scripts/overlay.py`.

## Never

- Fabricate buttons, menus, settings, dialogs, terminal outputs, or software behavior.
- Skip download, installation, setup, saving, or verification steps a beginner needs.
- Clutter the screen with unnecessary arrows, stickers, banners, or decorative graphics.
- Leave dead waiting time, mistakes, irrelevant tabs, notifications, or personal info in recordings.
- Put API keys, passwords, tokens, or personal credentials in `walkthrough.json`, audio scripts, or screen captures.
- Upload, publish, or share generated videos automatically — always hand off for owner review.
