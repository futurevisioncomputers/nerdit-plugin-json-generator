# Course Autopilot: one command from input JSON to a published, promoted course

Date: 2026-12-02. Status: design, awaiting owner approval.

> **Change 2026-12-08 (owner):** no social posts in this chain. "Remove the social post part from automation
> completely from this lesson generation because we already developed a different social post app for this." The
> owner makes a course's posts separately with Brand Studio and fresh Canva templates (those Reels differ from the
> course video). The pilot is the lesson and its video clip only. Nothing in the chain makes or offers a social post,
> during the pilot, after it or after delivery, until the owner asks for one. Every social pack, pack import and
> auto-post step below is struck; where this note and the text differ, this note wins.
Related: `skills/nerdit-chapter-generator/SKILL.md` ("Pilot lesson first", "After the owner's OK: run to the end"),
`skills/nerdit-story-video`, `skills/nerdit-lesson-illustrator`, `skills/nerdit-social-posts`,
`skills/nerdit-article-poster/scripts/scheduled_run.ps1` (the unattended Claude run this copies),
nerdit `docs/superpowers/specs/2026-12-01-article-studio-cloud-writer-design.md` (Codex first, Claude backup).

## 1. Why

The owner already has automatic articles, social posts, Trend Reels and video tools. Making a course is still a
chain of manual requests: run the chapter generator, wait at the pilot, make the lesson pictures by hand from
`PROMPTS.md`, run apply, build the video, upload `story.mp4` to YouTube, import the bundle in the admin, make the
social pack, import it. The owner wants to give an input file and a command, approve one pilot, and get back a
finished course waiting for one Publish tap, after which an article follows by itself (posts, Shorts and Reels struck
2026-12-08: made separately with Brand Studio).

## 2. What the owner decided (2026-12-01 and 2026-12-02)

- Runs **from the owner's PCs**, by command, not on GitHub ("i want to command to generate courses from my pcs").
- **Writer mode is chosen per run**: Claude, or Gemini ("hydrogen", Antigravity `agy`). Codex is added as a third mode
  (my proposal: it is already proven as the first writer in Article Studio).
- **Pilot first**, then after the owner's OK: all lessons, the AI lesson pictures, the story video, the YouTube upload
  of `story.mp4`, and an article. ~~The social pack and auto-posting, Shorts and Reels~~ (struck 2026-12-08: social
  posts are made separately with Brand Studio).
- Scope is the full course (option "B"): text plus AI pictures plus the story video.
- **Voice spend limit**: warn and mail the admin at 50 %, 70 % and 90 % of a monthly limit; after 90 %, new voice
  stops automatically.
- Owner said "go" to my recommended picks: monthly voice limit = **1,000,000 characters** (Google's free Chirp 3 HD
  amount, so the voice bill stays ₹0); a finished course **waits for the owner's Publish** (it is never made live by
  the bot); build in parts, each useful on its own.

## 3. Goals, non-goals, anti-goals

Goals
- One command starts a course; one OK after the pilot; one Publish tap at the end. Nothing else is needed from the owner
  unless a check fails after its fix rounds.
- A run survives a Claude usage limit, a PC restart or a closed day: it continues where it stopped.
- Every lesson still goes through the plugin's writers, gates and checkers (no bypass).
- Voice spend can never pass 90 % of the monthly limit through these tools.

Non-goals
- Running course generation on GitHub Actions (rejected: the owner wants the PC; lesson pictures need Chrome anyway).
- Rotating several accounts of one service to get past its limits (not built; see §11).
- Making the course live automatically.
- Any social post (2026-12-08): the owner makes them separately with Brand Studio.
- An admin page for voice use (mails plus a `status` command are enough for now).

Anti-goals (a failure even if everything "works")
- A course goes live, or a public post links to it, before the owner presses Publish.
- A lesson reaches the admin without passing its GATE and `verify_course.py`.
- Voice is recorded after the 90 % stop, or a video is left half-recorded because the stop hit mid-job.
- The bot retries a page that showed a bot or "unusual activity" block (Flow, Gemini, any site).
- A step silently does nothing: every stop leaves a reason in the state file, a toast and, for owner-facing stops, a mail.

## 4. Constraints (from the project's rules)

