---
name: nerdit-chapter-generator
description: >
  Generates a structured NERDIT LMS course JSON for a chapter. Use this skill whenever
  a user uploads a `course-[chaptername]_input.json` file and wants to produce a
  corresponding `course-[chaptername]_output.json` — a full course object with
  course-level metadata, a top-level assessment question bank, per-lesson HTML content,
  durations, per-lesson quiz questions, and a `lessonIds` index. Trigger on any mention
  of: generating lesson content, NERDIT LMS, course JSON, chapter JSON, input structure
  JSON, nerdit-wrapper, nerdit lessons, or any request to convert a chapter input JSON
  into a course output JSON. Even if the user simply says "generate the lesson" or
  "process my input JSON", use this skill.
---

# NERDIT Chapter Content Generator

## Running on any model (Claude, OpenAI/Codex or another agent)

This skill is plain instructions plus Python scripts; any model that can read files, write
files and run shell commands can follow it. Read each step in order and do exactly what it says.

- **`${CLAUDE_PLUGIN_ROOT}`** means the plugin's root folder: the folder that holds `skills/`
  and `agents/`. If your tool does not set this variable, write that folder's path in its place.
- **Subagents.** When a step says to spawn `nerdit-lesson-writer` or `nerdit-qa-validator` and
  your tool cannot start subagents, do that agent's job yourself: read
  `${CLAUDE_PLUGIN_ROOT}/agents/<name>.md` in full and follow it exactly, one lesson at a time.
- **Models (owner, 2026-11-27: save Claude tokens).** In Claude Code the agent files set the model:
  `nerdit-lesson-writer` runs on Sonnet, `nerdit-qa-validator` on Haiku. Do not pass a `model`
  override when spawning them; the GATE and `verify_course.py` hold the quality bar on any model.
  Only a lesson that still fails its GATE after the hook's fix rounds goes back to the main model.
- **Scripts decide; never guess their result.** Run every command shown, read its output, and
  act on its exit code: `0` = pass, go on; `1` = the content is wrong, fix what the lines name;
  `2` = the environment is missing something (an engine, a Python version, a file), fix the
  environment and run again. Never treat `2` as a pass and never skip a check.
- **Python:** run the scripts with Python 3.12 or newer. Some checks also need the Pyodide
  engine (`npm ci` in `tools/pyodide/`) or Python 3.14 / 3.12 installed: they say so with exit 2.
- **Copy, do not invent.** Markup, class names, file names and JSON fields come from
  `references/CORE.md` and the agent files. When unsure, re-read the rule instead of guessing.

## Course world (optional; required when a course declares one)

When `course-<chapter>_world.json` accompanies the input, resolve it with
`scripts/make_world_data.py --world <world.json> --out-dir <workdir>` and pass
`--world <world.json>` to `scripts/check_input.py --strict`, `scripts/gate_lesson.py`
and `scripts/verify_course.py --contract v11`. Run `scripts/check_world.py --world
<world.json> --course <output.json>` and `scripts/check_case.py --world <world.json> --course
<output.json>` (topic first, case study second, CORE.md §2) before QA. Follow `references/worlds/README.md`.
Without a world file, existing course behavior is unchanged.

Every writer receives WORLD_PATH, WORLD_DATA_PATH and its LESSON_STAGE, along with
the world's cast, arc and generated-row summary. Pass the same world and cast to
the illustrator. Use slices of those records, not new names or prices. Show the
course map below the overview, mark the current stage, and disclose synthetic data
before its first table. Intentional defects must name entity, row, column and exact
JSON value in a seed comment and use a column listed in `messiness`.

For an existing course, preserve its reviewed records. A freshly generated sample
world is never a substitute for its live export. Compare the live export against
the reviewed local lessons before starting an update. Follow any course-specific
pilot review checkpoint before refreshing the remaining lessons.

## Overview

This skill processes an uploaded `course-[chaptername]_input.json` file — a JSON array
of `{id, title, description}` lesson entries — and produces a `course-[chaptername]_output.json`
file: a single **course object** (not a bare array). For each lesson entry in the input, it
generates complete HTML lesson content styled with NERDIT LMS classes (targeting `css8.css`),
an estimated lesson duration, and 6 multiple-choice quiz questions derived from that lesson's
generated content — 3 of which live on the lesson itself and 3 of which feed the course's
top-level `assessment.questions` bank. Course-level fields outside of `lessons`/`lessonIds`/
`assessment.questions` are fixed defaults or current system-time timestamps — never derived
from the input.

---

## Multi-Agent Architecture

This skill is the **orchestrator**. It does not write lesson HTML or quiz questions itself —
it delegates to two specialized subagents (bundled in `agents/`) and assembles their output:

| Agent | Job | Runs |
|---|---|---|
| `nerdit-lesson-writer` | Writes one lesson's HTML fragment to `<workdir>/<id>.html`, its 6 MCQs to `<workdir>/<id>.quiz.json`, **and** its concept manifest to `<workdir>/<id>.concepts.json`; returns the three paths | Once per lesson, in parallel |
| `nerdit-qa-validator` | Read-only checklist pass over the script-assembled output file | Once, after assembly |

Why: each lesson's generation is independent and reference-heavy (the two reference files
alone are ~4,000 lines), so isolating each lesson in its own subagent context keeps quality
high and keeps this orchestrator's own context light regardless of chapter size. Generating
each lesson's questions in the same turn that wrote its HTML avoids re-reading the fragment
from disk in a second agent. Running lessons in parallel also cuts wall-clock time on
multi-lesson chapters.

**Delegation flow:**

1. Pre-flight and parse the input array (Step 1) and choose the run workdir (Step 6's
   destination).
2. Spawn one `nerdit-lesson-writer` agent per lesson. Independent lessons have no dependency
   on each other — launch them together in one batch of parallel Agent calls. Pass each agent:
   the lesson's `id`/`title`/`description`, the chapter name, whether this is a multi-lesson
   chapter (so it prefixes internal HTML ids), the lesson's **curriculum context** —
   `PRIOR_TOPICS` (title + description of every earlier lesson, in input order) and
   `UPCOMING_TOPICS` (title + description of every later lesson) — `HTML_PATH =
   <workdir>/<id>.html`, `QUIZ_PATH = <workdir>/<id>.quiz.json`, and
   `CONCEPTS_PATH = <workdir>/<id>.concepts.json`. Each returns only `FILE:`, `QUIZ:` and
   `CONCEPTS:` path lines — no file content ever enters your context. The curriculum context
   is static per lesson (computed from the input array alone), so it does not break the
   parallel batch.
3. Run `scripts/render_screens.py` (Step 3b) to draw every complex app screen the writers
   described, then run `scripts/assemble_course.py` (Step 4) to build the full `course-<chapter>_output.json`
   from the input, the `<id>.html` files, and the `<id>.quiz.json` files. The script owns all
   course defaults, ids, timestamps, durations, and `assets`.
4. Run `scripts/check_sequence.py --strict` (Step 4b) — deterministic, zero tokens. Exit 2
   means a lesson reaches for a construct a later lesson owns: regenerate that lesson with
   the violation lines, re-draw its screens (Step 3b), re-assemble, re-check, and do not
   proceed until it exits 0.
