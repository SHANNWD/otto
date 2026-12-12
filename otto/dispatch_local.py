"""Independent local proof of a saved candidate, without a dispatch transition."""
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from . import dispatch_events
from .dispatch_capacity import _hash, _token
from .dispatch_types import canonical_task
from .dispatch_workspace import (DestinationMoved, WorkspaceError, _check_branches,
                                 _check_command, _check_delta, _clean, _clone,
                                 _combined_tree, _git, _run_proof)


@dataclass(frozen=True)
class LocalProof:
    repository: str
    task: str
    attempt: str
    base_branch: str
    base: str
    task_branch: str
    head: str
    tree: str
    command_digest: str
    paths_digest: str
    venue: str = "local"


def _check_tips(source, base_branch, base, task_branch, head):
    expected = {f"refs/heads/{base_branch}": base, f"refs/heads/{task_branch}": head}
    # Read both local heads together. A symbolic alias adds a suffix and fails the match.
    refs = _git(source, "for-each-ref", "--format=%(refname) %(objectname) %(objecttype)%(symref)",
                *expected)
    if set(refs.splitlines()) != {f"{ref} {sha} commit" for ref, sha in expected.items()}:
        raise DestinationMoved("source base or task branch moved or does not match the pinned commit")


def verify_local(*, source: Path, repository: str, task: str, attempt: str,
                 base_branch: str, base: str, task_branch: str, head: str,
                 paths: tuple[str, ...], argv: tuple[str, ...], timeout: float = 300) -> LocalProof:
    """Rerun trusted argv at the pinned local task tip. Return evidence only.

    The caller binds repository and attempt identity to a current local source,
    supplies authorized paths and commands, and owns writer exclusion. As with
    Workspace.prove, the clone isolates files but does not sandbox processes.
    """
    try:
        canonical_task(task)
        dispatch_events.repository(repository, "repository")
        dispatch_events.sha(base, "base")
        dispatch_events.sha(head, "head")
    except ValueError as exc:
        raise WorkspaceError(str(exc)) from exc
    if (not isinstance(source, Path) or base_branch == task_branch
            or not all(map(_token, (task, attempt, base_branch, task_branch)))
            or not isinstance(paths, tuple) or not all(map(_token, paths))
            or not isinstance(argv, tuple) or not all(argv)):
        raise WorkspaceError("expected exact local proof identity, branches, paths and argv")
    _check_command(argv, timeout)
    source = source.resolve()
    _check_branches(source, base_branch, task_branch)
    _check_tips(source, base_branch, base, task_branch, head)
    with TemporaryDirectory(prefix="proof-") as directory:
        proof = Path(directory)
        _clone(source, proof, task_branch)
        if (_git(proof, "rev-parse", "--verify", "HEAD") != head
                or _git(proof, "rev-parse", "--is-shallow-repository") != "false"):
            raise WorkspaceError("expected the pinned task head with complete history")
        _git(proof, "checkout", "--detach", head)
        _clean(proof, include_ignored=True)
        _check_delta(proof, base, head, paths)
        tree, *parents = _git(proof, "show", "-s", "--format=%T %P", head).split()
        if len(parents) > 1:
            # Workspace.combine records the destination first and the worker second.
            if (len(parents) != 2 or parents[0] != base
                    or _combined_tree(proof, base, parents[1]) != tree):
                raise WorkspaceError("candidate is not the exact clean merge of base and worker")
        _check_tips(source, base_branch, base, task_branch, head)
        _run_proof(proof, head, argv, timeout)
    _check_tips(source, base_branch, base, task_branch, head)
    return LocalProof(repository, task, attempt, base_branch, base, task_branch, head,
                      tree, _hash(argv), _hash(paths))


def main(argv=None):
    """Emit a single JSON receipt for a trusted host invocation."""
    import argparse
    from dataclasses import asdict
    import json

    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source", type=Path, required=True, help="trusted local Git mirror")
    for option in ("repository", "task", "attempt", "base-branch", "base", "task-branch", "head"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--path", action="append", required=True, help="allowed path, repeatable")
    parser.add_argument("--timeout", type=float, default=300)
    parser.add_argument("command", nargs=argparse.REMAINDER, help="-- followed by trusted test argv")
    options = vars(parser.parse_args(argv))
    command = options.pop("command")
    if len(command) < 2 or command[0] != "--":
        parser.error("expected -- followed by a trusted proof command")
    try:
        receipt = verify_local(paths=tuple(options.pop("path")), argv=tuple(command[1:]), **options)
    except (WorkspaceError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(asdict(receipt), sort_keys=True))


if __name__ == "__main__":
    main()
