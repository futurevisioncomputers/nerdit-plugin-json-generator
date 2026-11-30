import json

from fixtures import BRIEF, RESEARCH, article
from make_pack import main, pack_article


def test_adds_the_schedule_block_and_the_sources():
    a = pack_article({**article(), "written_by": "codex"}, BRIEF, RESEARCH)
    assert a["schedule"] == {
        "look": "B", "kind": "salary and skills guide", "courseId": "c1", "writer": "claude",
        "preferredAt": "2026-12-02T04:30:00.000Z", "sources": RESEARCH,
    }
    assert a["slug"] == "advanced-microsoft-excel-salary-guide-for-india-pay-skills-and-roles"
    assert a["category"] == "Salary guide" and a["relatedCourseIds"] == ["c1"]
    assert a["pictures"] == article()["pictures"] and "written_by" not in a


def test_research_rows_without_a_quote_are_left_out():
    a = pack_article(article(), BRIEF, [*RESEARCH, {"url": "https://x.example"}, {"quote": "no url"}])
    assert a["schedule"]["sources"] == RESEARCH


def test_writes_article_json_into_the_pack_folder(tmp_path, capsys):
    for name, value in [("article.json", article()), ("brief.json", BRIEF), ("research.json", RESEARCH)]:
        (tmp_path / name).write_text(json.dumps(value), encoding="utf-8")
    out = tmp_path / "pack"
    code = main(["--article", str(tmp_path / "article.json"), "--brief", str(tmp_path / "brief.json"),
                 "--research", str(tmp_path / "research.json"), "--out", str(out)])
    assert code == 0
    assert json.loads((out / "article.json").read_text(encoding="utf-8"))["schedule"]["writer"] == "claude"
    assert sorted(p.name for p in out.iterdir()) == ["article.json"]


def test_sources_are_cut_like_import_pack():
    a = pack_article(article(), BRIEF, [{"url": "https://x", "quote": "q" * 1500}])
    assert len(a["schedule"]["sources"][0]["quote"]) == 1000

