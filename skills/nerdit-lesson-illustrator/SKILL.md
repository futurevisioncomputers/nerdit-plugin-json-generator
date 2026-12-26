---
name: nerdit-lesson-illustrator
description: >
  Plans and inserts teaching visuals into a NERDIT course JSON after its content is final:
  SVG diagrams drawn from each lesson's own data, and concept illustrations for real scenes.
  Use when the user wants images for lessons ("add images to this course", "plan lesson images",
  "illustrate the lessons", "apply the images I generated"). Two runs: `plan` writes a visual
  brief per slot, draws the diagrams, and writes a prompt sheet and placements for illustrations
  the user generates in their own tool (Codex CLI or any other); `apply` converts the generated
  images to small WebP files, checks each visual against its brief, inserts it with an intro,
  reading steps (none for animated visuals) and a check question, and produces a JSON plus image folder for the admin's
  "Import JSON + Images" page.
  Works for new courses (the chapter generator's output JSON) and existing courses (a JSON
  exported from the admin). Never calls an image API.
---

# NERDIT Lesson Illustrator

**Any model** (Claude, OpenAI/Codex or another agent) can run this skill: it is these steps plus
Python scripts. Do the steps in order; `scripts/…` paths are relative to this skill's folder.
Run every command shown and read its output: a non-zero exit means stop and fix what it prints,
never skip it. Never invent a file name, class or field; copy them from this file and
`references/style.md`.

All scripts live in `scripts/` next to this file. Run them with `python <script>` from any folder,
passing absolute paths. `<images>` is the `images/` folder next to the course JSON.

**Which image tool draws the illustrations** (diagrams are SVG and need none). Name the tool that
matches the model running the course: Gemini uses Nano Banana; Claude uses an image tool
connected to its session, else the Codex CLI; Codex uses its own image generation. Check that the
tool is there before you name it in the prompt sheet, and never say a picture came from a tool
that did not run. No tool: hand over the prompt sheet and say so. The scripts never call an image API.

House style, planning rules and visual-check criteria: `references/style.md`. Read it before
planning and before checking.

**Picture style (owner, 2026-12-26).** `brand-studio-plugin/skills/brand-playbook/video-craft.md` (section 2) says what
the owner's visuals share: one metaphor, one idea in each picture, a visible count of steps, real work with sample data,
one accent colour. Use it for the brief of a slot. `references/style.md` and the lesson's facts win; a yearly design trend
is for social posts, never for a teaching diagram. If `brand-studio-plugin` is not next to this plugin, skip this and say so.

## Run 1 — plan

1. Locate the course JSON. New course: `course-<chapter>_output.json` from the chapter generator's
   workdir. Existing course: the file the user exported with "Export output JSON" in the admin.
   If neither is given, ask for it.
2. `python scripts/extract_outline.py --course <course.json>` to find candidate sections.
   Add `--hints <workdir>` when the chapter generator's workdir is available, to see each
   section's planned visual and image idea.
3. For each candidate, read the whole section and its data:
   `python scripts/extract_outline.py --course <course.json> --full <lesson-id>:<section>`.
   Inspect any existing figure in that section before deciding it already covers the idea.
