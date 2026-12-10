# Media plan: one medium per place in a lesson — design

Status: **design, 2026-12-10, waiting for owner approval.** Follows the options report
`2026-12-10-one-medium-per-place-options.md`. The owner chose approach B.

## 1. Intent

Lessons now have several kinds of media: narrated video clips, animated visuals (motion), charts
and still pictures. When one lesson gets all of them, it looks messy. The owner wants every lesson
clean and easy to explain:

> "We have 4 to 5 sections. What we can do is see the content of each section, and according to
> the section, we can plan what type of media we can use." (owner, 2026-12-10)

Today three tools pick media on their own, and none of them checks the others:

- the lesson writer (CORE.md §7, the Visual Map);
- the lesson illustrator (`references/style.md`, motion styles);
- the story video ("a clip only where it helps").

So one section can end up with a figure, an animation and a video clip. Python DA Lesson 1 has 4
animations, and two of them sit back to back before section 1.

The fix: every lesson gets a **media plan**. The plan reads each section's content and gives it
**one** medium. Every tool makes only what the plan says. A checker refuses anything extra.

## 2. Goals, non-goals, anti-goals

**Goals**

- Each place in a lesson gets at most one medium, chosen from what that section teaches.
- The choice is made once, before the costly media get made (voice, images, motion specs).
- The owner sees one page with every place and its medium, and can change any place.
- Every tool (writer, illustrator, story video, Veo prompts) obeys the plan, and a checker
  enforces it on the final JSON.
- No extra model tokens for new courses. The writer already decides a `visual` for each section.

**Non-goals**

- Changing the published Python DA lessons 1–6. A report for them is possible; changing them
  needs the owner's separate request.
- New media engines. The growing chart and the flowing pipeline belong to the richer-motion work.
  The plan uses whatever styles exist when it runs.
- Site or admin changes. Both already show every medium.
- Experiments (`nerdit-sim`), code runners and the charts they draw, Try It blocks, plain HTML
  tables, code, run output and the cheat-sheet table. These are the lesson itself, or practice.
  They are not media, and they keep their own rules (for example, one experiment at most per
  lesson). A table drawn as a figure (`nerdit-figure` with `data-visual="value-table"` and the
  like) is a picture; see 5.1.

**Anti-goals** (what would make this a failure even if it works)

- Lessons that go bare because a quota ruled out a picture the section needed. The content
  decides, not a quota.
- A plan that the writer's content then contradicts. For example, the plan says "chart" but the
  section has no numbers.
- A new owner stop in the middle of an autopilot run. Owner rule since 2026-12-01: after the pilot
  OK, the run goes to the end with only the one stop for images.

## 3. Constraints

- **Content goes through the plugin only:** rule and checker land together, with tests first.
- **Pilot first:** the media plan is shown with the pilot lesson.
- **The lesson JSON stays under 1 MiB.** Videos stay on YouTube, with one `story.mp4` per course
  and start and end times for each slot.
