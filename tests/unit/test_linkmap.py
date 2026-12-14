"""The dependency chart places a child under its parent and names each link."""

from keel.services.linkmap import GAP_Y, NODE_HEIGHT, LinkItem, arrange


def _item(
    issue_id: int,
    number: int,
    title: str,
    *,
    parent_id: int | None = None,
    project_key: str = "KEEL",
    type: str = "story",
) -> LinkItem:
    return LinkItem(
        issue_id=issue_id,
        parent_id=parent_id,
        project_key=project_key,
        number=number,
        key=f"{project_key}-{number}",
        title=title,
        type=type,
    )


def test_a_child_sits_under_its_parent_and_each_link_is_named() -> None:
    epic = _item(1, 1, "Hull", type="epic")
    later = _item(2, 2, "Paint")
    child = _item(3, 3, "Frame", parent_id=1)
    chart = arrange(
        (epic, later, child),
        ((2, 3, "blocks"), (1, 2, "relates_to")),
        grouped=False,
    )
    boxes = {node.key: node for node in chart.nodes}
    assert boxes["KEEL-3"].y > boxes["KEEL-1"].y
    assert boxes["KEEL-3"].x == boxes["KEEL-1"].x
    assert boxes["KEEL-2"].y == boxes["KEEL-1"].y
    assert boxes["KEEL-2"].x > boxes["KEEL-1"].x
    assert boxes["KEEL-3"].y == NODE_HEIGHT + GAP_Y
    assert [edge.text for edge in chart.edges] == [
        "KEEL-1 contains KEEL-3",
        "KEEL-2 blocks KEEL-3",
        "KEEL-1 relates to KEEL-2",
    ]
    assert [edge.kind for edge in chart.edges] == ["parent", "blocks", "relates_to"]
    assert chart.lonely_note == ""


def test_a_missing_parent_leaves_the_child_as_its_own_tree() -> None:
    child = _item(3, 3, "Frame", parent_id=9)
    chart = arrange((child,), (), grouped=True)
    assert chart.empty is False
    assert chart.nodes[0].y == 0
    assert chart.edges == ()
    assert "do not join" in chart.lonely_note


def test_an_empty_chart_names_who_it_was_for() -> None:
    mine = arrange((), (), grouped=True)
    project = arrange((), (), grouped=False)
    assert mine.empty is True
    assert "assigned to you" in mine.empty_note
    assert "this project" in project.empty_note
