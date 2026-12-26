# Cross-project compatibility

The user requires the plugin, learner site and admin to stay synchronized.

- Check lesson-format, CSS, runner, schema and image changes against both `../nerdit/future-vision` and `../nerdit-admin`; follow the shared workflow in `../nerdit/AGENTS.md`.
- Lesson CSS in `skills/nerdit-chapter-generator/references/` is canonical. Update both apps' `src/lesson-css/` copies in the same change. Run `node ../nerdit/scripts/check-lesson-sync.mjs`; both app builds enforce it.
- Verify generated JSON can be imported, previewed, exported and published by admin and rendered by the learner site, including SVG titles/descriptions and all four teaching siblings.
- Keep raster filenames unique within a course and references relative to its upload folder. Inline SVG stays in the JSON and requires no upload.
- Link authoring plans to `../nerdit-admin/docs/course-json-images-import-plan.md`. Migrate the reviewed final JSON and its referenced raster files; do not copy superseded diagrams merely because they exist in an old export.
- Preserve unrelated generated lessons and runner work.

# Voice and screen language (owner, 26 Dec 2026: hard rule for every lesson video, Reel and social post made from now on)

- Lessons speak Hinglish: Google Cloud Text-to-Speech Chirp 3 HD `hi-IN-Chirp3-HD-Achird`. Casual spoken Hinglish, like
  an Indian teacher, written fully in Devanagari with English words spelled the way Indians say them (पाइथन, डेटा,
  वी-लुकअप), short sentences, commas for pauses. Latin letters make the Hindi voice switch accent mid-sentence. Lesson
  videos respell their narration automatically from
  `skills/nerdit-presenter-shorts/scripts/pronunciation-hi.json` (new plans carry `voice.spelling: "devanagari"`).
- Reels speak clear English in an Indian accent: `en-IN-Chirp3-HD-Achird` (Shaurya Creation: `en-IN-Chirp3-HD-Aoede`),
  plain short sentences, no Hindi and no Roman Hinglish.
- Never Google Flow / Veo speech for an explanation; edge-tts only as a fallback that is reported to the owner.
- Everything visible (on-screen text, titles, covers, end cards, captions) is English only: "Save this for later",
  not "Save karo"; "Price? Comment below", not "Price? Comment karo".
- One 1080p video file per output.
- New generations only: never re-voice or re-make finished content unless the owner asks.
- Checks: `storyplan.py check` (lessons), `nerdit-trend-reels/scripts/voice_rule.py` (explainer Reels, used by
  `animated_reel.py`, `brand-reels/scripts/reel_check.py` and `nerdit-social-posts/scripts/captions.py`),
  `nerdit-video-prompts/scripts/check_prompts.py` (no Veo Hinglish speech). Fix the content, never the checker.
