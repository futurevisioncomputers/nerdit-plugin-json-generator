import json

import article_check
from article_check import main, problems
from fixtures import BRIEF, RESEARCH, article, brief


def rules(found):
    return [p.split(":")[0] for p in found]


def test_the_fixture_passes():
    assert problems(article(), BRIEF, RESEARCH) == []


def test_a_short_draft_fails_on_words():
    a = article(markdown=article()["markdown"][:3000])
    assert "words" in rules(problems(a, BRIEF, RESEARCH))


def test_an_h1_fails():
    a = article(markdown="# Big title\n\n" + article()["markdown"])
    assert "h1" in rules(problems(a, BRIEF, RESEARCH))


def test_too_few_h2_fails():
    a = article(markdown=article()["markdown"].replace("## Where the jobs are", "Where the jobs are"))
    a["markdown"] = a["markdown"].replace("## How to prepare", "How to prepare")
    assert "h2" in rules(problems(a, BRIEF, RESEARCH))


def test_a_missing_course_link_fails():
    md = article()["markdown"].replace(BRIEF["course"]["url"], "https://nerdit.in/courses")
    assert "links" in rules(problems(article(markdown=md), BRIEF, RESEARCH))


def test_title_needs_the_keyword_and_length():
    found = problems(article(title="Excel pay in India: a short guide for every fresher"), BRIEF, RESEARCH)
    assert any(p.startswith("title") and "keyword" in p for p in found)
    assert "title" in rules(problems(article(title="Advanced Microsoft Excel"), BRIEF, RESEARCH))


def test_description_length():
    assert "description" in rules(problems(article(description="Too short."), BRIEF, RESEARCH))


def test_keyword_in_the_first_100_words():
    md = article()["markdown"].replace("Advanced Microsoft Excel skills still", "Spreadsheet skills still", 1)
    assert "keyword" in rules(problems(article(markdown=md), brief(), RESEARCH))


def test_tags_count():
    assert "tags" in rules(problems(article(tags=["Excel", "Pay"]), BRIEF, RESEARCH))


def test_stock_words_and_dashes_fail():
    md = article()["markdown"].replace("This guide shows", "This guide — a game-changer — shows")
    assert "slop" in rules(problems(article(markdown=md), BRIEF, RESEARCH))


def test_a_salary_figure_not_in_any_quote_fails_and_names_it():
    md = article()["markdown"].replace("earn ₹3.5 lakh a year", "earn ₹7 lakh a year")
    found = problems(article(markdown=md), BRIEF, RESEARCH)
    assert any(p.startswith("fact") and "7 lakh" in p for p in found)


def test_an_older_brief_with_a_facts_list_still_backs_a_figure():
    md = article()["markdown"] + "\n\nReporting analysts start at ₹2–5 lakh per year."
    assert any(p.startswith("fact") for p in problems(article(markdown=md), BRIEF, RESEARCH))
    assert problems(article(markdown=md), brief(facts=["Reporting analyst: ₹2–5 lakh per year"]), RESEARCH) == []


def test_money_figures_need_a_sources_section_with_two_outside_links():
    md = article()["markdown"].split("## Sources")[0] + "## More reading\n\nSee the [course](https://nerdit.in/courses)."
    assert "sources" in rules(problems(article(markdown=md), BRIEF, RESEARCH))


def test_a_picture_label_not_in_the_text_fails():
    a = article()
    a["pictures"][1]["steps"] = ["Power Query", "Power Pivot"]
    found = problems(a, BRIEF, RESEARCH)
    assert any(p.startswith("picture 2") and "Power Pivot" in p for p in found)


def test_a_picture_number_needs_its_unit_in_the_text():
    a = article()
    a["pictures"][0]["items"][0]["high"] = 12
    assert any(p.startswith("picture 1") and "12" in p for p in problems(a, BRIEF, RESEARCH))


def test_needs_two_or_three_pictures():
    assert "pictures" in rules(problems(article(pictures=article()["pictures"][:1]), BRIEF, RESEARCH))


def test_cli_prints_problems_ascii_safe_and_exits_1(tmp_path, capsys):
    (tmp_path / "article.json").write_text(json.dumps(article(title="₹ short")), encoding="utf-8")
    (tmp_path / "brief.json").write_text(json.dumps(BRIEF), encoding="utf-8")
    (tmp_path / "research.json").write_text(json.dumps(RESEARCH), encoding="utf-8")
    code = main([str(tmp_path / "article.json"), "--brief", str(tmp_path / "brief.json"), "--research", str(tmp_path / "research.json")])
    out = capsys.readouterr().out
    assert code == 1 and out.startswith("PROBLEM title:")
    out.encode("ascii")


def test_cli_ok(tmp_path, capsys):
    (tmp_path / "article.json").write_text(json.dumps(article()), encoding="utf-8")
    (tmp_path / "brief.json").write_text(json.dumps(BRIEF), encoding="utf-8")
    (tmp_path / "research.json").write_text(json.dumps(RESEARCH), encoding="utf-8")
    code = main([str(tmp_path / "article.json"), "--brief", str(tmp_path / "brief.json"), "--research", str(tmp_path / "research.json")])
    assert code == 0 and capsys.readouterr().out.strip() == "OK"


# ---------- final review fixes (2026-11-30) ----------

