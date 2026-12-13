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
        self.enterContext(patch.dict(os.environ, {"OTTO_MODAL_BASE_URL": "https://modal.example/v1",
                                                  "MODAL_PROXY_TOKEN": "fixture-modal"}))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve() / "control"
        root.mkdir()
        coord = self.coord = root.parent / "otto"
        coord.mkdir()
        git(coord, "init", "-q", "-b", "main")
        commit(coord, f"dev/projects/{TD}/tasks.md", HEADER + f"| TD-4 Write | {self.route} | — | result | test | [ ] |\n")
        self.base = commit(coord, "tests/test_result.py", """import unittest
import os
from pathlib import Path
class Check(unittest.TestCase):
    def test_result(self):
        self.assertNotIn('META_API_KEY', os.environ)
        self.assertNotIn('MODAL_PROXY_TOKEN', os.environ)
        self.assertEqual(Path('result').read_text(), 'pass')
""")
        git(coord, "update-ref", "refs/remotes/origin/main", self.base)
        index = root / "author-handoffs.sqlite3"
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
    def test_no_modal_configuration_no_handoff(self):
        with patch.dict(os.environ, {"MODAL_PROXY_TOKEN": ""}):
            with self.assertRaisesRegex(RuntimeError, "Modal access"):
                self.execute()
        self.assertFalse(inspect_handoffs(self.store))
        self.assertFalse((self.args.state_dir / "author-2").exists())
        self.worker.assert_not_called()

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


class EmptyRetirement(_LocalFixture):
    def setUp(self):
        super().setUp()
        self.worker.return_value = python("import os; os._exit(1)")
        with self.assertRaisesRegex(ValueError, "exit 1"):
            self.execute()
        self.row, = inspect_handoffs(self.store)
        self.args.operation = "retire"
        self.args.stop, self.args.release = 3, 4
        reserve = self.posts[2]
        orch, issuer = dev._ORCHESTRATORS[self.args.role]
        launch = self.launch_digest = dev.sha256(self.row["launch"].encode()).hexdigest()

        def receipt(ident, kind, sender, target, source, destination, statement):
            t = f"2026-12-12T13:13:0{ident}Z"
            header = dict(line.split(": ", 1) for line in reserve["body"].split("\n\n")[0].splitlines())
            header.update(type=kind, message_id=f"m{ident}", reply_to=reserve["html_url"],
                          to=target, from_session=source, to_session=destination, **{"from": sender})
            body = "\n".join(f"{k}: {v}" for k, v in header.items())
            return dict(reserve, id=ident, created_at=t, updated_at=t,
                        body=body + f"\n\n{statement}\n\nSigned: {sender}\n",
                        html_url=reserve["html_url"][:-1] + str(ident))

        self.posts[3] = receipt(3, "STATUS", orch, self.args.role, issuer, TD_SESSION,
                                f"Stopped empty attempt {launch}. No outstanding work or reply.")
        self.posts[4] = receipt(4, "RELEASE", self.args.role, orch, TD_SESSION, issuer,
                                f"Released empty attempt {launch} after {self.posts[3]['html_url']}")
        self.status = dict(main=self.base, open_tasks=[self.row["task"]],
                           tips={"177": self.posts[4]["html_url"]})
        self.stub("observe", return_value=self.status)

    def test_exact_external_stop_and_release_retire_once_without_worker_or_tick(self):
        out = self.execute()
        self.assertEqual(out["retired"], self.row["operation"])
        row, = inspect_handoffs(self.store)
        self.assertEqual(row["phase"], "closed")
        self.assertFalse(row["head"])
        evidence = json.loads(row["recovery"])
        self.assertEqual(evidence["stop"], self.posts[3]["html_url"])
        self.assertEqual(evidence["release"], self.posts[4]["html_url"])
        with self.assertRaises(ValueError):
            self.execute()
        self.worker.assert_called_once()
        self.assertTrue(Path(row["path"]).is_dir())

    def test_uncertain_stop_or_wrong_receipts_preserve_charge(self):
        for ident, old, new in ((3, self.launch_digest, "someone-else"), (3, "STATUS", "ACK"),
                                (4, "RELEASE", "STATUS"), (4, self.posts[3]["html_url"], "different"),
                                (4, TD_SESSION, "other"), (4, "Released", "Do not release. Released")):
            post = self.posts[ident]
            with self.subTest(old=old), patch.dict(post, body=post["body"].replace(old, new)):
                with self.assertRaises(ValueError):
                    self.execute()
        with patch.object(dev.os, "kill", return_value=None):
            with self.assertRaisesRegex(ValueError, "PID present"):
                self.execute()
        with patch.dict(self.status, tips={"177": "newer"}):
            with self.assertRaisesRegex(ValueError, "current project"):
                self.execute()
        self.assertEqual(inspect_handoffs(self.store), (self.row,))

    def test_published_branch_or_local_work_preserves_charge(self):
        self.remote.return_value[self.row["branch"]] = self.base
        with self.assertRaisesRegex(ValueError, "published"):
            self.execute()
        del self.remote.return_value[self.row["branch"]]
        git(self.row["path"], "branch", "keep")
        with self.assertRaisesRegex(ValueError, "local refs"):
            self.execute()
        (Path(self.row["path"]) / "work").write_text("keep")
        with self.assertRaisesRegex(ValueError, "uncommitted"):
            self.execute()
        self.assertEqual(inspect_handoffs(self.store), (self.row,))

    def test_maintenance_path_never_launches(self):
        with patch.object(dev.sys, "argv", ["dispatch", "launch", "--role", self.args.role,
                                           "--control", str(self.args.state_dir)]):
            with self.assertRaisesRegex(ValueError, "retirement only"):
                dev.main()
        self.worker.assert_called_once()

    def test_retirement_only_build_pins_the_original_installation(self):
        control = self.args.state_dir
        host = control / "otto-v1"
        host.mkdir()
        (control / "otto-current").symlink_to(host)
        cfg = dict(root=str(control.parent), revision="v1", limit=2,
                   index=list(self.store.binding[1:]))
        argv = ["dispatch", "retire", "--role", self.args.role, "--session", TD_SESSION,
                "--packet", str(self.args.packet), "--go", "1", "--reserve", "2",
                "--stop", "3", "--release", "4", "--control", str(control)]
        with patch.object(dev.sys, "argv", argv):
            for bad in (dict(index=[0, 0]), dict(revision="other"), dict(limit=3)):
                (host / "host.json").write_text(json.dumps({**cfg, **bad}))
                with self.assertRaises(ValueError):
                    dev.main()
                self.assertEqual(inspect_handoffs(self.store), (self.row,))
            (host / "host.json").write_text(json.dumps(cfg))
            self.assertEqual(dev.main()["retired"], self.row["operation"])
            self.assertEqual((control / "otto-current").resolve(), host)
            self.worker.assert_called_once()


