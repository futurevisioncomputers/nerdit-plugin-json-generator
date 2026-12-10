# Media Plan Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every place in a lesson (opening, each numbered section, closing) gets at most one medium:
`none`, `picture`, `chart`, `animation` or `video`. The writer picks it from the section's content, a
course media plan records it, and every media tool fills only its planned places.

**Architecture:**
- A shared module, `media.py`, splits lesson HTML into places and finds the media elements in each.
- `check_media.py` enforces the rules: draft mode in the lesson gate, final mode after the media
  are made.
- `plan_media.py` builds `media-plan.json` and `MEDIA-PLAN.md` from the writers' concept manifests
  (plus a detector that only warns), and can build the same plan from an existing course export.
- The illustrator, story video and Veo prompts read the plan only when it exists. Without it, they
  behave exactly as today.

**Tech Stack:** Python 3.12+, stdlib only; pytest. Markdown docs for the agent rules.

**Spec:** `docs/superpowers/specs/2026-12-10-media-plan-design.md`

## Global Constraints

- `MEDIA = ("none", "picture", "chart", "animation", "video")`, exactly these five, in ladder order.
- Animation styles come from `motion.STYLES`: `("bands", "journey", "data", "story")`.
- A place key is `"opening"`, an `int` section number, or `"closing"`. Plan JSON stores them the
  same way.
- Media elements (spec 5.1), counted once each, outermost only:
  - `nerdit-figure` with `data-visual="chart"` is `chart`; any other `nerdit-figure` is `picture`;
  - `nerdit-picture` spec is `picture`, and counts once with the figure whose `data-picture` equals
    the spec's `id`;
  - `nerdit-motion` is `animation`;
  - `nerdit-video` is `video`.
  - Nothing else is media: no `nerdit-figure-caption`, runner, sim, Try It or plain table.
- Hard rules (spec 5.3):
  1. one media element per place;
  2. at most one `video` among numbered places;
  3. `video` only in a video run;
  4. a closing holds no media, except the course-last lesson's recap slot (final mode);
  5. final mode: media match the plan.
- Soft warnings: more than 2 animations, more than 2 charts, moving media (animation or video) in
  neighbouring places, every numbered place the same medium, writer and detector disagree, a video
  run with no `video` place.
- No `medium` fields in a lesson's manifest, or no `media-plan.json`: every tool and the gate behave
  exactly as today, and all existing tests stay green.
- Scripts stay stdlib-only. Cross-skill imports use the existing pattern:
  `sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "nerdit-chapter-generator" / "scripts"))`.
- No change to lesson markup, the site or the admin. No release in this plan: 3.38.0 comes after a
  pilot lesson and the owner's OK.
- Test commands: `cd skills/<skill>/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q [file]`.
- Branch: `feat/media-plan`, from `feat/motion-visuals`. That branch is plugin `main` plus the
  design docs.

## Review Focus

1. **Old courses and refresh runs** (no `medium` fields, no plan file) must gate, plan images and
   build video exactly as before. Tests: Task 3
   `test_gate_without_medium_fields_adds_no_media_messages`, Task 6
   `test_add_without_media_plan_is_unchanged`, Task 7
   `test_part_skeleton_without_plan_keeps_every_topic`.
2. **Numbered closing headings** ("6 — Quick Reference", "7 — Practical Exercises" in the LangChain
   sample) must be the closing, not numbered places. Test: Task 1
   `test_langchain_sample_numbered_quick_reference_is_closing` (real sample HTML).
3. **A motion block inserted `before-section` on section 1** belongs to the opening. Tests: Task 1
   `test_place_at_section_start_is_previous_place`, Task 6
   `test_before_section_motion_counts_for_opening`.
4. **A picture spec and its drawing** count as one picture; an undrawn spec still counts. Test:
   Task 1 `test_picture_spec_and_its_drawing_count_once`.
5. **`set` to `video`** turns the lesson's old video place into `none`, and is refused when the plan
   has `"video": false`. Test: Task 5 `test_set_video_moves_the_lessons_one_clip`.

---

### Task 1: Places and media elements (`media.py`)

**Files:**
- Create: `skills/nerdit-chapter-generator/scripts/media.py`
- Test: `skills/nerdit-chapter-generator/scripts/test_media.py`

**Interfaces:**
- Produces:
  - `MEDIA: tuple[str, ...]`, `MOVING: frozenset[str]` (`{"animation", "video"}`), `STYLES` (re-exported from `motion`);
  - `@dataclass(frozen=True) Place(key: str | int, heading: str, start: int, end: int)`;
  - `@dataclass(frozen=True) Element(offset: int, medium: str, kind: str)`, where `kind` is the `data-visual` value, the motion `data-style`, `"video"` or `"picture-spec"`;
  - `places(content: str) -> list[Place]`;
  - `place_at(content: str, offset: int) -> Place`;
  - `elements(content: str) -> list[Element]`;
  - `by_place(content: str) -> dict[str | int, list[Element]]` (every place key present, possibly empty);
  - `parse_place(token: str) -> str | int` (`"opening"`, `"closing"`, `"3"` gives `3`; anything else raises `ValueError`).

