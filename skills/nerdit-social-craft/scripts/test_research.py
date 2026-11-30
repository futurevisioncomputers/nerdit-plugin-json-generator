"""Phase 6 research (owner 2026-11-30): the own-post audit and the YouTube Shorts swipe file."""
import json

import audit
import swipe
from hookscore import NO_FORMULA, classify


def test_classify_names_the_hook_formula_or_none():
    assert classify("Stop installing packages globally.") == "Negative Command"
    assert classify("Nobody tells you this about Excel jobs") == "Nobody Tells You"
    assert classify("Create a Route for Every HTTP Method") == NO_FORMULA


def _row(item, views, shares=0, fmt="reel", pack="p1"):
    return {"title": f"title {item}", "format": fmt, "packId": pack, "itemId": item, "platform": "instagram",
            "postedAt": "2026-11-20", "metrics": {"views": views, "reach": views, "shares": shares, "saved": 0}}


def test_audit_ranks_by_outlier_against_the_same_formats_median_and_uses_the_pack_hooks(tmp_path):
    pack = tmp_path / "course" / "social-pack" / "p1"
    pack.mkdir(parents=True)
    plan = {"packId": "p1", "items": [
        {"id": "d01-reel", "format": "reel", "hook": "Stop installing packages globally."},
        {"id": "d02-reel", "format": "reel", "hook": "Nobody tells you this about venvs"},
        {"id": "d03-reel", "format": "reel", "hook": "Create a project folder"},
        {"id": "d01-carousel", "format": "carousel", "slides": [{"kind": "cover", "hook": "Three venv mistakes"}]}]}
    (pack / "pack-plan.json").write_text(json.dumps(plan), encoding="utf-8")
    stats = {"rows": [_row("d01-reel", 120, shares=3), _row("d02-reel", 20), _row("d03-reel", 40),
                      _row("d01-carousel", 2, fmt="carousel"),
                      {"title": "Trend: AI hiring", "platform": "instagram", "postedAt": "2026-11-30", "metrics": None,
                       "error": "Not enough viewers"}]}
    rows = audit.rank(audit.with_hooks(stats, audit.pack_hooks([tmp_path])))
    assert [r["hook"] for r in rows][:3] == ["Stop installing packages globally.", "Create a project folder",
                                            "Three venv mistakes"]
    top = rows[0]
    assert top["outlier"] == 3.0 and top["formula"] == "Negative Command" and top["shares_per_100"] == 2.5
    md = audit.report(rows)
    assert "Negative Command" in md and "| 3.0x |" in md and "Not enough viewers" not in md


def test_audit_uses_the_title_when_no_pack_item_matches():
    rows = audit.rank(audit.with_hooks({"rows": [_row("x", 10, pack=None)]}, {}))
    assert rows[0]["hook"] == "title x"


class FakeYouTube:
    """search.list, videos.list, channels.list and playlistItems.list answers for two channels."""
    def __init__(self):
        self.calls = []

    def __call__(self, endpoint, params):
        self.calls.append(endpoint)
        if endpoint == "search":
            return {"items": [{"id": {"videoId": "v1"}}, {"id": {"videoId": "v2"}}]}
        if endpoint == "videos":
            ids = params["id"].split(",")
            table = {"v1": ("c1", "Stop learning Excel the slow way", 90000, "PT45S"),
                     "v2": ("c2", "Python lists in 30 seconds", 9000, "PT30S"),
                     "u1": ("c1", "a", 10000, "PT40S"), "u2": ("c1", "b", 20000, "PT50S"), "u3": ("c1", "long", 1, "PT20M"),
                     "w1": ("c2", "c", 9000, "PT20S"), "w2": ("c2", "d", 9000, "PT25S")}
            return {"items": [{"id": i, "snippet": {"channelId": table[i][0], "channelTitle": table[i][0].upper(),
                                                    "title": table[i][1]},
                               "statistics": {"viewCount": str(table[i][2])},
                               "contentDetails": {"duration": table[i][3]}} for i in ids if i in table]}
        if endpoint == "channels":
            return {"items": [{"id": params["id"], "contentDetails": {"relatedPlaylists": {"uploads": "UU" + params["id"]}}}]}
        if endpoint == "playlistItems":
            ids = {"UUc1": ["v1", "u1", "u2", "u3"], "UUc2": ["v2", "w1", "w2"]}[params["playlistId"]]
            return {"items": [{"contentDetails": {"videoId": i}} for i in ids]}
        raise AssertionError(endpoint)


def test_swipe_ranks_shorts_by_views_over_the_channels_median(tmp_path):
    fake = FakeYouTube()
    rows = swipe.collect(["Excel"], fake, limit=30)
    assert [r["id"] for r in rows] == ["v1", "v2"]
    assert rows[0]["outlier"] == 4.5          # 90,000 over the median of its 3 Shorts (10k, 20k, 90k) = 20,000
    assert rows[0]["formula"] == "Negative Command" and rows[0]["channel"] == "C1"
    assert rows[1]["outlier"] == 1.0
    md = swipe.write_md(rows, tmp_path / "swipe.md")
    text = md.read_text(encoding="utf-8")
    assert "Copy the shape, never the words" in text and "| 4.5x |" in text and "youtube.com/shorts/v1" in text


def test_swipe_reads_the_key_from_the_owners_file_and_sends_it_as_a_header(tmp_path, monkeypatch):
    key = tmp_path / "youtube-api-key.txt"
    assert swipe.read_key(key) is None
    key.write_text("  AIzaTEST  \n", encoding="utf-8")
    assert swipe.read_key(key) == "AIzaTEST"
    seen = {}

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"items": []}'

    def fake_open(req, timeout):
        seen["url"], seen["key"] = req.full_url, req.get_header("X-goog-api-key")
        return Resp()

    monkeypatch.setattr(swipe.urllib.request, "urlopen", fake_open)
    assert swipe.api("AIzaTEST")("search", {"q": "Excel"}) == {"items": []}
    assert seen["key"] == "AIzaTEST" and "AIzaTEST" not in seen["url"]


def test_a_format_with_a_zero_median_still_ranks_its_posts():
    rows = audit.rank(audit.with_hooks({"rows": [_row("a", 2, fmt="carousel"), _row("b", 0, fmt="carousel"),
                                                 _row("c", 0, fmt="carousel")]}, {}))
    assert [r["outlier"] for r in rows] == [2.0, 0.0, 0.0]
