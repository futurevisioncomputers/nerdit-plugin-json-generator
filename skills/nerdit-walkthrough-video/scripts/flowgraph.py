"""Latest NerdIT Animated Flowgraph Engine & Context-First Design Router.

Replaces old static 2-box SVG diagrams with smooth, 30 fps frame-accurate animated
flowgraphs: elevated glass cards, curved cubic Bezier connectors with progressive
draw-in, traveling glowing data-packet particles, active-node halo + completion checks,
optional loop-back arcs (e.g., --reload), and optional synchronized split-panel code
editor or terminal output.

Also provides `recommend_design(context)` to read context first and choose the right
design style and format automatically.
"""
from __future__ import annotations

import html
import json
import math
import subprocess
from pathlib import Path
from typing import Any

# Context -> Recommended design & format mapping
CONTEXT_DESIGN_MATRIX: dict[str, dict[str, Any]] = {
    "animated-flowgraph": {
        "bestFor": "Concepts, architecture, request/response lifecycle, pipelines, loops (--reload), multi-step workflows",
        "defaultAspect": "16:9",
        "visual": "Progressive node-by-node animated flowgraph with curved Bezier connectors and traveling data packets",
    },
    "split-code-flow": {
        "bestFor": "Explaining how specific code lines drive a runtime flow (e.g., FastAPI route, API handler, SQL query)",
        "defaultAspect": "16:9",
        "visual": "Animated flowgraph (left) synced with dark-navy syntax-highlighted code editor & active-line glow (right)",
    },
    "terminal-flow": {
        "bestFor": "CLI setup, venv creation, pip install, server startup, verification commands",
        "defaultAspect": "16:9",
        "visual": "Animated flowgraph header/rail synced with crisp step-by-step terminal output",
    },
    "web-walkthrough": {
        "bestFor": "Live web apps, Swagger UI /docs, dashboards, browser portals, online forms",
        "defaultAspect": "16:9",
        "visual": "Real Playwright browser capture with smooth animated cursor, click ripple, and highlight box",
    },
    "software-screencast": {
        "bestFor": "Desktop software, IDEs (VS Code, Excel, Tally, Android Studio), menus and dialogs",
        "defaultAspect": "16:9",
        "visual": "Real screen recording with selective crop-zoom, restrained visual cues, and bottom captions",
    },
    "comparison-matrix": {
        "bestFor": "Two ways side by side (Windows vs macOS/Linux, wrong vs right, before vs after)",
        "defaultAspect": "16:9",
        "visual": "Animated side-by-side comparison cards highlighting the exact difference",
    },
    "reel-micro-walkthrough": {
        "bestFor": "15–45 s social tip or quick shortcut for Instagram/YouTube Shorts",
        "defaultAspect": "9:16",
        "visual": "Vertical animated flowgraph/demo inside safe zone (x 65-1015, y 270-1250)",
    },
}

ROLE_COLORS: dict[str, dict[str, str]] = {
    "setup": {"accent": "#34D399", "bg": "rgba(52,211,153,0.12)", "border": "rgba(52,211,153,0.50)"},
    "code": {"accent": "#A78BFA", "bg": "rgba(167,139,250,0.12)", "border": "rgba(167,139,250,0.50)"},
    "server": {"accent": "#14B8A6", "bg": "rgba(20,184,166,0.14)", "border": "rgba(20,184,166,0.58)"},
    "client": {"accent": "#38BDF8", "bg": "rgba(56,189,248,0.12)", "border": "rgba(56,189,248,0.50)"},
    "docs": {"accent": "#FBBF24", "bg": "rgba(251,191,36,0.12)", "border": "rgba(251,191,36,0.50)"},
    "output": {"accent": "#22D3EE", "bg": "rgba(34,211,238,0.13)", "border": "rgba(34,211,238,0.52)"},
    "warn": {"accent": "#FB7185", "bg": "rgba(251,113,133,0.12)", "border": "rgba(251,113,133,0.50)"},
}