- [ ] **Step 1: Write the failing tests**

`LESSON` in the test is writer-style HTML with these parts, in order (Tasks 2 and 5 import it):
- an overview `<p>`;
- `<h2>1 — Load rows</h2>`, holding one short `<p>` and a `value-table` figure of two text rows,
  with no code;
- `<h2>Common mistakes</h2>`, unnumbered;
- `<h2>2 — Clean rows</h2>`, holding a `nerdit-motion data-style="data"`;
- `<h2>3 — Totals</h2>`, holding a `data-visual="chart"` figure and a `nerdit-video` slot;
- `<h2>📌 Quick Reference and Practice</h2>`, holding a `nerdit-predict`.

```python
def test_places_split_opening_numbered_and_closing():
    assert [p.key for p in places(LESSON)] == ["opening", 1, 2, 3, "closing"]
    one = places(LESSON)[1]
    assert "Common mistakes" in LESSON[one.start:one.end]          # unnumbered h2 folds into place 1

def test_elements_count_each_medium_once():
    got = {k: [e.medium for e in v] for k, v in by_place(LESSON).items()}
    assert got == {"opening": [], 1: ["picture"], 2: ["animation"], 3: ["chart", "video"], "closing": []}

def test_figure_caption_and_practice_are_not_media():
    assert all(e.kind != "nerdit-figure-caption" for e in elements(LESSON))
    assert not by_place(LESSON)["closing"]

def test_picture_spec_and_its_drawing_count_once():
    spec = '<script type="application/json" class="nerdit-picture">{"id": "roles", "type": "icons"}</script>'
    drawn = '<div class="nerdit-figure" data-visual="icon-row" data-picture="roles"><svg></svg></div>'
    html = f"<h2>1 — Roles</h2><p>x</p>{spec}{drawn}"
    assert [e.medium for e in elements(html)] == ["picture"]
    assert [e.kind for e in elements(f"<h2>1 — Roles</h2>{spec}")] == ["picture-spec"]

def test_place_at_section_start_is_previous_place():
    one = places(LESSON)[1]
    assert place_at(LESSON, one.start).key == "opening"            # a block inserted before-section 1
    assert place_at(LESSON, one.start + 5).key == 1

def test_langchain_sample_numbered_quick_reference_is_closing():
    lesson = sample_lesson("course-introduction-to-langchain-and-llm-applications_output.json", 0)
    keys = [p.key for p in places(lesson["content"])]
    assert keys == ["opening", 1, 2, 3, 4, 5, "closing"]           # "6 — Quick Reference" starts the closing

def test_parse_place():
    assert parse_place("opening") == "opening" and parse_place("3") == 3
    with pytest.raises(ValueError):
        parse_place("three")
```

`sample_lesson(name, i)` loads `../references/<name>` and returns `lessons[i]`.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_media.py`
Expected: FAIL, with `ModuleNotFoundError: No module named 'media'`.

- [ ] **Step 3: Implement `media.py`**

Places are built from `<h2>` plain text:
- A **numbered** heading matches `^\s*(\d+)\s*[—–.\-]`.
- The **closing** starts at the first `<h2>` whose text matches
  `📌|cheat\s*sheet|quick\s*reference|practi(?:ce|cal)|exercise|quiz|summary|recap|takeaway`
  (numbered or not), or at a `nerdit-cheatsheet` element, whichever comes first. With neither, the
  closing is an empty span at the end.
- The **opening** is everything before the first numbered non-closing `<h2>`.
- Each numbered place runs until the next numbered heading or the closing.
- `place_at(offset)` uses half-open spans `[start, end)`, so an offset exactly at a place's `<h2>`
  start belongs to the previous place.

Elements:
- Scan the opening tags (`<div`/`<script` with the class tokens above).
- Skip any element whose offset lies inside an element already counted. Match class tokens exactly,
  so `nerdit-figure-caption` is never `nerdit-figure`.
- Drop a `picture-spec` when a later figure has `data-picture` equal to the spec JSON's `id`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_media.py`
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-chapter-generator/scripts/media.py skills/nerdit-chapter-generator/scripts/test_media.py
git commit -m "feat(media): places and media elements of a lesson"
```

---

### Task 2: The rules (`check_media.py`)

**Files:**
- Create: `skills/nerdit-chapter-generator/scripts/check_media.py`
- Test: `skills/nerdit-chapter-generator/scripts/test_check_media.py`

**Interfaces:**
- Consumes (Task 1): `places`, `by_place`, `MEDIA`, `MOVING`, `STYLES`.
- Produces:
  - `read_visuals(concepts: dict) -> dict[str | int, dict] | None`: the manifest's `visuals` keyed by place (`section` 0 is `"opening"`; a later entry for the same place wins). Returns `None` when no entry has `medium`.
  - `planned_of(visuals: dict) -> dict[str | int, str]`: place to medium; `"opening"` and `"closing"` default to `"none"`.
  - `draft_problems(content: str, visuals: dict, video: bool) -> list[str]`.
  - `final_problems(content: str, planned: dict[str | int, str], course_first: bool, course_last: bool) -> list[str]`.
  - `soft_warnings(planned: dict[str | int, str], video: bool) -> list[str]`.
  - `video_topics(planned: dict[str | int, str]) -> set[int]`.
  - CLI: `check_media.py draft --html <f> --concepts <f> [--video]` and `check_media.py final --course <json> --plan <media-plan.json>`. Exit 0 on pass, 1 on problems. `draft` with no `medium` fields prints `no media plan, skipped` and exits 0.

- [ ] **Step 1: Write the failing tests**

Reuse Task 1's `LESSON`. `V` is this visuals list:
- opening `none`;
- 1 `picture`;
- 2 `animation`, style `data`;
- 3 `chart`.

Each entry is `{"section", "visual", "illustration", "medium", "style", "why"}`.

```python
def test_two_media_in_one_place_fail():
    p = draft_problems(LESSON, read_visuals({"visuals": V}), video=True)
    assert "place 3: 2 media elements (chart, video); a place holds one" in p

