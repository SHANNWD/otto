import unittest

from otto.dispatch_holders import elapsed_opportunities
from otto.dispatch_recovery import RecoveryAdvice, recovery_advice
from otto.dispatch_types import ActorKey


class Recovery(unittest.TestCase):
    def advice(self, **overrides):
        options = dict(holder=ActorKey("role:alpha/author", "session-a", 1),
                       liveness="running", missed_opportunities=0)
        return recovery_advice(**{**options, **overrides})

    def test_intervention_requires_specific_reply_even_after_cursor_advanced(self):
        stopped = dict(holder="worker-4", liveness="stopped", blocked=True,
                       intervention="reply-12:15")
        for prior in (None, "later-board-cursor", "earlier-reply"):
            self.assertEqual(self.advice(**stopped, acknowledged=prior),
                             RecoveryAdvice("acknowledge", "unanswered-intervention"))
        stopped.update(acknowledged="reply-12:15")
        self.assertEqual(self.advice(**stopped), RecoveryAdvice("escalate", "reported-block"))
        stopped.update(blocked=False)
        self.assertEqual(self.advice(**stopped).action, "consider-same-holder")
        self.assertEqual(self.advice(**stopped, resumes=1).action, "escalate")

    def test_no_timeout_allows_replacement_or_release(self):
        self.assertEqual(self.advice(missed_opportunities=1).action, "monitor")
        self.assertEqual(self.advice(missed_opportunities=2).action, "inspect")
        self.assertEqual(self.advice(missed_opportunities=2, threshold=3).action, "monitor")
        self.assertEqual(self.advice(missed_opportunities=200).action, "inspect")
        self.assertEqual(self.advice(liveness="unknown", missed_opportunities=200).action,
                         "reconcile")
        self.assertEqual(self.advice(holder=None, liveness="stopped").action, "reconcile")
        self.assertEqual(self.advice(blocked=True).action, "escalate")

    def test_unknown_slot_coverage_is_distinct_from_zero(self):
        count = elapsed_opportunities([{"scheduled_for": "2026-12-12T12:15:00Z"}],
                                      since="2026-12-12T12:00:00Z",
                                      observe_at="2026-12-12T12:45:00Z")
        self.assertIsNone(count)
        self.assertEqual(self.advice(missed_opportunities=count),
                         RecoveryAdvice("inspect", "schedule-unknown"))
        self.assertEqual(self.advice(missed_opportunities=0).action, "monitor")

    def test_stopped_review_never_takes_a_resume(self):
        for attempts in (0, 1, 3):
            self.assertEqual(self.advice(liveness="stopped", review=True,
                                         resumes=attempts, max_resumes=3),
                             RecoveryAdvice("reconcile", "review-no-retry"))

    def test_budget_is_bounded_even_after_lost_reply(self):
        for limit in (0, 1, 3):
            for used in range(5):
                result = self.advice(liveness="stopped", resumes=used, max_resumes=limit)
                self.assertEqual(result.action,
                                 "escalate" if used >= limit else "consider-same-holder")

    def test_invalid_inputs_cannot_produce_a_resume(self):
        for field, value in (("liveness", "idle"), ("holder", " "), ("review", None),
                             ("blocked", 0), ("intervention", ""), ("acknowledged", 4),
                             ("missed_opportunities", False), ("resumes", -1),
                             ("max_resumes", True), ("threshold", 0)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.advice(**{"liveness": "stopped", field: value})
