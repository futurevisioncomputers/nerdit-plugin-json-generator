---
name: nerdit-article-studio
description: >
  Writes the week's sourced NerdIT blog article for Article Studio (nerdit.in/blog): a salary and skills guide or a
  career roadmap for one NerdIT course, for the next free Claude slot in the admin's schedule. Codex CLI drafts it,
  Claude (Sonnet) fixes or rewrites it when Codex fails, a checker gates it, and the result is a pack the owner imports
  in the admin (Articles -> Schedule -> Import article pack); the server then draws its pictures and cover in the
  slot's look. Use when the owner says "make an article", "write this week's article", "article studio" or
  "Claude article". Never publishes anything.
---

# NerdIT Article Studio (Claude writer)

**Any model** (Claude, OpenAI/Codex or another agent) can run this skill: it is these steps plus Python scripts.
Do the steps in order; `scripts/…` paths are relative to this skill's folder. Run scripts with `python <script>` and
absolute paths. Read every output: a `PROBLEM` line or a non-zero exit means stop and fix it, never skip it.

Rules for the article: `references/article-rules.md` (read it before step 2).

Work folder: `~/.nerdit-social/article-studio/<slot date>-<course id>/`, never inside the plugin. Fetch the brief
into `~/.nerdit-social/article-studio/new/` first, then rename that folder once the brief names the slot and course.

## Steps

1. **Brief.** `python scripts/fetch_brief.py --out <work>` writes `<work>/brief.json`: the slot (date, look), the
   topic (course and kind), the course's lessons and page URL, the owner's facts list and the keyword.
   - When the owner names a course or a kind ("make a career roadmap for SQL"), add `--course <id or slug>` and / or
     `--kind "career roadmap"` (or `"salary and skills guide"`). If the server says it is not allowed (already
     written, within 14 days of another article, not a live course), tell the owner the reason and stop.
   - `No Claude article this week: ...` means nothing to write: tell the owner the reason and stop.
   - `NERDIT_MCP_TOKEN is not set` or `MCP 401`: the nerdit MCP token is missing or wrong (it is read from the
     environment or the `nerdit` server in `~/.claude.json`). Tell the owner; never ask for the token in chat.
2. **Research.** Search the web for the kind and the course's skills in India (salary pages, job boards, official
   reports). Save 3-8 sources as `<work>/research.json`: `[{"url": "...", "quote": "..."}]`, each quote copied
   **exactly** from the page and holding the fact it backs. Salary figures need 2 or more independent sources.
   Prefer pages from the last 2 years. Never write a quote you did not read on the page.
3. **Codex draft.** `python scripts/codex_write.py --brief <work>/brief.json --research <work>/research.json --out <work>/article.json`
   (read-only sandbox, empty temp folder, 600 s limit).
4. **Check.** `python scripts/article_check.py <work>/article.json --brief <work>/brief.json --research <work>/research.json > <work>/problems.txt`
   - On problems, run Codex once more with them:
     `python scripts/codex_write.py ... --out <work>/article.json --problems <work>/problems.txt`, then check again.
   - If Codex failed in step 3 (not found, not signed in, timed out, no JSON) or the second check still fails:
     **Sonnet** (this session's model) writes or fixes `<work>/article.json` itself under the same rules, in the
     shape `{"title", "description", "tags", "markdown", "pictures"}`, and re-runs the check until it prints `OK`.
     A number the research does not back is removed, never kept.
5. **Pack.** `python scripts/make_pack.py --article <work>/article.json --brief <work>/brief.json --research <work>/research.json --out <work>/pack`
6. **Tell the owner:** Articles -> Schedule -> **Import article pack** -> pick `<work>/pack/article.json`. The server
   places it in the brief's slot (or the next one the placement rule allows), draws the pictures and the cover in the
   slot's look and runs the fact check: the draft shows Ready, or Held with the number it could not source. Report
   the slot, the look, who wrote it (Codex or Sonnet) and the sources used.

Nothing here publishes: the schedule's Auto-publish switch and the owner decide when it goes live.

Tests: `cd skills/nerdit-article-studio/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`