def test_numbered_place_without_medium_fails():
    v = read_visuals({"visuals": [x for x in V if x["section"] != 2]})
    assert "place 2: no medium planned (add it to visuals in the concept manifest)" in draft_problems(LESSON, v, True)

def test_unknown_medium_and_missing_style_fail():
    v = read_visuals({"visuals": V + [{"section": 1, "medium": "gif"}]})   # last entry for a place wins
    assert "place 1: unknown medium gif" in draft_problems(LESSON, v, True)
    v = read_visuals({"visuals": [dict(x, style=None) if x["section"] == 2 else x for x in V]})
    assert "place 2: animation needs a style, one of bands, journey, data, story" in draft_problems(LESSON, v, True)

def test_element_against_plan_fails_but_missing_animation_is_draft_ok():
    v = read_visuals({"visuals": [dict(x, medium="none") if x["section"] == 1 else x for x in V]})
    assert "place 1: has a picture but the plan says none" in draft_problems(LESSON, v, True)
    assert not [p for p in draft_problems(NO_MOTION, read_visuals({"visuals": V}), True) if p.startswith("place 2")]

def test_two_video_places_fail_and_video_needs_a_video_run():
    v = read_visuals({"visuals": [dict(x, medium="video", style=None) for x in V if x["section"] in (1, 2)]})
    assert "2 video places; a lesson has at most one" in draft_problems(LESSON, v, True)
    assert "place 1: video, but this run makes no video (no VIDEO_PATH)" in draft_problems(LESSON, v, False)

def test_closing_holds_no_media_except_course_last_recap():
    html = LESSON.replace("<div class=\"nerdit-predict\">", '<div class="nerdit-video" data-nerdit-video="x"></div><div class="nerdit-predict">')
    planned = {"opening": "none", 1: "picture", 2: "animation", 3: "chart", "closing": "none"}
    assert "closing: has a video; the closing holds no media" in final_problems(html, planned, False, False)
    assert not [p for p in final_problems(html, dict(planned, closing="video"), False, True) if p.startswith("closing")]

def test_final_needs_every_planned_medium():
    planned = {"opening": "animation", 1: "picture", 2: "animation", 3: "chart", "closing": "none"}
    assert "place opening: planned animation is missing" in final_problems(LESSON, planned, False, False)

def test_soft_warnings():
    planned = {"opening": "animation", 1: "animation", 2: "video", 3: "animation", "closing": "none"}
    w = soft_warnings(planned, video=True)
    assert "3 animations in one lesson (more than 2)" in w
    assert "places opening and 1: two moving media side by side" in w
    assert "video run, but no video place: say why on the hardest section" in soft_warnings({1: "none", 2: "picture"}, True)

def test_no_medium_fields_means_no_plan():
    assert read_visuals({"visuals": [{"section": 1, "visual": "diagram", "illustration": None}]}) is None
```

`NO_MOTION` is `LESSON` with its `nerdit-motion` block removed. Each test asserts the exact message
from the Interfaces block.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_check_media.py`
Expected: FAIL, with `ModuleNotFoundError: No module named 'check_media'`.

- [ ] **Step 3: Implement `check_media.py`**

- Messages are exactly those in the tests.
- `draft_problems` checks hard rules 1–4, "element against plan", and that every numbered place
  has an entry (the opening may be left out and means `none`). In draft mode, an `animation`
  or `video` place with no element is allowed; a `picture`/`chart` place with no element is also
  allowed (the drawing comes in Step 3b).
