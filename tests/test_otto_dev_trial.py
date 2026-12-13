"""DT-5 preparation is bound to the approved packet and its entire Git history."""
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from scripts.otto_dev_dispatch import packet
from scripts.otto_dev_trial import TRIAL, PROBES, check_delta
from test_dispatch_workspace import commit, git


ROLE = "transitions-dispatch-manager"
RECEIPT = dict(owner=7653065956, source="0045114aa9779c25bbe49dbef91831e22ad44f1d",
               wheel_sha256="f546d4897389a7908b183a6f5e77061bc0a975246a3202fc72b94c73cc55c04d")
PATHS = ["otto.toml", "scripts/otto_dev.py", "transitions/task-claim.toml",
         "transitions/task-close.toml", "transitions/task-accept.toml",
         "scripts/test_dev_transitions.py"]
PACKET = dict(project="declared-transitions", row="DT-5", route="N", branch="main",
              base="a" * 40, paths=PATHS, tests=list(PROBES),
              prompt="Prepare an isolated trial only.", trial=RECEIPT)


class TrialPacket(unittest.TestCase):
    def test_exact_owner_artifact_and_packet(self):
        self.assertEqual(TRIAL, RECEIPT)
        raw = json.dumps(PACKET).encode()
        self.assertEqual(packet(raw, ROLE), (PACKET, sha256(raw).hexdigest()))

    def test_no_missing_or_changed_receipt(self):
        for trial in (None, {}, dict(RECEIPT, owner=7653065957), dict(RECEIPT, source="b" * 40),
                      dict(RECEIPT, wheel_sha256="c" * 64), dict(RECEIPT, publish=True)):
            candidate = dict(PACKET, trial=trial)
            if trial is None:
                del candidate["trial"]
            with self.subTest(trial=trial), self.assertRaises(ValueError):
                packet(json.dumps(candidate).encode(), ROLE)

    def test_no_change_of_assignment_or_scope(self):
        for change in (dict(project="task-dispatch-and-flow"), dict(row="DT-7"),
                       dict(route="X"), dict(branch="project/declared-transitions"),
                       dict(paths=PATHS[:-1]), dict(paths=PATHS + ["README.md"]),
                       dict(tests=["test_dev_transitions", "test_live"]),
                       dict(tests=["test_dev_transitions.TestOne"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                packet(json.dumps(dict(PACKET, **change)).encode(), ROLE)


PIN = "1" * 40
BASE = f'''version = 1
[otto]
commit = "{PIN}"
[workspace]
name = "astrid-dev"
[transitions]
register = "register_dev_transitions"
'''
EDIT = BASE + 'declarations = ["transitions/task-claim.toml"]\n'


class TrialDelta(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        git(self.root, "init", "-q", "-b", "main")
        self.base = commit(self.root, "otto.toml", BASE)

    def test_transitions_table_and_exact_files(self):
        for path in PATHS[1:]:
            commit(self.root, path, "# trial\n")
        head = commit(self.root, "otto.toml", EDIT)
        check_delta(self.root, self.base, head)

    def test_pin_change_even_when_later_restored(self):
        changed = commit(self.root, "otto.toml", EDIT.replace(PIN, RECEIPT["source"]))
        head = commit(self.root, "otto.toml", EDIT)
        for tip in (changed, head):
            with self.subTest(tip=tip), self.assertRaises(ValueError):
                check_delta(self.root, self.base, tip)

    def test_other_table_change(self):
        head = commit(self.root, "otto.toml", EDIT.replace("astrid-dev", "other"))
        with self.assertRaises(ValueError):
            check_delta(self.root, self.base, head)

    def test_outside_path_even_when_later_removed(self):
        changed = commit(self.root, "scripts/other.py", "# outside\n")
        git(self.root, "rm", "-q", "scripts/other.py")
        head = commit(self.root, "otto.toml", EDIT)
        for tip in (changed, head):
            with self.subTest(tip=tip), self.assertRaises(ValueError):
                check_delta(self.root, self.base, tip)

    def test_allowed_path_symlink_even_when_later_replaced(self):
        path = self.root / "scripts/otto_dev.py"
        path.parent.mkdir()
        path.symlink_to("../otto.toml")
        git(self.root, "add", "scripts/otto_dev.py")
        git(self.root, "commit", "-qm", "link")
        changed = git(self.root, "rev-parse", "HEAD")
        path.unlink()
        head = commit(self.root, "scripts/otto_dev.py", "# regular file\n")
        for tip in (changed, head):
            with self.subTest(tip=tip), self.assertRaises(ValueError):
                check_delta(self.root, self.base, tip)


class MovingTrial(unittest.TestCase):
    def test_only_pinned_proof_can_outlive_a_main_move(self):
        from scripts.otto_dev_trial import checked_tip
        base, tip = "a"*40, "b"*40
        refs = tip + "\trefs/heads/main\n"
        with self.assertRaises(ValueError):
            checked_tip(refs, base, started=False)
        self.assertEqual(checked_tip(refs, base, started=True), tip)
        self.assertEqual(checked_tip(refs, tip, started=False), tip)
        for missing in ("", refs + base + "\trefs/heads/task/declared-transitions/DT-5\n"):
            with self.assertRaises(ValueError):
                checked_tip(missing, base, started=True)

    def test_moved_main_needs_proof_that_no_trial_file_changed(self):
        from scripts.otto_dev_trial import checked_tip, trial_files_unchanged
        base, tip = "a" * 40, "b" * 40
        refs = f"{tip}\trefs/heads/main\n"
        self.assertEqual(checked_tip(refs, base, started=False,
                                     trial_unchanged=lambda b, t: True), tip)
        with self.assertRaises(ValueError):
            checked_tip(refs, base, started=False, trial_unchanged=lambda b, t: False)
        other = [{"filename": "docs/readme.md"}]
        self.assertTrue(trial_files_unchanged({"status": "ahead", "behind_by": 0, "files": other}))
        for bad in (
            {"status": "ahead", "behind_by": 0, "files": other + [{"filename": "otto.toml"}]},
            {"status": "ahead", "behind_by": 0,
             "files": [{"filename": "x.toml", "previous_filename": "transitions/task-claim.toml"}]},
            {"status": "diverged", "behind_by": 1, "files": other},
            {"status": "ahead", "behind_by": 0},
            {"status": "ahead", "behind_by": 0, "files": other * 300},
        ):
            self.assertFalse(trial_files_unchanged(bad), bad)

    def test_reject_edited_owner_record(self):
        from scripts.otto_dev_trial import verify_decision
        comment = dict(user={"login": "peteromallet"}, id=TRIAL["owner"],
                       issue_url="https://api.github.com/repos/banodoco/otto/issues/174",
                       created_at="one", updated_at="one", body="changed")
        with self.assertRaises(ValueError):
            verify_decision(comment)


class TrialRunner(unittest.TestCase):
    def test_exact_three_probes_and_no_skips(self):
        import subprocess
        import sys
        from scripts.otto_dev_trial import PROOF
        with tempfile.TemporaryDirectory() as temp:
            scripts = Path(temp)/"scripts"
            scripts.mkdir()
            path = scripts/"test_dev_transitions.py"
            test = "import unittest\nclass DevWorkflowTransitionsTests(unittest.TestCase):\n"
            test += "".join(f"    def {name.split('.')[-1]}(self): pass\n" for name in PROBES)
            self.assertEqual(len(PROBES), 3)
            for data, code in ((test, 0), (test.replace("pass", "self.skipTest('no')", 1), 1),
                               (test.replace("pass", "self.fail('red')", 1), 1)):
                path.write_text(data)
                result = subprocess.run([sys.executable, "-IB", "-c", PROOF, *PROBES],
                                        cwd=temp, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