5. Run `scripts/verify_course.py --contract v11` (Step 4c) — deterministic, zero tokens, and
   the gate that keeps the model from regenerating good lessons. Fix everything it reports
   before spawning QA; it is authoritative on every check it makes.
6. Spawn `nerdit-qa-validator` once against the assembled output file (Step 5) for the
   judgment-only checks the scripts cannot make. On a `FAIL` that is genuinely the agent's to
   own, re-run that lesson's `nerdit-lesson-writer` with the exact lines, re-draw its screens
   (Step 3b), re-assemble, re-verify. **At most 2 regeneration attempts per lesson** (Step 4c) — then stop and report.
   Then deliver (Step 6).
7. **Small fixes are yours, not a writer's (owner, 2026-11-07).** A fix of a few lines (a
   `pip install` line, a wording or cross-reference change, deleting a workaround line) is
   edited by you, the orchestrator, on the exact lines; then re-run `gate_lesson.py` for that
   lesson, which proves the fix. Resuming a finished writer re-reads its whole transcript
   (~200k tokens for a one-line fix on the FastAPI course; seven such fixes cost ~1.7M). Send
   a writer only work that needs rewriting: a code walk, a new or reshaped section, a capstone
   milestone. After a prose-only edit, set the lesson's `<id>.video.json` `htmlSha256` to the
   new HTML's hash when the video part does not quote the changed text; otherwise rewrite the
   video part.

**Lessons from the FastAPI course (owner, 2026-11-07)** — do these before spawning writers:
- Run `check_sequence.py` with `--concepts-dir <workdir>`; without the manifests it guesses
  ownership from titles and reports dozens of false violations.
- Tell every writer to keep its helper scripts in a folder named after its lesson id. Two
  parallel writers both saved `mkvideo.py` in the shared scratchpad and one rewrote the other
  lesson's video part.
- In a FastAPI/Starlette course, list `httpx2` (not `httpx`) in the requirements: Starlette
  1.10's `TestClient` deprecates `httpx`, and writers otherwise hide the warning with
  `warnings.filterwarnings` lines that later have to be removed from every lesson.
- List every package a lesson imports directly (for example `starlette`) in the requirements;
  `check_offline_outputs.py` fails on an unlisted import.

If the chapter has exactly one lesson, the parallelism in step 2 is moot but the same
delegation still applies — do not write lesson content directly in the orchestrator.

---

## Reference Files (authoritative — consult these at every step)

These two files are **bundled with this skill** in the `references/` directory. **Read them in full
before generating any content** — they are the single source of truth for every class name, block
structure, and formatting rule.

| File | Authority for |
|------|---------------|
| `references/CORE.md` | **The lesson rules, subject-agnostic.** Fixed skeleton, language rules, example units with mandatory outputs, predict/fill-blank practice, visual decision table, banned-component list, shared script helpers |
| `references/figures.md` | **The fifteen figure templates, plus app screens (§16) and scenes (§17)** and the figure rules (R10–R15, icon set). CORE.md §7's Visual Map picks the visual; this file carries the exact markup for it. Every concept section gets one main visual — copy a template, swap the labels, never improvise an SVG when one fits |
| `references/voice.md` | Banned phrases and voice rules, enforced by `check_prose.py` |
| `references/runners/<runner>.md` | **One runner's markup contract.** `sql`, `python`, `excel`, `plot`. Exactly one is passed per lesson — see Step 2b |
| `references/sim.md` | **The experiment (`nerdit-sim`) contract**: spec, Python model, ready-made pictures. A writer reads it only for a lesson that gets one; `check_sims.py` (in the gate and `verify_course.py`) runs every model offline. The renderer is `references/nerdit-sim.js`, served by the website from its root |
| `references/css8.css` | The base NERDIT LMS stylesheet — class names, color tokens, design variables (v9 lessons use these base classes; `css9-simple.css` is additive on top). When in doubt about exact markup a class expects, grep this file |
| `references/css9-simple.css` | Additive v9 patch loaded after `css8.css` — defines `nerdit-syntax`, `nerdit-example`, `nerdit-output`, `nerdit-demo-table`, `nerdit-figure`, `nerdit-predict`, `nerdit-fillblank`, `nerdit-tryit`, and the Excel widgets |
| `references/css10-brand.css` | Brand v2 token override (colours only). Never target it from lesson HTML; it declares no component classes |
| `references/nerdit-excel-engine.js` | Formula evaluator, sheet renderer, and pivot builder for Excel lessons. Ship it alongside the lesson HTML (Excel has no embeddable engine like sql.js or Pyodide) |
| `references/nerdit-plot-runner.js` | Runs Matplotlib via Pyodide and renders the resulting figure. Ship it alongside data-visualization lesson HTML |

### Lesson style

Every lesson follows `CORE.md` — wrapper `nerdit-wrapper nerdit-simple`.
It is the only style.

More reference files live in the same `references/` directory and are the **authoritative
schema example** for this skill's output — study them before assembling (Step 4):

| File | Authority for |
|------|---------------|
| `references/course-introduction-to-langchain-and-llm-applications_input.json` | Exact input schema — array of `{id, title, description}` |
| `references/course-introduction-to-langchain-and-llm-applications_output.json` | Exact output schema — course-level field set and order, `assessment` shape, per-lesson field set and order, `lessonIds` |
| `references/course-fastapi-beginner-to-intermediate_input.json` | The optional `outline` field in use — every lesson lists its source notes' numbered subtopics, code terms in backticks. Copy this shape when a course comes from notes or a syllabus |
| `references/course-sample-mixed_input.json` | The optional `runner` field in use — one chapter mixing all four runners (`sql`, `python`, `excel`, `plot`) across its lessons |
| `references/course-sample-mixed_output.json` | Proof the `runner` field never reaches the output, and the correct root-relative `assets` URL for each of the four engines |

If the user attaches their own sample input/output pair for the current chapter, prefer those
for field ordering/tone, but the bundled reference pair remains the schema source of truth.

> **The reference outputs are a schema model, not a teaching model.** The LangChain
> reference was generated before the sequencing rule existed, and its lesson 1 demonstrates
> `LLMChain` — which lesson 8 teaches. Copy its field shapes; never copy its habit of
> reaching forward for a construct. `scripts/check_sequence.py` reports that exact defect
> on it, on purpose.

**`CORE.md` is the single source of truth** for what a lesson may and may not contain.
A runner fragment adds one widget contract on top of it and overrides nothing.

---

## Converting an old course to v9 (optional — reform)

To rebuild an existing `*_output.json` in v9 (reshape the old material, not regenerate blind),
run the converter first, then the normal pipeline in reform mode:

