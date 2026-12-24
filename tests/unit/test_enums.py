from keel.domain.enums import (
    INITIAL_PRIORITY,
    IssueImpact,
    IssuePriority,
    IssueRiskAssessment,
    impacts_in_rank_order,
    label,
    priorities_in_rank_order,
    risk_assessments_in_rank_order,
)


def test_priority_rank_runs_from_blocker_to_trivial() -> None:
    assert [item.value for item in priorities_in_rank_order()] == [
        "p1",
        "p2",
        "p3",
        "p4",
        "p5",
    ]
    assert INITIAL_PRIORITY is IssuePriority.P4
    assert label(IssuePriority.P1) == "P1 — Highest"
    assert label(IssuePriority.P3) == "P3 — Major"
    assert label(IssuePriority.P4) == "P4 — Minor"
    assert label(IssuePriority.P5) == "P5 — Trivial"


def test_impact_rank_runs_from_critical_to_low() -> None:
    assert [item.value for item in impacts_in_rank_order()] == [
        "critical",
        "high",
        "medium",
        "low",
    ]
    assert label(IssueImpact.CRITICAL) == "Critical"
    assert label(IssueImpact.HIGH) == "High"
    assert label(IssueImpact.MEDIUM) == "Medium"
    assert label(IssueImpact.LOW) == "Low"


def test_risk_assessment_rank_runs_from_critical_to_low() -> None:
    assert [item.value for item in risk_assessments_in_rank_order()] == [
        "critical",
        "high",
        "medium",
        "low",
    ]
    assert label(IssueRiskAssessment.CRITICAL) == "Critical"
    assert label(IssueRiskAssessment.HIGH) == "High"
    assert label(IssueRiskAssessment.MEDIUM) == "Medium"
    assert label(IssueRiskAssessment.LOW) == "Low"
