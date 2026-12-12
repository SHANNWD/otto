"""Private development authority filters use real task tables in disposable packs."""
from pathlib import Path
import tempfile
import unittest

from scripts.otto_dev_eligibility import LANES, eligible


TD = "task-dispatch-and-flow"
DS = "declared-workspace-shapes"
TM = "organisation-templates"
SW = "software-development-template"
OPEN = "[ ]"
DONE = "[x] [MERGED](proof.md)"
HOLD = "[x] [HOLD 1/1](review.md) rounds used: 1 of 1"
HEADER = """| Task / outcome | Route | Depends on | Scope | Focused proof | Progress |
| --- | --- | --- | --- | --- | --- |
"""


class EligibilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def pack(self, project, *rows):
        directory = self.root / "dev" / "projects" / project
        directory.mkdir(parents=True, exist_ok=True)
        text = HEADER + "".join(
            f"| {row} Task | {route} | {deps} | scope | checks | {progress} |\n"
            for row, route, deps, progress in rows)
        (directory / "tasks.md").write_text(text, encoding="utf-8")

    def check(self, project, row, route):
        role, = (r for r, (_, projects) in LANES.items() if project in projects)
        return eligible(self.root, role, project, row, route)

    def test_hold_spent_repairs_independent_adoption_waits(self):
        for project, incumbent, adoption in ((DS, "R1.3", "DS-12"), (TD, "R.4", "TD-5a")):
            def write(progress):
                self.pack(project, ("R", "S", "—", HOLD),
                          (incumbent, "X", "R", progress),
                          ("R1.5", "N", "R", OPEN if progress == OPEN else DONE),
                          (adoption, "N", "R", OPEN))
            write(OPEN)
            for row, route in (("R", "S"), (incumbent, "X"), (adoption, "N")):
                with self.assertRaises(ValueError):
                    self.check(project, row, route)
            self.assertIsNone(self.check(project, "R1.5", "N"))
            write(DONE)
            self.assertIsNone(self.check(project, adoption, "N"))

    def test_declared_edges_checked_again_each_call(self):
        for status in (OPEN, DONE):
            self.pack(TD, ("TD-3", "X: special handling", "—", status),
                      ("TD-4", "N", "TD-3", OPEN))
            ready, blocked = (("TD-3", "X"), ("TD-4", "N"))
            if status == DONE:
                ready, blocked = blocked, ready
            self.assertIsNone(self.check(TD, *ready))
            with self.assertRaises(ValueError):
                self.check(TD, *blocked)

    def test_unresolved_or_ambiguous_pack(self):
        task = ("TD-4", "N", "TD-3", OPEN)
        for rows in ((task,), (task, task), (("TD-3", "X", "—", "[x]"), task),
                     (("TD-4", "N", "external owner approval", OPEN),),
                     (("R", "S", "—", HOLD), ("TD-4", "N", "R", OPEN))):
            self.pack(TD, *rows)
            with self.assertRaises(ValueError):
                self.check(TD, "TD-4", "N")

    def test_templates_contract_only_even_after_review(self):
        for project, contract, next_row in ((TM, "TM-1", "TM-2"), (SW, "SW-1", "SW-7")):
            self.pack(project, (contract, "S", "—", OPEN))
            self.assertIsNone(self.check(project, contract, "S"))
            self.pack(project, (contract, "S", "—", DONE), ("RS1", "S", contract, HOLD),
                      ("RS1.1", "N", "RS1", OPEN), (next_row, "X", "RS1", OPEN))
            self.assertIsNone(self.check(project, "RS1.1", "N"))
            with self.assertRaisesRegex(ValueError, "D1"):
                self.check(project, next_row, "X")

    def test_owner_rows_never_authorized_as_ordinary(self):
        for project, rows in ((DS, ("DS-9", "DS-10", "DS-11")), (TD, ("TD-5b",)),
                              ("agent-hosts-and-boards", ("HB-9",)),
                              ("declared-transitions", ("DT-5", "DT-7", "DT-M3", "DT-8"))):
            for row in rows:
                self.pack(project, (row, "X", "—", OPEN))
                with self.assertRaisesRegex(ValueError, "owner"):
                    self.check(project, row, "X")

    def test_dt5_trial_requires_verified_approval_and_normal_gates(self):
        role, project = "transitions-dispatch-manager", "declared-transitions"
        args = (self.root, role, project, "DT-5", "N")

        def write(prereq, trial):
            self.pack(project, ("DT-3c", "N", "—", prereq), ("DT-5", "N", "DT-3c", trial))

        write(OPEN, OPEN)
        with self.assertRaisesRegex(ValueError, "unmet dependency DT-3c"):
            eligible(*args, trial_approved=True)
        write(DONE, OPEN)
        for value in (False, None, "true", 1):
            with self.assertRaisesRegex(ValueError, "owner"):
                eligible(*args, trial_approved=value)
        self.assertIsNone(eligible(*args, trial_approved=True))
        with self.assertRaisesRegex(ValueError, "route"):
            eligible(*args[:-1], "X", trial_approved=True)
        write(DONE, DONE)
        with self.assertRaisesRegex(ValueError, "open task"):
            eligible(*args, trial_approved=True)

    def test_dt5_approval_cannot_travel_to_other_rows(self):
        role = "transitions-dispatch-manager"
        for project, row in (("declared-transitions", "DT-7"), (TD, "TD-5b"), (TD, "TD-5a")):
            self.pack(project, (row, "N", "—", OPEN))
            with self.assertRaisesRegex(ValueError, "only.*DT-5"):
                eligible(self.root, role, project, row, "N", trial_approved=True)

    def test_wrong_role_route_unknown_and_review(self):
        self.pack(TD, ("TD-1a", "N", "—", OPEN), ("RS1", "S", "—", OPEN),
                  ("R", "S", "—", OPEN))
        with self.assertRaises(ValueError):
            eligible(self.root, "boards-hosts-manager", TD, "TD-1a", "N")
        for row, route in (("TD-1a", "X"), ("TD-17", "N"), ("R", "S"), ("RS1", "S")):
            with self.assertRaises(ValueError):
                self.check(TD, row, route)
