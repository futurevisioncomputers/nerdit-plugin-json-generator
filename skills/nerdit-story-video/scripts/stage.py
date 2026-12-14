"""The video's stage: one HTML page that draws any moment of the video with renderAt(t).

Chromium shapes Devanagari correctly and draws the lessons' own SVG figures with the lesson CSS,
including animated figures (their CSS animations are paused and seeked to each frame's time).
Every visual element is positioned from the timeline, so a frame depends only on t.
"""
import json
from pathlib import Path

from storyplan import title_case

W, H = 1280, 720
LESSON_CSS = ("css8.css", "css9-simple.css", "css10-brand.css")  # the site's lesson stylesheet order
CSS_DIR = Path(__file__).resolve().parents[2] / "nerdit-chapter-generator" / "references"

STYLE = """
:root {
  --navy:#061D29; --navy-mid:#082B35; --teal-dark:#063C43; --teal:#00BFA5; --cyan:#27D8C4;
  --mint:#67E8D8; --cream:#FBF0E2; --offwhite:#F4F7F7; --mist:#DCE6EB; --muted:#A9BEC4;
  --red-soft:rgba(180,35,24,.18); --red-bd:rgba(248,113,113,.45); --red-ink:#FCA5A5;
  --green-soft:rgba(0,191,165,.15); --green-bd:rgba(39,216,196,.55);
  --font-sans:"Segoe UI","Nirmala UI",system-ui,sans-serif;
  --font-serif:Georgia,"Times New Roman",serif;
  --font-mono:"Consolas","Cascadia Code","Fira Code",Menlo,monospace;
}
* { box-sizing:border-box; margin:0; padding:0; }
html, body { width:1280px; height:720px; overflow:hidden;
  background:radial-gradient(circle at 50% 45%, #EEF4F7 0%, #D9E4EA 100%);
  font-family:var(--font-sans); color:var(--navy); }
.layer { position:absolute; inset:0; opacity:0; }

/* ---- Top navigation bar ---- */
.top { position:absolute; left:0; right:0; top:0; height:82px; padding:0 32px;
  background:linear-gradient(100deg, #041822 0%, #07222E 62%, #09303E 100%);
  display:flex; align-items:center; justify-content:space-between; gap:20px; z-index:10; overflow:hidden; }
.top-rings { position:absolute; right:-24px; top:-50px; width:260px; height:180px; pointer-events:none; opacity:.14; }
.top .title { flex:1 1 auto; min-width:0; font-family:var(--font-serif); font-size:26px; font-weight:700;
  color:#FFFFFF; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; position:relative; z-index:1; }
.top-right { display:flex; align-items:center; gap:14px; flex-shrink:0; position:relative; z-index:1; }
.topic-pill { padding:5px 15px; border-radius:999px; border:1.5px solid #0E7C73;
  background:rgba(0,191,165,.08); color:var(--cyan); font-size:12.5px; font-weight:800;
  letter-spacing:.1em; text-transform:uppercase; }
.top .dots { display:flex; align-items:center; }
.dot-step { display:flex; align-items:center; }
.dot-line { width:14px; height:2px; background:#1E4654; }
.dot-line.on { background:var(--teal); }
.top .dot { width:12px; height:12px; border-radius:50%; background:#0E3240; border:1.5px solid #2A5868; }
.top .dot.on { background:var(--teal); border-color:var(--teal); }
.top .dot.now { background:#FFFFFF; border:2.5px solid var(--cyan);
  box-shadow:0 0 10px rgba(39,216,196,.9), 0 0 2px #fff; transform:scale(1.15); }

/* ---- Left column: visual learning area + key idea ---- */
.box { position:absolute; left:32px; top:100px; width:472px; height:394px; border-radius:12px;
  overflow:hidden; background:#FFFFFF; box-shadow:0 8px 24px rgba(6,29,41,.10);
  display:flex; flex-direction:column; }
.box::after { content:""; position:absolute; inset:0; border-radius:12px;
  border:1.5px solid #08222E; pointer-events:none; z-index:6; }
.box-head { height:46px; flex:0 0 46px; background:#071E2A; padding:0 16px;
  display:flex; align-items:center; justify-content:space-between; gap:10px; position:relative; z-index:2; }
.box-course { font-size:11.5px; font-weight:700; letter-spacing:.06em; text-transform:uppercase;
  color:#C4D6DC; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; min-width:0; }
.box-kind { font-size:11.5px; font-weight:800; letter-spacing:.08em; text-transform:uppercase;
  color:var(--cyan); flex-shrink:0; }
.cam-wrap { position:relative; width:472px; height:348px; overflow:hidden; background:#FFFFFF; }
.cam { position:absolute; left:0; top:0; width:472px; height:348px; transform-origin:0 0; }
.cam img { width:100%; height:100%; object-fit:contain; display:block; padding:12px; background:#FFFFFF; }
.cam iframe { width:100%; height:100%; border:0; background:#FFFFFF; }
.ring { position:absolute; width:64px; height:64px; margin:-32px 0 0 -32px; border-radius:50%;
  border:5px solid var(--teal); box-shadow:0 0 0 5px rgba(39,216,196,.24); opacity:0; pointer-events:none; }
.broll { position:absolute; inset:0; background:#061D29; }

.key-card { position:absolute; left:32px; top:512px; width:472px; height:182px; border-radius:12px;
  background:var(--cream); border:1.5px solid #08222E; box-shadow:0 6px 18px rgba(6,29,41,.08);
  padding:22px 26px; display:flex; flex-direction:column; justify-content:center; }
.label { font-size:13px; font-weight:800; letter-spacing:.12em; color:#0B7A6F; text-transform:uppercase; }
.key { font-size:21.5px; font-weight:700; line-height:1.38; margin-top:8px; color:var(--navy); }
.key.compact { font-size:18.5px; line-height:1.34; }

/* ---- Right panel: code editor or concept panel ---- */
.panel { position:absolute; left:524px; top:100px; width:724px; height:594px; border-radius:14px;
  background:var(--navy); border:1.5px solid #0E303D; box-shadow:0 12px 32px rgba(6,29,41,.18);
  display:flex; flex-direction:column; overflow:hidden; }
.panel-head { height:46px; flex:0 0 46px; background:#04151F; border-bottom:1px solid #103240;
  padding:0 20px; display:flex; align-items:center; justify-content:space-between; }
.win-dots { display:flex; gap:8px; align-items:center; }
.win-dot { width:12px; height:12px; border-radius:50%; }
.win-dot.r { background:#FF5F56; } .win-dot.y { background:#FFBD2E; } .win-dot.g { background:#27C93F; }
.panel-lang { font-size:12.5px; font-weight:800; letter-spacing:.1em; color:#52B7E8; text-transform:uppercase; }
.panel-body { flex:1 1 auto; padding:24px 36px 12px 44px; display:flex; flex-direction:column;
  justify-content:center; gap:16px; overflow:hidden; position:relative; }

.code-stage { position:relative; width:100%; font-family:var(--font-mono); }
.code-line { position:relative; z-index:2; padding:3px 14px; line-height:1.62; color:#E1EEF2;
  white-space:pre-wrap; word-break:break-word; transition:opacity .2s; }
.hl-box { position:absolute; left:-2px; right:-2px; border-radius:8px;
  border:1.5px solid var(--cyan); background:rgba(39,216,196,.08);
  box-shadow:0 0 18px rgba(39,216,196,.35), inset 0 0 10px rgba(39,216,196,.06);
  opacity:0; pointer-events:none; z-index:1; }
.hl-arrow { position:absolute; left:-26px; width:20px; height:20px; color:#FFFFFF;
  opacity:0; pointer-events:none; z-index:3; display:flex; align-items:center; justify-content:center; }
.tok-kw { color:#82AAFF; } .tok-fn { color:#7DCFFF; } .tok-str { color:#7AD9B4; }
.tok-num { color:#F78C6C; } .tok-cmt { color:#5C7885; font-style:italic; }
.tok-dec { color:#FFCB6B; } .tok-op { color:#94B8C4; }

.concept-box { display:flex; flex-direction:column; gap:14px; }
.concept-eyebrow { font-size:12.5px; font-weight:800; letter-spacing:.12em; color:var(--cyan); text-transform:uppercase; }
.concept-card { background:rgba(14,46,58,.58); border:1px solid rgba(39,216,196,.26);
  border-radius:10px; padding:18px 22px; color:#E6F2F5; font-size:21px; font-weight:600; line-height:1.42; }
.concept-pt { background:rgba(14,46,58,.58); border:1px solid rgba(78,138,150,.4);
  border-radius:10px; padding:14px 18px; color:#E6F2F5; font-size:19px; font-weight:500;
  display:flex; gap:14px; align-items:baseline; opacity:0; }
.concept-pt i { font-style:normal; color:var(--teal); font-weight:800; }

.myth { display:flex; flex-direction:column; gap:10px; }
.row { font-size:17.5px; font-weight:600; line-height:1.35; padding:10px 14px 10px 44px; border-radius:10px;
  position:relative; opacity:0; }
.row b { position:absolute; left:14px; top:8px; font-size:20px; }
.row.wrong { background:var(--red-soft); border:1px solid var(--red-bd); color:var(--red-ink); }
.row.right { background:var(--green-soft); border:1px solid var(--green-bd); color:var(--mint); }

.panel-foot { padding:0 32px 22px 44px; display:flex; flex-wrap:wrap; gap:10px; min-height:54px; align-items:center; }
.chip { font-size:15.5px; font-weight:600; padding:6px 16px; border-radius:999px;
  background:#092B36; border:1.5px solid #167670; color:var(--mint); opacity:0; transform-origin:left center; }

/* ---- Intro screen ---- */
.card { position:absolute; inset:0; display:flex; flex-direction:column; justify-content:center; align-items:center; }
.intro { background:radial-gradient(circle at 50% 42%, #EEF4F7 0%, #D9E4EA 100%); }
.intro-steps { display:flex; align-items:center; margin-bottom:28px; }
.step-node { display:flex; align-items:center; }
.step-bar { width:72px; height:2px; background:#C5D3DB; }
.step-bar.on { background:var(--teal); }
.step-num { width:36px; height:36px; border-radius:50%; display:flex; align-items:center; justify-content:center;
  font-size:15px; font-weight:800; background:#E2EAEF; border:1.5px solid #A4B6C0; color:#4A6270; }
.step-num.on { background:var(--navy); border:2px solid var(--teal); color:#FFFFFF;
  box-shadow:0 0 0 4px rgba(0,191,165,.22), 0 0 12px rgba(39,216,196,.4); }
.intro-card { position:relative; width:960px; min-height:330px; background:#FFFFFF;
  border:1.5px solid #0B1F3A; box-shadow:0 20px 50px rgba(6,29,41,.14);
  padding:46px 56px; display:flex; flex-direction:column; justify-content:center; }
.intro-card h1 { font-size:42px; font-weight:800; line-height:1.15; letter-spacing:-.02em; color:var(--navy); }
.intro-pill { align-self:flex-start; margin:22px 0 20px; padding:6px 16px; border-radius:999px;
  background:#E6F8F5; border:1px solid #14B8A6; color:#0B7A6F; font-size:12.5px; font-weight:800;
  letter-spacing:.12em; text-transform:uppercase; }
.pt { font-size:23px; font-weight:500; margin:7px 0; opacity:0; display:flex; gap:14px; align-items:baseline; color:#102A38; }
.pt i { font-style:normal; color:var(--teal); font-weight:800; min-width:24px; }
.corner { position:absolute; width:22px; height:22px; border-color:var(--teal); border-style:solid; pointer-events:none; }
.corner.tl { top:-7px; left:-7px; border-width:3px 0 0 3px; }
.corner.tr { top:-7px; right:-7px; border-width:3px 3px 0 0; }
.corner.bl { bottom:-7px; left:-7px; border-width:0 0 3px 3px; }
.corner.br { bottom:-7px; right:-7px; border-width:0 3px 3px 0; }

/* ---- Full-screen dark completion & recap screens ---- */
.dark-screen { background:radial-gradient(circle at 50% 42%, #0A2A38 0%, #061D29 60%, #04131B 100%);
  color:#FFFFFF; padding:48px 100px; text-align:center; }
.dark-frame { position:absolute; inset:28px; border:1px solid rgba(39,216,196,.20); pointer-events:none; }
.dark-corner { position:absolute; width:24px; height:24px; border-color:#FFFFFF; border-style:solid; pointer-events:none; }
.dark-corner.tl { top:22px; left:22px; border-width:2.5px 0 0 2.5px; }
.dark-corner.tr { top:22px; right:22px; border-width:2.5px 2.5px 0 0; }
.dark-corner.bl { bottom:22px; left:22px; border-width:0 0 2.5px 2.5px; }
.dark-corner.br { bottom:22px; right:22px; border-width:0 2.5px 2.5px 0; }
.badge-icon { width:62px; height:62px; margin-bottom:16px;
  filter:drop-shadow(0 0 18px rgba(0,191,165,.65)); }
.screen-sub { font-size:14px; font-weight:800; letter-spacing:.14em; color:var(--muted);
  text-transform:uppercase; margin-bottom:6px; }
.screen-head { font-family:var(--font-serif); font-size:44px; font-weight:700; letter-spacing:.04em;
  color:#FFFFFF; text-transform:uppercase; margin-bottom:14px; }
.solid-pill { padding:6px 20px; border-radius:999px; background:var(--teal); color:#041A23;
  font-size:12.5px; font-weight:800; letter-spacing:.12em; text-transform:uppercase; margin-bottom:24px; }
.practise .q { font-family:var(--font-serif); font-size:28px; font-weight:700; line-height:1.32;
  color:#FFFFFF; max-width:840px; margin:0 0 26px; }
.glass-list { width:100%; max-width:820px; display:flex; flex-direction:column; gap:12px; }
.glass-row { background:rgba(14,46,58,.65); border:1px solid rgba(78,138,150,.45); border-radius:10px;
  padding:14px 22px; display:flex; gap:16px; align-items:baseline; text-align:left;
  font-size:20px; font-weight:500; color:#E8F1F4; }
.glass-row i { font-style:normal; color:var(--teal); font-weight:800; min-width:22px; }
.recap .glass-row { opacity:0; }
"""