def test_a_picture_with_a_number_label_is_malformed_as_on_the_server():
    a = article()
    a["pictures"][0] = {"type": "bars", "title": "Pay by role", "anchor": a["pictures"][0]["anchor"], "alt": "a", "caption": "c",
                        "items": [{"label": 4, "value": 4}, {"label": "Data analyst", "value": 9}]}
    assert any(p.startswith("picture 1") and "malformed" in p for p in problems(a, BRIEF, RESEARCH))


def test_a_quote_with_a_no_break_space_backs_the_figure():
    md = article()["markdown"].replace("earn ₹3.5 lakh a year on average when", "earn ₹50,000 a month on average when")
    research = [*RESEARCH, {"url": "https://example.org/pay", "quote": "Freshers earn ₹\u00a050,000 a month."}]
    assert not [p for p in problems(article(markdown=md), BRIEF, research) if p.startswith("fact")]


def test_an_unsourced_figure_with_a_no_break_space_in_a_caption_is_caught():
    a = article()
    a["pictures"][1]["caption"] = "Some roles pay 11\u00a0lakh."
    assert any(p.startswith("fact") and "11" in p for p in problems(a, BRIEF, RESEARCH))


def test_a_quote_without_a_url_backs_nothing_as_on_the_server():
    md = article()["markdown"].replace("earn ₹3.5 lakh a year", "earn ₹7 lakh a year")
    research = [*RESEARCH, {"quote": "Analysts earn ₹7 lakh."}]
    assert any(p.startswith("fact") and "7 lakh" in p for p in problems(article(markdown=md), BRIEF, research))


def test_only_the_first_1000_characters_of_a_quote_count():
    md = article()["markdown"].replace("earn ₹3.5 lakh a year", "earn ₹7 lakh a year")
    research = [*RESEARCH, {"url": "https://example.org/long", "quote": "x" * 1000 + " Analysts earn ₹7 lakh."}]
    assert any(p.startswith("fact") and "7 lakh" in p for p in problems(article(markdown=md), BRIEF, research))


def test_server_sources_cuts_and_filters_like_import_pack():
    rows = [{"url": "u" * 600, "quote": "q" * 1200}, {"url": "https://a"}, {"quote": "only"}, *[{"url": f"https://s{i}", "quote": "q"} for i in range(60)]]
    out = article_check.server_sources(rows)
    assert len(out[0]["url"]) == 500 and len(out[0]["quote"]) == 1000
    assert len(out) == 48   # the first 50 rows, then the two without url or quote are dropped


def test_a_draft_holding_the_mcp_token_is_refused_without_printing_it(monkeypatch):
    monkeypatch.setenv("NERDIT_MCP_TOKEN", "sekret-token-123")
    md = article()["markdown"] + "\n\nDebug: sekret-token-123"
    found = problems(article(markdown=md), BRIEF, RESEARCH)
    assert any(p.startswith("secret") for p in found)
    assert not any("sekret-token-123" in p for p in found)

# ---------- cloud writer (design 2026-12-01 §6.6): charts by kind, course kinds without research ----------
from fixtures import PAY_ANCHOR, SKILL_ANCHOR  # noqa: E402

STEPS = {"type": "steps", "title": "Skills to learn", "anchor": SKILL_ANCHOR, "steps": ["Power Query", "PivotTables", "VBA"],
         "alt": "Three skills in order", "caption": "Learn them in this order."}
ICONS = {"type": "icons", "title": "Pay by role", "anchor": PAY_ANCHOR,
         "items": [{"icon": "table", "label": "Data analyst"}, {"icon": "chart", "label": "MIS executive"}],
         "alt": "Two Excel roles", "caption": "Two roles that hire for these skills."}
RANGES = article()["pictures"][0]
HOWTO = {"courseId": "c1", "kind": "how-to guide", "category": "How-to"}
ROADMAP = {"courseId": "c1", "kind": "career roadmap", "category": "Roadmap"}


def test_a_salary_guide_needs_a_bars_or_ranges_chart():
    found = problems(article(pictures=[STEPS, ICONS]), BRIEF, RESEARCH)
    assert "pictures: a salary and skills guide needs a bars or ranges chart" in found
    assert problems(article(), BRIEF, RESEARCH) == []


def test_a_career_roadmap_needs_a_steps_picture():
    found = problems(article(pictures=[RANGES, ICONS]), brief(topic=ROADMAP), RESEARCH)
    assert "pictures: a career roadmap needs a steps picture" in found
    assert not any("career roadmap needs" in p for p in problems(article(pictures=[RANGES, STEPS]), brief(topic=ROADMAP), RESEARCH))


def test_a_course_kind_with_no_research_and_no_outside_numbers_passes():
    md = article()["markdown"].replace(PAY_ANCHOR, "Data analysts and MIS executives both use these skills every day.")
    md = md.replace("MIS executives earn ₹3.5 lakh a year on average when they start.", "MIS executives build the weekly reports.")
    icons = {**ICONS, "title": "Skills to learn", "anchor": "Data analysts and MIS executives both use these skills every day.",
             "items": [{"icon": "table", "label": "Data analysts"}, {"icon": "chart", "label": "MIS executives"}]}
    assert problems(article(markdown=md, pictures=[STEPS, icons]), brief(topic=HOWTO), []) == []
