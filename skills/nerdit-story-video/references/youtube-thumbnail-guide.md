# NERDIT YouTube Thumbnail Theme & Creation Guide

Use this guide whenever creating a **1280 × 720 (16:9)** YouTube thumbnail for a NERDIT course video or topic explainer.

---

## 1. NERDIT Thumbnail Visual Theme

Keep every course thumbnail unmistakably NERDIT while varying the accent color per course domain:

- **Primary Canvas:** Deep Navy `#0B1F3A` (or Navy-to-Slate dark radial gradient `#061D29` → `#0B1F3A`)
- **Primary Brand Accent:** Electric Teal `#14B8A6` / Cyan Glow `#38BDF8`
- **Highlight / Badge Accent:** Warm Gold `#FBBF24` (use sparingly for numbers, key words, or "PRO TIP" / "COMPLETE COURSE" chips)
- **Domain Accent Rotation** (optional top header band or glow, matching `canva-template-catalog.md`):
  - Knowledge Graphs / Data: **Teal `#14B8A6` + Electric Blue `#38BDF8`**
  - Multimodal AI / Vision: **Violet `#8B5CF6` + Cyan `#22D3EE`**
  - LLM Apps / Engineering: **Cobalt `#2563EB` + Emerald `#10B981`**
  - Databases / SQL: **Indigo `#4F46E5` + Amber `#F59E0B`**
- **Typography:**
  - Headline: **Ultra-bold condensed sans-serif**, ALL CAPS, `#FFFFFF` with 1 highlighted keyword in the domain accent or Gold `#FBBF24`
  - Subtitle / Tag Pill: Clean medium geometric sans-serif, high contrast (`>= 4.5:1`)
- **Logo Rule:** Place the official NERDIT pill logo (`MAHcv-kLkA4` / `nerdit-logo.png`) **once**, small and clean (top-left, clear margin).

---

## 2. Layout & Safe Zones (`1280 × 720`)

| Zone | Coordinates | Rule |
|---|---|---|
| **Main Headline** | Left side (`x: 60–680, y: 120–560`) | **2–4 words max**, giant readable font (80–120 px) |
| **Focal Visual** | Right side (`x: 680–1220, y: 60–610`) | ONE crisp visual: clean node-edge graph, glowing AI chip/vision frame, or laptop code preview |
| **Top-Left Badge** | `x: 60–340, y: 48–104` | Short eyebrow pill (e.g., `COMPLETE GUIDE`, `BEGINNER TO PRO`) or NERDIT logo |
| **YouTube Timestamp Safe Zone** | Bottom-right (`x >= 1080, y >= 620`) | **KEEP EMPTY** — YouTube overlays the video duration badge here |
| **Outer Margin** | `>= 48 px` all sides | Prevents edge clipping on TV/mobile crops |

---

## 3. Proven Ways to Create Higher-CTR Thumbnails

1. **One Core Idea Only:** Show the *outcome or concept* at a glance (e.g., a glowing Knowledge Graph turning messy tables into connected answers, an image + text merging into a VLM brain, or an LLM app connecting to APIs/DBs).
2. **Visual Contrast Over Text Density:** High-contrast dark navy background + glowing teal/white focal graphic + 1 bright yellow/cyan accent word beats paragraphs every time.
3. **Rule of Thirds + Depth Layering:** Put text on the left third, the hero graphic across the right two-thirds, with subtle soft glow or drop shadow separating foreground from background.
4. **Show Real Course Concepts:** Use simplified, clean mini-diagrams (3–5 bold nodes, crisp icons, clear arrows) instead of busy screenshots with tiny unreadable code.
5. **Canva Workflow (Recommended):**
   - Start from a **16:9 Canva template** in **`Future Vision Computers`** (`DAHcvugIfdw`, `DAHcvjEb53c`, or `DAHcvlmiBfs`) per `skills/nerdit-social-posts/references/canva-template-catalog.md`.
   - Swap title (2–4 words), domain accent band, and hero visual.
   - Export as **JPG/PNG (`1280 × 720`, under 2 MB)**.
6. **Check Safe Zones Programmatically:**
   ```bash
   python skills/brand-reels/scripts/overlay.py thumbnail.png --kind youtube
   ```
7. **The 168 × 94 Mobile Test:** Shrink the thumbnail to ~10% size (YouTube mobile feed size). If you cannot read the main words AND understand the visual in **1 second**, simplify it.
8. **A/B Test 2 Variations:** Make one *concept-visual* version and one *bold-question/benefit* version (e.g., `"GRAPHS IN 1 VIDEO"` vs `"SQL vs NEO4J"`). Keep the winner.

---

## 4. Common Mistakes to Avoid

- More than 4–5 words of main text (unreadable on mobile)
- Placing text, logos, or badges in the bottom-right timestamp corner (`x >= 1080, y >= 620`)
- Cluttered tiny code screenshots or full slide dumps
- Multiple competing logos or watermarks
- Low-contrast text (e.g., thin cyan text on white or dark grey text on navy)
- Clickbait claims, fake guarantees, or prices on thumbnails