1. `python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/input_from_output.py"
   --in <old_output.json> --workdir <workdir> [--chapter <slug>]` → writes
   `course-<chapter>_input.json` and `<workdir>/_src/<id>.html` (each old lesson's HTML).
2. Run Steps 1–6 on that input, but pass each `nerdit-lesson-writer` its
   `SOURCE_PATH = <workdir>/_src/<id>.html` so it reshapes the old material into v9.
3. A lesson whose old content was empty has no usable source — generate it fresh (omit `SOURCE_PATH`).

For a brand-new course (no old JSON), skip this section and start at Step 1.

## Refreshing a finished course (optional — refresh mode)

To improve finished lessons without rewriting them (new figures, SQL layout, less code, or
shorter prose with code walks — `concise`, which never changes code, outputs or seeds):

1. Copy each lesson's three files into `<workdir>/_before/`.
2. Run one `nerdit-lesson-writer` at a time with `SOURCE_PATH = <workdir>/_before/<id>.html`,
   `REFRESH = figures[,sql-layout][,trim][,concise]` and the usual `HTML_PATH`, `QUIZ_PATH` and
   `CONCEPTS_PATH`. Pass the same list to `gate_lesson.py --modes`.
3. Draw the lesson's screens (figures.md §16), then gate it:

       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/render_screens.py" --dir <workdir> --id <id>
       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/gate_lesson.py" --input <input.json> --dir <workdir> --id <id> --before-dir <workdir>/_before --modes figures,sql-layout

   The gate runs verify (v11), the SQL output check, the SVG checks, `scripts/check_screens.py`
   (screen specs, the sync rule, stale drawings, click-paths with no screen), `check_prose.py`
   and `scripts/check_refresh.py`. At most 2 attempts per lesson, then stop and report.
4. Assemble as in Step 4, then write the image briefs as in Step 5b.

## Previewing a course

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/build_preview.py" --course <course.json> --out <preview.html>

One page with every lesson, the site's styles and the site's code colours. Open it in a browser.

## Step 1 — Detect and Read the Input File

1. Look for the uploaded file matching the pattern `course-[chaptername]_input.json`.
   - The `[chaptername]` token is a variable slug (e.g., `numpy-fundamentals`,
     `introduction-to-langchain-and-llm-applications`). Extract it from the filename by
     stripping the `course-` prefix and `_input.json` suffix.
   - If the user's file uses the older `input_[chaptername]_structure.json` naming, still
     process it the same way — extract `[chaptername]` and proceed; the *output* must still
     use the new `course-[chaptername]_output.json` naming and course-object schema below.
2. Parse the file as a JSON array. Each element is a lesson object with the fields:
   - `id` — unique lesson identifier string
   - `title` — lesson title string
   - `description` — short lesson description string
   - `runner` — *optional*. One of `sql`, `python`, `excel`, `plot`, `none`. Selects the
     runner fragment passed to that lesson's writer. Generation context only: it is never
     copied into the output, and the assembler ignores it.
   - `focus` — *optional*. `concept` or `hands-on` (default `hands-on`). Sets how much code the
     lesson shows (CORE.md §4). Like `runner`, it never reaches the output.
   - `outline` — *optional*. A list of strings: every subtopic the lesson must teach, in order,
     usually the numbered headings of the source notes. A `description` is one paragraph, so
     without it the writer covers what the paragraph names and drops the rest. Put code terms
     in backticks (``"Validate with `Path()` and `Query()`"``): the gate checks the tagged
     section shows them. Generation context only, never in the output. Over 15 items warns —
     split the lesson.
3. Resolve the runner for every lesson before spawning anything.
   - If `runner` is absent on some or all lessons, infer it from the chapter name and the
     lesson descriptions, then **print your per-lesson choice and get the user's
     confirmation before spawning any agent.** Inference costs nothing; twelve
     wrongly-generated lessons cost a full run.
   - If a `runner` value is not one of the five listed above, stop and show the valid
     values. Do **not** fall back to `none` — that would silently produce a whole chapter
     with no practice widgets.
4. **The array order is the course order** — lesson 1 is taught first, and a learner reaching
   lesson N has seen lessons 1..N only. Everything downstream depends on this, so before
   spawning anything, read the titles in order and check the syllabus builds up: does any
   lesson's subject depend on a topic that only appears *later* (a project lesson before the
   feature it uses, conditions after loops)? If so, list the inversions and ask the user
   whether to reorder the input. Never reorder it yourself — the order is theirs, and lesson
   ids often encode it.
5. Run the input pre-flight before generating anything:

       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_input.py" \
         --input <path to the input JSON>

   `ERROR` lines mean the input cannot produce good lessons — most often a `description`
   that repeats its `title` verbatim, which leaves the writer nothing to expand and leaves
   Step 4b guessing who owns each concept. Show them to the user and agree on real
   descriptions before spawning any writer. `WARN` lines are advisory.
6. Ask the user what the course assumes learners already know (e.g. "basic Python syntax",
   "SQL SELECT"). Keep the list — it becomes `--allow` in Step 4b. Without it, lesson 1 is
   checked against an empty world and legitimate prerequisite vocabulary reads as a forward
   reference. If the user has no answer, use an empty allowlist and say so.
7. Ask once whether the course gets videos (default **yes** for new courses/lessons). For new
   lessons, the **default video generator is `nerdit-walkthrough-video`** (context-first design
   selection + latest 30 fps animated flowgraphs replacing old static 2-box flowgraphs + live
   web/UI captures where needed + Hinglish `hi-IN-Chirp3-HD-Achird` voiceover). Run:
   `python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-walkthrough-video/scripts/from_lesson.py" --html <workdir>/<id>.html --out <workdir>/walkthroughs/<id> --media-plan <workdir>/media-plan.json [--stills|--build]`
   (keep `--video` / `VIDEO_PATH` as well when the owner also wants a single stitched
   `nerdit-story-video` YouTube `story.mp4` for the whole course).
8. If the file cannot be found or parsed, notify the user and stop.

---

## Step 2 — Generate Content for Each Lesson (delegated)

> **Timestamps + ids are the assembler script's job** (Step 4), not yours. Do not capture or
> pass `COURSE_TS` / `QID_SESSION_TS` / `QID_BATCH_TS`. `assemble_course.py` generates one
> consistent set at assembly time, so the course `id` suffix, `createdAt`/`updatedAt`, and every
> question id share the same session/batch pair by construction.

**Workdir:** decide the output directory up front (ask the user per Step 6's destination rules —
never the plugin folder). Every `<id>.html`, `<id>.quiz.json`, and the final output JSON live there.

**Pilot lesson first (owner, 2026-11-04).** Before launching the other writers, write ONE lesson
alone: the most code-heavy one (or the first, for a course without code), with its video part.
Gate it (`gate_lesson.py`), preview it (Previewing a course) and run its video pilot
(`nerdit-walkthrough-video/scripts/from_lesson.py` with `--stills` and `--build`, or
`nerdit-story-video` "Pilot first" when making a stitched full-course `story.mp4`). Run Step 4d
on the pilot lesson too, so its `MEDIA-PLAN.md` (one medium per place) goes with it. Show the owner
the page, the pilot clip and that media plan and wait for their OK; a place they change goes
through `plan_media.py set` (Step 4d) and a small fix of the lesson. A pattern they reject is then
fixed once, in the rules or the prompt, not in 28 lessons after a full run. Skip only when the
owner says so.

