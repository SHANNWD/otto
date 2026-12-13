"""Offline regression fixtures for the installation's bounded status report."""
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from scripts import otto_dev_status as status


ROLE = "transitions-dispatch-manager"
ORCH = "transitions-dispatch-orchestrator"
TASK = "task:task-dispatch-and-flow/R.4"
ROOT = Path(__file__).resolve().parents[1]
MAIN = "a" * 40


def event(n, index, sender, target, kind, body, extra=""):
    return dict(url=f"https://github.com/banodoco/otto/issues/{n}#issuecomment-{index}",
                createdAt=str(index), updatedAt=str(index),
                body=(f"run: otto-organisations-2026-12\nfrom: {sender}\nfrom_session: session\n"
                      f"to: {target}\ntype: {kind}\n{extra}\n\n{body}"))


def graph():
    repo = {"ref": {"target": {"oid": MAIN}}}
    for n in (174, 175, 131, 177):
        rows = [event(n, 1, "other", ROLE, "STATUS", "earlier")]
        repo[f"b{n}"] = dict(number=n, state="OPEN",
                            comments=dict(nodes=rows, pageInfo=dict(hasPreviousPage=n == 174)))
    return repo


class DevStatus(unittest.TestCase):
    def observe(self, repo, handoffs=()):
        response = json.dumps({"data": {"repository": repo}})
        rows = [dict(task=TASK, progress="[ ]"),
                dict(task="task:declared-transitions/DT-3c", progress="[x]")]
        with (patch.object(status.subprocess, "check_output",
                           side_effect=[response, MAIN, "", MAIN, ""]) as run,
              patch.object(status, "load_workspace"),
              patch.object(status, "preview", return_value={"tasks":rows})):
            result = status.observe(ROOT, ROLE, handoffs=handoffs)
        self.assertEqual(len([c for c in run.call_args_list if c.args[0][0] == "gh"]), 1)
        return result

    def test_amendment_needs_specific_ack(self):
        repo = graph()
        entries = repo["b177"]["comments"]["nodes"]
        grant = event(177, 3, ORCH, ROLE, "GO", "resume", "task: R.4")
        entries.extend([event(177, 2, ROLE, ORCH, "STATUS", "**R.4 author BLOCKED**"), grant])
        report = self.observe(repo)
        self.assertEqual(report["latest"][TASK]["activity"], "blocked")
        self.assertEqual(report["unanswered_go"], {TASK:grant["url"]})
        self.assertEqual(report["truncated_boards"], [174])
        self.assertEqual(report["open_tasks"], [TASK])
        self.assertEqual(report["checked"], 1)
        entries.append(event(177, 4, ROLE, ORCH, "ACK", "**ACK R.4 resumed**",
                             "reply_to: "+grant["url"]))
        report = self.observe(repo)
        self.assertEqual(report["unanswered_go"], {})
        self.assertEqual(report["latest"][TASK]["activity"], "resume-reported")
        self.assertEqual(report["missing_task"], [entries[1]["url"], entries[3]["url"]])
        self.assertNotIn("author BLOCKED", json.dumps(report))

    def test_closed_proof_matches_only_its_original_open_reservation(self):
        repo = graph()
        entries = repo["b177"]["comments"]["nodes"]
        grant = event(177, 2, ORCH, ROLE, "GO", "prepare", "task: R.4")
        reserve = event(177, 3, ROLE, ORCH, "RESERVE", "take",
                        "task: R.4\nreply_to: " + grant["url"])
        entries.extend([grant, reserve])
        row = dict(task=TASK, phase="closed", head="b"*40, operation="go-2",
                   allocation="reserve-3", recovery=grant["url"][:-1] + "4")
        for change in (dict(phase="proved"), dict(head=None), dict(operation="go-1"),
                       dict(allocation="reserve-1"), dict(recovery=None),
                       dict(allocation="3"), dict(operation="2")):
            report = self.observe(repo, [dict(row, **change)])
            self.assertEqual(report["unanswered_go"], {TASK:grant["url"]})
            self.assertEqual(report["latest"][TASK]["activity"], "reserved")
        report = self.observe(repo, [row])
        self.assertEqual(report["unanswered_go"], {})
        self.assertEqual(report["open_tasks"], [TASK])
        self.assertEqual(report["latest"][TASK]["activity"], "proved-and-released")
        entries.append(event(177, 5, ORCH, ROLE, "GO", "amend", "task: R.4"))
        report = self.observe(repo, [row])
        self.assertEqual(report["unanswered_go"], {TASK:entries[-1]["url"]})

    def test_possible_missed_reply_across_boards(self):
        repo = graph()
        request = event(175, 2, ROLE, ORCH, "STATUS", "need coordinator")
        reply = event(175, 3, "otto-lead", ROLE, "MESSAGE", "designated",
                      "reply_to: "+request["url"])
        reminder = event(177, 4, ROLE, ORCH, "STATUS", "obstacle #175 2 still open")
        repo["b175"]["comments"]["nodes"].extend([request, reply])
        repo["b177"]["comments"]["nodes"].append(reminder)
        flags = self.observe(repo)["possible_missed_replies"]
        self.assertEqual(flags, [dict(request=request["url"], reply=reply["url"],
                                      revisit=reminder["url"])])
        reminder["body"] = reminder["body"].replace("2 still", "22 still")
        self.assertEqual(self.observe(repo)["possible_missed_replies"], [])

    def test_closed_or_mismatched_board_is_not_an_empty_queue(self):
        for field, value in (("number", 130), ("state", "CLOSED")):
            repo = graph()
            repo["b131"][field] = value
            with self.assertRaises(ValueError):
                self.observe(repo)

    def test_stale_or_locally_modified_records_are_not_current(self):
        for answers in ([MAIN, " M dev/tasks.md"], ["b"*40]):
            with (patch.object(status.subprocess, "check_output", side_effect=answers),
                  self.assertRaises(ValueError)):
                status._check(ROOT, MAIN)
