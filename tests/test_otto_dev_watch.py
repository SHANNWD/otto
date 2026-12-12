import copy
import unittest

from scripts.otto_dev_watch import summarize


ROLE = "transitions-dispatch-manager"
ORCH = "transitions-dispatch-orchestrator"
PROJECT = "task-dispatch-and-flow"


def entry(kind, text="", *, task=None, reply=None, sender=None):
    author, target = (ORCH, ROLE) if kind == "GO" else (ROLE, ORCH)
    header = (f"run: otto-organisations-2026-12\nfrom: {sender or author}\nfrom_session: session\n"
              f"to: {target}\ntype: {kind}")
    if task:
        header += "\ntask: " + task
    if reply:
        header += "\nreply_to: " + reply
    return dict(body=header+"\n\n"+text, url=kind, createdAt="then", updatedAt="then")


def watch(*entries):
    return summarize(entries, role=ROLE, project=PROJECT)


class Watch(unittest.TestCase):
    def test_receipt_chain_and_unlinked_block(self):
        events = [entry("GO", task="R.4"),
                  entry("RESERVE", reply="GO"),
                  entry("ACK", "**ACK R.4 launched**\nChat https://chatgpt.com/c/abc-123", reply="GO"),
                  entry("STATUS", "**R.4 author BLOCKED (outside scope)**", reply="lane")]
        original = copy.deepcopy(events)
        go, reserve, ack, block = watch(*events)
        self.assertEqual(original, events)
        self.assertTrue(all(i["task"] == "task:task-dispatch-and-flow/R.4" for i in (go, reserve, ack, block)))
        for hint in (reserve, ack):
            self.assertTrue(hint["missing_task"])
            self.assertEqual(hint["go"], "GO")
        self.assertEqual(ack["activity"], "start-reported")
        self.assertEqual(ack["reason"], "liveness-unknown")
        self.assertEqual(block["activity"], "blocked")
        self.assertEqual(block["action"], "escalate")
        self.assertTrue(block["tentative"])
        self.assertIsNone(block["go"])

    def test_resume_is_not_a_new_start_or_a_release(self):
        go = entry("GO", task="R.4")
        ack = entry("ACK", "**ACK R.4 resumed (same author/chat).**", task="R.4", reply="GO")
        linked = entry("ACK", "**ACK R.4 resumed (same author/chat).**", reply="GO")
        self.assertEqual(watch(go, linked)[-1]["activity"], "resume-reported")
        self.assertTrue(watch(go, linked)[-1]["missing_task"])
        hint = watch(go, ack)[-1]
        self.assertEqual(hint["activity"], "resume-reported")
        self.assertFalse(hint["missing_task"])
        self.assertEqual(hint["action"], "reconcile")
        self.assertEqual(hint["reason"], "holder-unknown")

    def test_no_guess_from_substring_conflicts_or_missing_parent(self):
        for text in ("**R.4 + R.5 author BLOCKED**", "Status says R.4 author BLOCKED",
                     "R.4 author not BLOCKED", "R.4 author BLOCKEDNESS"):
            self.assertIsNone(watch(entry("STATUS", text))[0]["task"])
        go = entry("GO", task="R.4")
        self.assertIsNone(watch(go, entry("ACK", task="R.3", reply="GO"))[-1]["task"])
        self.assertIsNone(watch(entry("ACK", "ACK R.4 launched", reply="gone"))[0]["task"])
        self.assertEqual(watch(go, entry("ACK", "ACK R.4 not resumed", reply="GO"))[-1]["activity"],
                         "unknown")

    def test_migration_card_header(self):
        hint = summarize([entry("GO", task="DT-M2")], role=ROLE, project="declared-transitions")
        self.assertEqual(hint[0]["task"], "task:declared-transitions/DT-M2")

    def test_edited_or_untrusted_messages_do_not_create_links(self):
        go = entry("GO", task="R.4")
        for bad in (dict(go, updatedAt="later"), entry("GO", sender="other", task="R.4"),
                    entry("GO", task="R.4\ntask: R.5")):
            self.assertIsNone(watch(bad, entry("ACK", reply="GO"))[-1]["task"])
        self.assertEqual(watch(entry("STATUS", "R.4 author BLOCKED", sender="other")), [])