- `final_problems` checks rules 1–5 against `planned`:
  - `course_first` allows a `video` element in the opening (the intro slot);
  - `course_last` allows one `video` element in the closing (the recap slot);
  - neither intro nor recap counts toward rule 2.
- The `final` CLI loads the course and the plan, calls `final_problems` per lesson with the first
  and last flags, and prefixes each line with the lesson id.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_check_media.py`
Expected: 9 passed.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-chapter-generator/scripts/check_media.py skills/nerdit-chapter-generator/scripts/test_check_media.py
git commit -m "feat(media): one medium per place, draft and final checks"
```

---

### Task 3: Lesson gate runs the draft check

**Files:**
- Modify: `skills/nerdit-chapter-generator/scripts/gate_lesson.py` (`gate()`, after the `check_pictures` block; `video_problems`)
- Test: `skills/nerdit-chapter-generator/scripts/test_gate_lesson.py`

**Interfaces:**
- Consumes (Task 2): `read_visuals`, `planned_of`, `draft_problems`, `soft_warnings`, `video_topics`.
- Produces:
  - `gate()` failures are prefixed `media: `, warnings `media: `.
  - `video_problems(lesson_dir, lid, title, html, planned=None)` passes `planned` on to Task 7's `lesson_video_problems`.

- [ ] **Step 1: Write the failing tests**

```python
def test_gate_without_medium_fields_adds_no_media_messages(tmp_path):
    inp, d = setup(tmp_path)
    fails, warns = gate(inp, d, "c-01")
    assert not [m for m in fails + warns if m.startswith("media:")]

def test_gate_fails_a_place_with_two_media(tmp_path):
    html = LESSON.replace("</section>", '<div class="nerdit-video" data-nerdit-video="c-01-t1-video"></div></section>')
    inp, d = setup(tmp_path, html)
    concepts = dict(CONCEPTS, visuals=[{"section": 1, "visual": "value-table", "illustration": None,
                                        "medium": "picture", "style": None, "why": "one table"}])
    (d / "c-01.concepts.json").write_text(json.dumps(concepts), encoding="utf-8")
    fails, _ = gate(inp, d, "c-01")
    assert "media: place 1: 2 media elements (picture, video); a place holds one" in fails
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_gate_lesson.py -k media`
Expected: the second test FAILS (no `media:` line yet). The first passes, because it pins today's
behaviour.

- [ ] **Step 3: Implement**

- In `gate()`: read `<lid>.concepts.json` and call `read_visuals`. When the result is not `None`,
  add `draft_problems(html, visuals, video)` to `fails` and `soft_warnings(planned_of(visuals),
  video)` to `warns`, both prefixed `media: `.
- Pass `planned_of(visuals)` (numbered places only) to `video_problems` when `video` is set.

- [ ] **Step 4: Run the whole gate test file**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_gate_lesson.py`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-chapter-generator/scripts/gate_lesson.py skills/nerdit-chapter-generator/scripts/test_gate_lesson.py
git commit -m "feat(media): lesson gate runs the draft media check"
```

---

### Task 4: The detector

**Files:**
- Create: `skills/nerdit-chapter-generator/scripts/plan_media.py` (detector part)
- Test: `skills/nerdit-chapter-generator/scripts/test_plan_media.py`

**Interfaces:**
- Produces:
  - `Guess = namedtuple("Guess", "medium style reason")`;
  - `detect(section_html: str) -> Guess`, where `medium` is one of `MEDIA` or `"check"`.

- [ ] **Step 1: Write the failing tests**

Each test builds one section in the writer's real markup (`nerdit-run` code blocks, `nerdit-vtable`
tables). The rules are checked in this order, and the first match wins:

```python
def test_table_change_in_code_is_a_data_animation():
    assert detect(section(code="df = df.fillna(0)")) [:2] == ("animation", "data")

def test_number_table_is_a_chart():
    rows = [("Aarav", "1,200"), ("Diya", "950"), ("Kabir", "1,500")]
    assert detect(section(table=rows)).medium == "chart"

def test_three_ordered_steps_are_a_journey():
    assert detect(section(ol=["save", "run", "read the output"]))[:2] == ("animation", "journey")

def test_analogy_or_named_parts_are_a_picture():
    assert detect(section(text="Think of a variable like a labelled box.")).medium == "picture"
    assert detect(section(ul=["<strong>int</strong> whole", "<strong>str</strong> text", "<strong>bool</strong> yes/no"])).medium == "picture"

def test_long_why_with_no_structure_is_a_video():
    assert detect(section(text=("Why does Python stop at the first error? " * 30))).medium == "video"

def test_short_section_with_one_command_is_none():
    assert detect(section(text="print() shows a value.", code="print(5)")).medium == "none"

def test_nothing_clear_is_check():
    assert detect(section(text="word " * 140)).medium == "check"
```