TOP_RINGS_SVG = (
    '<svg class="top-rings" viewBox="0 0 260 180" fill="none">'
    '<circle cx="170" cy="90" r="46" stroke="#27D8C4" stroke-width="1.2"/>'
    '<circle cx="170" cy="90" r="78" stroke="#27D8C4" stroke-width="1"/>'
    '<circle cx="170" cy="90" r="112" stroke="#27D8C4" stroke-width="0.9"/>'
    '</svg>'
)

CHECK_BADGE_SVG = (
    '<svg class="badge-icon" viewBox="0 0 64 64" fill="none">'
    '<path d="M32 4l5.4 5.2 7.4-1.5 2.7 7 6.8 3.2-1.2 7.4 4.9 5.8-4.9 5.8 1.2 7.4-6.8 3.2-2.7 7-7.4-1.5L32 60l-5.4-5.2-7.4 1.5-2.7-7-6.8-3.2 1.2-7.4L6 32l4.9-5.8-1.2-7.4 6.8-3.2 2.7-7 7.4 1.5L32 4z" fill="#14B8A6"/>'
    '<path d="M22.5 32.5l6.2 6.2 13-13.2" stroke="#FFFFFF" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)

ARROW_SVG = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none">'
    '<path d="M4 5v7a4 4 0 0 0 4 4h11m0 0l-4-4m4 4l-4 4" stroke="#FFFFFF" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)

SCRIPT = r"""
const D = window.DATA, TL = D.timeline, FADE = 0.35, MOVE = 0.9, PAD_IN = 0.5, BUILD = 0.8;
const BOX_W = 472, BOX_H = 348;
const GLOW = 'drop-shadow(0 0 4px rgba(0,191,165,.9)) drop-shadow(0 0 12px rgba(39,216,196,.55))';
const GHOST = 0.14;
const $ = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls;
  if (html !== undefined) e.innerHTML = html; return e; };
const esc = s => String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
const ease = p => p < .5 ? 2*p*p : 1 - Math.pow(-2*p + 2, 2) / 2;
const back = p => { const c = 1.7; return 1 + (c + 1) * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); };
const fade = (t, s, e) => clamp(Math.min((t - s) / FADE, (e - t) / FADE), 0, 1);
const seg = (kind, n) => TL.segments.find(s => s.kind === kind && s.scene === n);
const loads = [];
const stage = document.body;

// Syntax highlighter for Python, SQL, JS/TS, JSON/HTML
const KW = new Set(('import from as def return class if elif else for in while with try except finally raise pass '
  + 'break continue and or not is lambda yield async await True False None SELECT FROM WHERE JOIN LEFT RIGHT INNER '
  + 'OUTER ON GROUP BY ORDER HAVING LIMIT AS AND OR NOT IN IS NULL INSERT INTO VALUES UPDATE SET DELETE CREATE TABLE '
  + 'COUNT SUM AVG MIN MAX DISTINCT const let var function export true false null undefined').split(' '));
function highlightCode(line) {
  let out = '', i = 0;
  const n = line.length;
  while (i < n) {
    const ch = line[i];
    if ((ch === '#' || (ch === '-' && line[i + 1] === '-')) && !line.slice(0, i).includes('"')) {
      out += '<span class="tok-cmt">' + esc(line.slice(i)) + '</span>'; break;
    }
    if (ch === '"' || ch === "'" || ch === '`') {
      let j = i + 1;
      while (j < n && line[j] !== ch) { if (line[j] === '\\') j++; j++; }
      j = Math.min(n, j + 1);
      out += '<span class="tok-str">' + esc(line.slice(i, j)) + '</span>';
      i = j; continue;
    }
    if (ch === '@' && /[A-Za-z_]/.test(line[i + 1] || '')) {
      let j = i + 1;
      while (j < n && /[\w.]/.test(line[j])) j++;
      out += '<span class="tok-dec">' + esc(line.slice(i, j)) + '</span>';
      i = j; continue;
    }
    if (/\d/.test(ch) && (i === 0 || !/[A-Za-z_]/.test(line[i - 1]))) {
      let j = i;
      while (j < n && /[\d.]/.test(line[j])) j++;
      out += '<span class="tok-num">' + esc(line.slice(i, j)) + '</span>';
      i = j; continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i;
      while (j < n && /\w/.test(line[j])) j++;
      const word = line.slice(i, j);
      if (KW.has(word)) out += '<span class="tok-kw">' + esc(word) + '</span>';
      else if (line[j] === '(') out += '<span class="tok-fn">' + esc(word) + '</span>';
      else out += esc(word);
      i = j; continue;
    }
    if ('=+-*/<>!()[],.:{}'.includes(ch)) {
      out += '<span class="tok-op">' + esc(ch) + '</span>';
      i++; continue;
    }
    out += esc(ch); i++;
  }
  return out || ' ';
}

function addDarkCorners(el) {
  el.append($('div', 'dark-frame'));
  for (const c of ['tl', 'tr', 'bl', 'br']) el.append($('div', 'dark-corner ' + c));
}

// Intro card with step progress track and teal corner brackets
const introSeg = TL.segments.find(s => s.kind === 'intro'), recapSeg = TL.segments.find(s => s.kind === 'recap');
const intro = $('div', 'layer'); const ic = $('div', 'card intro');
const introSteps = $('div', 'intro-steps');
const stepEls = D.intro.points.map((_, i) => {
  const wrap = $('div', 'step-node');
  const bar = i > 0 ? $('div', 'step-bar') : null;
  if (bar) wrap.append(bar);
  const num = $('div', 'step-num', String(i + 1));
  wrap.append(num);
  introSteps.append(wrap);
  return { bar, num };
});
const icBox = $('div', 'intro-card');
for (const c of ['tl', 'tr', 'bl', 'br']) icBox.append($('div', 'corner ' + c));
icBox.append($('h1', '', esc(D.intro.title)), $('div', 'intro-pill', 'In this video'));
const introPts = D.intro.points.map(p => { const e = $('div', 'pt', '<i>✓</i><span>' + esc(p) + '</span>'); icBox.append(e); return e; });
ic.append(introSteps, icBox); intro.append(ic); stage.append(intro);

// Recap card (dark navy with glowing badge, REMEMBER pill, COURSE RECAP heading, corner brackets)
const recap = $('div', 'layer'); const rc = $('div', 'card dark-screen recap');
addDarkCorners(rc);
rc.append($( 'div', '', D.checkBadgeSvg ), $('div', 'solid-pill', 'Remember'), $('div', 'screen-head', 'Course Recap'));
const rcList = $('div', 'glass-list');
const recapPts = D.recap.points.map((p, i) => {
  const e = $('div', 'glass-row', '<i>' + (i + 1) + '</i><span>' + esc(p) + '</span>');
  rcList.append(e); return e;
});
rc.append(rcList); recap.append(rc); stage.append(recap);

// Split-screen scenes
const scenes = D.scenes.map((s, i) => {
  const n = i + 1, main = seg('scene', n), myth = seg('myth', n);
  const layer = $('div', 'layer'), box = $('div', 'box');
  const headTitle = (s.courseLabel ? s.courseLabel + ' — ' : '') + s.title;
  const boxHead = $('div', 'box-head');
  boxHead.append($('div', 'box-course', esc(headTitle)), $('div', 'box-kind', esc(s.visualLabel || 'VISUAL MODEL')));
  const camWrap = $('div', 'cam-wrap'), cam = $('div', 'cam'), ring = $('div', 'ring');
  let doc = null, total = 0, groups = null;
  if (s.kind === 'broll') {
    cam.append($('div', 'broll'));
  } else if (s.imageUri) {
    const img = $('img'); img.src = s.imageUri;
    loads.push(new Promise(r => { if (img.complete) r(); else { img.onload = r; img.onerror = r; } }));
    cam.append(img);
  } else {
    const fr = $('iframe'); fr.srcdoc = s.srcdoc || '';
    loads.push(new Promise(r => fr.addEventListener('load', () => {
      doc = fr.contentDocument; const svg = doc.querySelector('svg.nerdit-anim');
      if (svg) svg.classList.add('na-play');
      total = Math.max(0, ...doc.getAnimations().map(a => a.effect.getComputedTiming().endTime || 0));
      groups = svg ? [...svg.children].filter(g => g.tagName.toLowerCase() === 'g' && /\bna-/.test(g.getAttribute('class') || ''))
        .map(g => { const anims = doc.getAnimations().filter(a => a.effect && a.effect.target && g.contains(a.effect.target));
          const end = Math.max(0, ...anims.map(a => { const c = a.effect.getComputedTiming();
            return isFinite(c.endTime) ? c.endTime : (c.delay || 0) + 1000; }));
          return { g, anims, end }; }) : null;
      r(); })));
    cam.append(fr);
  }
  cam.append(ring); camWrap.append(cam); box.append(boxHead, camWrap);

  const keyCard = $('div', 'key-card');
  keyCard.append($('div', 'label', 'Key idea'), $('div', 'key' + (s.keyIdea.length > 70 ? ' compact' : ''), esc(s.keyIdea)));

  const panel = $('div', 'panel');
  const pHead = $('div', 'panel-head');
  const wDots = $('div', 'win-dots');
  wDots.append($('div', 'win-dot r'), $('div', 'win-dot y'), $('div', 'win-dot g'));
  pHead.append(wDots, $('div', 'panel-lang', esc(s.editorTitle || (s.code ? 'PYTHON' : 'CONCEPT NOTES'))));
  const pBody = $('div', 'panel-body');

  let codeStage = null, lineEls = [], hlBox = null, hlArrow = null, conceptPts = [];
  if (s.code) {
    codeStage = $('div', 'code-stage');
    const lines = s.code.split('\n');
    const maxLen = Math.max(...lines.map(l => l.length), 10);
    const fs = clamp(Math.min(18.5, 620 / Math.max(maxLen * 0.62, 1), 390 / Math.max(lines.length * 1.68, 1)), 13.5, 18.5);
    codeStage.style.fontSize = fs.toFixed(1) + 'px';
    hlBox = $('div', 'hl-box');
    hlArrow = $('div', 'hl-arrow', D.arrowSvg);
    codeStage.append(hlBox, hlArrow);
    lineEls = lines.map(ln => {
      const el = $('div', 'code-line', highlightCode(ln));
      codeStage.append(el);
      return el;
    });
    pBody.append(codeStage);
  } else {
    const cb = $('div', 'concept-box');
    cb.append($('div', 'concept-eyebrow', 'Concept Focus'));
    if (s.points && s.points.length) {
      conceptPts = s.points.map((pt, idx) => {
        const el = $('div', 'concept-pt', '<i>' + (idx + 1) + '</i><span>' + esc(pt) + '</span>');
        cb.append(el); return el;
      });
    } else {
      cb.append($('div', 'concept-card', esc(s.purpose || s.keyIdea)));
    }
    pBody.append(cb);
  }

  let wrong = null, right = null;
  if (s.myth) {
    const m = $('div', 'myth');
    wrong = $('div', 'row wrong', '<b>✗</b>' + esc(s.myth.wrong));
    right = $('div', 'row right', '<b>✓</b>' + esc(s.myth.right));
    m.append(wrong, right); pBody.append(m);
  }

  const pFoot = $('div', 'panel-foot');
  const chips = main.terms.map(tm => { const c = $('div', 'chip', esc(tm.text)); pFoot.append(c); return c; });
  panel.append(pHead, pBody, pFoot);
  layer.append(box, keyCard, panel); stage.append(layer);
  return { s, n, main, myth, layer, cam, ring, chips, wrong, right, lineEls, hlBox, hlArrow, conceptPts,
           get doc() { return doc; }, get total() { return total; }, get groups() { return groups; },
           start: main.start, end: myth ? myth.end : main.end };
});

// Top bar
const topBar = $('div', 'top');
topBar.insertAdjacentHTML('beforeend', D.topRingsSvg);
const topTitle = $('div', 'title');
const topRight = $('div', 'top-right');
const topicPill = $('div', 'topic-pill');
const dots = $('div', 'dots');
const dotEls = D.scenes.map(() => {
  const wrap = $('div', 'dot-step');
  const line = $('div', 'dot-line');
  const d = $('div', 'dot');
  wrap.append(line, d); dots.append(wrap);
  return { wrap, line, d };
});
topRight.append(topicPill, dots);
topBar.append(topTitle, topRight); stage.append(topBar);

function camera(sc, t) {
  let st = { x: .5, y: .5, zoom: 1 }, ringKey = null;
  for (const k of sc.main.focus) {
    if (t < k.t) break;
    const p = ease(clamp((t - k.t) / MOVE, 0, 1));
    st = { x: st.x + (k.x - st.x) * p, y: st.y + (k.y - st.y) * p, zoom: st.zoom + (k.zoom - st.zoom) * p };
    ringKey = p >= 1 && k.ring ? k : null;
  }
  const z = st.zoom * (1 + .03 * clamp((t - sc.start) / Math.max(sc.end - sc.start, 0.1), 0, 1));
  const tx = clamp(BOX_W / 2 - st.x * BOX_W * z, BOX_W - BOX_W * z, 0);
  const ty = clamp(BOX_H / 2 - st.y * BOX_H * z, BOX_H - BOX_H * z, 0);
  sc.cam.style.transform = `translate(${tx}px, ${ty}px) scale(${z})`;
  if (ringKey) {
    sc.ring.style.left = (ringKey.x * BOX_W) + 'px'; sc.ring.style.top = (ringKey.y * BOX_H) + 'px';
    const pulse = 1 + .12 * Math.sin((t - ringKey.t) * 2 * Math.PI * 1.1);
    sc.ring.style.transform = `scale(${pulse / z})`; sc.ring.style.opacity = 1;
  } else sc.ring.style.opacity = 0;
}

function lineBounds(sc, lines) {
  const valid = (lines || []).map(n => sc.lineEls[n - 1]).filter(Boolean);
  if (!valid.length) return null;
  const top = Math.min(...valid.map(e => e.offsetTop)) - 2;
  const bottom = Math.max(...valid.map(e => e.offsetTop + e.offsetHeight)) + 2;
  return { top, height: bottom - top };
}

function renderCodeHighlight(sc, t) {
  if (!sc.hlBox || !sc.lineEls.length) return;
  const steps = sc.main.codeSteps || [];
  if (!steps.length) { sc.hlBox.style.opacity = 0; sc.hlArrow.style.opacity = 0; return; }
  let idx = -1;
  for (let i = 0; i < steps.length; i++) if (t >= steps[i].t) idx = i;
  if (idx < 0) { sc.hlBox.style.opacity = 0; sc.hlArrow.style.opacity = 0; return; }
  const cur = lineBounds(sc, steps[idx].lines);
  if (!cur) { sc.hlBox.style.opacity = 0; sc.hlArrow.style.opacity = 0; return; }
  let top = cur.top, height = cur.height, op = 1;
  if (idx === 0) {
    op = ease(clamp((t - steps[0].t) / 0.25, 0, 1));
  } else {
    const prev = lineBounds(sc, steps[idx - 1].lines);
    const p = ease(clamp((t - steps[idx].t) / 0.35, 0, 1));
    if (prev) { top = prev.top + (cur.top - prev.top) * p; height = prev.height + (cur.height - prev.height) * p; }
  }
  sc.hlBox.style.top = top + 'px'; sc.hlBox.style.height = height + 'px'; sc.hlBox.style.opacity = op;
  sc.hlArrow.style.top = (top + height / 2 - 10) + 'px'; sc.hlArrow.style.opacity = op;
}

// "Now practise" completion cards
const practise = TL.segments.filter(s => s.kind === 'practise').map(s => {
  const layer = $('div', 'layer'), c = $('div', 'card dark-screen practise');
  addDarkCorners(c);
  const tNum = s.topic ? 'TOPIC ' + String(s.topic).padStart(2, '0') : 'TOPIC';
  c.append($( 'div', '', D.checkBadgeSvg ), $('div', 'screen-sub', tNum), $('div', 'screen-head', 'Complete'),
           $('div', 'solid-pill', 'Now practise'));
  if (s.card.question) c.append($('div', 'q', esc(s.card.question)));
  const list = $('div', 'glass-list');
  list.append($('div', 'glass-row', '<i>1</i><span>' + esc(s.card.tryIt) + '</span>'));
  if (s.card.pack) list.append($('div', 'glass-row', '<i>2</i><span>' + esc(s.card.pack) + '</span>'));
  c.append(list); layer.append(c); stage.append(layer); return { s, layer };
});

window.renderAt = function (t) {
  practise.forEach(p => { p.layer.style.opacity = fade(t, p.s.start, p.s.end); });
  intro.style.opacity = fade(t, introSeg.start, introSeg.end);
  introPts.forEach((e, i) => {
    const active = t >= introSeg.points[i];
    const p = clamp((t - introSeg.points[i]) / .4, 0, 1);
    e.style.opacity = p; e.style.transform = `translateX(${(1 - ease(p)) * 24}px)`;
    stepEls[i].num.classList.toggle('on', active);
    if (stepEls[i].bar) stepEls[i].bar.classList.toggle('on', active);
  });
  recap.style.opacity = fade(t, recapSeg.start, recapSeg.end);
  recapPts.forEach((e, i) => { const p = clamp((t - recapSeg.points[i]) / .4, 0, 1);
    e.style.opacity = p; e.style.transform = `translateY(${(1 - ease(p)) * 18}px)`; });
  let current = null;
  for (const sc of scenes) {
    const on = t >= sc.start - FADE && t < sc.end + FADE;
    sc.layer.style.opacity = on ? fade(t, sc.start, sc.end) : 0;
    if (on) {
      current = sc; camera(sc, t);
      renderCodeHighlight(sc, t);
      sc.conceptPts.forEach((pt, idx) => {
        const dur = Math.max(sc.main.end - sc.main.start - 1.0, 1);
        const at = sc.start + PAD_IN + dur * idx / Math.max(sc.conceptPts.length, 1);
        const p = clamp((t - at) / 0.35, 0, 1);
        pt.style.opacity = p; pt.style.transform = `translateY(${(1 - ease(p)) * 12}px)`;
      });
      sc.main.terms.forEach((tm, i) => { const p = clamp((t - tm.t) / .3, 0, 1);
        sc.chips[i].style.opacity = p ? 1 : 0; sc.chips[i].style.transform = `scale(${p ? back(p) : 0})`; });
      if (sc.wrong) {
        sc.wrong.style.opacity = clamp((t - sc.myth.start - .2) / .3, 0, 1);
        sc.right.style.opacity = clamp((t - sc.myth.rightAt) / .3, 0, 1);
      }
      const doc = sc.doc, parts = sc.main.parts, gs = sc.groups;
      if (doc && parts && gs && gs.length === parts.length) {
        let active = -1;
        parts.forEach((p, i) => { if (p.named && t >= p.t) active = i; });
        const inGroup = new Set();
        gs.forEach((x, i) => {
          x.anims.forEach(a => { inGroup.add(a); a.pause(); a.currentTime = x.end; });
          const p = clamp((t - parts[i].t) / 0.4, 0, 1);
          x.g.style.filter = `opacity(${(GHOST + (1 - GHOST) * ease(p)).toFixed(3)})` + (i === active ? ' ' + GLOW : '');
        });
        doc.getAnimations().forEach(a => { if (!inGroup.has(a)) { a.pause(); a.currentTime = Math.max(0, t - sc.start - PAD_IN) * 1000; } });
      } else if (doc) {
        const spoken = Math.max(sc.main.end - sc.main.start - 1.3, 1);
        const at = sc.total ? clamp((t - sc.start - PAD_IN) / (spoken * BUILD), 0, 1) * sc.total : Math.max(0, t - sc.start - PAD_IN) * 1000;
        doc.getAnimations().forEach(a => { a.pause(); a.currentTime = at; });
      }
    }
  }
  topBar.style.opacity = current ? 1 : 0;
  if (current) {
    topTitle.textContent = current.s.title;
    const tNum = current.s.topic;
    topicPill.textContent = tNum ? 'TOPIC ' + String(tNum).padStart(2, '0') : 'LESSON';
    let firstInGroup = true;
    dotEls.forEach((el, i) => {
      const same = D.scenes[i].group === current.s.group;
      el.wrap.style.display = same ? 'flex' : 'none';
      if (!same) return;
      el.line.style.display = firstInGroup ? 'none' : 'block';
      firstInGroup = false;
      el.line.className = 'dot-line' + (i + 1 <= current.n ? ' on' : '');
      el.d.className = 'dot' + (i + 1 < current.n ? ' on' : i + 1 === current.n ? ' now' : '');
    });
  }
};

window.ready = Promise.all([document.fonts.ready, ...loads]).then(() => true);
"""


def figure_doc(svg: str, css: str) -> str:
    """A standalone page for one lesson figure, styled exactly like the lesson."""
    return ("<!doctype html><html><head><meta charset='utf-8'><style>" + css + "</style><style>"
            "html,body{margin:0;height:100%;background:#fff;overflow:hidden}"
            ".nerdit-wrapper{height:100%;display:flex;align-items:center;justify-content:center;"
            "padding:18px;box-sizing:border-box;background:#fff;box-shadow:none;margin:0;border-radius:0}"
            ".nerdit-figure{width:100%;height:100%;max-width:none!important;margin:0!important}"
            "svg{width:100%;height:100%}</style></head><body><div class='nerdit-wrapper'>"
            "<div class='nerdit-figure'>" + svg + "</div></div></body></html>")


def lesson_css(css_dir: Path = CSS_DIR) -> str:
    return "\n".join((css_dir / name).read_text(encoding="utf-8") for name in LESSON_CSS
                     if (css_dir / name).is_file())


def _default_visual_label(kind: str) -> str:
    return {
        "chart": "CHART OUTPUT",
        "table": "TABLE OUTPUT",
        "code": "CODE OUTPUT",
        "broll": "IN CONTEXT",
    }.get(kind, "VISUAL MODEL")


def build_stage(plan: dict, timeline: dict, svgs: list, css: str, headings: dict | None = None,
                meta: list[dict] | None = None) -> str:
    """svgs: one entry per scene, the SVG markup to draw (None for a B-roll or raster-image scene).
    headings: {(lessonId, topic): section heading}; the top bar shows the page's own heading.
    meta: optional per-scene dicts with resolved {code, imageUri, visualLabel, editorTitle, courseLabel}."""
    course_label = (plan.get("courseLabel") or plan.get("world") or plan.get("course") or "").strip()
    default_editor = (plan.get("editorTitle") or "").strip()
    scenes = []
    for idx, (s, svg) in enumerate(zip(plan["scenes"], svgs)):
        extra = (meta[idx] if meta and idx < len(meta) else {}) or {}
        shown = (headings or {}).get((s.get("lessonId"), s.get("topic"))) or s["title"]
        code = extra.get("code")
        if code is None and isinstance(s.get("code"), str):
            code = s["code"]
        item = {
            "kind": s["kind"],
            "topic": s.get("topic"),
            "title": title_case(shown),
            "keyIdea": s["keyIdea"],
            "purpose": s.get("purpose", ""),
            "points": s.get("points") or [],
            "myth": s.get("myth"),
            "group": f"{s.get('lessonId')}|{s.get('topic')}",
            "visualLabel": s.get("visualLabel") or extra.get("visualLabel") or _default_visual_label(s.get("kind", "vector")),
            "courseLabel": s.get("courseLabel") or extra.get("courseLabel") or course_label,
            "editorTitle": s.get("editorTitle") or extra.get("editorTitle") or default_editor,
            "code": code,
        }
        if extra.get("imageUri"):
            item["imageUri"] = extra["imageUri"]
        elif svg is not None:
            item["srcdoc"] = figure_doc(svg, css)
        scenes.append(item)
    data = {
        "timeline": timeline,
        "scenes": scenes,
        "intro": {"title": title_case(plan["intro"]["title"]), "points": plan["intro"]["points"]},
        "recap": {"points": plan["recap"]["points"]},
        "topRingsSvg": TOP_RINGS_SVG,
        "checkBadgeSvg": CHECK_BADGE_SVG,
        "arrowSvg": ARROW_SVG,
    }
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return ("<!doctype html><html><head><meta charset='utf-8'><style>" + STYLE + "</style></head><body>"
            "<script>window.DATA = " + blob + ";</script><script>" + SCRIPT + "</script></body></html>")