4. Choose the visual by its teaching job (`references/style.md`): a **diagram** for any
   relationship, sequence, change, timeline or table; a **process** illustration (AI-drawn,
   markers ① ② ③ only, replaces that section's diagram) when a drawn scene of a process or data
   flow teaches it better; an **illustration** only for a real scene or analogy. Write `<images>/plan.json` as
   `{"version": 2, "cast": "<optional recurring characters>", "items": [ ... ]}` with one item per
   visual: `lessonId, section, heading, position, anchor, kind, question, objective, sourceRefs,
   knownTerms, newTerms, labels, takeaway, misconception, intro, caption, alt, explanation,
   checkQuestion {question, answer, reasoning}` and, for illustrations, `subject`.
   Optional per item: `layout` (`single` or `contrast`) for illustration and process items;
   `animated: true` on a diagram whose idea is a sequence (at most two per course; draw it with
   figures.md template 18).
   **Motion visuals** (`kind: "motion"`, contract `../nerdit-chapter-generator/references/motion.md`):
   a process the learner watches happen, drawn on the page from a spec. Pick the style by what the
   section shows: `journey` (one thing travels through steps, decisions or a loop), `data` (a table
   changes), `story` (one comic opener before §1 that says why the lesson matters), `bands` (the
   lesson or course in stages). Item: `lessonId, section, heading, position, kind, style, spec,
   question, objective, takeaway, misconception, intro, caption`; `journey`/`data` add
   `checkQuestion`. Motion items never carry `explanation`: the animation steps through the process
   itself, and reading steps under it are refused. `position` may be `before-section` (story, course map) or
   `replace-figure` with `replaces`: the start of the old figure's `aria-label`, which is removed
   and the motion visual goes in its place. Every number, code fragment, file name and table value
   in the spec must be in the lesson. Motion items need no file, prompt or drawing, and are not
   counted as animated diagrams.
   Plan-level, from the course world: `props` (the course's own objects) and `characters`
   [{name, look}] for character sheets. `position` may also be `before-code`.
   Labels are copied exactly from the section or fixture. `explanation` is the visible reading
   order: with two or more steps, the figure carries matching markers ① ② ③.
   `section` and `heading` come from the `§` line; `anchor` is copied exactly from a `¶` line of
   that section (leave it empty for `before-practice`). Include only lessons not yet in
   `<images>/manifest.json`; to redo one lesson use `--replan <lesson-id>` with only that lesson's items.
   (A plain JSON list is the older v1 plan format; it still works but has no teaching brief.)
5. `python scripts/manifest.py add --course <course.json> --plan <images>/plan.json --images-dir <images> [--media-plan <workdir>/media-plan.json]`.
   On errors, fix `plan.json` and run again (nothing is saved until the plan is clean).
   **With a media plan** (chapter generator Step 4d; always pass it when `media-plan.json` exists)
   a slot goes only where the plan allows: a motion slot only in an `animation` place, in the
   plan's style; a diagram, illustration, screen or process picture only in a `picture` place;
   never in a place that already holds a medium, unless the item is `replace-figure`. A refused
   item names the planned medium (`plan item 2: place 3 is planned chart; a motion slot needs
   animation`): drop it, or ask the owner to change the place with `plan_media.py set`.
6. For each diagram listed under "Diagrams to draw" in `PROMPTS.md`, write the SVG to
   `<images>/diagrams/<file>` following `figures.md` (tokens only, viewBox, role, aria-label,
   labels as `<text>`, markers ① ② ③). Illustrations go to the user as before.
7. Tell the user: how many visuals per lesson and why (lessons with no visual first), the path of
   `PROMPTS.md`, and that each illustration must be saved into `<images>/incoming/` under the
   filename shown. Then stop.

## Run 2 — apply

1. `python scripts/convert_images.py --images-dir <images>`. It reports converted, waiting and
   ignored files, and checks each diagram SVG against the figure contract.
2. Check every converted visual against its brief using the criteria in `references/style.md`:
   read each raster preview at both sizes (`preview/<id>.jpg` and `preview/<id>-phone.jpg`) and
   each diagram's SVG source. Write `<images>/results.json` as before:
   `[{"id", "result": "pass"|"fail", "reason", "revisedSubject"?}]`.
   For a fail, give a one-line reason and a corrected `revisedSubject` that fixes the cause.
   For a failed diagram, also fix its SVG in `<images>/diagrams/` and run step 1 again.
3. `python scripts/manifest.py record --images-dir <images> --results <images>/results.json`.
   If the user wants to keep an image you failed: `python scripts/manifest.py accept --images-dir <images> --id <image-id>`.
4. `python scripts/insert_images.py --course <course.json> --images-dir <images>`. It also
   re-encodes heavy images already in the lessons (`--no-optimise` skips that). If it reports
   problems, nothing is written: fix them (usually `--replan <lesson-id>` for a moved paragraph)
   and run again. For a lesson with motion visuals, also run
   `python ../nerdit-chapter-generator/scripts/check_motion.py --course <out.json> --lesson <lesson-id>`.
   For an **existing course**, prove nothing else changed before the upload:
   `python scripts/compare_courses.py --before <export.json> --after <out.json> --allow <lesson-id> [--allow ...]`
   (same lessons in the same order, only allowed lessons' content changed, questions untouched,
   course under 1,000,000 bytes — one Firestore document).
5. Tell the user what was inserted, what is still waiting or failed (see "Regenerate" in
   `PROMPTS.md`), and the upload step:
   Admin → Import JSON + Images → `course-<chapter>_output.with-images.json` + folder `<images>/upload/`
   (create mode for a new course, update mode for an existing one).

Apply can run as often as needed: images arrive in batches, and re-running gives the same lessons.
A new course whose JSON the chapter generator rebuilt loses inserted images; run apply again — the
manifest and `upload/` restore them without generating anything.

When a course world is supplied, read its cast and story beats before planning.
Keep invented characters' `look` consistent across lessons. Respect the course map
and the writer's `visuals` hints. Never invent a business permission record or
replace exact world data with an illustration. Keep real business logos out of images.

## Companion Lesson Video / Animated Reel Explainers

When a lesson section is planned for a quick video or animated social Reel explainer in addition to on-page diagrams/motion visuals, reuse the lesson's grounded data & teaching sequence with:

```bash
python ../nerdit-trend-reels/scripts/animated_reel.py --explainer <lesson-explainer.json> --out <images>/video/<lessonId>-topic.mp4 --aspect 16:9 --standalone
```

Pass `--aspect 9:16` to turn any lesson insight into a social Reel for **Brand Studio** and **NERDIT Admin** (`pending` approval queue via `../nerdit-trend-reels/scripts/upload_pending.py`).

## Never

- Call an image generation API, or embed images as `data:` URIs.
- Edit the input course JSON.
- Ask for text, numbers, charts or tables inside an image; exact data belongs in SVG figures.