The signal rules:
- **data animation:** code contains `fillna`, `dropna`, `drop_duplicates`, `groupby`, `merge(`,
  `.join(`, `pivot`, `GROUP BY`, `JOIN`, `UPDATE`, `DELETE FROM`.
- **chart:** a table with 3 or more data rows whose cells in one column are all numbers
  (₹ and commas allowed).
- **journey:** an `<ol>` with 3 or more `<li>`, or 2 or more `→`.
- **picture:** "like a", "imagine" or "think of"; or a `<ul>` of 3–6 items, each starting with
  `<strong>`.
- **video:** 180 or more words containing why, behind the scenes, under the hood, mistake or error.
- **none:** fewer than 100 words and at most one code block.
- Anything else is `check`.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_plan_media.py`
Expected: FAIL, with `ModuleNotFoundError: No module named 'plan_media'`.

- [ ] **Step 3: Implement `detect`** with the rule order above. `reason` names the signal it found,
  for example `"the table changes: fillna"`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: same as Step 2.
Expected: 7 passed.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-chapter-generator/scripts/plan_media.py skills/nerdit-chapter-generator/scripts/test_plan_media.py
git commit -m "feat(media): detector guesses a section's medium"
```

---

### Task 5: Build, set and report the plan

**Files:**
- Modify: `skills/nerdit-chapter-generator/scripts/plan_media.py`
- Test: `skills/nerdit-chapter-generator/scripts/test_plan_media.py`

**Interfaces:**
- Consumes (Tasks 1, 2, 4): `places`, `by_place`, `parse_place`, `read_visuals`, `soft_warnings`, `detect`.
- Produces:
  - `build_plan(course: dict, concepts_dir: Path, video: bool) -> dict`, in the spec 5.4 shape: `{"version": 1, "courseId", "video", "lessons": [{"lessonId", "places": [...], "warnings": [...]}]}`, where each place is `{"place", "heading", "medium", "style", "why", "source", "detector", "warnings"}`. A place whose writer pick differs from the detector's guess (not `"check"`) gets the warning `writer <medium>, detector <guess>`. The closing is `{"medium": "none", "source": "rule"}`;
  - `from_course(course: dict) -> dict`: the same shape, with `source` `"detector"`, a `today` list of element kinds on each place, and `video` set to whether any `nerdit-video` exists;
  - `set_place(plan: dict, lesson_id: str, place: str | int, medium: str, style: str | None = None) -> list[str]`;
  - `planned(plan: dict, lesson_id: str) -> dict[str | int, str]`;
  - `load_plan(path: Path) -> dict`;
  - `render_md(plan: dict) -> str`.
  - CLI:
    - `plan_media.py build --course <course.json> --concepts-dir <workdir> --out <workdir> [--video]`, which writes `media-plan.json` and `MEDIA-PLAN.md`;
    - `plan_media.py from-course --course <export.json> --out <dir>`;
    - `plan_media.py set --plan <media-plan.json> --lesson <id> --place <opening|N|closing> --medium <m> [--style s]`, which rewrites both files.

- [ ] **Step 1: Write the failing tests**

```python
def test_build_takes_the_writers_pick_and_warns_on_disagreement(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V_CHART_ON_1), video=True)
    one = place_of(plan, "c-01", 1)
    assert (one["medium"], one["source"], one["detector"]) == ("chart", "writer", "none")
    assert "writer chart, detector none" in one["warnings"]
    closing = place_of(plan, "c-01", "closing")
    assert (closing["medium"], closing["source"]) == ("none", "rule")

def test_lesson_without_medium_fields_uses_the_detector(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, None), video=False)
    assert {p["source"] for p in plan["lessons"][0]["places"] if p["place"] != "closing"} == {"detector"}

def test_from_course_lists_today_and_flags_two_media():
    plan = from_course(course_of(LESSON))
    three = place_of(plan, "c-01", 3)
    assert three["today"] == ["chart", "video"] and "today: 2 media" in three["warnings"]

def test_set_place_validates_and_marks_owner(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V), video=True)
    assert set_place(plan, "c-01", 2, "animation") == ["place 2: animation needs a style, one of bands, journey, data, story"]
    assert set_place(plan, "c-01", 9, "none") == ["c-01 has no place 9"]
    assert set_place(plan, "c-01", 1, "picture") == [] and place_of(plan, "c-01", 1)["source"] == "owner"

def test_set_video_moves_the_lessons_one_clip(tmp_path):
    plan = build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V_VIDEO_ON_3), video=True)
    assert set_place(plan, "c-01", 1, "video") == []
    assert (place_of(plan, "c-01", 1)["medium"], place_of(plan, "c-01", 3)["medium"]) == ("video", "none")
    plan["video"] = False
    assert set_place(plan, "c-01", 2, "video") == ["this course makes no video"]

def test_markdown_has_one_table_per_lesson_and_totals(tmp_path):
    md = render_md(build_plan(course_of(LESSON), concepts_dir_with(tmp_path, V), video=True))
    assert "| Place | Heading | Medium | Style | Why | Warnings |" in md and "## Course totals" in md
```

