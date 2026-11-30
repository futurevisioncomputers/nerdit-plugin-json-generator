import json

from scene_check import RULES, main, scene_errors

GOOD = ("Cinematic 16:9 video, slow push-in on a bright white study desk by a window: an open notebook with "
        "hand-drawn curves, a laptop with a soft lilac abstract gradient, a cup of tea, morning daylight. " + RULES)


def test_a_good_opener_prompt_passes():
    assert scene_errors(GOOD, "opener 1", "16:9", 4) == []


def test_the_rule_sentence_must_be_in_the_prompt():
    assert scene_errors(GOOD.replace(RULES, ""), "opener 1", "16:9", 4) == [
        f"opener 1: the prompt must end with the rule sentence: {RULES}"]


def test_quoted_words_are_refused_because_veo_would_draw_or_say_them():
    errors = scene_errors(GOOD.replace("a cup of tea", 'a mug that says "Learn"'), "scene 1", "16:9", 4)
    assert errors == ["scene 1: quoted words ('Learn'): Veo would draw or say them; describe the scene without them"]


def test_people_and_news_footage_words_are_refused():
    prompt = GOOD.replace("a cup of tea", "a crowd of office workers protesting, a news anchor")
    errors = scene_errors(prompt, "scene 2", "9:16", 4)
    assert errors == ["scene 2: no people in a scene: workers, crowd",
                      "scene 2: no news-footage look: protesting, news anchor"]


def test_brands_and_words_on_screen_are_refused():
    prompt = GOOD.replace("a cup of tea", "the OpenAI logo on a poster with a headline")
    errors = scene_errors(prompt, "scene 1", "9:16", 4)
    assert errors == ["scene 1: no brands or real names: OpenAI",
                      "scene 1: nothing that carries words: logo, poster, headline"]


def test_ratio_and_length_are_checked():
    assert scene_errors(GOOD, "opener 1", "4:3", 4) == ["opener 1: ratio must be 16:9 or 9:16, not 4:3"]
    assert scene_errors(GOOD, "opener 1", "16:9", 12) == ["opener 1: 12 s is outside 3 to 8 s"]


def test_a_short_prompt_is_too_thin():
    assert scene_errors("A desk. " + RULES, "opener 1", "16:9", 4) == [
        "opener 1: the scene needs at least 20 words before the rule sentence (has 2)"]


def test_cli_reads_a_scenes_file(tmp_path, capsys):
    path = tmp_path / "scenes.json"
    path.write_text(json.dumps({"scenes": [{"prompt": GOOD, "ratio": "16:9", "seconds": 4},
                                           {"prompt": "A desk. " + RULES, "ratio": "16:9", "seconds": 4}]}), encoding="utf-8")
    assert main([str(path)]) == 1
    assert "scene 2: the scene needs at least 20 words" in capsys.readouterr().out