- **One story-video clip per lesson** (owner's pick, 2026-12-09) fits the video limit below.
- **Plugin, site and admin stay in step** (AGENTS.md). This design changes only the plugin.

## 4. Approaches considered

| | Approach | Trade-off |
| --- | --- | --- |
| A | Rules inside each tool, with no plan file | About 1 day of work. But whichever tool runs first wins, nobody sees the whole lesson, and the video tool cannot know about an animation that gets made later. |
| **B** | **One media plan per course, decided from each section's content (chosen)** | About 3–4 days. One view of the course before anything costly is made, and the waste stops at the source. |
| C | Hide extra media on the site at display time | Least code. But media still get made that nobody sees, the JSON stays messy, and the choice is made blindly. |

The owner chose B on 2026-12-10.

## 5. The design

### 5.1 Places and media

A **place** is one of:

- `opening`: everything before the first numbered section;
- each numbered section `N` (heading "N — …");
- `closing`: the Quick Reference / 📌 cheat sheet section.

A lesson usually has 4–5 numbered sections, so it has 6–7 places.

**Mapping headings to places.** The writer's contract fixes the order: overview, 3–5 numbered
sections, then the closing.

- An `<h2>` without a number (a stray "Common mistakes", say) belongs to the place before it.
- Anything before the first numbered heading is the opening.
- The closing runs from the 📌 / cheat-sheet heading (the pattern `place_video.py` already uses) to
  the end.
- Tools that count every `<h2>`, like the illustrator, map through the heading text.

The **medium** of a place is exactly one of these five. This is the complete list of media
elements. Anything not in this table is not media and never counts.

| Medium | What the learner sees | Media elements in the HTML |
| --- | --- | --- |
| `none` | text, code, plain tables, run output, Try It, runners, experiments | none |
| `picture` | one still figure | a `nerdit-figure` whose `data-visual` is anything except `chart` (diagram, value-table, decision-grid, time-window, unit-tiles, course-map, illustration, screen); a `nerdit-picture` (icon row, ranges) |
| `chart` | one chart of real numbers | a `nerdit-figure` with `data-visual="chart"`; a growing chart once it exists |
| `animation` | one motion visual with Play, Back, Next and Replay | a `nerdit-motion` block (story, journey, data, bands; a pipeline once it exists) |
| `video` | one narrated clip | a `nerdit-video` slot |

A chart drawn by the learner's own plot-runner code is run output, not a `chart` medium.

**Strict:** one media element per place, not one per type. A section that needs two pictures is
really two ideas: split it, or pick the one that teaches.

### 5.2 How the medium is chosen

**For new courses, the writer chooses.** The lesson writer already has the section in front of it
and already writes `visuals` in the concept manifest. Each entry gains three fields:

```json
{"section": 3, "visual": "value-table", "illustration": null,
 "medium": "picture", "style": null, "why": "one table of four records shows the fields"}
```

- `section` is `0` for the opening; the closing needs no entry (it is always `none`, see below).
- `medium` comes from the closed list.
- `style` is used only for `animation`: `story`, `journey`, `data` or `bands`.
- `why` is at most 100 characters.

The writer chooses with one table, which is added to CORE.md §7 next to the Visual Map:

| The section mainly… | Medium |
| --- | --- |
| compares real numbers (3–12 values of one measure) | `chart` |
| changes a table (fills blanks, drops, groups, joins rows) | `animation` (data) |
| moves one thing through 3 or more steps, or splits, merges, loops or decides | `animation` (journey) |
| names parts or types, or has a structure with no order | `picture` |
| uses a real-world scene or an analogy | `picture` (illustration) |
| walks through a click path in an app | `picture` (screen) |
| explains a hidden mechanism, a "why", a mistake and its result, or several ideas working together | `video` |
| gives a short definition or one command | `none` |

**The ladder.** When two rows fit, take the simplest medium that fully teaches:
`none` → `picture` → `chart` → `animation` → `video`.

- Use an animation only when order or change matters.
- Use a video only when the idea needs a voice, footage, or a longer chain of reasoning than steps
  on screen can show.
- The caption-first test still applies: no sentence of what it teaches means no medium.

**What the writer then does in the lesson:**

- `picture` or `chart`: it draws the still figure or chart in the section, as today.
- `animation`: it draws no still figure there. The illustrator adds the motion visual later.
- `video`: it draws no figure. Its video part writes a clip for this section only. Every other
  section goes in `skipTopics` with the reason `media plan: <medium>`. The clip needs no figure on
  the page: the video part already draws its own vector scenes (`video-vectors/<id>-t<N>-*.svg`) and
  uses the section's tables and code, as complement clips do today.
- `none`: no media element.

**Video only in a video run.** The writer may pick `video` only when the orchestrator passes it
`VIDEO_PATH`, which already happens only when the run makes a video. In a video run, each lesson
gets **exactly one** `video` place: the section that most needs a voice (owner's pick of one clip
per lesson). If no section honestly fits, the lesson may have none. The writer's `why` on its
hardest section then says so, and the plan shows a warning. The writer enforces this, and
`check_media.py --draft` in the gate fails two `video` places, so the writer fixes it in its own run.

**The opening and closing pick like any place.** Lesson 1's opening can hold a story animation, a
course map (still picture, or `bands` animation), a scene illustration or the course intro clip.
The writer picks one. The intro clip exists only when lesson 1's opening is planned `video`. The
recap clip exists only when the last lesson's closing is planned `video`. Every other closing is
`none`.

**The detector double-checks the writer.** `plan_media.py` reads each section's HTML for signals:

- number tables;
- before/after tables, and `fillna` / `dropna` / `groupby` / `merge` / `JOIN` / `GROUP BY` in code;
- ordered steps and arrow chains;
- analogy words;
- screen steps;
- section length.

From these it makes its own guess. The writer's pick stands. A disagreement shows as a warning in
the plan (for example, "§3 planned chart, but no numbers found"), so the owner or Claude can look
at it.

**For existing courses** (an admin export with no manifests), `plan_media.py --from-course`
fills the plan from the detector alone. Places where it is unsure are marked `check`, and Claude
decides them in chat. It also lists the media each place has **today**, so a place with two media
stands out.

### 5.3 Rules

**Hard rules.** The checker fails on any of these:

1. A place has more than one media element (5.1's list).
2. A lesson has more than one `video` place among its numbered sections. The course intro clip
   (lesson 1 opening) and recap clip (last lesson closing) don't count toward this, but each still
   uses up its place's one medium.
3. A `video` place in a lesson written without `VIDEO_PATH`.
4. A closing other than the last lesson's has a medium.
5. In the final check: the lesson's media don't match the plan, meaning a planned medium is missing
   or an unplanned one is present.

**Soft rules.** These show as warnings on the plan page, and the owner decides:

- more than 2 animations in a lesson;
- more than 2 charts in a lesson;
- animation or video in two neighbouring places;
- every numbered section with the same medium;
- the writer's pick and the detector's guess disagree;
- a lesson in a video run with no `video` place.

### 5.4 The plan file

`plan_media.py` builds `<workdir>/media-plan.json` from all the manifests, plus a readable
`<workdir>/MEDIA-PLAN.md`.

```json
{"version": 1, "courseId": "…", "video": true,
 "lessons": [{"lessonId": "…", "places": [
   {"place": "opening", "medium": "animation", "style": "story", "why": "…", "source": "writer",
    "detector": "picture", "warnings": ["writer and detector disagree"]},
   {"place": 1, "heading": "Python and Its Interpreter", "medium": "animation", "style": "journey",
    "why": "…", "source": "writer", "detector": "animation", "warnings": []},
   {"place": "closing", "medium": "none", "source": "rule"}]}]}
```

- `source` is one of `writer`, `detector` or `owner`.
- `plan_media.py set <lessonId> <place> <medium> [--style s]` changes one place and marks it
  `source: "owner"`. That is how the owner's changes get in.
- `MEDIA-PLAN.md` shows one table per lesson (place, heading, medium, style, why, warnings), then
  the course totals.

### 5.5 What each tool does with the plan

| Tool | Change |
| --- | --- |
| Lesson writer (`agents/nerdit-lesson-writer.md`, rule pack) | writes `medium` / `style` / `why` for every place; follows 5.2 in the lesson and in its video part |
| `gate_lesson.py` | runs `check_media.py --draft` on the lesson when its manifest has `medium` fields: every place has a medium, hard rules 1–4, nothing outside the plan (a planned animation or video may still be missing). With no `medium` fields (refresh runs, old writers) it prints "no media plan, skipped" and passes |
| New `plan_media.py` (chapter generator, new step 4d after 4c) | builds `media-plan.json` and `MEDIA-PLAN.md`; `set`; `--from-course` for existing courses |
| Lesson illustrator (`manifest.py add`, `plan`) | reads the plan; adds a motion visual only to `animation` places (style from the plan), illustrations, process pictures and diagrams only to `picture` places, charts only to `chart` places; refuses any other slot and names the planned medium |
| Story video (`storyplan.py part`, `scaffold`, `check`) | clips only for `video` places; every other section goes in `skipTopics` with `media plan: <medium>`; `check` fails a clip outside the plan |
| Veo prompts | shot lists only for `video` places |
| New `check_media.py` | `--draft` (gate and step 4d) and `--final` (after illustrator apply and `place_video.py`: every planned medium present, hard rules 1–5). Not wired into `verify_course.py` or `check_refresh.py`: refresh mode writes no `medium` fields, so it never makes or changes a media plan |
| CORE.md §7, style.md, story-video SKILL.md | the table, the ladder, the rules; "one main visual per concept section" now counts animation and video as that visual |

Courses with no media plan (refresh runs, old exports) keep today's behaviour. The tools use the
plan only when `media-plan.json` exists.

### 5.6 The owner's flow

1. **Pilot lesson.** The writer writes it with its media choices. `plan_media.py` writes
   `MEDIA-PLAN.md` for that lesson, and the owner sees it with the pilot. That is the existing stop,
   not a new one. The owner OKs it or changes places in chat; Claude runs `set` and fixes the
   lesson.
2. **The rest of the course runs to the end,** as today. The full `MEDIA-PLAN.md` is shown at the
   existing single images stop, together with the image prompt sheet, before any illustration,
   motion or video gets made. Changes there go through `set`. A change never re-runs a lesson
   writer; who makes the new medium:

   | Change to | Made by |
   | --- | --- |
   | `none` | small fix: Claude removes the media element and runs the gate |
   | `animation` | illustrator (a motion slot, `replace-figure` when a still was there) |
   | `picture` | illustrator (diagram, illustration or process picture); a writer figure the section already had stays |
   | `chart` | small fix: Claude adds a figures.md §9 chart from the section's own numbers and runs the gate; refused when the section states no numbers |
   | `video` | only before the video run: that lesson's video part is re-done for that section by one lean Sonnet agent with the lesson and its video part, not the full writer; the old `video` place, if any, becomes `none` in the same `set` |
3. **Illustrator apply, story video and place_video** make only what is planned.
   `check_media.py --final` passes, then the course is imported.

### 5.7 When each medium is made, and where it sits (owner question, 2026-12-10)

The media are made at different times, and the video comes last. Every place is still decided
first, while the lesson is written. Later tools never choose a place: they fill the place the plan
reserved for them.

| Order | Step | What happens |
| --- | --- | --- |
| 1 | Writer (Step 2) | writes the lesson and picks a medium for each place; draws `picture` and `chart` places now, inside the section; leaves `animation` and `video` places empty, reserved in the plan |
| 2 | `plan_media.py` (Step 4d) | writes `media-plan.json` and `MEDIA-PLAN.md` |
| 3 | Illustrator (after the content is final) | makes a motion visual only for each `animation` place and inserts it there; makes illustrations for `picture` places that need one |
| 4 | Story video (last) | makes clips only for `video` places, all in one `story.mp4`; `place_video.py` puts an empty slot in each `video` place, with that clip's start and end seconds |
| 5 | Admin | the owner uploads `story.mp4` to YouTube once and pastes one link; every slot plays its own part |
| 6 | `check_media.py --final` | every reserved place is filled, and nothing is extra |

Where each medium sits inside its place:

| Medium | Position | Why |
| --- | --- | --- |
| `picture` | after the explanation, before the code (a process picture just before the code that does it) | the learner sees the idea, then the code |
| `chart` | right after the sentence or table that states the numbers | the chart shows what those numbers mean |
| `animation` | after the section's explanation, before its code (`after-explanation`); `replace-figure` when it replaces an old still | the learner watches the process step by step, then sees the code that does it |
| `video` | at the end of the section, after its Try It (today's `place_video.py` rule) | the learner reads and tries first, then the clip explains the hard part another way |
| opening medium | after the overview text, before section 1 (the intro clip goes in the same place) | it sets up the lesson |

## 6. Decided by the owner, and calls made for the owner

**Owner (2026-12-10):**

- Approach B.
- Plan each lesson section by section, from each section's content.
- Each section gets one type of medium.

**Earlier owner picks this design builds on:**

- one story-video clip per lesson (2026-12-09);
- pilot first;
- no new stops after the pilot OK.

**My calls (the owner can change any of them):**

- Strictly one media element per place, not one per type (5.1).
- In a video run, exactly one topic video per lesson (none only with a reason, shown as a warning).
  Animations and charts get soft warnings above 2, not hard limits, so the content decides.
- The complete list of media elements in 5.1. Runner charts, experiments, Try It and plain tables
  are not media.
- Unnumbered headings belong to the place before them.
- Changes at the images stop never re-run a lesson writer (5.6 table).
- No limit on still pictures. Most sections have one main still visual today, and stills are
  calm.
- The writer chooses and the detector only warns. For existing courses, the detector proposes and
  Claude settles the unsure places.
- The plan is shown at the pilot and at the existing images stop; no new stop.
- The opening picks one medium like any place. The course intro and recap clips exist only when
  their place is planned `video`.
- Published Python DA lessons stay as they are.

## 7. Left to the builder

- The detector's signal thresholds and word lists. Tune them on Python DA lessons 1–6 and the
  plugin's sample course fixtures. Test with real lesson HTML, not made-up snippets.
- The exact look of `MEDIA-PLAN.md`, the CLI flags, and where the shared place/medium helpers live.
- The branch name. Start it from plugin `main`; it stays independent of `feat/motion-visuals`.

## 8. How we know it works

- A fixture section with a motion visual and a video slot fails `check_media.py --draft`.
- A lesson with two topic clips fails. A course with no video run refuses a `video` place.
- `plan_media.py --from-course` on the Python DA export lists today's media per place. It flags
  lesson 1's opening, which has 2 media.
- `manifest.py add` refuses a motion slot for a place planned `none` or `picture`.
- `storyplan.py part` makes one clip, only for the `video` place.
- A pilot lesson from the next new course: every place has a medium, `MEDIA-PLAN.md` reads
  cleanly, and the final check passes after illustrator apply and place_video.
- All plugin suites stay green. Release as 3.38.0 after the owner OKs the pilot.