- Content only through the plugin pipeline; rule and checker change together (`content-through-plugin-only`).
- Pilot first; OWNER_OK files carry the date and the owner's words; the workspace hooks enforce them (`nerdit-hooks`).
- No new `onSchedule` functions and no new Cloud Scheduler jobs (each costs about ₹5/month); no GCP compute; Firestore
  reads stay tiny (`gcp-billing-nov-2026`, `firestore-egress-sept-bill`).
- Deploys, pushes and plugin releases need the owner's explicit OK.
- Only Claude can drive Chrome (claude-in-chrome). Chrome is shared with the 11:00 article poster and the 11:30 Trend
  Reel, which already use a shared-Chrome lock.
- Writers run on Sonnet, the QA validator on Haiku, scheduled runs pass `--model sonnet` (`model-split`).
- Lesson writers may run 3 at a time; other agents one at a time (`one-agent-at-a-time`).
- Generated files never go inside the plugin folder.
- The PC must be on and awake for the run to advance; Task Scheduler runs only while it is.

## 5. Approaches considered

Where it runs (decided by the owner):
- A. GitHub writes, PC finishes pictures and video. B. Everything on GitHub (Codex pictures and video rendering
  untested there; 6-hour job cap; 2,000 free minutes). **C. Everything on the PC: chosen by the owner** ("from my pcs").

How the conductor drives the work (my call):
- **Sequence existing skill runs (chosen).** The conductor is a small state machine. Each big step is one unattended
  `claude -p` run of an existing skill with a fixed prompt and tool allowlist (the `scheduled_run.ps1` pattern), or a
  deterministic script. The skills stay the single source of truth for how a course is made.
- Re-implement the chapter generator's steps in Python (rejected: a second copy of SKILL.md's flow would drift from it).

How the course reaches the admin (my call):
- **Chrome drives the existing admin Import page and saves the course with "Draft (hidden from catalog)" on (chosen).**
  The course is then a real Firestore course with `isDraft: true`, listed as "Draft" in the admin from any device; the
  owner previews it and taps the existing Draft/Live toggle (`AdminPanel.tsx` `updateCourse(id, { isDraft })`). No
  second copy of the import logic (image upload, link rewriting, lessons subcollection).