**After the owner's OK: run to the end.** (owner, 2026-12-01: a run stopped after the pilot and the
practice pack and video waited for a second request.) The OK covers the whole course and its video.
Do not stop to ask "shall I continue?" between these steps, on any model:
1. Write `<images>/video/pilot/OWNER_OK` (the date and the owner's words): the pilot clip is
   approved, so the video skill must not ask for a second pilot OK.
2. Spawn the remaining writers (Step 2b), then Steps 3b, 4, 4b, 4c, 4d, 5, 5b and, when any lesson has
   a files spec, the practice pack (Step 5c).
3. Stop once, for the only thing the owner must do: give them `<workdir>/images/PROMPTS.md` to make
   those images into `<workdir>/images/incoming/`, together with `<workdir>/MEDIA-PLAN.md` (Step 4d)
   so they see every place's medium before any illustration, motion or video is made. Skip this
   stop when Step 5b wrote 0 image briefs (motion visuals need nothing from the owner); the owner
   then sees `MEDIA-PLAN.md` with the delivery (Step 6). A change the owner asks for goes through
   `plan_media.py set` and the Step 4d change table, never a writer re-run.
4. When the owner says the images are in (straight away when step 3 was skipped): run the
   `nerdit-lesson-illustrator` skill's `apply`,
   then generate the lesson walkthrough videos with **`nerdit-walkthrough-video`**
   (`nerdit-walkthrough-video/scripts/from_lesson.py --course <course.json> --lesson <id> --out <workdir>/walkthroughs/<id> --media-plan <workdir>/media-plan.json --build`)
   — plus `nerdit-story-video` sections 2–3 (`place_video.py --media-plan`) when a single stitched
   full-course `story.mp4` was requested (Step 1.7), then `check_media.py final` (Step 4d), then
   the course bundle (Step 5d), and deliver it (Step 6).
The only other stops: a check that still fails after its fix rounds, or a missing tool (exit 2).

**No social posts** (owner, 2026-12-08). This run and its pilot make no social post, Reel, carousel,
story card or pack, and never ask whether to make one. That holds for the pilot, for the run to the end
after it, and after delivery, until the owner asks for a social post in their own message. The owner
makes a course's social posts separately, with Brand Studio and fresh Canva templates; those Reels
differ from the course video.

Process every lesson object in the input array. For each lesson:

### 2a. Preserve source metadata (copy exactly — no changes, no reformatting)

```
lesson.id    = input.id
lesson.title = input.title
```

`input.description` is **not** copied into the output lesson object (the new schema has no
per-lesson `description` field) — pass it to `nerdit-lesson-writer` as generation context only,
the same way `title` is used to inform content, but it does not appear in the assembled output.

### 2b. Delegate the lesson to `nerdit-lesson-writer`

Do not generate the HTML lesson yourself. Spawn the `nerdit-lesson-writer` agent for this
lesson (in groups of 3–4 in parallel — see the batching note below),
passing it: `id`, `title`, `description`, chapter name, whether this is a multi-lesson chapter,
`RUNNER` (the value resolved in Step 1), `FOCUS` (the lesson's `focus`, default `hands-on`), `OUTLINE` (the
lesson's `outline` as a numbered list, verbatim; omit when absent), `PRIOR_TOPICS` + `UPCOMING_TOPICS` (the curriculum
context — see below), `HTML_PATH = <workdir>/<id>.html`,
`QUIZ_PATH = <workdir>/<id>.quiz.json`,
`CONCEPTS_PATH = <workdir>/<id>.concepts.json`, `RULES = <the pack path>`, `ENV = <workdir>/_env.md` (below), and the lesson's
`GATE` command:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/gate_lesson.py" --input <input.json> --dir <workdir> --id <id> [--world <world.json>] [--new-course] --run-dir <workdir>/gate-run --requirements <course requirements.txt> [--capstone <workdir>/capstone]

The orchestrator must always pass `--new-course` for a new course: it turns on the new-course
rules, and icon rows and range bars (figures.md §19–20) fail the gate without it.

The writer runs it before returning and fixes what it prints, while the lesson is still in hand;
`--run-dir` also runs the lesson's offline examples and practice answers in real Python (one
venv per course, cached in `gate-run/venv`). Omit `--run-dir`/`--requirements` for a course with
no Python. You still run the gate yourself after it returns; a writer that reports PASS is rarely
resumed.

**Environment first (once per course, before the first writer):**

    python scripts/course_env.py --workdir <workdir> [--requirements <course requirements.txt>]

It installs the browser engine when missing, builds the gate venv once, and writes
`<workdir>/_env.md` (Python and package versions, engine state) and an empty
`<workdir>/_course_notes.md`. Exit 1 means something is missing: fix it before spawning. Pass
every writer `ENV = <workdir>/_env.md`; writers then never probe pip or install the engine.

**Course notes between groups:** a writer may return `NOTE: <what fails> → <what to write
instead>` lines after its paths: course-wide fixes (a library warning, an engine limit). Append
each new one to `<workdir>/_course_notes.md` as `- <note>` (skip duplicates) before spawning the
next group, so later writers apply it instead of rediscovering it.

**Spawn writers in groups of 3–4, not all at once.** Each finished group frees its context; a
usage limit that hits mid-course then stops at most one group, and the next session resumes from
the files already on disk instead of re-reading every running writer.

**Rule pack (saves tokens on every writer):** before spawning, run once per course
`python scripts/rules_pack.py --preset <preset> --runner <RUNNER> --out <workdir>`, and once more
with `--project` when the course has a capstone. It prints the pack path. Each writer reads that
one file instead of CORE.md, figures.md, voice.md, its runner fragment and deprecated.md (about
30% fewer characters for a Python course, and one read instead of five), and opens only the
figure templates it draws. Give the capstone lesson the `-project` pack. Always pass `--runner`
(use `none` for no runner): without it the pack holds only CORE.md and figures.md, and the
writer must open the other files itself.

