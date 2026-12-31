---
name: nerdit-article-studio
description: >
  Writes the next sourced NerdIT blog article for Article Studio (nerdit.in/blog): a how-to guide, beginner explainer,
  course spotlight, salary and skills guide or career roadmap for one NerdIT course, for the next free slot in the
  admin's schedule. Also runs every night on GitHub (nerdit-cloud-poster, Article writer). Codex CLI drafts it,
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
   topic (course and kind), the course's lessons and page URL and the keyword. Kinds: how-to guide, beginner
   explainer, course spotlight (taught from the course; outside numbers only from research quotes), salary and skills
   guide, career roadmap.
   - When the owner names a course or a kind ("make a career roadmap for SQL"), add `--course <id or slug>` and / or
     `--kind "career roadmap"` (or any of the five kinds). If the server says it is not allowed (already
     written, within 14 days of another article, not a live course), tell the owner the reason and stop.
   - `No Claude article this week: ...` (exit 2) means nothing to write: tell the owner the reason and stop.
   - `NERDIT_MCP_TOKEN is not set` or `MCP 401`: the nerdit MCP token is missing or wrong (it is read from the
     environment or the `nerdit` server in `~/.claude.json`). Tell the owner; never ask for the token in chat.
2. **Research.** Search the web for the kind and the course's skills in India (salary pages, job boards, official
   reports). A course kind (how-to guide, beginner explainer, course spotlight) that uses no outside numbers may save
   `[]`. Otherwise save 3-8 sources as `<work>/research.json`: `[{"url": "...", "quote": "..."}]`, each quote copied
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

## Article Design & Logo Rule (Compulsory)

- **Canva templates only (categorize first -> apply category ratios & rotated style):** Follow `../nerdit-social-posts/references/canva-template-catalog.md` whenever creating article covers, promo cards, quizzes, or reels: categorize the visual first (Blog Cover `16:9`, Course Showcase, Feature Breakdown, Multi-Course Collage `4:5`, Quiz Card `4:5`, or Newsflash `4:5`), apply that category's trending visual-to-text ratio (`55:45`–`60:40`), and pick a rotated Canva template in **`Future Vision Computers`**. Never invent new design templates from AI tools (`create-design`, Gemini, etc.).
- **Font visibility & Official NerdIT logo:** Always keep short/small badges, tags, and subtitles in clearly legible sans-serif fonts (never fancy/script small fonts), and stamp the updated opaque white-right pill NerdIT logo (`skills/nerdit-social-posts/assets/nerdit-logo.png` / Canva asset `MAHcv-kLkA4`).

## Cloud run (GitHub)

The private repo `nerdit-cloud-poster` runs these steps every night at 00:30 IST (`.github/workflows/article-writer.yml`),
each step with only its own secret; a Claude step never has the MCP token, the writer key or the Codex login:

1. `fetch_brief.py --out work --scheduled` (NERDIT_MCP_TOKEN). exit 2: nothing to write, report `nothing` and stop.
   exit 3: Auto-write is off, stop without a report.
2. Claude (Sonnet) does step 2 only: it reads `work/brief.json` and `references/article-rules.md`, researches, and
   writes `work/research.json` (verbatim quotes, `[]` allowed for a course kind). No other files.
3. `codex_write.py`, `article_check.py`, one `--problems` retry (CODEX_AUTH_KEY decrypts the ChatGPT login just for this
   step). `codex_write.py` exit 5 means the Codex sign-in expired: Claude writes instead and the report says so.
4. Only when Codex failed or the second check still fails, Claude (Sonnet) does the Sonnet part of step 4: it writes or
   fixes `work/article.json` and runs `article_check.py` until it prints `OK`, at most 3 rounds.
5. `make_pack.py`, then `import_pack.py --pack work/pack/article.json` (NERDIT_WRITER_KEY): the server places, draws
   and checks it, Ready or Held.
6. `writer_report.py` (NERDIT_WRITER_KEY) always: wrote, nothing or failed, the Codex state and who wrote it. The admin's
   Cloud writer line and the 20:00 email show it.

Tests: `cd skills/nerdit-article-studio/scripts && PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`

## Lessons Learned (Continuously Updated)
- **Promo teaser gate (`Auto-Post: OFF` vs `Post/Reel Gen: ON`):** `publishingPaused` only pauses publishing, not generation; gate `completeArticleGoLive()` and sheet-brief promo creation on `shouldCreateArticlePromoPost(brand)` (`active !== false && autoGenerateDailyPosts === true && !publishingPaused`).
- **Research-first topic planning:** load `researchIdeas` (`status == 'approved'`) before falling back to static topics in `dailyWriterPlan()`.
- **Retail brand guardrails (`akruti-sarees`, `shaurya-creation`):** pass `courses: []`, ban prices/discounts/"courses/fees/career" wording, and restrict AI cover prompts to fabric/texture flat-lay props (no people, faces, models, garments, or mannequins).
- **Akruti Shopify `-copy` handle quirk:** `https://akrutiwholesale.com/products.json?limit=50` has older duplicated `-copy` handles whose slugs may not match their titles; rank title matches highest and prefer clean non-`-copy` handles for the 5 reference links.
- **Firebase Functions deploy timeout on Windows:** `firebase deploy` can exit `1` silently during `Loading and analyzing source code` under the default discovery timeout; run with `FUNCTIONS_DISCOVERY_TIMEOUT=60` and deploy Hosting and Functions separately if needed.
- **Firestore REST token expiry:** `firebase-tools.json` OAuth tokens expire after ~1 hour; run `firebase projects:list --json` to refresh. In PowerShell 5.1, put upload/JSON scripts in `.mjs` files instead of `node -e "..."` to avoid `${}` interpolation errors.
