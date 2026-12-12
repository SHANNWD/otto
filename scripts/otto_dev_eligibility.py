"""Static requirements for fresh development authors in this release.

The coordinator must already be verified clean and current. This checks recorded
dependencies, not the underlying proofs, board authority or active custody.
"""
from pathlib import Path
import re

from otto.dispatch_project import project_cards
from otto.dispatch_types import Card
from scripts.lane_checkpoint import LANES


# dispatch-mechanism.md rulings and boards-and-hosts.md owner-only Marketing.
_OWNER = {
    "declared-transitions": {"DT-5", "DT-7", "DT-M3", "DT-8"},
    "task-dispatch-and-flow": {"TD-5b"},
    "agent-hosts-and-boards": {"HB-9"},
    "declared-workspace-shapes": {"DS-9", "DS-10", "DS-11"},
    "software-development-template": {"SW-9", "SW-11"},
}
_INCUMBENTS = {("task-dispatch-and-flow", "R.4"), ("declared-workspace-shapes", "R1.3")}
_CONTRACTS = {"organisation-templates": "TM-1", "software-development-template": "SW-1"}
_FINDINGS = {"R": r"R[0-9]*\.[0-9]+", "RS1": r"RS1\.[0-9]+"}


def _cards(coord, project):
    path = coord / "dev" / "projects" / project / "tasks.md"
    try:
        if path.resolve(strict=True) != coord.resolve() / path.relative_to(coord):
            raise ValueError("unexpected task pack location")
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError("missing development task pack") from exc

    def describe(task, row, order):
        return Card(task, f"tasks.md:{row.line}", "", "", None, None,
                    fields={"route": row.route, "progress": row.progress})

    # Otto validates unique IDs, checked-row evidence links and local edges.
    # Prose and cross-project dependencies require a separate ruling.
    return {c.task.split("/")[1]: c for c in
            project_cards("project:" + project, text, bind=describe)}


def eligible(coord: Path, role: str, project: str, row: str, route: str, *,
             trial_approved: bool = False) -> None:
    """Reject non-author work and unresolved prerequisites. Never reserve a task.

    The caller may set trial_approved only after verifying the pinned owner
    receipt for isolated DT-5 preparation. Astrid's lead retains all merges.
    """
    if role not in LANES or project not in LANES[role][1]:
        raise ValueError("project outside assigned lane")
    if row in _FINDINGS:
        raise ValueError("review stops require the separate review budget procedure")
    if (project, row) in _INCUMBENTS:
        raise ValueError("reconcile the original assignment, no fresh author")
    if trial_approved is not False and (
            trial_approved is not True or (project, row) != ("declared-transitions", "DT-5")):
        raise ValueError("owner trial approval applies only to isolated DT-5 preparation")
    if row in _OWNER.get(project, ()) and not trial_approved:
        raise ValueError("requires separate owner authority")
    cards = _cards(coord, project)
    card = cards.get(row)
    if not card or card.progress_closed:
        raise ValueError("expected an open task")
    if route not in ("N", "S", "X") or card.fields["route"].partition(":")[0] != route:
        raise ValueError("route differs from task")
    if project in _CONTRACTS and row != _CONTRACTS[project] and not re.fullmatch(_FINDINGS["RS1"], row):
        # The release brief opens contract preparation only. A task checkbox
        # cannot establish D1 publication or the subsequent cross-project joins.
        raise ValueError("template implementation requires D1 and verified release joins")

    for ref in card.dependencies:
        dep = ref.split("/")[1]
        if not cards[dep].progress_closed:
            raise ValueError(f"unmet dependency {dep}")
        if dep not in _FINDINGS:
            continue
        # A checked HOLD consumes a round. Repairs can proceed independently,
        # but adoption must wait for the corresponding findings to close.
        progress = cards[dep].fields["progress"]
        verdict = re.match(r"^\[x\] \[(ACCEPT|HOLD)(?: 1/1)?\]\(", progress)
        if not verdict:
            raise ValueError(f"unresolved verdict for {dep}")
        pattern = _FINDINGS[dep]
        if re.fullmatch(pattern, row):
            continue
        findings = [k for k in cards if re.fullmatch(pattern, k)]
        if verdict[1] == "HOLD" and not findings:
            raise ValueError(f"unresolved {dep} HOLD")
        for finding in findings:
            if not cards[finding].progress_closed:
                raise ValueError(f"unresolved {dep} finding {finding}")