**Video part (when the course gets a video, Step 1.7):** build the packs with `--video` too, pass
each writer `VIDEO_PATH = <workdir>/<id>.video.json` and add `--video` to its GATE command. The
writer returns a fourth line `VIDEO:`. After assembly, run
`python ../nerdit-story-video/scripts/storyplan.py merge --images-dir <images> --course <course.json>
--lessons-dir <workdir>`: it builds `plan.json` from every lesson's part and fails on a missing or
stale one (regenerate that lesson's writer). The video skill then writes only the intro and recap.

The writer returns three path lines (`FILE:`, `QUIZ:`, `CONCEPTS:`). Read none of the files
back into your context: the assembler consumes the first two in Step 4, and
`check_sequence.py` consumes the manifests in Step 4b.

**Curriculum context (mandatory — this is what keeps lesson N from using lesson N+1's
concepts):** the input array order **is** the course order. For lesson at index `i`, build:

- `PRIOR_TOPICS` — the `title` + `description` of every lesson at index `< i`, in order
  (empty for the first lesson)
- `UPCOMING_TOPICS` — the `title` + `description` of every lesson at index `> i`

Include both lists verbatim in the agent prompt. The writer treats `PRIOR_TOPICS` + its
own lesson as the learner's entire knowledge and must not put any `UPCOMING_TOPICS`-owned
construct in code — e.g. no loops inside the conditions lesson, no `LLMChain` inside the
prompt-templates lesson. Never spawn a writer without these two lists on a multi-lesson
chapter.

Before spawning, confirm `references/runners/<RUNNER>.md` exists on disk (skip this check when
`RUNNER` is `none`). If it does not, stop — an agent that proceeds without its fragment emits a
Try It block whose handler does not exist.

The agent owns
every content rule (skeleton, language, example/output, Try It, banned components, HTML hygiene)
and every question rule — see `agents/nerdit-lesson-writer.md`. It **writes the fragment to
`HTML_PATH`, the 6 questions to `QUIZ_PATH`, and the concept manifest to `CONCEPTS_PATH`**,
then returns only its three path lines. Duration is computed later by the assembler, and
question ids are assigned by it.

The quiz file holds two 3-item arrays, **without ids**:

- `lessonQuestions` — 3 questions, each `{text, options[4], correctOptionIndex}`
- `assessmentQuestions` — 3 *different* questions (not restatements of the lesson set), same shape

The concepts file holds two string arrays:

- `teaches` — the terms this lesson defines or introduces (5–20)
- `uses` — terms it leans on without defining; every one must come from this lesson or an
  earlier one

The manifest is what makes Step 4b's ownership a declared fact instead of a guess from the
title and description, and it is the only way a *prose-level* forward reference is caught —
a lesson that explains embeddings three lessons early has no telltale code to scan.

---

## Step 3 — (removed)

The `meta.json` sidecar is gone: `nerdit-lesson-writer` writes each lesson's questions
straight to `<workdir>/<id>.quiz.json`, and `id`/`title` reach the assembler from the input
file it already reads. Nothing to do here — go to Step 3b.

`description` remains generation context only — it is passed to the agent but never appears in
the assembled output.

---

## Step 3b — Draw the screens (deterministic script)

Writers describe app click-paths and scenes as specs (figures.md §16–17); they never draw them.
Before assembling, draw every complex screen (type A) in the app's own colours:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/render_screens.py" --dir <workdir>

Then draw every icon row and range bar (figures.md §19–20, new courses only) in the course colours:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/render_pictures.py" --dir <workdir>

Same exit codes: 1 lists each problem (a label or number the lesson does not contain, an icon
outside the list, a label too long for its card) and writes nothing. `scripts/check_pictures.py`
is the same check. `gate_lesson.py` runs it too but accepts a picture that is not drawn yet (the
writer never draws); Step 4c needs every drawing.

Exit 1 lists each spec problem: a word the lesson does not contain, a view too wide for a phone,
a formula the Excel engine cannot compute. Nothing is written until every lesson is clean. Fix
it with the lesson's writer (it counts toward the regeneration budget), then run it again.
`scripts/check_screens.py` is the same check, run by `gate_lesson.py`.

## Step 4 — Assemble the Output JSON (deterministic script)

Run the bundled assembler via Bash. It reads the input file, every `<workdir>/<id>.html`, and
every `<workdir>/<id>.quiz.json`, then writes the full course object — course-level fixed defaults, `id` +
`createdAt`/`updatedAt` from one timestamp, all question ids (one shared session/batch pair),
per-lesson `content` + computed `duration` + engine `assets`, the `assessment` bank (all
`assessmentQuestions` concatenated in lesson order, `passingScore` 70, `examQuestionCount` 20),
and `lessonIds`. It also folds code-walk steps that re-explain a line an earlier lesson walked
(`fold_repeats.py`, zero tokens), so no writer reads earlier lessons and no lesson is regenerated
for a repeat:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/assemble_course.py" \
      --chapter <chaptername> \
      --input   <path to the input JSON> \
      --html-dir <workdir> \
      --out     <workdir>/course-<chaptername>_output.json

You own none of the schema details — they live in the script and are checked in Step 5. If the
script prints `WARNING missing HTML` or `WARNING missing quiz`, that lesson's agent failed to
write one of its two files: re-run that lesson's `nerdit-lesson-writer`, then re-run the script.
If it exits 2 with an `ERROR:` naming a lesson and a `.quiz.json` path, that file is malformed —
re-run that lesson's agent and re-assemble.

The script also prints the assembled **Firestore document size**. The whole course object is
stored in a single Firestore document (hard cap 1,048,576 bytes). If it prints a size `WARNING`
(over the ~1 MB budget), **surface that to the user** and recommend splitting the chapter into
fewer lessons — the report lists the heaviest lessons. Pass `--strict` to make the script fail
the run instead of warning.

---

## Step 4b — Check Concept Sequencing (deterministic script, blocking)

Run the sequencing checker on the assembled file before spawning QA:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_sequence.py" \
      --input        <path to the input JSON> \
      --course       <workdir>/course-<chaptername>_output.json \
      --concepts-dir <workdir> \
      --allow        "<the Step 1 assumed-knowledge list, comma separated>" \
      --strict

It compares each lesson's **code blocks** and its manifest's declared `uses` against the
terms later lessons own (declared `teaches` first, then named APIs from any lesson's
title/description, then language constructs from titles) and prints one line per violation:

    lesson 07 prompt-templates-07: uses 'LLMChain' -- first taught in lesson 08 "Chains and Sequential Workflows"

**Exit 2 means the run is not deliverable.** Every violation is a learner meeting a
construct before the lesson that teaches it. For each reported lesson:

1. Re-run that lesson's `nerdit-lesson-writer` (Step 2) with a `VIOLATIONS` block holding
   that lesson's exact report lines. It regenerates all three files.
2. Re-draw its screens (Step 3b), then re-run the assembler (Step 4).
3. Re-run this check.

Repeat until it exits 0. Do not continue to Step 5 with known violations, and never deliver
a course that has not passed this check exit-0.

Do **not** "fix" a violation by reordering the input — the order is the user's syllabus. If
a violation is genuinely a syllabus problem rather than a lesson defect (the construct
cannot be avoided at that point — an auth lesson that must raise an error before the
error-handling lesson), stop and tell the user which lesson should move, with the report
lines as evidence. Reordering is their decision, and lesson `id` values stay unchanged when
they do it: ids are referenced by learner progress records.

The check is still a floor, not a ceiling: it only names terms it can recognise
mechanically or that a writer declared. Conceptual leaks past both are the QA agent's job
in Step 5. It costs zero model tokens — always run it.

---

## Step 4c — Verify Deterministically (script, blocking, zero tokens)

Run the course verifier on the assembled file **before** spawning the QA agent:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/verify_course.py"       --input    <path to the input JSON>       --output   <workdir>/course-<chaptername>_output.json       --contract v11

Exit 0 = every mechanical check passed. Exit 1 = at least one failed, one line each.

Then check every lesson's screens and scenes on the same file. A lesson the writer regenerated
after Step 3b fails here until its screens are drawn again:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_screens.py" --course <workdir>/course-<chaptername>_output.json

Exit 1 lists each failure with its lesson id. Re-run Step 3b, then Step 4, and check again.

For a new course, check its pictures the same way:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_pictures.py" --course <workdir>/course-<chaptername>_output.json --new-course

**This step exists to stop needless regeneration.** Roughly three quarters of the Step 5
checklist is decidable by reading the JSON or walking the DOM — field literals, id formats,
counts, timestamps, banned and retired components, `<pre>`/output pairing, a Try It per
section, unique element ids, cheatsheet markup, figures, the SVG contract, hex colours. A
script decides those in milliseconds and is never wrong about them. A model asked to eyeball
the same list produces confident false failures — on 2026-09-05 it invented an `assets` rule
this plugin's own reference output contradicts, and called correct cheatsheet markup broken.
Every one of those false failures used to trigger a full lesson regeneration.

So: fix what this reports first, and only then spawn QA. The agent then sees a file that
already clears the mechanical bar, and has far less surface on which to be wrong.

**The script is authoritative on everything it checks.** If Step 5's agent reports a failure
on an item listed in this script's output contract, the agent is wrong — do not regenerate.
Say so in one line and move on.

For SQL lessons, also run the output checker and fix every mismatch before QA:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_sql_outputs.py" --course <workdir>/course-<chaptername>_output.json

A mismatch means a shown result does not follow from the seed data: regenerate that lesson with
the reported lines (counts toward the 2-attempt budget). Lines marked unchecked (query plans,
non-table output) are read by hand, not regenerated.

For Python and Matplotlib lessons, run the Python output checker next to it. It runs every
example on the website's own engine (Pyodide 0.26.2; set up once with `npm ci` in
`tools/pyodide/`, see its README):

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_python_outputs.py" --course <workdir>/course-<chaptername>_output.json