The helpers are local to the test file:
- `course_of(html)` is `{"id": "c", "lessons": [{"id": "c-01", "title": "T", "content": html}]}`.
- `concepts_dir_with(tmp, visuals)` writes `c-01.concepts.json` with `teaches`, `uses` and, unless
  `visuals` is `None`, `visuals`.
- `place_of(plan, lid, key)` returns that place's dict.
- `V_CHART_ON_1` and `V_VIDEO_ON_3` are Task 2's `V` with place 1 set to `chart`, and with place 3
  set to `video`.

Place 1 of `LESSON` is short with no code, so `detect` gives `none` there.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_plan_media.py`
Expected: the new tests FAIL with `ImportError` (`build_plan` not defined). Task 4's tests still pass.

- [ ] **Step 3: Implement** the functions and CLI from the Interfaces block.
  - `set_place` uses `MEDIA` and `STYLES` for validation, `parse_place` for the CLI, and
    `render_md` for the file rewrite.
  - Lesson-level `warnings` come from `soft_warnings(planned(plan, lid), plan["video"])`.

- [ ] **Step 4: Run the tests to make sure they pass**

Run: same as Step 2.
Expected: 13 passed.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-chapter-generator/scripts/plan_media.py skills/nerdit-chapter-generator/scripts/test_plan_media.py
git commit -m "feat(media): build, set and report the course media plan"
```

---

### Task 6: Illustrator obeys the plan

**Files:**
- Modify: `skills/nerdit-lesson-illustrator/scripts/manifest.py` (`add_slots_v2`, `main` `add` parser)
- Test: `skills/nerdit-lesson-illustrator/scripts/test_media_plan_items.py`

**Interfaces:**
- Consumes (Tasks 1, 5): `media.place_at`, `media.by_place`, `plan_media.load_plan`, `plan_media.planned`.
- Produces:
  - `add_slots_v2(m, course, plan, replan=None, media_plan: dict | None = None) -> list[str]`;
  - CLI `manifest.py add ... --media-plan <path>`;
  - `KIND_MEDIUM = {"motion": "animation", "diagram": "picture", "illustration": "picture", "screen": "picture", "process": "picture"}`.

- [ ] **Step 1: Write the failing tests**

Import `COURSE`, `LID`, `JOURNEY`, `STORY`, `item` and `journey_item` from `test_motion_items.py`.
Its section 1 holds `OLD_FIG`, a picture, and `journey_item()` replaces it.

```python
def add(items, mp=None):
    return mf.add_slots_v2(mf.new_manifest(COURSE, "export.json"), COURSE, {"items": items}, media_plan=mp)

def test_add_without_media_plan_is_unchanged():
    assert add([journey_item()]) == []

def test_slot_in_a_place_planned_otherwise_is_refused():
    assert add([journey_item()], plan_with({1: "none"})) == [
        "plan item 1: place 1 is planned none; a motion slot needs animation"]

def test_animation_style_must_match_the_plan():
    assert add([journey_item()], plan_with({1: ("animation", "data")})) == [
        "plan item 1: place 1 is planned animation (data); this item is journey"]

def test_new_slot_in_a_place_that_already_has_one_is_refused():
    it = item(JOURNEY, "after-explanation", anchor=FIRST_P_ANCHOR)     # not replace-figure: OLD_FIG stays
    assert add([it], plan_with({1: ("animation", "journey")})) == [
        "plan item 1: place 1 already has a picture; use replace-figure or plan nothing here"]

def test_before_section_motion_counts_for_opening():
    assert add([item(STORY, "before-section")], plan_with({"opening": ("animation", "story"), 1: "picture"})) == []
```

- `plan_with(places)` builds a minimal Task 5 plan for `LID` (a bare medium string, or a
  `(medium, style)` pair).
