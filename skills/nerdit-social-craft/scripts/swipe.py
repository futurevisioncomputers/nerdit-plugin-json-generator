"""Monthly YouTube Shorts swipe file (phase 6, owner 2026-11-30): which hook shapes work in our topics right now.

Idea from github.com/Jakeschincariol/instagram-agent-skill (MIT), skills/ig-viral: rank by outlier multiple, not raw
views. A Short's outlier multiple = its views over the median views of its channel's last 12 Shorts, so a small
channel's breakout counts as much as a big channel's normal day. Each row names its channel and the hook formula
(hookscore.classify on the title). Copy the shape, never the words.

YouTube Data API v3 with the owner's own API key (Google Cloud console, key limited to YouTube Data API v3), saved in
~/.nerdit-social/youtube-api-key.txt and sent as a header, never in the URL. Free quota: 10,000 units a day; a run
uses about 100 per topic plus 3 per channel (about 500). Runs on this PC only.

CLI: swipe.py [--topics "AI jobs India,Excel tips,Python for beginners,data analytics career"] [--max 30]
     writes ~/.nerdit-social/swipe.md
"""
import json
import os
import re
import statistics
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hookscore import classify
from textio import say

API = "https://www.googleapis.com/youtube/v3/"
TOPICS = ("AI jobs India", "Excel tips", "Python for beginners", "data analytics career")
SHORT_MAX = 180          # YouTube Shorts run up to 3 minutes
CHANNEL_SHORTS = 12
DAYS = 90


def home() -> Path:
    return Path(os.environ.get("NERDIT_SOCIAL_HOME") or Path.home() / ".nerdit-social")


def read_key(path: Path | None = None) -> str | None:
    path = Path(path) if path else home() / "youtube-api-key.txt"
    key = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    return key or None


def api(key: str):
    """fetch(endpoint, params) -> JSON, with the key in the X-goog-api-key header."""
    def fetch(endpoint: str, params: dict) -> dict:
        req = urllib.request.Request(API + endpoint + "?" + urllib.parse.urlencode(params),
                                     headers={"X-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    return fetch


def seconds(iso: str) -> int:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    d, h, mi, s = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def _videos(fetch, ids: list[str]) -> list[dict]:
    out = []
    for i in range(0, len(ids), 50):
        out += fetch("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[i:i + 50])}).get("items") or []
    return out


def channel_median(fetch, channel: str) -> float:
    """Median views of the channel's last 12 Shorts (3 quota units)."""
    ch = fetch("channels", {"part": "contentDetails", "id": channel}).get("items") or []
    if not ch:
        return 0.0
    uploads = ch[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = fetch("playlistItems", {"part": "contentDetails", "playlistId": uploads, "maxResults": 50}).get("items") or []
    vids = _videos(fetch, [it["contentDetails"]["videoId"] for it in items])
    views = [int(v["statistics"].get("viewCount") or 0) for v in vids
             if 0 < seconds(v["contentDetails"].get("duration")) <= SHORT_MAX][:CHANNEL_SHORTS]
    return float(statistics.median(views)) if views else 0.0


def collect(topics, fetch, limit: int = 30, per_topic: int = 15) -> list[dict]:
    since = (datetime.now(timezone.utc) - timedelta(days=DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    ids = []
    for topic in topics:
        found = fetch("search", {"part": "id", "q": topic, "type": "video", "videoDuration": "short", "order": "viewCount",
                                 "publishedAfter": since, "relevanceLanguage": "en", "maxResults": per_topic})
        ids += [it["id"]["videoId"] for it in found.get("items") or [] if it["id"]["videoId"] not in ids]
    rows, medians = [], {}
    for v in _videos(fetch, ids):
        if not 0 < seconds(v["contentDetails"].get("duration")) <= SHORT_MAX:
            continue
        channel = v["snippet"]["channelId"]
        if channel not in medians:
            medians[channel] = channel_median(fetch, channel)
        views = int(v["statistics"].get("viewCount") or 0)
        median = medians[channel]
        title = v["snippet"]["title"]
        rows.append({"id": v["id"], "title": title, "channel": v["snippet"]["channelTitle"], "views": views,
                     "outlier": round(views / median, 1) if median else 0.0, "formula": classify(title)})
    return sorted(rows, key=lambda r: r["outlier"], reverse=True)[:limit]


def write_md(rows: list[dict], path: Path | None = None) -> Path:
    path = Path(path) if path else home() / "swipe.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# YouTube Shorts swipe file", "", f"Made {datetime.now():%d %b %Y}. Outlier = views over the channel's "
             f"median of its last {CHANNEL_SHORTS} Shorts. Copy the shape, never the words; credit nobody's content as "
             "ours.", "", "| Outlier | Views | Formula | Title | Channel | Link |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['outlier']:.1f}x | {r['views']:,} | {r['formula']} | {r['title'].replace('|', '/')} | "
                     f"{r['channel']} | https://www.youtube.com/shorts/{r['id']} |")
    formulas = {}
    for r in rows:
        formulas.setdefault(r["formula"], []).append(r["outlier"])
    lines += ["", "## Formulas that break out", "", "| Formula | Shorts | Mean outlier |", "|---|---|---|"]
    for name, values in sorted(formulas.items(), key=lambda kv: -statistics.mean(kv[1])):
        lines.append(f"| {name} | {len(values)} | {statistics.mean(values):.1f}x |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str]) -> int:
    key = read_key()
    if not key:
        say(f"no YouTube API key in {home() / 'youtube-api-key.txt'}: the owner makes one in the Google Cloud console "
            "(APIs & Services > Credentials > Create credentials > API key, restricted to YouTube Data API v3)")
        return 1
    topics = argv[argv.index("--topics") + 1].split(",") if "--topics" in argv else list(TOPICS)
    limit = int(argv[argv.index("--max") + 1]) if "--max" in argv else 30
    rows = collect([t.strip() for t in topics if t.strip()], api(key), limit=limit)
    say(f"wrote {write_md(rows)} ({len(rows)} Shorts)")
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