- A server endpoint that imports a bundle (rejected for now: it would duplicate `courseBundleImport.ts` and the import
  page's upload logic; reconsider if the Chrome step proves flaky).

## 6. Design

### 6.1 Commands

A new plugin skill `nerdit-course-autopilot` with a Python entry point `autopilot.py` (Python 3.12+, stdlib only)
and a thin PowerShell wrapper so the owner can type `nerdit-course ...` in a terminal. The owner can also say it to
Claude Code ("start course autopilot for <file> with codex"), which runs the same commands.

| Command | What it does |
|---|---|
| `start <input.json> --writer claude\|codex\|gemini [--workdir <dir>]` | Checks the input (`check_input.py`), creates the run, starts the pilot stage. |
| `ok <slug> "<owner's words>"` | Records the pilot OK (writes both OWNER_OK files) and lets the full stage start. |
| `fix <slug> "<notes>"` | Sends the pilot back: notes go into the writer prompt, the pilot is redone. |
| `status [<slug>]` | Shows each run's stage, current step, last error, next action and voice use this month. |
| `resume <slug>` | Runs the next step now (the hourly tick does the same by itself). |
| `stop <slug>` | Parks the run; nothing more happens until `resume`. |
| `voice status` / `voice allow <chars>` | Shows this month's voice use / raises this month's limit (owner only). |

Default workdir (my call): a folder `<chaptername>-course` next to the input file, the way existing course folders
(`flask-course`, `fastapi-course`) sit in the workspace. Never inside the plugin.

### 6.2 Stages and steps

"Writer" = the run's chosen mode (§6.4). "Claude" = `claude -p --model sonnet`. "Chrome" = a Claude run with the
claude-in-chrome tools, holding the shared Chrome lock.

Stage 1, pilot (starts at `start`):
1. Input check (script).
2. Chapter generator, pilot only: the most code-heavy lesson with its video part, gated, previewed (Writer + Claude
   orchestrator). Existing flow, "Pilot lesson first".
3. Pilot lesson's image briefs, then its pictures made in Gemini (Chrome, §6.5), then illustrator `apply` for that
   lesson only. New: the owner sees the picture style before 50 lessons of pictures are made.
4. Video pilot: stills sheet and one-topic clip (`voice.py --only`, `build_video.py --only`), through the voice meter.
5. Report: one Markdown page (preview path, pictures, stills, clip) + toast + mail "Pilot ready for <course>".
   **Stop: waits for `ok` or `fix`.**

Stage 2, full (starts at `ok`):
6. Chapter generator "run to the end" up to its image stop: remaining lessons (3 writers at a time), 3b, 4, 4b, 4c, 5,
   5b, 5c. The skill already does this after the OK.
7. Lesson pictures for every brief in `images/PROMPTS.md` into `images/incoming/` (Chrome, Gemini). This replaces
   the skill's only owner stop. Gemini's daily picture cap may spread this over days; the tick continues it.
8. Illustrator `apply`, full story video (voice through the meter, then build), thumbnail (Claude + scripts, existing).
9. YouTube: upload `story.mp4` unlisted with its thumbnail and description (script, §6.7).
10. Course bundle with the YouTube link in every slot (`make_bundle.py`, script; re-run if step 8 already made one).
11. Admin import as Draft (Chrome, §6.8). Mail "Course ready for review: <admin link>".
    **Stop: waits for the owner's Publish** (the tick checks whether `isDraft` turned false).

Stage 3, promote (starts when the course is live):
12. ~~Social pack for the live course URL~~ (struck 2026-12-08: no social posts in this chain).
13. ~~Social pack import in the admin~~ (struck 2026-12-08).
14. Article: nothing to run on the PC. Article Studio's server-side topic picker gives a course published in the last
    14 days with no article first place, as a course spotlight (small nerdit change, §6.9).
15. Done: mail "Course <title> is live, article planned for <date>".

### 6.3 State, ticks, locks, failures

- State file `<workdir>/autopilot/state.json`: slug, writer mode, stage, step, attempts per step, timestamps, last error,
  YouTube video id, admin course id. Written after every step; a step is done only when its check passes.
- A list of active runs in `~/.nerdit-social/course-autopilot/runs.json`.
- Task Scheduler task "NerdIT course autopilot" runs `autopilot.py tick` hourly (local timer, no cloud cost). A tick
  takes the run lock, advances each active run by at most one step, and leaves Chrome steps for when the shared Chrome
  lock is free (never during the 11:00/11:30 runs).
- A step that fails is retried on later ticks: up to 3 attempts for content checks, unlimited (one per tick) for
  "Claude usage limit" and "PC was off". After the last attempt the run parks with a mail naming the step and the error.
- Bot or "unusual activity" pages park the run at once (no retry) and mail the owner.
- The `claude -p` runs start in the workspace folder so the workspace hooks (writer GATE re-run, OWNER_OK guards)
  apply to them, and with the installed plugin as `--plugin-dir`, as `scheduled_run.ps1` does.
- Notifications: a desktop toast for every stop; a mail (server, §6.10) for pilot ready, review ready, parked, live,
  and voice thresholds.

### 6.4 Writer modes

The mode decides who writes lessons (and the other judgment steps the skill delegates). Checks are always scripts;
Chrome steps are always Claude.

- `claude`: today's flow: `nerdit-lesson-writer` subagents on Sonnet.
- `codex`: for each lesson, `codex exec` writes the lesson files in the workdir from the writer agent's instructions
  (the chapter generator already supports "any model": a tool without subagents does the writer's job itself). The
  conductor re-runs the lesson's GATE; a lesson still failing after Codex's rounds goes to a Claude writer (Article
  Studio's "Codex first, Claude backup").
- `gemini`: the same with `agy -p --model <hydrogen>`. **Only if a spike passes**: `agy` 1.5.18 has `--mode auto`, but it
  is unproven whether a headless run can write files and run the gate scripts. The spike needs the owner's permission
  (it uses `--dangerously-skip-permissions`, which the session's safety check refused on 2026-12-01). If the spike
  fails, `--writer gemini` is refused with a clear message.
- The chapter generator gains a `writer` option so manual runs can use the modes too.

### 6.5 Lesson pictures in Gemini (Chrome)

Reuse the Gemini-in-Chrome procedure the social-posts skill already uses for student photos (open gemini.google.com
in the owner's Chrome, one new chat per prompt, download the picture), driven from `images/PROMPTS.md`, saving each
picture under the filename the brief names in `images/incoming/`. The illustrator's `apply` remains the checker
(it rejects a picture that does not match its brief; a rejected picture is regenerated once, then the run parks).
Light backgrounds rule applies through the briefs as today.

### 6.6 Voice meter

One counter that every script calling Google Text-to-Speech goes through: `nerdit-story-video/scripts/voice.py` and
`nerdit-presenter-shorts/scripts/voice_short.py`, in manual runs too.

- Before a recording job, the script counts the characters it will send to Google (cache hits cost 0; count exactly the
  string sent, spaces and newlines included, as Google bills) and asks the server to reserve them.
- The counter lives on the server, one Firestore document per month (IST calendar month), so all the owner's PCs share
  it. The reservation is one transaction: if `used + job` would pass 90 % of the limit, it is refused and nothing is
  recorded (no half-recorded video); otherwise `used` grows by `job`.
- Crossing 50 %, 70 % or 90 % sends one mail each per month to the admin alert address. A refusal at the stop sends
  one "voice stopped for this month" mail and parks any autopilot run at its voice step.
- Server unreachable: the script refuses to record (fails closed).
- A reservation whose recording then fails stays counted (a small over-count, on the safe side).
- `voice allow <chars>` raises this month's limit; the 1st of the next month starts a fresh document with the default
  limit of 1,000,000 characters.
- The meter counts only these tools. Any other use of the same Google key is not counted; the existing GCP budget mails
  remain the backstop. Google's numbers (checked 2026-12-01): Chirp 3 HD has 1 million free characters a month, then
  US$30 per million.

### 6.7 YouTube upload of story.mp4

`story.mp4` is too large for a Cloud Function and must not go to Firebase Storage. The PC uploads it directly with the
YouTube Data API resumable upload, unlisted, embedding on, with `thumbnail.jpg` and the description (at most 5,000
characters, as `one_link.py` makes it). The access token comes from the server, which already holds the channel's
refresh token from the admin's YouTube connection (project `nerdit-youtube-poster`). Quota: one upload per course uses
1,600 units of 10,000/day. The video id is saved in the run state; a re-run never uploads twice.

### 6.8 Admin import as Draft, and watching for Publish

A Chrome step opens the admin (fv.nerdit.in), Data manager, Import: picks the bundle zip, "Upload images & prepare
draft", sets "Draft (hidden from catalog)" on, and publishes the course as a draft. Success = the course appears in the
admin course list as "Draft". The conductor records the course id. Each tick then reads that course's `isDraft` (one
small read through the existing read-only `nerditMcp` or public Firestore REST, whichever can see drafts); when it is
false, Stage 3 starts.

### 6.9 Article for the new course

Article Studio's nightly cloud writer already picks topics from the owner's courses. Change its topic picker so a course
published in the last 14 days with no article goes first, as a course spotlight. No PC step; the article lands as a
draft/Ready slot the way articles do today, under the owner's Auto-publish switch.

### 6.10 Server additions and keys

One key-protected HTTPS action set for the PC (a new action on an existing function, or one new `onRequest` function:
never `onSchedule`), authorised by an "autopilot key" the admin makes (same pattern as the article writer key) and kept
in a Windows user environment variable on each PC:
- `voiceReserve(chars)`, `voiceStatus()`, `voiceAllow(chars)`;
- `notify(template, fields)`: fixed templates only, sent only to the admin alert address through the existing
  `sendLoggedMail` "admin-alert" path (the key cannot mail anyone else or send free text as HTML);
- `youtubeUploadToken()`: a short-lived access token for the upload scope.
The key never appears in logs, files or prompts; `claude -p` runs do not receive it (only the conductor's own scripts).

## 7. Build order (each part works on its own)

1. **Voice meter** (§6.6, §6.10 voice and notify actions). Protects every video run, manual ones included.
2. **Conductor**: commands, state, hourly tick, pilot stop, `ok`/`fix`, resume, toasts and mails, Claude writer mode,
   running the chapter generator and video steps.
3. **Admin import as Draft by Chrome + Publish watch + article picker change.** (Social pack import struck 2026-12-08.)
4. **YouTube upload of story.mp4.**
5. **Lesson pictures in Gemini (Chrome)**, removing the last owner stop; then the **Codex** mode; then the **Gemini**
   mode spike and, if it passes, the Gemini mode.

Each part: tests first, a pilot on one real input file, the owner's OK, then release (plugin version bump, push and
deploy only with the owner's OK).

## 8. Left to the builder

- Exact prompts and tool allowlists for each `claude -p` step; which judgment steps go to the chosen writer.
- Whether the server actions live on an existing function or a new `onRequest` one.
- How the course's `isDraft` is read (MCP tool vs REST), whichever can see a draft course.
- How the one YouTube link with start/end parts is written into the bundle (`place_video.py` / `one_link.py`).
- The PowerShell wrapper and Task Scheduler registration script (copy `schedule_task.ps1`).
- Gemini picture download details and filename mapping.

## 9. Risks

- Chrome steps are the most fragile (extension drops, page changes, upload limits). Each has a success check and parks
  with a mail instead of guessing.
- Gemini's daily picture cap and possible bot blocks can delay pictures by days.
- A full course run uses a lot of Claude even on Sonnet; Codex mode reduces it.
- Codex and Gemini drafting quality for lessons is unproven; the GATE and the Claude backup keep the bar.

## 10. Verification

- Unit tests: state machine transitions and resume, attempt limits, lock handling, voice reservation thresholds and the
  90 % refusal (Firestore emulator), notify templates, "never upload twice".
- Dry run: `autopilot.py start --dry-run` prints each step and the command it would run.
- Pilot: one real small input file end to end, owner checks the draft course on the real admin and site.

## 11. Settled after the builder check (overrides anything above that differs)

1. ~~**Social pack OK.**~~ Struck 2026-12-08: the owner removed social posts from this chain ("we already developed a
   different social post app for this"). The conductor never writes a pack's `pilot/OWNER_OK`.
2. **Unlisted link in a draft course** is fine: it is today's manual flow (an unlisted video is not listed or searched).
   ~~**First post timing:** the admin's pack import moves day 1 …~~ (struck 2026-12-08: no pack in this chain).
3. **Admin import page** takes the bundle zip (`CourseImportView.tsx`, zip file input). The Draft switch lives in the
   course details (`CourseDetailsView.tsx`, "Draft (hidden from catalog)") and shows in the publish review
   (`PublishView.tsx`). Chrome's file upload refuses files under `~/.nerdit-social`; the bundle sits in the workdir.
   Part 3 starts with a pilot of this Chrome step on the real page; if Chrome cannot drive it reliably, a key-protected
   server import endpoint moves into Part 3 (my call).
4. **Reading a draft's status:** a `courseStatus(courseId)` action joins the autopilot key's actions (one document
   read: `isDraft`, title, slug). No dependency on `nerditMcp` or public REST (my call).
5. **Gemini pacing** (its daily picture cap on the owner's login is unknown): at most 10 pictures per Chrome session
   (setting), Chrome steps only when the shared lock is free and never between 10:45 and 12:30 IST; a Gemini "limit"
   message ends pictures for that day and the next day continues; a mail only after 3 days with no new picture (my call).
6. **One PC per run.** The workdir and state are local; `resume` and the tick act on the PC that holds the run. The
   voice meter is shared by all PCs (my call).
7. **YouTube:** the connection already has `youtube.upload` + `youtube.readonly` (granted 2026-11-23). Before uploading,
   the script reads the channel's `status.longUploadsStatus`; a video over 15 minutes on a channel where long uploads are
   not allowed parks the run with a mail ("verify the channel by phone"). A refused custom thumbnail does not stop the
   upload; the done mail says the thumbnail is missing.
8. **Mail:** the existing `sendLoggedMail` "admin-alert" path to `ADMIN_ALERT_EMAIL`. New templates are code, deployed
   with the part's server change.

## 12. Note on accounts

Rotating several personal accounts of the same service to get past its per-person limits probably breaks that service's
terms and risks all the accounts being banned together. The writer modes spread work across different services
(Claude, Codex, Gemini) instead; each mode uses one login.
