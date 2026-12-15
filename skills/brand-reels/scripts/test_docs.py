import json
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def test_skill_md_names_only_files_that_exist():
    skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    named = set(re.findall(r"(?:scripts>?/)(\w+\.py)", skill))
    assert {"reel_check.py", "cover_check.py", "overlay.py"} <= named
    assert sorted(n for n in named if not (HERE / n).is_file()) == []
    refs = set(re.findall(r"references/([\w-]+\.(?:md|json))", skill))
    assert refs and sorted(r for r in refs if not (ROOT / "references" / r).is_file()) == []


def test_skill_md_has_frontmatter_name():
    assert (ROOT / "SKILL.md").read_text(encoding="utf-8").startswith("---\nname: brand-reels\n")


def test_third_party_notice_names_both_repos():
    notice = (ROOT / "THIRD_PARTY.md").read_text(encoding="utf-8")
    assert "Jake Schincariol" in notice and "Charlie Hills" in notice and notice.count("MIT License") == 2


def test_every_brand_has_a_reference_file():
    brands = json.loads((ROOT / "references" / "brands.json").read_text(encoding="utf-8"))["brands"]
    files = {"futurevision": "futurevision.md", "nerdit": "nerdit.md", "shaurya": "shaurya-creation.md"}
    assert set(brands) == set(files)
    assert all((ROOT / "references" / f).is_file() for f in files.values())


SERIES = ROOT.parents[2] / "brand-studio-plugin" / "brands"
FOLDERS = {"futurevision": "futurevision", "nerdit": "nerdit", "shaurya": "shaurya-creation"}


@pytest.mark.skipif(not SERIES.is_dir(), reason="brand-studio-plugin is not next to this plugin")
def test_week_matches_the_brand_studio_series():
    """series.json is the one list of weekly series; the short reference must name the same ones."""
    for folder in FOLDERS.values():
        kit = json.loads((SERIES / folder / "series.json").read_text(encoding="utf-8"))
        text = " ".join((ROOT / "references" / f"{folder}.md").read_text(encoding="utf-8").split())
        assert [s["name"] for s in kit["series"] if s["name"] not in text] == [], folder


def test_ai_tools_replace_tally():
    for name in ("futurevision.md", "nerdit.md"):
        text = (ROOT / "references" / name).read_text(encoding="utf-8")
        assert "tool's own page" in text
    assert "No Tally series" in (ROOT / "references" / "futurevision.md").read_text(encoding="utf-8")
