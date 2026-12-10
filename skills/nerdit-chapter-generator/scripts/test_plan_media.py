"""The course media plan (plan_media.py, spec §5.2-5.4): detector, build, set and report."""
from plan_media import detect


def section(text="A short line.", code=None, table=None, ol=None, ul=None):
    """One numbered section in the lesson writer's markup."""
    parts = ["<section><h2>2 — Topic</h2>", f"<p>{text}</p>"]
    if ol:
        parts.append("<ol>" + "".join(f"<li>{x}</li>" for x in ol) + "</ol>")
    if ul:
        parts.append("<ul>" + "".join(f"<li>{x}</li>" for x in ul) + "</ul>")
    if table:
        rows = "<tr><th>Name</th><th>Sales</th></tr>" + "".join(
            f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in table)
        parts.append(f'<div class="nerdit-figure" data-visual="value-table"><table class="nerdit-vtable">{rows}'
                     '</table><div class="nerdit-figure-caption">Sales.</div></div>')
    if code:
        parts.append('<div class="nerdit-run"><div class="nerdit-in"><span class="nerdit-tag">You type</span>'
                     f'<pre data-lang="python"><code>{code}</code></pre></div></div>')
    parts.append("</section>")
    return "\n".join(parts)


def test_table_change_in_code_is_a_data_animation():
    assert detect(section(code="df = df.fillna(0)"))[:2] == ("animation", "data")


def test_number_table_is_a_chart():
    rows = [("Aarav", "1,200"), ("Diya", "950"), ("Kabir", "1,500")]
    assert detect(section(table=rows)).medium == "chart"


def test_three_ordered_steps_are_a_journey():
    assert detect(section(ol=["save", "run", "read the output"]))[:2] == ("animation", "journey")


def test_analogy_or_named_parts_are_a_picture():
    assert detect(section(text="Think of a variable like a labelled box.")).medium == "picture"
    assert detect(section(ul=["<strong>int</strong> whole", "<strong>str</strong> text",
                              "<strong>bool</strong> yes/no"])).medium == "picture"


def test_long_why_with_no_structure_is_a_video():
    assert detect(section(text=("Why does Python stop at the first error? " * 30))).medium == "video"


def test_short_section_with_one_command_is_none():
    assert detect(section(text="print() shows a value.", code="print(5)")).medium == "none"


def test_nothing_clear_is_check():
    assert detect(section(text="word " * 140)).medium == "check"
