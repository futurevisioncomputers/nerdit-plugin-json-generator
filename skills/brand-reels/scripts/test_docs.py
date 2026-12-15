import json
import re
from pathlib import Path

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
