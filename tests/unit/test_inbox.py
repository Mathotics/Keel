from keel.web.inbox import encode_collapsed, encode_toggle, parse_collapsed


def test_a_blank_cookie_means_every_section_is_open() -> None:
    assert parse_collapsed(None) == frozenset()
    assert parse_collapsed("") == frozenset()
    assert encode_collapsed(()) == ""


def test_unknown_keys_are_dropped_and_order_is_canonical() -> None:
    parsed = parse_collapsed("waiting,nope,assigned.due.week.month.upcoming.completed")
    assert parsed == frozenset(
        {"waiting", "assigned", "due", "week", "month", "completed"},
    )
    assert encode_collapsed(parsed) == "due.week.month.assigned.waiting.completed"


def test_toggling_a_section_adds_or_removes_it() -> None:
    assert encode_toggle((), "assigned") == "assigned"
    assert encode_toggle(("assigned", "blocked"), "assigned") == "blocked"
    assert encode_toggle(("blocked",), "nope") == "blocked"


def test_sql_widget_fold_keys_are_kept_after_inbox_sections() -> None:
    parsed = parse_collapsed("w12.assigned.w3.nope")
    assert parsed == frozenset({"assigned", "w3", "w12"})
    assert encode_collapsed(parsed) == "assigned.w3.w12"
    assert encode_toggle(("assigned",), "w3") == "assigned.w3"