SVG_ICONS: dict[str, str] = {
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "terminal": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
    "code": '<path d="M8 8l-5 4 5 4M16 8l5 4-5 4M14 4l-4 16"/>',
    "server": '<rect x="3" y="4" width="18" height="7" rx="2"/><rect x="3" y="13" width="18" height="7" rx="2"/><circle cx="7" cy="7.5" r="1"/><circle cx="7" cy="16.5" r="1"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    "docs": '<path d="M6 2h9l4 4v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><path d="M14 2v5h5M8 12h8M8 16h6"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    "loop": '<path d="M17 2l3 3-3 3"/><path d="M4 11V9a4 4 0 0 1 4-4h12"/><path d="M7 22l-3-3 3-3"/><path d="M20 13v2a4 4 0 0 1-4 4H4"/>',
    "lock": '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    "file": '<path d="M6 2h8l5 5v15H6z"/><path d="M14 2v5h5"/>',
    "layers": '<path d="M12 2l9 5-9 5-9-5 9-5z"/><path d="M3 12l9 5 9-5"/><path d="M3 17l9 5 9-5"/>',
    "spark": '<path d="M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z"/>',
}


def recommend_design(text: str, aspect: str = "16:9", has_live_web: bool = False, has_code: bool = False) -> dict[str, Any]:
    """Read context text and pick the best walkthrough visual design & format."""
    import re

    t = (text or "").lower()
    if aspect == "9:16" or any(k in t for k in ("reel", "short", "vertical", "9:16", "30 sec")):
        design = "reel-micro-walkthrough"
    elif has_live_web or any(k in t for k in ("/docs", "swagger", "browser", "website", "dashboard", "portal", "login page")):
        design = "web-walkthrough"
    elif any(k in t for k in ("vs ", "versus", "compare", "difference between", "windows and mac", "before and after")):
        design = "comparison-matrix"
    elif any(k in t for k in ("pip install", "python -m venv", "venv", "mkdir", "terminal", "command line", "uvicorn ", "npm install", "cli ")):
        design = "terminal-flow"
    elif has_code or re.search(r"(@app\.|\bdef\s|\bfunction\b|\broute\b|\bapi\b|main\.py|\bsql\b|\bquery\b)", t):
        design = "split-code-flow"
    elif any(k in t for k in ("flow", "pipeline", "architecture", "lifecycle", "request", "reload", "loop", "how it works")):
        design = "animated-flowgraph"
    else:
        design = "software-screencast"

    meta = CONTEXT_DESIGN_MATRIX[design]
    return {
        "design": design,
        "aspect": aspect or meta["defaultAspect"],
        "reason": meta["bestFor"],
        "visual": meta["visual"],
        "usesAnimatedFlowgraph": design in ("animated-flowgraph", "split-code-flow", "terminal-flow", "reel-micro-walkthrough"),
    }


def _highlight_python(code: str) -> list[str]:
    """Minimal safe syntax highlighter for dark-navy editor panels."""
    import re

    out: list[str] = []
    kw = {"from", "import", "def", "return", "class", "if", "else", "for", "in", "as", "with", "True", "False", "None"}
    for line in (code or "").splitlines():
        raw = html.escape(line)
        if raw.lstrip().startswith("#"):
            out.append(f'<span class="tk-cm">{raw}</span>')
            continue
        if raw.lstrip().startswith("@"):
            out.append(f'<span class="tk-dec">{raw}</span>')
            continue
        # Highlight double/single quoted strings first via token placeholders
        strings: list[str] = []

        def _stash(m: re.Match[str]) -> str:
            strings.append(m.group(0))
            return f"\x00S{len(strings) - 1}\x00"

        tmp = re.sub(r'(&quot;.*?&quot;|&#x27;.*?&#x27;)', _stash, raw)
        tmp = re.sub(
            r"\b(" + "|".join(sorted(kw, key=len, reverse=True)) + r")\b",
            r'<span class="tk-kw">\1</span>',
            tmp,
        )
        for i, s in enumerate(strings):
            tmp = tmp.replace(f"\x00S{i}\x00", f'<span class="tk-str">{s}</span>')
        out.append(tmp if tmp else " ")
    return out


