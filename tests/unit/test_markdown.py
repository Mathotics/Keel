from markupsafe import Markup

from keel.web.markdown import render_markdown


def test_emphasis_and_a_list_become_html() -> None:
    html = str(render_markdown("A **bold** note\n\n- one\n- two"))
    assert "<strong>bold</strong>" in html
    assert "<li>one</li>" in html
    assert isinstance(render_markdown("A **bold** note"), Markup)


def test_a_line_break_in_plain_text_is_kept() -> None:
    html = str(render_markdown("first line\nsecond line"))
    assert "<br" in html
    assert "first line" in html
    assert "second line" in html


def test_a_blank_line_keeps_two_quotes_apart() -> None:
    html = str(render_markdown("> I am a quote\n\n> I am a quote too"))
    assert html.count("<blockquote>") == 2
    continued = str(render_markdown("> I am a quote\n> I am a quote too"))
    assert continued.count("<blockquote>") == 1
    fenced = str(render_markdown("```\n> I am a quote\n\n> I am a quote too\n```"))
    assert "<blockquote>" not in fenced


def test_empty_source_renders_nothing() -> None:
    assert str(render_markdown("")) == ""
    assert str(render_markdown("   ")) == ""


def test_script_and_javascript_urls_are_stripped() -> None:
    html = str(
        render_markdown(
            "<script>alert(1)</script>\n[bad](javascript:alert(1))\n[ok](https://example.com)",
        ),
    )
    assert "<script" not in html.lower()
    assert "javascript:" not in html.lower()
    assert 'href="https://example.com"' in html


def test_a_bare_url_is_linked() -> None:
    html = str(render_markdown("See https://example.com/docs for more."))
    assert 'href="https://example.com/docs"' in html


def test_a_bare_email_stays_plain_text() -> None:
    html = str(render_markdown("Write to person@example.com for more."))
    assert "person@example.com" in html
    assert "mailto:" not in html


def test_fenced_code_and_a_table_become_html() -> None:
    html = str(
        render_markdown(
            "```\nprint(1)\n```\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n",
        ),
    )
    assert "<pre>" in html
    assert "<code>" in html
    assert "print(1)" in html
    assert "<table>" in html
    assert "<th>a</th>" in html
    assert "<td>1</td>" in html


def test_a_table_keeps_gfm_structure_and_cell_markup() -> None:
    html = str(
        render_markdown(
            "Intro\n\n"
            "a | b\n"
            "--- | ---\n"
            "1 | 2\n\n"
            "| Left | Center | Right |\n"
            "| :--- | :---: | ---: |\n"
            "| **b** | *i* | `c` |\n",
        ),
    )
    assert "<table>" in html
    assert "<thead>" in html
    assert "<tbody>" in html
    assert "<th>a</th>" in html
    assert "<td>1</td>" in html
    assert 'align="center"' in html
    assert 'align="right"' in html
    assert "<strong>b</strong>" in html
    assert "<em>i</em>" in html
    assert "<code>c</code>" in html
    assert "<p>Intro</p>" in html


def test_table_cells_keep_escaped_pipes_and_even_columns() -> None:
    piped = str(
        render_markdown(
            "| `a | b` | c \\| d |\n| --- | --- |\n| 1 | 2 |\n",
        ),
    )
    assert "<code>a | b</code>" in piped
    assert "c | d" in piped
    short = str(render_markdown("| a | b | c |\n| --- | --- | --- |\n| 1 |\n"))
    assert short.count("<td>") == 3
    long = str(render_markdown("| a | b |\n| --- | --- |\n| 1 | 2 | 3 |\n"))
    assert long.count("<td>") == 2
    assert "<td>3</td>" not in long


def test_a_table_needs_three_hyphens_and_stays_apart_from_neighbors() -> None:
    weak = str(render_markdown("| a | b |\n| -- | -- |\n| 1 | 2 |\n"))
    assert "<table>" not in weak
    joined = str(render_markdown("para\n| a | b |\n| --- | --- |\n| 1 | 2 |\n"))
    assert "<table>" not in joined
    after = str(render_markdown("| a | b |\n| --- | --- |\n| 1 | 2 |\npara\n"))
    assert "<table>" in after
    assert "<p>para</p>" in after
    assert "<td>para</td>" not in after
    listed = str(render_markdown("| a | b |\n| --- | --- |\n| 1 | 2 |\n- item\n"))
    assert "<table>" in listed
    assert "<li>item</li>" in listed


def test_checkboxes_render_in_lists_and_paragraphs() -> None:
    html = str(
        render_markdown(
            "- [ ] open\n"
            "- [x] done\n"
            "- [X] also\n"
            "* [ ] star\n"
            "+ [ ] plus\n"
            "- [ ] **bold** *i* `c` [a](https://example.com)\n",
        ),
    )
    assert html.count('type="checkbox"') == 6
    assert html.count(" disabled") == 6
    assert html.count(" checked") == 2
    assert "<ul>" in html
    assert "<li>" in html
    assert "<strong>bold</strong>" in html
    assert "<em>i</em>" in html
    assert "<code>c</code>" in html
    assert 'href="https://example.com"' in html
    nested = str(
        render_markdown("- parent\n    - [ ] child\n    - [x] done\n- regular")
    )
    assert nested.count('type="checkbox"') == 2
    assert "<li>regular</li>" in nested
    numbered = str(render_markdown("1. [ ] first\n2. [X] second"))
    assert numbered.count('type="checkbox"') == 2
    inline = str(render_markdown("Please [ ] check and [x] finish."))
    assert inline.count('type="checkbox"') == 2
    assert "Please " in inline
    standalone = str(render_markdown("[ ] standalone text\n[X] also alone"))
    assert standalone.count('type="checkbox"') == 2
    assert standalone.count(" checked") == 1


def test_checkbox_markers_need_a_trailing_space() -> None:
    html = str(render_markdown("- [ ]Task\n- [x]Done\n\n[ ]standalone"))
    assert "checkbox" not in html
    assert "[ ]Task" in html
    assert "[ ]standalone" in html
    fenced = str(render_markdown("```\n- [ ] not a task\n```"))
    assert "checkbox" not in fenced
    coded = str(render_markdown("Keep `[ ] code` literal."))
    assert "checkbox" not in coded
    interactive = str(render_markdown("- [x] done", interactive=True))
    assert 'type="checkbox"' in interactive
    assert " checked" in interactive
    assert "disabled" not in interactive
    pasted = str(render_markdown('<input type="text" name="secret">'))
    assert "<input" not in pasted


def test_event_handlers_are_stripped() -> None:
    html = str(
        render_markdown('<p onclick="alert(1)">ok</p><img src="x" onerror="alert(1)">'),
    )
    assert "onclick" not in html.lower()
    assert "onerror" not in html.lower()
    assert "<img" not in html.lower()
    assert "ok" in html
