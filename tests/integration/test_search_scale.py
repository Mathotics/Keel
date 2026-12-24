"""Substring search stays on the FTS index once a project is large."""

from time import perf_counter

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from keel.db.models import Issue
from keel.db.models.user import utc_now
from keel.db.search import drop_search, install_search
from keel.domain.enums import IssueType
from keel.services import find as find_service
from keel.services import issues as issue_service
from keel.services import projects as project_service
from keel.services.find import FindResults

TOKEN = "zzplinktoken"
SCALE = 10_000


def test_search_indexes_rebuild_from_existing_rows(session: Session) -> None:
    owner = project_service.create_project(session, "KEEP", "Keep")
    issue_service.create_issue(
        session,
        owner.id,
        type=IssueType.STORY,
        title="Quiet",
        description=f"holds {TOKEN}",
    )
    connection = session.connection()
    drop_search(connection)
    install_search(connection)

    outcome = find_service.find(session, TOKEN)
    assert isinstance(outcome, FindResults)
    assert [hit.key for hit in outcome.issues] == ["KEEP-1"]


def test_find_on_ten_thousand_issues_stays_fast(session: Session) -> None:
    owner = project_service.create_project(session, "BULK", "Bulk")
    moment = utc_now()
    rows = [
        {
            "project_id": owner.id,
            "number": number,
            "type": "story",
            "title": f"Bulk {number}",
            "description": TOKEN if number == SCALE else "",
            "definition_of_done": "",
            "location": "",
            "target_release": "",
            "status": "todo",
            "priority": "p4",
            "created_at": moment,
            "updated_at": moment,
        }
        for number in range(1, SCALE + 1)
    ]
    session.execute(insert(Issue), rows)
    session.commit()
    indexed = session.scalar(select(Issue.id).where(Issue.number == SCALE))
    assert indexed is not None

    started = perf_counter()
    outcome = find_service.find(session, TOKEN)
    elapsed = perf_counter() - started

    assert isinstance(outcome, FindResults)
    assert [hit.key for hit in outcome.issues] == [f"BULK-{SCALE}"]
    assert elapsed < 1.0, f"search took {elapsed:.3f}s"
