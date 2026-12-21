"""Record real browser/web software walkthrough steps with smooth cursor guidance.

Drives a live Playwright Chromium window using each step's `webAction` specification:
  {"type": "goto", "url": "https://..."}
  {"type": "click", "selector": "..."}
  {"type": "fill", "selector": "...", "value": "..."}
  {"type": "select", "selector": "...", "value": "..."}
  {"type": "press", "key": "Enter"}
  {"type": "hover", "selector": "..."}
  {"type": "scroll", "y": 400}
  {"type": "wait", "ms": 800}
  {"type": "assertText", "text": "..."}

Never fabricates UI elements — fails immediately if a selector or assertion does not exist
on the real page.

Usage:
  python record_web.py --dir <workdir> [--headed] [--video] [--update-plan]
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import walkthrough as wt  # noqa: E402

CURSOR_INIT_JS = r"""
(() => {
  if (document.getElementById('nerdit-wt-cursor')) return;
  const cur = document.createElement('div');
  cur.id = 'nerdit-wt-cursor';
  cur.style.cssText = [
    'position:fixed', 'left:24px', 'top:24px', 'width:22px', 'height:22px',
    'border-radius:50%', 'pointer-events:none', 'z-index:2147483647',
    'background:rgba(13,148,136,0.28)', 'border:2.5px solid #0D9488',
    'box-shadow:0 0 0 4px rgba(13,148,136,0.16)',
    'transform:translate(-50%,-50%)', 'transition:left 0.38s cubic-bezier(.22,1,.36,1), top 0.38s cubic-bezier(.22,1,.36,1), transform 0.12s ease'
  ].join(';');
  document.documentElement.appendChild(cur);

  window.__nerditMoveCursor = (x, y) => {
    cur.style.left = `${x}px`;
    cur.style.top = `${y}px`;
  };
  window.__nerditPulseCursor = () => {
    cur.style.transform = 'translate(-50%,-50%) scale(1.55)';
    setTimeout(() => { cur.style.transform = 'translate(-50%,-50%) scale(1)'; }, 180);
  };
  window.__nerditHighlightRect = (rect) => {
    let box = document.getElementById('nerdit-wt-hl');
    if (!rect) { if (box) box.remove(); return; }
    if (!box) {
      box = document.createElement('div');
      box.id = 'nerdit-wt-hl';
      box.style.cssText = [
        'position:fixed', 'pointer-events:none', 'z-index:2147483646',
        'border:3px solid #14B8A6', 'border-radius:8px',
        'box-shadow:0 0 0 4px rgba(20,184,166,0.22)'
      ].join(';');
      document.documentElement.appendChild(box);
    }
    box.style.left = `${rect.x - 4}px`;
    box.style.top = `${rect.y - 4}px`;
    box.style.width = `${rect.width + 8}px`;
    box.style.height = `${rect.height + 8}px`;
  };
})();
"""


def find_chromium() -> str | None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        if Path(p.chromium.executable_path).is_file():
            return None
    root = Path(
        os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        or Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    )
    found = sorted(
        glob.glob(str(root / "chromium-*" / "chrome-win*" / "chrome.exe"))
        + glob.glob(str(root / "chromium-*" / "chrome-linux*" / "chrome"))
    )
    if not found:
        raise SystemExit("ERROR: no Chromium found — run `python -m playwright install chromium`")
    return found[-1]


def _highlight_and_move(page: Any, locator: Any) -> None:
    box = locator.bounding_box()
    if not box:
        return
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.evaluate(CURSOR_INIT_JS)
    page.evaluate("(rect) => window.__nerditHighlightRect(rect)", box)
    page.evaluate("([x, y]) => window.__nerditMoveCursor(x, y)", [cx, cy])
    page.wait_for_timeout(420)


def _run_web_action(page: Any, action: dict[str, Any]) -> None:
    kind = action.get("type")
    timeout = int(action.get("timeoutMs", 15000))
    if kind == "goto":
        page.goto(action["url"], wait_until="networkidle", timeout=timeout)
        page.evaluate(CURSOR_INIT_JS)
    elif kind == "click":
        loc = page.locator(action["selector"]).first
        loc.wait_for(state="visible", timeout=timeout)
        loc.scroll_into_view_if_needed()
        _highlight_and_move(page, loc)
        page.evaluate("() => window.__nerditPulseCursor()")
        loc.click(timeout=timeout)
        page.wait_for_timeout(350)
    elif kind == "hover":
        loc = page.locator(action["selector"]).first
        loc.wait_for(state="visible", timeout=timeout)
        loc.scroll_into_view_if_needed()
        _highlight_and_move(page, loc)
        loc.hover(timeout=timeout)
        page.wait_for_timeout(250)
    elif kind == "fill":
        loc = page.locator(action["selector"]).first
        loc.wait_for(state="visible", timeout=timeout)
        loc.scroll_into_view_if_needed()
        _highlight_and_move(page, loc)
        loc.fill(str(action.get("value", "")), timeout=timeout)
        page.wait_for_timeout(250)
    elif kind == "select":
        loc = page.locator(action["selector"]).first
        loc.wait_for(state="visible", timeout=timeout)
        _highlight_and_move(page, loc)
        loc.select_option(str(action.get("value", "")), timeout=timeout)
        page.wait_for_timeout(250)
    elif kind == "press":
        page.keyboard.press(action["key"])
        page.wait_for_timeout(250)
    elif kind == "scroll":
        page.mouse.wheel(0, int(action.get("y", 400)))
        page.wait_for_timeout(450)
    elif kind == "wait":
        page.wait_for_timeout(int(action.get("ms", 800)))
    elif kind == "assertText":
        needle = str(action["text"])
        page.get_by_text(needle).first.wait_for(state="visible", timeout=timeout)
    else:
        raise ValueError(f"Unsupported webAction type: {kind!r}")


def record_steps(work_dir: Path, headed: bool = False, save_video: bool = False, update_plan: bool = False) -> None:
    plan_path = work_dir / "walkthrough.json"
    if not plan_path.is_file():
        raise SystemExit(f"ERROR: missing {plan_path}")
    plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
    settings = plan.get("settings") or {}
    w, h = int(settings.get("width", 1280)), int(settings.get("height", 720))

    targets: list[tuple[dict[str, Any], str]] = []
    for step in plan.get("demonstration") or []:
        if isinstance(step.get("webAction"), dict):
            targets.append((step, step["id"]))
    ver = plan.get("verification")
    if isinstance(ver, dict) and isinstance(ver.get("webAction"), dict):
        targets.append((ver, "verification"))
    if not targets:
        raise SystemExit("ERROR: no steps contain a 'webAction' object to record")

    rec_dir = work_dir / "recordings"
    rec_dir.mkdir(parents=True, exist_ok=True)

    from playwright.sync_api import sync_playwright

    exe = find_chromium()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not headed, executable_path=exe) if exe else p.chromium.launch(headless=not headed)
        ctx_kwargs: dict[str, Any] = {"viewport": {"width": w, "height": h}}
        if save_video:
            ctx_kwargs["record_video_dir"] = str(rec_dir)
            ctx_kwargs["record_video_size"] = {"width": w, "height": h}
        context = browser.new_context(**ctx_kwargs)
        page = context.new_page()
        for step, sid in targets:
            action = step["webAction"]
            print(f"RUN: {sid} ({action.get('type')})")
            _run_web_action(page, action)
            shot = rec_dir / f"{sid}.png"
            page.screenshot(path=str(shot))
            if update_plan:
                step.setdefault("media", {})["screenshot"] = f"recordings/{shot.name}"
                step["verifiedUi"] = True
            print(f"OK: saved {shot.name}")
        video_obj = page.video
        context.close()
        if video_obj and save_video:
            target_video = rec_dir / "web-session.webm"
            Path(video_obj.path()).replace(target_video)
            print(f"OK: saved session video -> {target_video}")
        browser.close()

    if update_plan:
        plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"OK: updated media paths & verifiedUi in {plan_path}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Capture real browser walkthrough screenshots/video with smooth cursor")
    p.add_argument("--dir", required=True)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--video", action="store_true")
    p.add_argument("--update-plan", action="store_true")
    args = p.parse_args(argv)
    record_steps(Path(args.dir).resolve(), headed=args.headed, save_video=args.video, update_plan=args.update_plan)
    return 0


if __name__ == "__main__":
    sys.exit(main())
