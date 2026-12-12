"""One disposable development assignment. Only external observations and model are stubs."""
from argparse import Namespace
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from otto.dispatch_reserved import HandoffIndex
from otto.dispatch_workers import enable_handoffs, inspect_handoffs
from scripts import otto_dev_dispatch as dev
from test_dispatch_workspace import commit, git, python
from test_otto_dev_eligibility import TD, HEADER
from test_otto_dev_grant import pair, TD_SESSION


class _LocalFixture(unittest.TestCase):
    route = "X"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        coord = self.coord = root / "repo"
        coord.mkdir()
        git(coord, "init", "-q", "-b", "main")
        commit(coord, f"dev/projects/{TD}/tasks.md", HEADER + f"| TD-4 Write | {self.route} | — | result | test | [ ] |\n")
        self.base = commit(coord, "tests/test_result.py", """import unittest
import os
from pathlib import Path
class Check(unittest.TestCase):
    def test_result(self):
        self.assertNotIn('META_API_KEY', os.environ)
        self.assertEqual(Path('result').read_text(), 'pass')
""")
        git(coord, "update-ref", "refs/remotes/origin/main", self.base)
        index = root / "index"
        index.touch()
        self.store = HandoffIndex(index)
        enable_handoffs(self.store)
        go, reserve, kw = pair()
        self.args = Namespace(role=kw["role"], packet=root / "packet", go=1, reserve=2,
                              session=TD_SESSION, operation="launch", state_dir=root,
                              seen=["174=6", "175=7", "177=2"], release=3)
        self.p = dict(project=TD, row="TD-4", route=self.route, branch="main", base=self.base,
                      tests=["test_result"], paths=["result"], prompt="Write pass.")
        raw = json.dumps(self.p).encode()
        self.args.packet.write_bytes(raw)
        digest = dev.packet(raw, self.args.role)[1]
        for c in (go, reserve):
            c["body"] = c["body"].replace("R.4", "TD-4").replace("a"*40, self.base).replace("b"*64, digest)
            c["body"] = c["body"].replace("route: X", "route: " + self.route)
        self.posts = {1:go, 2:reserve}
        self.stub("read_comment", side_effect=self.posts.__getitem__)
        self.stub("guard")
        self.checkpoint = self.stub("checkpoint")
        self.remote = self.stub("remote_refs", return_value={"main": self.base})
        self.worker = self.stub("author_command", return_value=python(
            "from pathlib import Path; Path('result').write_text('pass')"))

    def stub(self, name, **options):
        return self.enterContext(patch.object(dev, name, **options))

    def execute(self):
        return dev.execute(self.args, dict(limit=2, revision="v1"), self.store, self.coord)


class MetaSwitch(_LocalFixture):
    route = "N"

    def test_missing_route_access_creates_no_handoff_or_author_directory(self):
        with patch.dict(os.environ, {"HOME": str(self.args.state_dir)}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Meta author access"):
                self.execute()
        self.assertEqual(list(inspect_handoffs(self.store)), [])
        self.assertFalse((self.args.state_dir / "author-2").exists())
        self.worker.assert_not_called()

    def test_meta_binding_only_reaches_stub_author_and_never_its_proof(self):
        self.worker.return_value = python(
            "import os; from pathlib import Path; "
            "assert os.environ.get('META_API_KEY') == 'author-fixture'; "
            "assert 'OTHER' not in os.environ; Path('result').write_text('pass')")
        with patch.dict(os.environ, {"META_API_KEY": "author-fixture", "OTHER": "private"}):
            result = self.execute()
        self.assertNotIn("author-fixture", json.dumps(result))
        self.assertNotIn("author-fixture", repr(inspect_handoffs(self.store)))


class LocalSwitch(_LocalFixture):
    def test_one_worker_exact_proof_no_repeat_and_explicit_release(self):
        outcome = self.execute()
        row, = inspect_handoffs(self.store)
        self.assertEqual(row["phase"], "proved")
        self.assertEqual(outcome["proof"]["head"], row["head"])
        self.assertFalse((self.coord / "result").exists())
        self.assertGreaterEqual(self.checkpoint.call_count, 3)
        with self.assertRaises((ValueError, FileExistsError)):
            self.execute()
        self.worker.assert_called_once()
        self.args.operation = "settle"
        self.stub("observe", return_value={"open_tasks": []})
        r = self.posts[2]
        t = "2026-12-12T13:13:03Z"
        body = r["body"].replace("m2\n", "m3\n").replace("RESERVE", "RELEASE").replace(
            self.posts[1]["html_url"], r["html_url"]).replace(
            "Dispatch per assignment.", "Head " + row["head"])
        body = "\n".join("from_session: "+TD_SESSION if line.startswith("from_session:") else line
                         for line in body.splitlines())
        self.posts[3] = dict(r, id=3, created_at=t, updated_at=t, body=body,
                             html_url=r["html_url"][:-1]+"3")
        with self.assertRaises(ValueError):
            self.execute()
        git(self.coord, "fetch", "-q", row["path"], row["branch"])
        git(self.coord, "update-ref", "refs/remotes/origin/main", row["head"])
        self.execute()
        self.assertEqual(inspect_handoffs(self.store)[0]["phase"], "closed")

    def test_new_task_branch_or_changed_packet_no_work(self):
        self.remote.return_value["task/"+TD+"/TD-4"] = self.base
        with self.assertRaisesRegex(ValueError, "existing task"):
            self.execute()
        self.args.packet.write_text(json.dumps({**self.p, "prompt":"different"}))
        with self.assertRaisesRegex(ValueError, "mismatch"):
            self.execute()
        self.worker.assert_not_called()
        self.assertFalse(inspect_handoffs(self.store))

    def test_lost_authority_at_activation_keeps_charge_without_work(self):
        self.checkpoint.side_effect = [None, None, None, ValueError("unread")]
        with self.assertRaisesRegex(ValueError, "unread"):
            self.execute()
        row, = inspect_handoffs(self.store)
        self.assertEqual(row["phase"], "taken")
        self.assertFalse((Path(row["path"]) / "result").exists())

    def test_failed_proof_retained(self):
        self.worker.return_value = python("open('result','w').write('red')")
        with self.assertRaisesRegex(ValueError, "proof failed"):
            self.execute()
        self.assertEqual(inspect_handoffs(self.store)[0]["phase"], "testing")
