"""Tests for release transition carry disposition guard (#359)."""

from __future__ import annotations

from argparse import Namespace

from otto.delivery_guards import (
    _release_carry_guard,
    inspect_release_carry_disposition,
    register_transitions,
)


def test_release_carry_disposition_rejects_unresolved_and_accepts_valid():
    errors = inspect_release_carry_disposition([
        {"id": "c1", "disposition": "existing_work"},
        {"id": "c2", "disposition": ""},
        {"id": "c3"},
        {"id": "c4", "disposition": "deferred"},
    ])
    assert len(errors) == 2
    assert "'c2'" in errors[0]
    assert "'c3'" in errors[1]

    assert inspect_release_carry_disposition([
        {"id": "c1", "disposition": "proposed_change"},
        {"id": "c2", "disposition": "decision"},
    ]) == []


def test_release_transition_registered_and_parses_carries_json():
    transitions = {t.name: t for t in register_transitions(None)}
    assert "release-transition" in transitions
    assert _release_carry_guard(None, Namespace(carries='[{"id":"x","disposition":"deferred"}]')) == []
    bad = _release_carry_guard(None, Namespace(carries='[{"id":"x"}]'))
    assert len(bad) == 1 and "'x'" in bad[0]
