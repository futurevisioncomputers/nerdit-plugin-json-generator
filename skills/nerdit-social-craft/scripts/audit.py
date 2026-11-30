"""Own-post audit (phase 6, owner 2026-11-30): which of our posts worked, and which hook formula they used.

Raw views mislead (a Reel always beats a carousel), so each post is ranked by its outlier multiple: its views over
the median views of our posts of the same format. Shares per 100 views come next. The hook comes from the pack's
pack-plan.json (rows carry packId and itemId); a post made outside a pack (a Trend Reel) uses its title.

Input: the JSON that the nerdit MCP tool `social_post_stats` returns (days 60), saved to a file by the conductor.
Output: ~/.nerdit-social/audit.md (top 5 and bottom 5 with hook and formula, and the formulas' averages).

CLI: audit.py <stats.json> <folder>...    folders that hold course work dirs (their social-pack/*/pack-plan.json)
"""
import json
import os
import statistics
import sys
from pathlib import Path

from hookscore import classify
from textio import say


def pack_hooks(roots: list[Path]) -> dict[tuple[str, str], str]:
    """(packId, itemId) -> the hook shown on screen (a Reel's hook, a carousel's cover hook)."""
    out = {}
    for root in roots:
        for plan_path in Path(root).glob("**/social-pack/*/pack-plan.json"):
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            for item in plan.get("items") or []:
                cover = next((s.get("hook") for s in item.get("slides") or [] if s.get("kind") == "cover"), None)
                hook = item.get("hook") or cover
                if hook:
                    out[(plan.get("packId"), item["id"])] = hook
    return out


def with_hooks(stats: dict, hooks: dict) -> list[dict]:
    """Rows that have numbers, each with its hook and formula (rows without insights are left out)."""
    rows = []
    for r in stats.get("rows") or []:
        m = r.get("metrics")
        if not m:
            continue
        hook = hooks.get((r.get("packId"), r.get("itemId"))) or r.get("title") or ""
        rows.append({"hook": hook, "formula": classify(hook), "format": r.get("format") or "post",
                     "platform": r.get("platform"), "date": r.get("postedAt"), "item": r.get("itemId"),
                     "views": int(m.get("views") or 0), "shares": int(m.get("shares") or 0), "saved": int(m.get("saved") or 0)})
    return rows


def rank(rows: list[dict]) -> list[dict]:
    """Best first: outlier multiple (views over the format's median), then shares per 100 views."""
    medians = {f: statistics.median([r["views"] for r in rows if r["format"] == f]) for f in {r["format"] for r in rows}}
    for r in rows:
        median = max(medians[r["format"]], 1)       # a format nobody watched yet: 1 view is the yardstick
        r["outlier"] = round(r["views"] / median, 1)
        r["shares_per_100"] = round(100 * r["shares"] / r["views"], 1) if r["views"] else 0.0
    return sorted(rows, key=lambda r: (r["outlier"], r["shares_per_100"]), reverse=True)


def _table(rows: list[dict]) -> list[str]:
    lines = ["| Outlier | Views | Shares/100 | Format | Formula | Hook |", "|---|---|---|---|---|---|"]
    return lines + [f"| {r['outlier']:.1f}x | {r['views']} | {r['shares_per_100']} | {r['format']} | {r['formula']} | "
                    f"{r['hook'].replace('|', '/')} |" for r in rows]


def report(rows: list[dict]) -> str:
    formulas = {}
    for r in rows:
        formulas.setdefault(r["formula"], []).append(r["outlier"])
    lines = ["# Own-post audit", "", f"{len(rows)} posts with insights. Outlier = views over the median of our posts "
             "of the same format. Lean the next pack's hooks toward the formulas at the top.", "", "## Top 5", ""]
    lines += _table(rows[:5]) + ["", "## Bottom 5", ""] + _table(rows[-5:][::-1]) + ["", "## Formulas", "",
                                                                                      "| Formula | Posts | Mean outlier |", "|---|---|---|"]
    for name, values in sorted(formulas.items(), key=lambda kv: -statistics.mean(kv[1])):
        lines.append(f"| {name} | {len(values)} | {statistics.mean(values):.1f}x |")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        say(__doc__)
        return 2
    stats = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    rows = rank(with_hooks(stats, pack_hooks([Path(a) for a in argv[1:]])))
    if not rows:
        say("no posts with insights in the stats file")
        return 1
    home = Path(os.environ.get("NERDIT_SOCIAL_HOME") or Path.home() / ".nerdit-social")
    home.mkdir(parents=True, exist_ok=True)
    (home / "audit.md").write_text(report(rows), encoding="utf-8")
    say(f"wrote {home / 'audit.md'} ({len(rows)} posts)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
