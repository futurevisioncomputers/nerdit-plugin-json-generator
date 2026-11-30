from transcript import match_errors, merge_tokens

# The spike's real takes (2026-11-24): Dev added "in cream" to clip 1 and reordered clip 2.
LINE1 = ("PwC is training eighty-five thousand of its own people for the AI age. Not a small tech team. "
         "Eighty-five thousand. That's a clear signal of what your company will expect from you next.")
HEARD1 = ("PwC is training 85,000 of its own people for the AI age. Not a small tech team. 85,000 in cream. "
          "That's a clear signal of what your company will expect from you next.").split()
LINE2 = ("So don't wait to be asked. Learn how AI actually works, in plain English. "
         "Start Machine Learning Fundamentals free on nerdit dot in. Link in bio.")
HEARD2 = ("So, don't wait to be asked, learn how AI actually works in plain English on nerdit.in. "
          "Start Machine Learning Fundamentals on Bio. Link in bio.").split()


def test_spike_clip1_fails_on_extra_words():
    errors = match_errors(HEARD1, LINE1)
    assert any(e.startswith("extra:") and "cream" in e for e in errors)


def test_spike_clip2_fails_on_missing_free():
    assert any(e.startswith("missing:") and "free" in e for e in match_errors(HEARD2, LINE2))


def test_exact_take_passes():
    assert HEARD1[18:20] == ["in", "cream."]
    assert match_errors(HEARD1[:18] + HEARD1[20:], LINE1) == []


def test_no_speech():
    assert match_errors([], LINE1) == ["no speech heard"]


def test_merge_tokens_joins_and_fixes():
    words = merge_tokens([(" PWC", 0, .3), (" 85", .4, .6), (",000", .6, .8), (" nerdid", 1.0, 1.2), (".in", 1.2, 1.4)])
    assert [w["w"] for w in words] == ["PwC", "85,000", "nerdit.in"]
    assert words[1] == {"w": "85,000", "s": .4, "e": .8}


def test_whisper_number_forms_match_spoken_words():
    assert match_errors("Pay rose 72% this year.".split(), "Pay rose seventy-two percent this year.") == []
    assert match_errors("PwC trains 85K people.".split(), "PwC trains eighty-five thousand people.") == []
    assert match_errors("PwC trains 85 thousand people.".split(), "PwC trains eighty-five thousand people.") == []
    assert match_errors("A $1 billion bet.".split(), "A one billion dollars bet.") == []
    assert match_errors("About 1.5 million jobs.".split(), "About one point five million jobs.") == []


def test_whisper_split_percent_sign_matches_spoken_percent():
    # Pilot 2026-11-26: Whisper wrote "42 %" as two words for "forty-two percent".
    assert match_errors("Only 42 % say it.".split(), "Only forty-two percent say it.") == []


# ---- 2026-11-30 daily run: Dev said every word, the check failed on how Whisper wrote two of them (120 credits) ----
LINE_1130 = ("Entry-level IT workers, this AI shift matters to you. Nasscom says AI could help Indian IT grow without "
             "hiring as fast. Those roles could face more pressure. Link in bio.")
HEARD_1130 = ("Entry level IT workers, this AI shift matters to you. NASCOMM says AI could help Indian IT grow without "
              "hiring as fast. Those roles could face more pressure. Link in bio").split()


def test_real_take_from_30_nov_passes():
    assert match_errors(HEARD_1130, LINE_1130) == []


def test_hyphenated_word_matches_two_heard_words():
    assert match_errors(["Entry", "level", "roles"], "Entry-level roles.") == []
    assert match_errors(["entry-level", "roles"], "Entry level roles.") == []


def test_a_name_spelled_a_little_differently_matches():
    assert match_errors(["NASCOMM", "says"], "Nasscom says.") == []


def test_a_different_word_still_fails():
    assert match_errors(["Nascar", "says"], "Nasscom says.") == ["missing: nasscom", "extra: nascar"]
    assert match_errors(["fourteen", "percent"], "Forty percent.") != []


def test_link_in_bio_run_together_matches():
    assert match_errors(["LinkinBio"], "Link in bio.") == []
    assert match_errors(["link-in-bio"], "Link in bio.") == []


def test_captions_take_the_scripts_spelling_of_a_close_word():
    # 30 Nov: the check let "NASCOMM" pass as Nasscom, and the caption showed "NASCOMM says AI"
    from transcript import respell
    heard = [{"w": "NASCOMM", "s": 4.1, "e": 4.4}, {"w": "says", "s": 4.5, "e": 4.6}, {"w": "Entry", "s": 0.8, "e": 1.2},
             {"w": "Nasscomm,", "s": 5.0, "e": 5.3}, {"w": "72%", "s": 6.0, "e": 6.4}]
    out = respell(heard, "Entry-level staff: Nasscom says AI, Nasscom, 72 percent.")
    assert [w["w"] for w in out] == ["Nasscom", "says", "Entry", "Nasscom,", "72%"]
    assert out[0]["s"] == 4.1 and out[0]["e"] == 4.4
