import json
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"
RULES = SKILL.parent / "references" / "article-rules.md"
PLUGIN = Path(__file__).resolve().parents[3] / ".claude-plugin" / "plugin.json"


def test_steps_run_codex_first_then_the_checker_then_sonnet():
    full = SKILL.read_text(encoding="utf-8")
    text = full.split("## Steps", 1)[1]
    order = [text.index(s) for s in ["fetch_brief.py", "research.json", "codex_write.py", "article_check.py", "Sonnet", "make_pack.py",
                                     "Import article pack"]]
    assert order == sorted(order)
    assert "--problems" in text and "~/.nerdit-social/article-studio/" in full


def test_rules_carry_the_picture_schema_and_the_number_rule():
    text = RULES.read_text(encoding="utf-8")
    for s in ["bars | ranges | steps | compare | icons", "900", "## Sources", "word for word", "keyword"]:
        assert s in text


def test_the_plugin_description_names_the_skill():
    assert "nerdit-article-studio" in json.loads(PLUGIN.read_text(encoding="utf-8"))["description"]


def test_cloud_run_section_and_no_facts_list_in_the_steps():
    full = SKILL.read_text(encoding="utf-8")
    assert "## Cloud run (GitHub)" in full
    cloud = full.split("## Cloud run (GitHub)", 1)[1]
    for s in ["--scheduled", "exit 2", "exit 3", "exit 5", "import_pack.py", "writer_report.py", "research.json"]:
        assert s in cloud
    assert "facts list" not in full.split("## Steps", 1)[1].split("## Cloud run (GitHub)", 1)[0]
    for kind in ["how-to guide", "beginner explainer", "course spotlight", "salary and skills guide", "career roadmap"]:
        assert kind in full
