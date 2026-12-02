from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "SKILL.md"
RUNNER = Path(__file__).resolve().parent / "scheduled_run.ps1"


def test_step_3_is_claude_first_with_the_checker():
    # Owner 2026-11-28: Gemini passed 0 of 2 replays (docs/superpowers/specs/2026-11-28-phase5-replay.md).
    text = SKILL.read_text(encoding="utf-8")
    assert "checked_check.py <run>" in text and "courses.json" in text and "WebFetch" in text
    assert "gemini_check.py" in text and "optional" in text and "never in a scheduled run" in text


def test_scheduled_run_may_call_the_checker_but_not_gemini():
    names = next(line for line in RUNNER.read_text(encoding="utf-8").splitlines() if line.strip().startswith("$names"))
    assert "'checked_check.py'" in names and "gemini_check.py" not in names


def test_editorial_asks_for_what_the_checker_needs():
    text = (SKILL.parent / "references" / "editorial.md").read_text(encoding="utf-8")
    assert "`published`" in text and "starts with the" in text and "outlet name exactly as in `outlets`" in text


def test_editorial_states_link_order_and_exact_quotes():
    text = (SKILL.parent / "references" / "editorial.md").read_text(encoding="utf-8")
    assert "one link per outlet, in the same order" in text and "never a Google News link" in text
    assert "word for word" in text and "fetch the page once more" in text


def test_scenes_come_only_from_spare_credits_and_the_scheduled_run_may_make_them():
    # Owner 2026-11-30: "Only from spare credits"; the credits gate decides, a planned Reel never goes short.
    skill = " ".join(SKILL.read_text(encoding="utf-8").split())
    assert "5b. **Scenes, only from spare credits" in skill and "runs.py credits <N> --scenes 2" in skill
    assert "Exit 1 → skip this step" in skill
    assert "'scenes.py'" in RUNNER.read_text(encoding="utf-8")


def _runner_prompt():
    return next(line for line in RUNNER.read_text(encoding="utf-8").splitlines() if line.strip().startswith("$fullPrompt"))


def test_scheduled_prompt_keeps_each_bash_call_one_plain_script():
    # 2 Dec 2026 run: "cd ... && S=...; python $S/runs.py credits 459; echo ... >> $R/run.log; python $S/collect.py"
    # matched no allow rule, dontAsk denied it, and Sonnet stopped as if Bash were off. 27 and 30 Nov had the same
    # denials and only got through because the model happened to retry with the plain command.
    prompt = _runner_prompt()
    assert "one script per Bash call" in prompt
    assert "no cd" in prompt and "no variables" in prompt and "no echo or redirects" in prompt
    assert "Write and Edit tools" in prompt


def test_scheduled_prompt_says_a_denial_means_retry_plain_not_stop():
    prompt = _runner_prompt()
    assert "not that Bash is off" in prompt and "send it again as that one plain command" in prompt


def test_runner_allowlist_has_no_write_rule():
    # Claude Code ignores Write(path) in --allowedTools (only Edit(path) rules cover file writes) and warned about it
    # at the top of every run log; the Edit rule is the one that lets the run write its files.
    runner = RUNNER.read_text(encoding="utf-8")
    assert "'Write(" not in runner and "'Edit(~/.nerdit-social/trend-reels/**)'" in runner


def test_skill_writes_run_log_with_write_and_edit_and_keeps_bash_plain():
    skill = " ".join(SKILL.read_text(encoding="utf-8").split())
    assert "with the Write and Edit tools, never `echo >>` in Bash" in skill
    assert "one script per Bash call" in skill and "send it again as the plain command" in skill