- `FIRST_P_ANCHOR` is `lessonhtml.anchor_of` of the first paragraph in section 1 of
  `test_motion_items.CONTENT`.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-lesson-illustrator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_media_plan_items.py`
Expected: FAIL, with `TypeError: add_slots_v2() got an unexpected keyword argument 'media_plan'`.
The first test passes.

- [ ] **Step 3: Implement**

- When `media_plan` is given, compute each item's offset:
  - motion: `motion_offset`;
  - any other kind: `locate(content, number, heading, position, anchor)`.
- Map the offset with `place_at`, compare it with `planned(media_plan, lid)`, and check for an
  existing element via `by_place`. `replace-figure` is exempt, because it removes the old element.
- Messages are exactly as tested.

- [ ] **Step 4: Run the illustrator suite**

Run: `cd skills/nerdit-lesson-illustrator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
Expected: all pass (139 before this task, plus 5).

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-lesson-illustrator/scripts/manifest.py skills/nerdit-lesson-illustrator/scripts/test_media_plan_items.py
git commit -m "feat(media): illustrator adds slots only where the media plan allows"
```

---

### Task 7: Story video obeys the plan

**Files:**
- Modify: `skills/nerdit-story-video/scripts/storyplan.py` (`lesson_part_skeleton`, `lesson_video_problems`, `scaffold_plan`, `main`)
- Modify: `skills/nerdit-story-video/scripts/place_video.py` (`add_slots`, `main`)
- Test: `skills/nerdit-story-video/scripts/test_media_plan_video.py`

**Interfaces:**
- Consumes (Tasks 2, 5): `check_media.read_visuals`, `check_media.planned_of`, `plan_media.load_plan`, `plan_media.planned`.
- Produces:
  - `lesson_part_skeleton(html_text, lesson_id, title, planned: dict[int, str] | None = None) -> dict`;
  - `lesson_video_problems(video, html_text, lesson_id, title, vectors_dir, planned: dict[int, str] | None = None) -> list[str]`;
  - `scaffold_plan(images_dir, course_path, media_plan: dict | None = None) -> dict`;
  - `media_plan_errors(plan: dict, media_plan: dict) -> list[str]`;
  - CLI: `part ... --concepts <id>.concepts.json`, `scaffold ... --media-plan <path>`, `check ... --media-plan <path>`;
  - `place_video.add_slots(course, clips, media_plan: dict | None = None) -> tuple[dict, list[str]]`, CLI `--media-plan`.

- [ ] **Step 1: Write the failing tests**

```python
def test_part_skeleton_without_plan_keeps_every_topic():
    sk = lesson_part_skeleton(HTML, "c-01", "T")
    assert sorted({c["topic"] for c in sk["clips"]}) == [1, 2, 3]

def test_part_skeleton_with_plan_makes_one_clip_and_skips_the_rest():
    sk = lesson_part_skeleton(HTML, "c-01", "T", planned={1: "picture", 2: "video", 3: "none"})
    assert [c["topic"] for c in sk["clips"]] == [2]
    assert sk["skipTopics"] == [{"topic": 1, "reason": "media plan: picture"}, {"topic": 3, "reason": "media plan: none"}]

def test_clip_outside_the_plan_is_a_problem():
    part = filled_part(topics=[1, 2])
    p = lesson_video_problems(part, HTML, "c-01", "T", VECTORS, planned={1: "picture", 2: "video", 3: "none"})
    assert "c-01: topic 1 has a clip but the media plan says picture" in p

def test_scaffold_with_media_plan_only_scaffolds_video_places(tmp_path):
    plan = scaffold_plan(tmp_path, course_file(tmp_path), media_plan=mp({"c-01": {2: "video"}}))
    assert {(s["lessonId"], s["topic"]) for s in plan["scenes"]} == {("c-01", 2)}

def test_place_video_skips_intro_and_recap_unless_planned():
    course, notes = add_slots(course_dict(), CLIPS_WITH_INTRO_RECAP, media_plan=mp({"c-01": {2: "video"}}))
    html = course["lessons"][0]["content"]
    assert 'data-nerdit-video="c-01-t2-video"' in html and "intro" not in html and "recap" not in html
```

`HTML` has three numbered sections in writer markup. `filled_part`, `course_file`, `course_dict`,
`CLIPS_WITH_INTRO_RECAP` and `mp` are helpers local to the test file.

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd skills/nerdit-story-video/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_media_plan_video.py`
Expected: FAIL, with `TypeError ... unexpected keyword argument 'planned'`. The first test passes.

- [ ] **Step 3: Implement**

- `planned=None` / `media_plan=None` keeps today's output byte for byte.
- `media_plan_errors` reports each clip topic not planned `video`, with the same message as
  `lesson_video_problems`.
- `place_video` places:
  - the intro slot only when lesson 1's opening is planned `video`;
  - the recap slot only when the last lesson's closing is planned `video`;
  - a topic slot only for a `video` place.
- Every slot it skips adds a note `skipped <key>: media plan`.

- [ ] **Step 4: Run the story-video suite**

Run: `cd skills/nerdit-story-video/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-story-video/scripts/storyplan.py skills/nerdit-story-video/scripts/place_video.py skills/nerdit-story-video/scripts/test_media_plan_video.py
git commit -m "feat(media): story video makes clips only for planned video places"
```

---

### Task 8: Veo prompts obey the plan

**Files:**
- Modify: `skills/nerdit-video-prompts/scripts/topic_briefs.py` (`briefs`, `main`)
- Test: `skills/nerdit-video-prompts/scripts/test_video_prompts.py`

**Interfaces:**
- Consumes (Task 5): `plan_media.load_plan`, `plan_media.planned`.
- Produces: `briefs(course, only=None, media_plan: dict | None = None) -> list[dict]`; CLI `--media-plan <path>`.