def build_flowgraph_html(
    seg: dict[str, Any],
    w: int,
    h: int,
    duration: float,
    burn_captions: bool = True,
) -> str:
    """Build a self-contained deterministic HTML page exposing window.renderAt(t)."""
    fg = seg.get("flowgraph") or {}
    nodes: list[dict[str, Any]] = list(fg.get("nodes") or [])
    edges: list[dict[str, Any]] = list(fg.get("edges") or [])
    code_panel = fg.get("codePanel")
    terminal_panel = fg.get("terminalPanel")
    layout = fg.get("layout") or ("split" if (code_panel or terminal_panel) else "horizontal")
    title = seg.get("title") or fg.get("title") or "How It Works"
    subtitle = fg.get("subtitle") or ""
    badge = f"Step {seg['stepNumber']}" if seg.get("stepNumber") else (fg.get("badge") or "ANIMATED FLOW")
    caption = (seg.get("caption") or "").strip() if burn_captions else ""

    has_side = bool(code_panel or terminal_panel)
    # Stage coordinates for SVG flowgraph canvas
    svg_w = int(w * (0.56 if has_side else 0.90))
    svg_h = int(h * 0.62)
    svg_left = int(w * (0.04 if has_side else 0.05))
    svg_top = int(h * 0.17)

    # Auto-compute node positions if not explicitly provided
    n_count = max(1, len(nodes))
    node_w = min(220, max(148, int((svg_w - 60) / (2 if (has_side and n_count >= 3) else n_count) - 24)))
    node_h = 112 if not has_side else 102

    placed_nodes: list[dict[str, Any]] = []
    for i, node in enumerate(nodes):
        if "x" in node and "y" in node:
            nx = float(node["x"]) * svg_w
            ny = float(node["y"]) * svg_h
        elif has_side and n_count >= 3:
            # Clean zig-zag vertical-ish 2-column grid for split layouts
            cols = 2
            row, col = divmod(i, cols)
            rows = math.ceil(n_count / cols)
            gx = (col + 0.5) * (svg_w / cols)
            gy = (row + 0.5) * (svg_h / max(1, rows))
            nx, ny = gx, gy
        else:
            nx = (i + 0.5) * (svg_w / n_count)
            ny = svg_h * (0.44 if any(e.get("loop") for e in edges) else 0.50)

        role = node.get("role") or "server"
        palette = ROLE_COLORS.get(role, ROLE_COLORS["server"])
        icon_name = node.get("icon") or "bolt"
        placed_nodes.append(
            {
                "id": node.get("id") or f"n{i}",
                "index": i,
                "cx": round(nx, 1),
                "cy": round(ny, 1),
                "w": node_w,
                "h": node_h,
                "title": str(node.get("title") or f"Step {i + 1}"),
                "note": str(node.get("note") or ""),
                "tag": str(node.get("tag") or role).upper(),
                "role": role,
                "accent": palette["accent"],
                "bg": palette["bg"],
                "border": palette["border"],
                "icon": SVG_ICONS.get(icon_name, SVG_ICONS["bolt"]),
                "activeLine": node.get("activeLine"),
                "activeLines": node.get("activeLines"),
                "terminalUpTo": node.get("terminalUpTo"),
            }
        )

    node_by_id = {n["id"]: n for n in placed_nodes}
    if not edges and len(placed_nodes) > 1:
        edges = [
            {"from": placed_nodes[i]["id"], "to": placed_nodes[i + 1]["id"], "label": ""}
            for i in range(len(placed_nodes) - 1)
        ]

    # Build smooth cubic Bezier paths (including curved loop-back arcs!)
    svg_edges: list[dict[str, Any]] = []
    for idx, e in enumerate(edges):
        a = node_by_id.get(e.get("from", ""))
        b = node_by_id.get(e.get("to", ""))
        if not a or not b:
            continue
        is_loop = bool(e.get("loop"))
        if is_loop:
            x1, y1 = a["cx"], a["cy"] + a["h"] / 2 + 4
            x2, y2 = b["cx"], b["cy"] + b["h"] / 2 + 4
            arc_y = min(svg_h - 34, max(y1, y2) + 96)
            d = f"M {x1} {y1} C {x1} {arc_y}, {x2} {arc_y}, {x2} {y2}"
            lx, ly = (x1 + x2) / 2, arc_y + 12
            color = "#FBBF24"
        elif abs(a["cy"] - b["cy"]) > 40 and abs(a["cx"] - b["cx"]) < 60:
            # Vertical step
            dy = 1 if b["cy"] > a["cy"] else -1
            x1, y1 = a["cx"], a["cy"] + dy * (a["h"] / 2 + 4)
            x2, y2 = b["cx"], b["cy"] - dy * (b["h"] / 2 + 6)
            mid_y = (y1 + y2) / 2
            d = f"M {x1} {y1} C {x1} {mid_y}, {x2} {mid_y}, {x2} {y2}"
            lx, ly = (x1 + x2) / 2 + 12, mid_y
            color = b["accent"]
        elif b["cx"] >= a["cx"]:
            # Left -> Right curved flow
            x1, y1 = a["cx"] + a["w"] / 2 + 2, a["cy"]
            x2, y2 = b["cx"] - b["w"] / 2 - 4, b["cy"]
            mx = (x1 + x2) / 2
            d = f"M {x1} {y1} C {mx} {y1}, {mx} {y2}, {x2} {y2}"
            lx, ly = mx, min(a["cy"] - a["h"] / 2 - 22, (y1 + y2) / 2 - 14)
            color = b["accent"]
        else:
            # Wrap-around row transition (e.g., row 0 col 1 -> row 1 col 0)
            x1, y1 = a["cx"], a["cy"] + a["h"] / 2 + 2
            x2, y2 = b["cx"], b["cy"] - b["h"] / 2 - 4
            my = (y1 + y2) / 2
            d = f"M {x1} {y1} C {x1} {my}, {x2} {my}, {x2} {y2}"
            lx, ly = (x1 + x2) / 2, my - 10
            color = b["accent"]

        svg_edges.append(
            {
                "id": f"e{idx}",
                "d": d,
                "label": str(e.get("label") or ""),
                "lx": round(lx, 1),
                "ly": round(ly, 1),
                "color": color,
                "loop": is_loop,
                "toIndex": b["index"],
            }
        )

    # Optional side panel HTML
    side_html = ""
    if code_panel:
        ed_title = html.escape(str(code_panel.get("title") or "PYTHON"))
        lines_html = "".join(
            f'<div class="code-line" data-line="{i}"><span class="ln">{i}</span><span class="lc">{line}</span></div>'
            for i, line in enumerate(_highlight_python(code_panel.get("code") or ""), 1)
        )
        side_html = f"""
        <div class="side-panel">
          <div class="ed-head">
            <span class="dots"><i class="r"></i><i class="y"></i><i class="g"></i></span>
            <span class="ed-title">{ed_title}</span>
          </div>
          <div class="code-body">{lines_html}</div>
        </div>"""
    elif terminal_panel:
        t_title = html.escape(str(terminal_panel.get("title") or "TERMINAL"))
        t_lines_html = ""
        for idx, entry in enumerate(terminal_panel.get("lines") or [], 1):
            kind = entry.get("kind") or "cmd"
            txt = html.escape(str(entry.get("text") or ""))
            prefix = '<span class="tp">$ </span>' if kind == "cmd" else ""
            cls = f"tl tl-{kind}"
            t_lines_html += f'<div class="{cls}" data-tidx="{idx}">{prefix}{txt}</div>'
        side_html = f"""
        <div class="side-panel term-panel">
          <div class="ed-head">
            <span class="dots"><i class="r"></i><i class="y"></i><i class="g"></i></span>
            <span class="ed-title">{t_title}</span>
          </div>
          <div class="term-body">{t_lines_html}</div>
        </div>"""

    nodes_html = ""
    for n in placed_nodes:
        left = n["cx"] - n["w"] / 2
        top = n["cy"] - n["h"] / 2
        nodes_html += f"""
        <div class="fg-node" id="node-{n['index']}" data-idx="{n['index']}"
             style="left:{left:.1f}px;top:{top:.1f}px;width:{n['w']}px;height:{n['h']}px;
                    --accent:{n['accent']};--nbg:{n['bg']};--nborder:{n['border']};">
          <div class="fg-tag-row">
            <span class="fg-ic"><svg viewBox="0 0 24 24">{n['icon']}</svg></span>
            <span class="fg-tag">{html.escape(n['tag'])}</span>
            <span class="fg-check">✓</span>
          </div>
          <div class="fg-title">{html.escape(n['title'])}</div>
          <div class="fg-note">{html.escape(n['note'])}</div>
        </div>"""

    edges_svg = ""
    labels_svg = ""
    for e in svg_edges:
        dash = 'stroke-dasharray="7 6"' if e["loop"] else ""
        edges_svg += f"""
        <path id="bg-{e['id']}" d="{e['d']}" fill="none" stroke="rgba(148,163,184,0.22)" stroke-width="3" {dash}/>
        <path id="fg-{e['id']}" class="edge-active" data-to="{e['toIndex']}" data-loop="{1 if e['loop'] else 0}"
              d="{e['d']}" fill="none" stroke="{e['color']}" stroke-width="3.5" stroke-linecap="round"
              style="filter:drop-shadow(0 0 6px {e['color']});"/>
        <circle id="pt-{e['id']}" r="5.5" fill="#FFFFFF" stroke="{e['color']}" stroke-width="2.5"
                style="filter:drop-shadow(0 0 8px {e['color']});opacity:0;"/>"""
        if e["label"]:
            bw = max(62, len(e["label"]) * 8 + 18)
            labels_svg += f"""
            <g id="lb-{e['id']}" class="edge-label" style="opacity:0;">
              <rect x="{e['lx'] - bw/2:.1f}" y="{e['ly'] - 13:.1f}" width="{bw}" height="24" rx="12"
                    fill="#061D29" stroke="{e['color']}" stroke-width="1.4"/>
              <text x="{e['lx']:.1f}" y="{e['ly'] + 3.5:.1f}" text-anchor="middle" fill="{e['color']}"
                    font-size="12" font-weight="700" font-family="Segoe UI, Arial, sans-serif">{html.escape(e['label'])}</text>
            </g>"""

    side_left = svg_left + svg_w + int(w * 0.025)
    side_w = w - side_left - int(w * 0.04)
    side_css = (
        f".side-panel{{position:absolute;left:{side_left}px;top:{svg_top}px;width:{side_w}px;height:{svg_h}px;}}"
        if has_side
        else ""
    )

    spec_json = json.dumps(
        {
            "duration": max(2.0, float(duration)),
            "nodeCount": len(placed_nodes),
            "nodes": [
                {
                    "index": n["index"],
                    "activeLines": n["activeLines"] or ([n["activeLine"]] if n["activeLine"] else []),
                    "terminalUpTo": n["terminalUpTo"],
                }
                for n in placed_nodes
            ],
            "edges": [{"id": e["id"], "toIndex": e["toIndex"], "loop": e["loop"]} for e in svg_edges],
        }
    )

    cap_html = f'<div class="caption-bar">{html.escape(caption)}</div>' if caption else ""

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
    * {{ box-sizing:border-box; margin:0; padding:0; }}
    html,body {{ width:{w}px; height:{h}px; overflow:hidden; font-family:'Segoe UI',Inter,Arial,sans-serif; background:#061D29; color:#F8FAFC; }}
    .stage {{
      position:relative; width:{w}px; height:{h}px;
      background:
        radial-gradient(circle at 18% 12%, rgba(20,184,166,0.18), transparent 40%),
        radial-gradient(circle at 86% 85%, rgba(56,189,248,0.14), transparent 42%),
        linear-gradient(145deg, #051822 0%, #092635 100%);
    }}
    .dot-grid {{
      position:absolute; inset:0; opacity:0.20;
      background-image: radial-gradient(rgba(94,234,212,0.55) 1px, transparent 1px);
      background-size: 28px 28px;
    }}
    .top-bar {{ position:absolute; top:0; left:0; width:100%; height:4px; background:rgba(255,255,255,0.08); }}
    .top-fill {{ height:100%; width:0%; background:linear-gradient(90deg, #14B8A6, #38BDF8); box-shadow:0 0 12px rgba(20,184,166,0.7); }}
    .header {{
      position:absolute; top:{int(h * 0.045)}px; left:{int(w * 0.045)}px; right:{int(w * 0.045)}px;
      display:flex; justify-content:space-between; align-items:flex-end; gap:18px;
    }}
    .hdr-left h1 {{ font-size:{max(26, int(h * 0.048))}px; font-weight:800; letter-spacing:-0.02em; color:#FFFFFF; }}
    .hdr-left p {{ font-size:{max(14, int(h * 0.022))}px; color:#94A3B8; margin-top:4px; }}
    .hdr-pill {{
      padding:6px 15px; border-radius:999px; font-size:13px; font-weight:700; letter-spacing:0.08em;
      text-transform:uppercase; color:#5EEAD4; background:rgba(20,184,166,0.16); border:1.5px solid rgba(94,234,212,0.45);
      white-space:nowrap;
    }}
    .flow-wrap {{ position:absolute; left:{svg_left}px; top:{svg_top}px; width:{svg_w}px; height:{svg_h}px; }}
    .flow-svg {{ position:absolute; inset:0; width:{svg_w}px; height:{svg_h}px; overflow:visible; }}
    .fg-node {{
      position:absolute; border-radius:16px; padding:12px 14px;
      background:linear-gradient(160deg, rgba(11,36,50,0.92), rgba(7,24,34,0.95));
      border:1.8px solid rgba(148,163,184,0.28);
      box-shadow:0 12px 28px rgba(0,0,0,0.34);
      display:flex; flex-direction:column; justify-content:space-between;
      opacity:0.28; transform:translateY(10px) scale(0.96);
    }}
    .fg-node.active {{
      border-color:var(--accent);
      background:linear-gradient(160deg, var(--nbg), rgba(7,24,34,0.96));
      box-shadow:0 0 0 4px rgba(20,184,166,0.18), 0 18px 36px rgba(0,0,0,0.48), 0 0 28px var(--nbg);
      transform:translateY(0) scale(1.045); opacity:1;
      z-index:5;
    }}
    .fg-node.done {{
      border-color:var(--nborder); opacity:0.95; transform:translateY(0) scale(1.0);
    }}
    .fg-tag-row {{ display:flex; align-items:center; gap:7px; }}
    .fg-ic {{
      width:24px; height:24px; border-radius:7px; display:inline-flex; align-items:center; justify-content:center;
      background:var(--nbg); border:1px solid var(--nborder);
    }}
    .fg-ic svg {{ width:15px; height:15px; fill:none; stroke:var(--accent); stroke-width:2.1; stroke-linecap:round; stroke-linejoin:round; }}
    .fg-tag {{ font-size:10px; font-weight:800; letter-spacing:0.09em; color:var(--accent); }}
    .fg-check {{
      margin-left:auto; width:19px; height:19px; border-radius:50%; background:#10B981; color:#052E1C;
      font-size:12px; font-weight:900; display:none; align-items:center; justify-content:center;
    }}
    .fg-node.done .fg-check {{ display:inline-flex; }}
    .fg-title {{ font-size:16px; font-weight:800; color:#F8FAFC; line-height:1.18; }}
    .fg-note {{ font-size:12px; color:#94A3B8; line-height:1.25; }}
    .side-panel {{
      border-radius:16px; background:rgba(5,20,29,0.96); border:1.5px solid rgba(94,234,212,0.28);
      box-shadow:0 16px 38px rgba(0,0,0,0.42); overflow:hidden; display:flex; flex-direction:column;
    }}
    {side_css}
    .ed-head {{
      display:flex; align-items:center; gap:10px; padding:10px 14px;
      background:rgba(255,255,255,0.04); border-bottom:1px solid rgba(255,255,255,0.08);
    }}
    .dots i {{ display:inline-block; width:9px; height:9px; border-radius:50%; margin-right:5px; }}
    .dots .r {{ background:#FB7185; }} .dots .y {{ background:#FBBF24; }} .dots .g {{ background:#34D399; }}
    .ed-title {{ font-size:11px; font-weight:800; letter-spacing:0.12em; color:#5EEAD4; margin-left:auto; }}
    .code-body {{ padding:14px 0; font-family:Consolas,'Cascadia Code',monospace; font-size:15px; line-height:1.65; flex:1; }}
    .code-line {{ display:flex; gap:12px; padding:1px 16px; border-left:3px solid transparent; opacity:0.62; }}
    .code-line.hl {{
      background:rgba(20,184,166,0.18); border-left-color:#2DD4BF; opacity:1;
      box-shadow:inset 0 0 18px rgba(20,184,166,0.12);
    }}
    .code-line .ln {{ width:20px; text-align:right; color:#475569; user-select:none; }}
    .tk-kw {{ color:#38BDF8; font-weight:700; }}
    .tk-str {{ color:#34D399; }}
    .tk-dec {{ color:#FBBF24; font-weight:700; }}
    .tk-cm {{ color:#64748B; font-style:italic; }}
    .term-body {{ padding:16px; font-family:Consolas,'Cascadia Code',monospace; font-size:14px; line-height:1.68; flex:1; }}
    .tl {{ opacity:0.14; transform:translateX(-6px); white-space:pre-wrap; }}
    .tl.show {{ opacity:1; transform:translateX(0); }}
    .tl-cmd {{ color:#F8FAFC; font-weight:700; }}
    .tp {{ color:#14B8A6; font-weight:900; }}
    .tl-out {{ color:#94A3B8; }}
    .tl-ok {{ color:#34D399; font-weight:700; }}
    .caption-bar {{
      position:absolute; left:50%; bottom:{max(20, int(h * 0.042))}px; transform:translateX(-50%);
      max-width:86%; background:rgba(5,20,29,0.94); color:#FFFFFF;
      border:1.5px solid rgba(94,234,212,0.48); border-radius:12px;
      padding:10px 24px; font-size:{max(16, int(h * 0.027))}px; font-weight:600; text-align:center;
      box-shadow:0 12px 30px rgba(0,0,0,0.45);
    }}
    </style></head><body>
      <div class="stage">
        <div class="dot-grid"></div>
        <div class="top-bar"><div class="top-fill" id="topFill"></div></div>
        <div class="header">
          <div class="hdr-left"><h1>{html.escape(title)}</h1>{f'<p>{html.escape(subtitle)}</p>' if subtitle else ''}</div>
          <div class="hdr-pill">{html.escape(badge)}</div>
        </div>
        <div class="flow-wrap">
          <svg class="flow-svg" viewBox="0 0 {svg_w} {svg_h}">{edges_svg}</svg>
          {nodes_html}
          <svg class="flow-svg" style="z-index:12;pointer-events:none;" viewBox="0 0 {svg_w} {svg_h}">{labels_svg}</svg>
        </div>
        {side_html}
        {cap_html}
      </div>
      <script>
        const SPEC = {spec_json};
        const paths = {{}};
        SPEC.edges.forEach(e => {{
          const el = document.getElementById('fg-' + e.id);
          if (el) {{
            const len = el.getTotalLength();
            paths[e.id] = {{ el, len, pt: document.getElementById('pt-' + e.id), lb: document.getElementById('lb-' + e.id) }};
            el.style.strokeDasharray = len;
            el.style.strokeDashoffset = len;
          }}
        }});

        function clamp(v, a, b) {{ return Math.max(a, Math.min(b, v)); }}

        window.renderAt = function(t) {{
          const dur = SPEC.duration;
          const p = clamp(t / dur, 0, 1);
          document.getElementById('topFill').style.width = (p * 100).toFixed(2) + '%';

          // Reserve final 18% of clip with full graph illuminated and loop packet cycling
          const n = Math.max(1, SPEC.nodeCount);
          const span = dur * 0.80;
          const beat = span / n;
          const activeIdx = Math.min(n - 1, Math.floor(t / Math.max(0.01, beat)));
          const allDone = t >= span;

          let hlLines = [];
          let termMax = 0;

          SPEC.nodes.forEach((meta, i) => {{
            const el = document.getElementById('node-' + i);
            if (!el) return;
            el.classList.remove('active', 'done');
            if (allDone || i < activeIdx) {{
              el.classList.add('done');
              if (meta.terminalUpTo && meta.terminalUpTo > termMax) termMax = meta.terminalUpTo;
            }} else if (i === activeIdx) {{
              el.classList.add('active');
              hlLines = meta.activeLines || [];
              if (meta.terminalUpTo && meta.terminalUpTo > termMax) termMax = meta.terminalUpTo;
            }}
          }});

          document.querySelectorAll('.code-line').forEach(lineEl => {{
            const ln = Number(lineEl.getAttribute('data-line'));
            lineEl.classList.toggle('hl', hlLines.includes(ln));
          }});

          document.querySelectorAll('.tl').forEach(tEl => {{
            const idx = Number(tEl.getAttribute('data-tidx'));
            tEl.classList.toggle('show', allDone || idx <= termMax);
          }});

          SPEC.edges.forEach(e => {{
            const rec = paths[e.id];
            if (!rec) return;
            if (e.loop) {{
              // Loop arc lights up smoothly with continuously cycling photon packet
              const lp = clamp((t - span * 0.45) / (dur * 0.22), 0, 1);
              rec.el.style.strokeDashoffset = (rec.len * (1 - lp)).toFixed(1);
              if (rec.lb) rec.lb.style.opacity = lp > 0.25 ? '1' : '0';
              if (rec.pt) {{
                if (lp >= 0.98) {{
                  const cyc = ((t * 0.72) % 1);
                  const pos = rec.el.getPointAtLength(rec.len * cyc);
                  rec.pt.setAttribute('cx', pos.x.toFixed(1));
                  rec.pt.setAttribute('cy', pos.y.toFixed(1));
                  rec.pt.style.opacity = '1';
                }} else {{
                  rec.pt.style.opacity = '0';
                }}
              }}
              return;
            }}

            const startT = Math.max(0, (e.toIndex - 0.55) * beat);
            const drawP = clamp((t - startT) / Math.max(0.25, beat * 0.55), 0, 1);
            rec.el.style.strokeDashoffset = (rec.len * (1 - drawP)).toFixed(1);
            if (rec.lb) rec.lb.style.opacity = drawP > 0.5 ? '1' : '0';
            if (rec.pt) {{
              if (drawP > 0.02 && drawP < 1.0) {{
                const pos = rec.el.getPointAtLength(rec.len * drawP);
                rec.pt.setAttribute('cx', pos.x.toFixed(1));
                rec.pt.setAttribute('cy', pos.y.toFixed(1));
                rec.pt.style.opacity = '1';
              }} else if (allDone) {{
                const cyc = ((t * 0.55 + e.toIndex * 0.27) % 1);
                const pos = rec.el.getPointAtLength(rec.len * cyc);
                rec.pt.setAttribute('cx', pos.x.toFixed(1));
                rec.pt.setAttribute('cy', pos.y.toFixed(1));
                rec.pt.style.opacity = '0.9';
              }} else {{
                rec.pt.style.opacity = '0';
              }}
            }}
          }});
        }};
        window.renderAt(0);
      </script>
    </body></html>"""


def render_flowgraph_stills(page: Any, markup: str, duration: float, out_still_png: Path, mid_png: Path | None = None) -> None:
    page.set_content(markup, wait_until="load")
    if mid_png is not None:
        page.evaluate(f"window.renderAt({duration * 0.45:.3f})")
        page.wait_for_timeout(120)
        page.screenshot(path=str(mid_png))
    page.evaluate(f"window.renderAt({duration * 0.94:.3f})")
    page.wait_for_timeout(120)
    page.screenshot(path=str(out_still_png))


def render_flowgraph_mp4(
    page: Any,
    ff: str,
    markup: str,
    duration: float,
    audio_path: Path | None,
    w: int,
    h: int,
    fps: int,
    sample_rate: int,
    out_mp4: Path,
) -> Path:
    """Render true frame-by-frame animated flowgraph video piped directly to ffmpeg."""
    page.set_content(markup, wait_until="load")
    total_frames = max(1, int(math.ceil(duration * fps)))
    cmd = [
        ff, "-y", "-loglevel", "error",
        "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
    ]
    if audio_path and audio_path.is_file():
        cmd += ["-i", str(audio_path), "-shortest"]
    else:
        cmd += ["-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate={sample_rate}", "-t", f"{duration:.3f}"]

    cmd += [
        "-vf", f"scale={w}:{h},format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(fps),
        "-c:a", "aac", "-b:a", "160k", "-ar", str(sample_rate), "-ac", "2",
        "-movflags", "+faststart", str(out_mp4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(total_frames):
            t = i / fps
            page.evaluate(f"window.renderAt({t:.4f})")
            proc.stdin.write(page.screenshot(type="jpeg", quality=92))
    finally:
        proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed while rendering animated flowgraph -> {out_mp4}")
    return out_mp4
