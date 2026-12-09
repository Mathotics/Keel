from datetime import datetime

from sqlalchemy.orm import Session

from keel.domain.enums import IssueStatus, IssueType
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services import users as user_service
from keel.services import wbs as wbs_service
from keel.services.issues import IssueFilters


def _node(chart: wbs_service.WbsChart, key: str) -> wbs_service.WbsNode:
    found = [node for node in _walk(chart.nodes) if node.key == key]
    assert len(found) == 1
    return found[0]


def _walk(nodes: tuple[wbs_service.WbsNode, ...]) -> list[wbs_service.WbsNode]:
    found: list[wbs_service.WbsNode] = []
    for node in nodes:
        found.append(node)
        found.extend(_walk(node.children))
    return found


def _fact(node: wbs_service.WbsNode, name: str) -> str:
    found = [fact.value for fact in node.facts if fact.label == name]
    assert len(found) == 1
    return found[0]


def test_a_child_is_numbered_under_its_parent_and_a_missing_parent_is_a_root(
    session: Session,
) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    ada = user_service.create_user(session, "Ada")
    epic = issue_service.create_issue(
        session,
        project.id,
        IssueType.EPIC,
        "Hull",
        assignee_id=ada.id,
    )
    issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Frame",
        assignee_id=ada.id,
        parent_id=epic.id,
        estimate_minutes=60,
    )
    issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Loose",
        assignee_id=ada.id,
    )
    chart = wbs_service.open_wbs(session, ada.id)
    assert [node.key for node in chart.nodes] == ["KEEL"]
    project_node = chart.nodes[0]
    assert [node.title for node in project_node.children] == ["Hull", "Loose"]
    assert project_node.children[0].code == "1.1"
    assert project_node.children[0].children[0].code == "1.1.1"
    assert project_node.children[0].children[0].title == "Frame"
    assert project_node.children[1].code == "1.2"
    assert _fact(project_node.children[0], "Type") == "Epic"
    assert _fact(project_node.children[0], "Status") == "To Do"
    assert chart.outline_href == "/wbs"
    assert chart.chart_href == "/wbs?layout=chart"


def test_an_unassigned_parent_drops_out_and_the_child_starts_a_branch(
    session: Session,
) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    ada = user_service.create_user(session, "Ada")
    epic = issue_service.create_issue(
        session,
        project.id,
        IssueType.EPIC,
        "Hull",
    )
    issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Frame",
        assignee_id=ada.id,
        parent_id=epic.id,
    )
    chart = wbs_service.open_wbs(session, ada.id)
    assert [node.title for node in _walk(chart.nodes) if node.kind != "project"] == [
        "Frame",
    ]
    assert _node(chart, "KEEL-2").code == "1.1"


def test_effort_rolls_up_the_visible_tree_and_skips_a_cancelled_remaining(
    session: Session,
) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    ada = user_service.create_user(session, "Ada")
    epic = issue_service.create_issue(
        session,
        project.id,
        IssueType.EPIC,
        "Hull",
        assignee_id=ada.id,
        estimate_minutes=60,
        remaining_minutes=60,
    )
    story = issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Frame",
        assignee_id=ada.id,
        parent_id=epic.id,
        estimate_minutes=30,
        remaining_minutes=30,
    )
    dropped = issue_service.create_issue(
        session,
        project.id,
        IssueType.SUBTASK,
        "Dropped",
        assignee_id=ada.id,
        parent_id=story.id,
        remaining_minutes=15,
    )
    issue_service.update_issue(session, dropped.id, status=IssueStatus.CANCELLED)
    chart = wbs_service.open_wbs(
        session,
        ada.id,
        show=("effort", "progress"),
        explicit=True,
    )
    epic_node = _node(chart, "KEEL-1")
    assert _fact(epic_node, "Estimate") == "1h"
    assert _fact(epic_node, "Estimate rollup") == "1h 30m"
    assert _fact(epic_node, "Remaining rollup") == "1h 30m"
    assert "15m" not in _fact(epic_node, "Remaining rollup")
    assert _fact(epic_node, "Progress") == "0 of 2 done, 1 cancelled"
    assert chart.outline_href == "/wbs?fields=1&show=effort&show=progress"


def test_done_stays_until_the_status_filter_and_a_project_page_is_not_mine(
    session: Session,
) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    other = project_service.create_project(session, "SITE", "Site")
    ada = user_service.create_user(session, "Ada")
    issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Undated",
        assignee_id=ada.id,
    )
    finished = issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Finished",
        assignee_id=ada.id,
    )
    issue_service.update_issue(session, finished.id, status=IssueStatus.DONE)
    issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Open",
    )
    issue_service.create_issue(
        session,
        other.id,
        IssueType.STORY,
        "Elsewhere",
        assignee_id=ada.id,
        due_at=datetime(2026, 10, 4, 9, 0),
    )
    mine = wbs_service.open_wbs(session, ada.id)
    assert [node.title for node in _walk(mine.nodes) if node.kind != "project"] == [
        "Undated",
        "Finished",
        "Elsewhere",
    ]
    assert [node.key for node in mine.nodes] == ["KEEL", "SITE"]
    narrowed = wbs_service.open_wbs(
        session,
        ada.id,
        filters=IssueFilters(statuses=(IssueStatus.TODO,)),
    )
    assert "Finished" not in [node.title for node in _walk(narrowed.nodes)]
    project_chart = wbs_service.open_wbs(
        session,
        None,
        project_id=project.id,
        base="/projects/KEEL/wbs",
    )
    titles = [node.title for node in project_chart.nodes]
    assert titles == ["Undated", "Finished", "Open"]
    assert project_chart.grouped is False
    assert "Elsewhere" not in titles
    assert project_chart.empty_note == "Nothing in this project matches this breakdown."


def test_clearing_every_field_leaves_the_key_and_title(session: Session) -> None:
    project = project_service.create_project(session, "KEEL", "Keel")
    ada = user_service.create_user(session, "Ada")
    issue_service.create_issue(
        session,
        project.id,
        IssueType.STORY,
        "Frame",
        assignee_id=ada.id,
        start_at=datetime(2026, 10, 3, 9, 0),
    )
    chart = wbs_service.open_wbs(
        session,
        ada.id,
        show=(),
        explicit=True,
        layout="chart",
    )
    node = _node(chart, "KEEL-1")
    assert node.facts == ()
    assert node.title == "Frame"
    assert chart.layout == "chart"
    assert chart.chart_href == "/wbs?layout=chart&fields=1"
    assert all(not choice.on for choice in chart.choices)
