"""Tests for release handover readiness report (#337)."""

from __future__ import annotations

from otto.delivery_guards import release_handover_readiness


def test_release_handover_readiness_joins_schedules_and_custody():
    report = release_handover_readiness(
        host_schedules=[
            {"id": "d1", "owner": "lead", "pending_decision": False},
            {"id": "d2", "owner": "orch-a", "pending_decision": True},
            {"id": "d3", "owner": "orch-b", "pending_decision": False},
        ],
        dispatch_custody=[
            {"id": "d1", "spent": True, "holder": "lead"},
            {"id": "d2", "spent": False, "holder": "orch-a"},
            {"id": "d3", "spent": False, "active_writer": "orch-b"},
        ],
    )
    assert report["ready"] is False
    assert report["transferable"] == ["d1"]
    assert report["spent_sends"] == ["d1"]
    assert report["holds"] == [
        {"item": "d2", "reason": "pending_decision", "holder": "orch-a"},
        {"item": "d3", "reason": "active_predecessor_writer", "holder": "orch-b"},
    ]

    ready_report = release_handover_readiness(
        host_schedules=[{"id": "d1", "owner": "lead", "pending_decision": False}],
        dispatch_custody=[{"id": "d1", "spent": False, "holder": "lead"}],
    )
    assert ready_report["ready"] is True
    assert ready_report["holds"] == []
