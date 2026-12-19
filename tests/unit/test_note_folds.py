from keel.web.note_folds import encode_folded, encode_toggle, merge_folded, parse_folded


def test_a_blank_cookie_means_every_note_section_is_open() -> None:
    assert parse_folded(None) == frozenset()
    assert parse_folded("") == frozenset()
    assert encode_folded(()) == ""


def test_unknown_keys_are_dropped_and_order_is_numeric() -> None:
    parsed = parse_folded("10,nope,2.01.0")
    assert parsed == frozenset({"10", "2"})
    assert encode_folded(parsed) == "2.10"


def test_toggling_a_section_adds_or_removes_it() -> None:
    assert encode_toggle((), "12") == "12"
    assert encode_toggle(("12", "4"), "12") == "4"
    assert encode_toggle(("12",), "nope") == "12"


def test_a_page_posts_only_the_sections_it_is_showing() -> None:
    current = frozenset({"9", "2"})
    assert merge_folded(current, "2", "2.8") == frozenset({"9", "2"})
    assert merge_folded(current, "", "2.8") == frozenset({"9"})
    assert merge_folded(current, "8", None) == frozenset({"8"})


def test_the_cookie_keeps_at_most_two_hundred_sections() -> None:
    raw = ".".join(str(number) for number in range(1, 203))
    assert len(parse_folded(raw)) == 200
    assert "201" not in parse_folded(raw)