Exit 1 = a shown output, error line or chart does not match, or a Try It starter raises:
regenerate that lesson with the reported lines (counts toward the 2-attempt budget). The writer
cannot run code, so paste each mismatch's full `Python prints` block into the regeneration
prompt: the output to show is exactly that text. Exit 2 = the engine is missing, or its first
package download failed (no internet): fix the engine, never skip the check and never count it
against the lesson. `offline` lines (libraries the browser
cannot load) are read by hand. **Before planning a Python course**, ask the engine what loads
instead of trusting memory:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_python_outputs.py" --probe numpy,pandas,sklearn,scipy,matplotlib,statsmodels,seaborn

Then the voice check, which fails on any phrase in `references/voice.md`:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_prose.py" --course <workdir>/course-<chaptername>_output.json

Then three more checks for code courses, each blocking like the ones above:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_modern_code.py" --course <workdir>/course-<chaptername>_output.json
    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_quiz.py" --course <workdir>/course-<chaptername>_output.json
    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_offline_outputs.py" --course <workdir>/course-<chaptername>_output.json --requirements <course-<chaptername>_requirements.txt> --workdir <workdir>/offline [--files-dir <pack out-dir>/files] [--capstone <workdir>/capstone]

  When chapters read practice files, build the pack first (`practice_files.py`) and pass
  `--files-dir`, so each chapter's data files sit beside its examples; pass `--capstone` when the
  capstone page imports the project's own modules from `solution/`.

- `check_modern_code.py` exit 1: shown code uses an API in `references/deprecated.md`. Add
  `--new-course` for a course created after 2026-10-23 (it then also requires `httpx2`).
- `check_quiz.py` exit 1: a quiz marks an option that is not what its snippet computes. With
  `--new-course`, a snippet that uses a name it never defines (`NameError`) also fails. Pass
  the `FAIL` line into the regeneration; the correct option is the one it names.
- `check_offline_outputs.py`: only for lessons with `data-run="offline"` examples. Exit 1 =
  a library is not pinned in the requirements, or an output differs (fix the shown output to
  what the line reports). Exit 2 = Python 3.14 and 3.12 are both missing, or pip had no network.

And, for every course, the check that explanation and code agree:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_code_prose.py" --course <workdir>/course-<chaptername>_output.json

Exit 1 = the prose names code the page does not have (`df.tail(2)` when the code calls
`df.head(2)`), or says a number is printed that the output does not show. Change the prose to
match the code and its real output, never the other way round.

`check_python_outputs.py` also runs every answer now (practice solutions, predict blocks,
fill-ins): an `answer` failure is regenerated like any mismatch. A practice solution or a
Python predict answer must show its output (`shows no output` fails): the output is compared.

`WARN` lines from these scripts are advice: fix them when cheap, never loop on them.

### Regeneration budget (applies to 4b, 4c and 5)

Re-running a `nerdit-lesson-writer` regenerates **all three** of that lesson's files, so a
single wrong question id rewrites content that was fine. Keep it bounded:

- **At most 2 regeneration attempts per lesson per run.** Count them.
- Pass the exact failure lines into the retry, never a paraphrase — a writer told "fix the
  quiz" rewrites the lesson; one told `qid does not match lesson-<SESSION>-<id>-qN-<BATCH>`
  fixes the ids.
- On a third failure for the same lesson, **stop**. Report the lesson, the failing lines, and
  what was tried. A writer that has missed the same check twice will miss it a third time,
  and the user would rather see the defect than pay for another round.
- Never regenerate a lesson that is not itself named in a failure line. A course-level
  failure (a bad count, a timestamp mismatch) is the assembler's business, not a writer's —
  re-run Step 4, not Step 2.

### Re-running this skill on an existing workdir

If `<workdir>/<id>.html`, `<id>.quiz.json` and `<id>.concepts.json` all already exist for a
lesson, **do not spawn a writer for it.** Re-assemble (Step 4) and re-run 4b/4c: a lesson
that passes needs nothing, and a lesson that fails will be named. Regenerating a chapter's
worth of passing lessons to fix one is the single most expensive mistake this pipeline can
make. Say which lessons were reused and which were written fresh.

---

## Step 4d — Media plan (deterministic script, one medium per place)

Each lesson has places: the opening (before §1), each numbered section and the closing (from the
📌 cheat sheet on). Each place gets one medium (`none`, `picture`, `chart`, `animation`, `video`),
picked by the writer in its concept manifest (CORE.md §7 "Choosing the medium"). Build the course
plan from the manifests with `plan_media.py build`:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/plan_media.py" build --course <workdir>/course-<chaptername>_output.json --concepts-dir <workdir> --out <workdir> [--video]

Pass `--video` when the run makes a video (the writers got `VIDEO_PATH`). It writes
`<workdir>/media-plan.json` and `<workdir>/MEDIA-PLAN.md`: one table per lesson (place, heading,
medium, style, why, warnings) and the course totals. Warnings (the writer and the detector
disagree, more than 2 animations or charts, two moving media side by side) are for the owner;
they never fail the run. Every later tool obeys the plan when `media-plan.json` exists:
`manifest.py add --media-plan`, `storyplan.py scaffold/check --media-plan`,
`place_video.py --media-plan`, `topic_briefs.py --media-plan`.

**The owner changes a place** (at the pilot or the images stop) with:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/plan_media.py" set --plan <workdir>/media-plan.json --lesson <id> --place <opening|N|closing> --medium <none|picture|chart|animation|video> [--style <bands|journey|data|story>]

It marks the place `source: "owner"` and rewrites both files. A change never re-runs a lesson
writer; who makes the new medium:

| Change to | Made by |
| --- | --- |
| `none` | small fix: remove the media element and run the gate |
| `animation` | illustrator (a motion slot, `replace-figure` when a still was there) |
| `picture` | illustrator (diagram, illustration or process picture); a writer figure the section already had stays |
| `chart` | small fix: add a figures.md §9 chart from the section's own numbers and run the gate; refused when the section states no numbers |
| `video` | default for new lessons: run `nerdit-walkthrough-video/scripts/from_lesson.py` (context-first animated flowgraph + live capture + `hi-IN-Chirp3-HD-Achird` voiceover); for a stitched `story.mp4`, one lean Sonnet agent re-does that lesson's video part for that section (`set` moves the lesson's old `video` place to `none`) |

**Final check.** After illustrator `apply` and `place_video.py`, check that every planned medium
is present and nothing is extra:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_media.py" final --course <final course JSON> --plan <workdir>/media-plan.json

Exit 1 lines name the lesson and place. Fix the place (the change table above), never the plan,
unless the owner changes it.

**Existing courses** (an admin export, no manifests): the detector proposes the plan and each place
lists the media it has today, so a place with two media stands out. Places it is unsure of say
`check`; decide them in chat with `set`:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/plan_media.py" from-course --course <export.json> --out <dir>

Refresh runs write no `medium` fields, so they make no media plan and every tool behaves as before.

## Step 5 — Validate What Only Judgment Can Check (delegated)

