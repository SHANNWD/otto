"""Use Otto's worker execution for an existing external reservation authority.

The host still owns admission, reservations, liveness and release. Never convert
a board comment into an Otto capacity receipt or mix backends in one wave.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3

from .dispatch_capacity import _hash, _token
from .dispatch_types import canonical_task, canonical_scope
from .dispatch_workers import HandoffError, Permit, _Execution, _write


@dataclass(frozen=True)
class Reservation:
    run: str
    task: str
    lane: str
    route: str
    repo: str
    base: str
    grant: str
    receipt: str

    @property
    def repositories(self):
        return (self.repo,)


class HandoffIndex:
    """Open the host's single existing local index. No implicit create or reset."""

    def __init__(self, path: Path):
        if not path.is_absolute() or path.resolve(strict=True) != path:
            raise HandoffError("expected canonical index path")
        self.path = path
        stat = path.stat()
        self.binding = (path, stat.st_dev, stat.st_ino)

    def _index_open(self, write=False):
        stat = self.path.stat()
        if self.binding != (self.path, stat.st_dev, stat.st_ino):
            raise HandoffError("index identity changed")
        return sqlite3.connect(self.path.as_uri() + ("?mode=rw" if write else "?mode=ro"),
                               uri=True, timeout=5)


class ReservedDispatch(_Execution):
    """Serve a fresh, externally confirmed single-repository author.

    The trusted parent verifies the actual GO, reserve readback, policy, source
    and current exclusive custody before each handoff. No adoption of running
    workers. A failed check leaves existing charges intact.
    """
    def __init__(self, store, reservation, *, permit, verify, scratch, limit):
        if (not isinstance(reservation, Reservation) or not isinstance(permit, Permit)
                or not all(_token(x) for x in vars(reservation).values())
                or not canonical_scope(reservation.lane).startswith("lane:")
                or canonical_task(reservation.task) != reservation.task
                or type(limit) is not int or limit < 1 or not callable(verify)):
            raise HandoffError("invalid external reservation")
        self.store, self.choice, self.run = store, reservation, reservation.run
        self.repo, self.base, self.attempt = reservation.repo, reservation.base, reservation.receipt
        self.operation, self.allocation = reservation.grant, reservation.receipt
        self.path = Path(scratch).resolve(strict=True) / ("worker-" + _hash(self.operation))
        self.permit, self.verify, self.limit = permit, verify, limit

    def belongs(self, scope):
        return scope in (self.choice.lane, "project:" + self.choice.task[5:].split("/")[0])

    def _available(self, db, grant):
        super()._available(db, grant)
        held, = db.execute("SELECT COUNT(*) FROM worker_handoffs WHERE phase!='closed'").fetchone()
        if held >= self.limit:
            raise HandoffError("host limit reached, retain the original assignment")

    def _digest(self, grant):
        return _hash([self.choice, str(grant.source), grant.base_branch, grant.task_branch,
                      grant.paths, grant.proof, grant.policy, self.limit])

    def _permit(self):
        return self.permit

    @contextmanager
    def _current(self, launch=None):
        if self.verify(self.choice, self.permit, launch) is not True:
            raise HandoffError("unconfirmed reservation or stale authority")
        yield

    def settle(self, agent, *, confirm_release):
        """Close a proved handoff only after the external host confirms release."""
        with _write(self.store) as db:
            row = self._row(db, agent, "proved")
            if row["binding"] != self._digest(self.permit):
                raise HandoffError("different grant")
            evidence = confirm_release(self.choice, dict(row))
            if not _token(evidence):
                raise HandoffError("missing external release evidence")
            db.execute("UPDATE worker_handoffs SET phase='closed',recovery=? WHERE operation=?",
                       (evidence, self.operation))