class PreparationPackets(unittest.TestCase):
    def test_exact_preparation_files_only(self):
        for project, row, route, allowed, excluded in (
            ("software-development-template", "SW-7", "S",
             ["guidance/roles/lead.md", "templates/delivery/lane.md", "templates/delivery/release.md",
              "tests/test_sw7_guidance.py"],
             ["guidance", "guidance/roles/launch.py", "guidance/../README.md", "guidance-old/test.md",
              "templates/delivery/README.md",
              "dev/agent/start.md", "dev/releases/workspace-delivery/references/astrid-execution.md"]),
            ("organisation-templates", "TM-2", "X",
             ["otto/templates.py", "otto/cli.py", "otto/config.py", "tests/test_tm2_catalogue.py"],
             ["otto/templates.py.bak", "templates/starter/file", "guidance/start.md", "tests/test_other.py"]),
        ):
            packet = dict(project=project, row=row, route=route, branch="main", base="a"*40,
                          tests=["test_example"], paths=allowed, prompt="Prepare.")
            self.assertEqual(dev.packet(json.dumps(packet).encode(), "templates-dispatcher")[0], packet)
            for path in excluded:
                raw = json.dumps(dict(packet, paths=allowed + [path])).encode()
                with self.subTest(path=path), self.assertRaises(ValueError):
                    dev.packet(raw, "templates-dispatcher")

    def test_project_base_must_have_current_preparation_packs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            git(root, "init", "-q", "-b", "main")
            project = "software-development-template"
            branch = "project/" + project
            base = commit(root, "dev/projects/organisation-templates/tasks.md", "old contract")
            git(root, "update-ref", "refs/remotes/origin/" + branch, base)
            main = commit(root, "dev/projects/organisation-templates/tasks.md", "current contract")
            git(root, "update-ref", "refs/remotes/origin/main", main)
            packet = dict(project=project, row="SW-7", branch=branch, base=base, paths=["guidance/test.md"])
            with patch.object(dev, "remote_refs", return_value={"main": main, branch: base}):
                with self.assertRaisesRegex(ValueError, "stale preparation"):
                    dev.current(root, packet, "task/" + project + "/SW-7")