- [ ] **Step 1: Write the failing test**

```python
def test_briefs_only_for_planned_video_places():
    got = briefs(course_with_three_topics(), media_plan=mp({"l-01": {2: "video"}}))
    assert [(b["lessonId"], b["topic"]) for b in got] == [("l-01", 2)]
```

- [ ] **Step 2: Run it to make sure it fails**

Run: `cd skills/nerdit-video-prompts/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_video_prompts.py -k planned`
Expected: FAIL, with `TypeError ... unexpected keyword argument 'media_plan'`.

- [ ] **Step 3: Implement** the filter. With no plan, the briefs are unchanged.

- [ ] **Step 4: Run the suite**

Run: `cd skills/nerdit-video-prompts/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add skills/nerdit-video-prompts/scripts/topic_briefs.py skills/nerdit-video-prompts/scripts/test_video_prompts.py
git commit -m "feat(media): Veo briefs only for planned video places"
```

---

### Task 9: Rules in the docs, then the acceptance run

**Files:**
- Modify:
  - `skills/nerdit-chapter-generator/references/CORE.md` §7: new subsection "Choosing the medium"; the spec 5.2 table and ladder; spec 5.3 rules; spec 5.7 "where each medium sits"; "one main visual" now counts animation and video;
  - `agents/nerdit-lesson-writer.md`: in "Concept manifest" `visuals`, add `medium` / `style` / `why`, `section` 0 for the opening, and spec 5.2 "what the writer then does"; in "Video part", one clip only for the `video` place, the `part ... --concepts` command, and `video` only with `VIDEO_PATH`;
  - `skills/nerdit-chapter-generator/SKILL.md`: new "Step 4d — Media plan" (`plan_media.py build`); the images stop shows `MEDIA-PLAN.md`, and changes there follow the spec 5.6 table (`set`; never a writer re-run); after illustrator apply and `place_video.py`, `check_media.py final`; existing courses use `plan_media.py from-course`;
  - `skills/nerdit-lesson-illustrator/SKILL.md` and `references/style.md`: `add --media-plan`, and slots only where the plan allows;
  - `skills/nerdit-story-video/SKILL.md`: `scaffold`/`check`/`place_video.py --media-plan`, and clips only for `video` places;
  - `skills/nerdit-video-prompts/SKILL.md`: `--media-plan`;
  - `README.md`: one line naming `plan_media.py` and `check_media.py`.
- Test: `skills/nerdit-chapter-generator/scripts/test_docs_refs.py`

- [ ] **Step 1: Write the failing doc test**

```python
def test_docs_name_the_media_plan():
    core = (HERE.parent / "references" / "CORE.md").read_text(encoding="utf-8")
    writer = (HERE.parents[2] / "agents" / "nerdit-lesson-writer.md").read_text(encoding="utf-8")
    skill = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    assert "none → picture → chart → animation → video" in core
    assert '"medium"' in writer and "VIDEO_PATH" in writer and "--concepts" in writer
    assert "plan_media.py build" in skill and "check_media.py final" in skill and "MEDIA-PLAN.md" in skill
```

- [ ] **Step 2: Run it to make sure it fails**

Run: `cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q test_docs_refs.py -k media`
Expected: FAIL on the first assertion.

- [ ] **Step 3: Write the doc changes** listed under Files. Plain words, matching the spec, with
  the commands exactly as in Tasks 2, 5, 6, 7 and 8.

- [ ] **Step 4: Run every suite**

Run each, in order:
`cd skills/nerdit-chapter-generator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
`cd skills/nerdit-lesson-illustrator/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
`cd skills/nerdit-story-video/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
`cd skills/nerdit-video-prompts/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
Expected: all pass.

- [ ] **Step 5: Acceptance on real lessons** (owner data, not committed)

Run: `python skills/nerdit-chapter-generator/scripts/plan_media.py from-course --course ../incoming/python-data-analysts/course-export.with-images.json --out <scratch>/pda-media`
Expected:
- `MEDIA-PLAN.md` lists 20 lessons.
- Lesson `python-setup-and-first-script-01` opening shows `today: story, bands` with the warning
  `today: 2 media`.
- No traceback.

Record the outcome, and any detector thresholds tuned on these lessons, in the ledger.

- [ ] **Step 6: Commit**

```bash
git add skills/nerdit-chapter-generator/references/CORE.md agents/nerdit-lesson-writer.md skills/nerdit-chapter-generator/SKILL.md skills/nerdit-lesson-illustrator/SKILL.md skills/nerdit-lesson-illustrator/references/style.md skills/nerdit-story-video/SKILL.md skills/nerdit-video-prompts/SKILL.md README.md skills/nerdit-chapter-generator/scripts/test_docs_refs.py
git commit -m "docs(media): writer, generator, illustrator and video rules for the media plan"
```
