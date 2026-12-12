"""Read-only recovery guidance for an existing dispatch attempt."""

from dataclasses import dataclass

from .dispatch_holders import two_slot_obligation_open
from .dispatch_types import ActorKey


@dataclass(frozen=True)
class RecoveryAdvice:
    action: str
    reason: str


def recovery_advice(*, holder: str | ActorKey | None, liveness: str,
                    missed_opportunities: int | None, blocked: bool = False,
                    intervention: str | None = None, acknowledged: str | None = None,
                    resumes: int = 0, max_resumes: int = 1, threshold: int = 2,
                    review: bool = False) -> RecoveryAdvice:
    """Advise the current parent without reserving, sending or releasing anything.

    Supply observations for one attempt. A stopped worker requires positive
    evidence from the host. Missing replies or an unchanged branch alone
    leave liveness unknown. Count opportunities since verified activity using
    the existing slot table. A board cursor cannot acknowledge an intervention.
    Only pass its exact ID as acknowledged after verifying the holder's reply.

    Count previous resume sends, including uncertain sends, against the same
    attempt. Even consider-same-holder requires fresh authority, reconciliation
    of pending proof or delivery and an exclusive checkpoint before any send.
    """
    for count, minimum in ((resumes, 0), (max_resumes, 0), (threshold, 1)):
        if type(count) is not int or count < minimum:
            raise ValueError("invalid recovery count or limit")
    if missed_opportunities is not None and (
            type(missed_opportunities) is not int or missed_opportunities < 0):
        raise ValueError("invalid missed opportunity count")
    if type(review) is not bool or type(blocked) is not bool:
        raise ValueError("expected explicit review and blocked flags")
    if liveness not in ("running", "stopped", "unknown"):
        raise ValueError("invalid liveness observation")
    for identity in (intervention, acknowledged):
        if identity is not None and (not isinstance(identity, str) or not identity.strip()):
            raise ValueError("invalid intervention reference")

    if holder is None:
        return RecoveryAdvice("reconcile", "holder-unknown")
    if not isinstance(holder, ActorKey) and (not isinstance(holder, str) or not holder.strip()):
        raise ValueError("invalid holder")
    if intervention is not None and intervention != acknowledged:
        return RecoveryAdvice("acknowledge", "unanswered-intervention")
    if blocked:
        return RecoveryAdvice("escalate", "reported-block")
    if liveness == "unknown":
        return RecoveryAdvice("reconcile", "liveness-unknown")
    if liveness == "stopped":
        if review:
            return RecoveryAdvice("reconcile", "review-no-retry")
        if resumes >= max_resumes:
            return RecoveryAdvice("escalate", "resume-budget-exhausted")
        return RecoveryAdvice("consider-same-holder", "confirmed-stop")

    due = two_slot_obligation_open(missed_opportunities, required=threshold)
    if due is None:
        return RecoveryAdvice("inspect", "schedule-unknown")
    if due:
        return RecoveryAdvice("inspect", "missed-opportunities")
    return RecoveryAdvice("monitor", "running")