Step 4c has already decided everything mechanical. Spawn `nerdit-qa-validator` against the
assembled `<workdir>/course-<chaptername>_output.json` for the rest — the checks that need a
reader, not a parser. Always pass the input JSON path (it needs lesson order) and the
`<workdir>` (for each lesson's `<id>.concepts.json`).

**Digest first (saves about a third of the validator's input):** before spawning, run

    python scripts/qa_digest.py --course <workdir>/course-<chaptername>_output.json --out <workdir>/_digest

and pass `DIGEST_DIR = <workdir>/_digest`. Each `<id>.md` holds the lesson as plain text: every
heading, paragraph, table, code block, figure label and caption, `<details>` answer, practice
spec and question with its marked answer. Only tag attributes, styles, SVG geometry and helper
scripts are gone, and Step 4c already judged those. Re-run it after any regeneration.

What the agent owns, and nothing else:

- [ ] Each numbered `<h2>` section teaches **exactly one** concept — not two smuggled into one
- [ ] Language: sentences ≤ 20 words, ≤4 per paragraph, second person, no undefined jargon;
      each concept explains the idea (what, how it works, when to use it) before its case
      study from the course world; ≤3 key terms per
      section; plain words (`check_prose.py` fails each of these)
- [ ] **Conceptual** sequencing leaks that `check_sequence.py` cannot name mechanically — an
      idea used before the lesson that explains it, where no shared term gives it away
- [ ] The preset is respected and consistent across the chapter (CORE.md §2b)
- [ ] **(Excel)** Every documented formula output actually evaluates to the stated value
      against `nerdit-excel-engine.js` — a worked example claiming `301300` must produce it
- [ ] **(data-viz)** Every documented chart description matches what the code really renders
- [ ] Each figure teaches the thing its caption claims, and the caption is true of the picture
- [ ] Quiz questions are answerable from the lesson, and a lesson's `assessmentQuestions` test
      the same material as its `lessonQuestions` without restating them verbatim
- [ ] The concept manifest's `teaches`/`uses` honestly describe the lesson

**Do not re-check anything in Step 4c's contract.** Field literals, id formats, counts,
timestamps, banned/retired components, `<pre>`/output pairing, Try It presence, unique ids,
cheatsheet markup, figure wrappers, the SVG contract, hex colours — the script has already
decided those and is authoritative. A `FAIL` from this agent on one of them is a false
positive: note it in one line, do not regenerate.

On a genuine failure, re-run that lesson's `nerdit-lesson-writer` with the exact reported
lines, re-draw its screens (Step 3b), re-assemble (Step 4), and re-run 4b and 4c before
validating again. Respect the
2-attempt budget in Step 4c. Then deliver (Step 6).

---

## Step 5b — Image briefs in the same run (deterministic script)

Simple screens (type B) and scenes become images. Their briefs come straight from the specs,
so the owner gets the course and its image prompts together:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/visual_briefs.py" \
      --course <workdir>/course-<chaptername>_output.json --out <workdir>/images/plan.json

**Then the motion visuals** (when Step 4d made a plan): writers leave every `animation` place
empty, so add one motion item per `animation` place in `MEDIA-PLAN.md` to the same
`<workdir>/images/plan.json` (`{"items": [...]}`; create it when `visual_briefs.py` wrote none):
`kind: "motion"`, the plan's `style`, the spec written from the section's own facts as in the
illustrator's plan step 4 (contract `references/motion.md`), position `after-explanation`
(`before-section` on §1 for an opening, `replace-figure` when a still is there). Motion needs
nothing from the owner; the illustrator's `apply` inserts it. Then add every item in one call
(`manifest.py add` refuses a lesson it already planned):

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-lesson-illustrator/scripts/manifest.py" add \
      --course <workdir>/course-<chaptername>_output.json --plan <workdir>/images/plan.json \
      --images-dir <workdir>/images --media-plan <workdir>/media-plan.json

Leave out `--media-plan` only when Step 4d made no plan. With it, a slot whose place the plan gives
another medium is refused with the planned medium named. Skip this step only when `visual_briefs.py`
reports 0 briefs and the media plan has no `animation` place. The illustrator's `apply` step
converts, checks and inserts the images once they are saved into `<workdir>/images/incoming/`.

## Step 5c — Practice pack (code and data courses; deterministic scripts)

Run this only when at least one lesson has a `nerdit-files-spec` block (CORE.md §6e). Do the
steps in this order. `<short>` is a short course slug such as `ai-apis`; `<n>` is the pack
version (1 for a new course, +1 whenever any file changes).

1. Generate the world rows the files are cut from:

       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/make_world_data.py" --world <course-<chaptername>_world.json> --out-dir <workdir>/world

2. Build the pack, the single files, the manifest and the marked course JSON:

       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/practice_files.py" --course <workdir>/course-<chaptername>_output.json --world <workdir>/world/world_data.json --course-short <short> --version <n> --requirements <course-<chaptername>_requirements.txt> --workdir <workdir> --out-dir <workdir>/pack

   It writes `<workdir>/pack/<short>-practice-pack-v<n>.zip`, `<workdir>/pack/files/`,
   `<workdir>/pack/files.manifest.json` and `<workdir>/pack/course-<chaptername>_output.json`
   (the course with its files boxes). Exit 2 lists every broken name, source or size: fix the
   lesson's spec (regenerate the lesson with those lines), then run this step again.

3. Check the pack as a learner would use it:

       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_files.py" --out-dir <workdir>/pack --course <workdir>/pack/course-<chaptername>_output.json --as-learner --pythons 3.14,3.12

   The last line names the Python it passed on (`Learner run passed on Python 3.14`). Exit 1 =
   a file fails: the line names the file and the error; fix the lesson code it came from and
   start again at step 2. Exit 2 = neither Python is installed: install one, never skip.

4. Run step 2 again with `--python <the version step 3 printed>` added, so every box shows the
   version the pack really passed on. Without it the boxes say Python 3.12.

5. **Capstone chapter only** (`focus: "project"`, CORE.md §8b). After step 3, unzip the pack
   (step 3 leaves it in `<workdir>/pack/learner/unzipped/<short>-practice-pack-v<n>/`) and run:

       python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/check_capstone.py" --dir <that folder>/<capstone chapter folder> --course <workdir>/pack/course-<chaptername>_output.json --lesson <capstone lesson id> --manifest <workdir>/pack/files.manifest.json --requirements <that folder>/requirements.txt

   Exit 1 lines name the milestone and the problem: fix `<workdir>/capstone/` (solution,
   tests or README) and start again at step 2. Run it with the Python step 3 passed on
   (`--python <path>`) when that is not the one you run the script with; it needs pytest.

6. Deliver `<workdir>/pack/course-<chaptername>_output.json` (not the Step 4 file) and the pack
   folder together, as the course bundle of Step 5d.

## Step 5d — Course bundle for the admin (deterministic script)

The admin imports one zip per course version. Build it last, after the images are applied
(illustrator `apply`) and the story video is built, so their files are inside:

    python "${CLAUDE_PLUGIN_ROOT}/skills/nerdit-chapter-generator/scripts/make_bundle.py" --course <workdir>/pack/course-<chaptername>_output.json --pack <workdir>/pack --images <images folder> --slug <course-slug> --version <n> --out-dir <workdir>/bundle [--youtube-url <url>]

It writes `<workdir>/bundle/<course-slug>-bundle-v<n>.zip` (course JSON, `media/images/`,
`media/files/`, `videos/clips.json` — always included even before video build so staff have the
option to add the YouTube video link while uploading in the NERDIT application — the video
description and thumbnail when built, and `bundle.json` with `videoOptions.allowYoutubeLink: true`)
and checks it with `check_bundle.py`. Exit 2 = a lesson links an image or file that does not exist:
produce it, never delete the link to pass. Exit 1 = the check failed: each `FAIL` line names the
file. MP4s never go in the bundle; staff upload them to YouTube and paste the links into
`videos/clips.json` or the admin's Videos box (or pass `--youtube-url` when building the bundle).
A course without practice files uses `<workdir>` as `--pack` and the Step 4 course JSON.

## Step 6 — Deliver Output File

Deliver what the run reached: the course bundle zip (Step 5d) when the run got there; otherwise the
course JSON (the practice pack version, `<workdir>/pack/course-<chaptername>_output.json`, when
Step 5c ran, else the Step 4 file) together with the practice pack folder. With a media plan, give
`<workdir>/MEDIA-PLAN.md` with it, and `check_media.py final` must have passed.

> **Never write output into this plugin's own folder** (the `nerdit-chapter-generator` skill
> directory, its `references/`, or anywhere under the plugin install). The plugin folder is
> read-only source — do not add generated files to it.
>
> **Decide the destination with the user — do not pick a location on your own:**
> 1. First ask the user where to save the output file (a directory path they choose), and
>    write it there.
> 2. If the user has no preference or wants a quick preview, offer to **display the output and
>    provide a download** instead of writing to disk — render the JSON as a downloadable
>    Artifact / file the user can save wherever they like.
> 3. Only fall back to a session scratch/temp directory (never the plugin folder) if the user
>    explicitly declines both — and tell them the exact path you used.

### 6a. Output JSON file

1. Determine the chapter name from the input filename
   (e.g., `course-numpy-fundamentals_input.json` → chapter name is `numpy-fundamentals`).
2. Name the output JSON file: `course-[chaptername]_output.json`
   (e.g., `course-numpy-fundamentals_output.json`).
3. Save it to the user-chosen destination from the Step 6 destination preamble above (or present it for
   download). Do not hard-code a path, and do not write it into the plugin folder.

### 6b. Deliver the file

Deliver the file by the method chosen with the user in the Step 6 destination preamble:

- **User picked a destination** → confirm the file is written there and print the full
  path so the user can locate it.
- **User wanted preview/download** → present the file for download (e.g. as a downloadable
  Artifact / attachment) without writing it to the plugin folder.

On a hosted environment that provides `present_files`, call it with the saved file path so
the user can download it. On the CLI, just report the destination path (or provide the
downloadable file).

After delivering, provide a brief summary listing:
- Number of lessons processed
- Lesson titles generated
- Total question counts (lesson-level total and `assessment.questions` total)
- Any notable decisions made (e.g., which visualization type was chosen per lesson)
- Visuals: drawn screens (A), image screens (B) and scenes per lesson, plus the path of
  `<workdir>/images/PROMPTS.md` when Step 5b wrote briefs
- What is left of the run (Step 2, "After the owner's OK"), usually: make the images in
  `PROMPTS.md` into `<workdir>/images/incoming/`; then, without another request, the
  illustrator's `apply`, the full story video and the bundle

---

## Multi-Lesson Handling

When the input JSON array contains multiple lesson objects, process them all in sequence.
Each lesson is independent — generate a full lesson for each one. The `lessons` array must
contain all lessons in the same order as the input, and `lessonIds` must mirror that order.

For multi-lesson inputs, assign unique `id` values to all chart canvas elements and tab
content `div`s across all generated lessons (not just within each lesson), so if the
frontend ever renders multiple lessons on one page, there are no ID collisions.
A safe pattern: prefix canvas IDs with a slug of the lesson `id` field.

---

## Content Quality Standards

- Write at the level of a skilled technical educator — clear, precise, pedagogically sound, and **beginner-friendly** (everyday analogies, short sentences, zero unexplained jargon).
- You may consult reputable educational websites (such as **W3Schools**, **GeeksforGeeks**, **freeCodeCamp**, **MDN**, and official docs like **Neo4j**, **Hugging Face**, or **AWS Neptune**) for clearer explanations and simpler mental models, always rewritten in original prose (never copy-pasted).
- **Functional, easy-to-understand graphs & diagrams:** keep node-edge graphs, flowcharts, and charts properly spaced, non-overlapping, clearly labeled with directional arrows, and rendered cleanly using CSS color tokens and proper `viewBox` scaling.
- **Course naming, short description & YouTube thumbnail:** before finalizing a new course, propose **at least 5 strong course name options** plus a **short NERDIT upload description** (1–2 crisp sentences) for owner selection. For YouTube thumbnails, follow `../nerdit-story-video/references/youtube-thumbnail-guide.md`.
- Start from foundational concepts, build to advanced topics within each lesson.
- Explanations must be in real prose paragraphs, not bare bullet lists.
- Code examples must be syntactically correct and runnable where possible.
- Every lesson must feel complete — a learner should be able to study it standalone.
- The course order is a contract: a lesson may use only concepts it or an earlier lesson
  taught. Constructs owned by later lessons never appear in code; at most one prose
  "You will learn X in a later lesson" mention is allowed.
- Do not repeat the same boilerplate structure for every lesson; adapt sections to suit
  the specific lesson's natural learning flow.
- Every one of the 6 questions generated per lesson (3 lesson-level + 3 assessment-level)
  must be answerable from that lesson's own generated `content` — never from the input
  `description` alone, and never invented.
