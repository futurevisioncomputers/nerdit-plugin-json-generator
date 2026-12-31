# Article Visual, Cover & Template Rotation Spec (Daily Fresh Design)

Base SVG rules remain in `../nerdit-lesson-illustrator/references/style.md` and `../nerdit-chapter-generator/references/figures.md`.
For **Brand Studio blog articles**, never ship the same layout every day. Rotate **three layers daily** (by date + brand + article seed) while keeping each brand's official rule-book palette and typography fixed:

## 1. Brand Palettes & Typography (Rule-Book Locked)

| Brand | Primary | Accent | Heading Font | Tone |
| --- | --- | --- | --- | --- |
| **Future Vision Computers** | `#1F1B5C` (Indigo) | `#B91C1C` (Crimson) | Segoe UI Variable Display / Sans | Practical, local Surat career clarity |
| **NERDIT** | `#0B1F3A` (Deep Navy) | `#0D9488` (Teal) | Segoe UI Variable Display / Sans | Crisp engineering & runnable proof |
| **Akruti Sarees** | `#6E1D34` (Maroon) | `#9E7217` (Antique Gold) | Georgia Pro / Serif | Refined wholesale textile editorial |
| **Shaurya Creation** | `#4A1D1F` (Maroon) | `#C26A08` (Amber) | Georgia Pro / Serif | Warm festive & occasion styling |

## 2. Five Rotating In-Article Visual Layouts (`article_motion.py`)

Each visual in an article automatically rotates through a **different** layout variant (`layoutVariant`), so consecutive cards never look identical:

1. **`editorial-card`** — Elevated white card, dual-tone top accent stripe, `01–04` pills, `2×2` or `3-col` grid.
2. **`swiss-grid`** — Zero border-radius, crisp structural ink borders, solid accent eyebrow blocks, magazine print feel.
3. **`soft-pill`** — Airy radial brand tint, floating pill-cornered cards, deep primary spotlight card on the active step.
4. **`timeline-spine`** — Full-width horizontal rows anchored to a vertical left spine (zero overlapping circles).
5. **`split-poster`** — Bold full-bleed primary color header band with white display title + crimson/gold divider rule over clean cards.

**Content rules:**
- **2–3 images per article** (`journey`, `bands`, `data`, `story`, `chart`, **`contrast`** (`✕` mistake vs `✓` better), **`decision-grid`** (`✓` / `—` rule matrix with clear outcome) — max 1 per style).
- **Schema guardrails (`article_motion.py`):** `data` highlight ops must use `{"op": "highlight", "rows": [0]}`; never use icon `'star'` (allowed: `'check'`, `'target'`, `'bolt'`, `'play'`, `'group'`, `'briefcase'`, `'book'`, `'file'`, `'screen'`, `'filter'`, `'code'`, `'terminal'`, `'table'`).
- **Mobile-first high-contrast rendering:** `680 px` CSS viewport (`1360 px` retina PNG) so text stays crisp and large on phones; never fade inactive cards below `0.9` opacity or use grayscale on readable steps.
- **Teach, don't decorate.** Every word, number, and table cell must come directly from the article text.
- **No colliding shapes or clipped labels.** Always visually inspect rendered PNGs before uploading.

## 3. Five Rotating 16:9 Cover Layouts (`cover_compose.py`)

Auto-rotated daily by date + brand + title (or explicit `--layout`):

1. **`split-right`** — Light editorial left panel + rounded inset hero photo right.
2. **`band-hero`** — Full-width panoramic hero top + bold centered headline band bottom.
3. **`split-left-dark`** — Framed hero photo left + deep brand-primary right panel with crisp white typography.
4. **`editorial-frame`** — Magazine double-hairline masthead border, centered title, wide inset hero photo below.
5. **`diagonal-badge`** — Full-bleed hero photo with angled solid brand panel on the left two-thirds.

**Cover hard rules:** single brand logo/wordmark, exact article title (never truncated), flush bottom footer (`3 SURAT CENTRES • VESU • CITYLIGHT • PAL` + `futurevisioncomputers.com` for FV; `NERDIT.IN` for NerdIT; `akrutiwholesale.com` for Akruti), no AI-made people or garments for retail brands.

## 4. Five Rotating Article Structure Templates (`runner.mjs`)

1. **Problem → Solution Playbook** (mistake → why it fails → fix → Old vs Better table → checklist)
2. **Myth vs Fact Field Guide** (3–4 busted myths → reality → summary table → readiness checklist)
3. **Side-by-Side Decision Guide** (2–3 real options → criteria table → "Choose X if…" checklist)
4. **Phase-by-Phase Blueprint** (3 numbered phases → Phase/Output/Mistake table → checklist)
5. **Practical Q&A Explainer** (4–5 real buyer/student question headings → trade-off table → recap)

## 5. Brand-Specific Source & Link Rules

- **Akruti Sarees (`akruti-sarees`):** Fetch live products from `https://akrutiwholesale.com/products.json?limit=50`, pick the **5 closest matching real items**, and link all 5 in a **"Shop Similar Sarees (Akruti Wholesale Catalogue)"** section. Zero prices, zero discounts, zero "courses/fees/career" wording.
- **Future Vision (`futurevision`) & NERDIT (`nerdit`):** Lead with verified research priorities (e.g., Office & GenAI, Zoho Books + GST, Adajan/Pal, Core + AI workflows). Link only that brand's real courses. Never invent fees, salaries, or "guaranteed job" claims.
