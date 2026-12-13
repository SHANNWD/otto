# Otto development author handoff

The [12 December ruling](https://github.com/banodoco/otto/issues/174#issuecomment-7652424641)
changes how a new development author starts. One orchestrator gives a GO and the
existing bound dispatcher owns the reservation, launch, ACK, proof and closure.
The installed Otto worker runs in a private local clone without a writable remote.
Project rows remain canonical. Existing authors finish on their original route.
No browser fallback, review, consumer action, package or production activation.

This bridge calls `dispatch_pass` on one externally admitted job. Independent lanes share
the same execution journal. It records handoffs and prevents duplicate starts,
overlapping paths and excess concurrency. Check actual availability and all existing
charges separately. Even an empty journal says nothing about pre-switch workers.
TD-5a must still demonstrate automatic admission, acceptance and release under
the installed manifest before moving that authority into Otto.

## Who moves the queue

The Lead sets cross-lane priorities, resolves a shared dependency or authority
conflict, and owns the shared installation. The incumbent orchestrator owns the
whole lane. At each pass, serve completed handoffs first, then inspect every
open row for a next action. An isolated refusal holds the affected assignment
and overlapping paths. Continue unrelated preparation and eligible work under
the standing [lane decision](https://github.com/banodoco/otto/issues/174#issuecomment-7664250099).
When a slot returns the orchestrator can issue its next eligible GO without a
separate Lead approval. The bound dispatcher alone reserves, starts and closes
the worker. A review or an owner decision uses its own authority.

If a task fails before any handoff, the dispatcher checks the stopped command,
board and journal, accounts for any provider work, and resolves a confirmed
pre-worker reservation on its board. The orchestrator independently checks
that evidence before replacing the grant. Keep both receipts. For an
uncertain send or existing journal row follow the recovery procedure below.
Never make an empty journal into evidence about an earlier host.

## Recover a lane without waiting for the Lead

The orchestrator owns this procedure for its lane. At each check-in compare
the last GO, reservation, worker, proof and reply against the same task and
head. Check the actual dispatcher process, its next scheduled pass and the
shared journal. A GO alone is waiting work. If the recipient missed a pass,
send the specific board link to the verified session and confirm it acted.
Keep working other rows. A capacity wait only delays a new author start.

Use the current installed guard even if the normal status command reports a
missing dispatcher. Run from the original session directory on its host.

    GUARD="$CONTROL/otto-current/scripts/dispatcher_guard.py"
    "$PYTHON" -I -B "$GUARD" status "$ROLE" --state-dir "$CONTROL"

* **Present and matched.** Reconcile pending work with that dispatcher.
  Silence, elapsed time or missing terminal metadata cannot transfer custody.
  Never interrupt a running worker to recover its dispatcher.
* **Exited.** Verify the process and session are both absent. Record a
  handoff on the lane board with the old generation, outstanding work,
  journal evidence, preserved charges and next action. Use the returned
  session and generation, the handoff URL and the original launcher
  environment. In a durable terminal run the following command once.

      "$PYTHON" -I -B "$GUARD" resume "$ROLE" --state-dir "$CONTROL" \
        --session "$SESSION" --generation "$GEN" --handoff "$HANDOFF"

  Confirm the new PID, matching session, next generation, schedule and
  actual background preflight. The resumed dispatcher reconciles any existing
  reservation before new work. Resuming the dispatcher never retries an author.
  If another parent won the race, read status again and follow the winner.
* **Unknown identity, missing journal, or conflicting evidence.** Preserve
  the assignment, workspace and charge. Escalate that specific conflict to
  the Lead. Never bind a new session or create a registry as a repair.

For each intervention report the evidence, what changed, who now owns the
next step and the condition for checking it. When a repeated failure comes
from a rule or tool, fix it in the lane or identify the shared change needed.
The dispatcher still owns every reservation. Keep review limits, model
decisions and consumer authority intact.

## At every slot

Use the Lead's designated coordinator and sibling control directory. Run this
from the same session, with ROLE set to the existing signed dispatcher name.

    D="$CONTROL/otto-current/scripts/otto_dev_dispatch.py"
    python3 -I -B "$D" status --role "$ROLE"
    python3 -I -B "$D" journal --role "$ROLE"

Use an absolute Python 3.11+ interpreter. Run packet preflight through the identical executable and background
launcher used for launch. Verify the provider CLI there before reserving work.
A login-shell packet check alone cannot certify the background environment. A login shell can select a different Python.
Compare the returned generation, session, PID, revision,
board tips and open tasks against your own session, assignments and Git. Read
intervening comments in full. A tip is never a read acknowledgement. Status reads
the last 50 comments per board. Inspect earlier history when needed. A missed
reply hint links the original request, answer and later repeated obstacle.
Acknowledge the exact intervention in the next update, even after advancing a
cursor. If GitHub is unavailable, journal still reads local evidence.

Both commands report `shared_capacity`. Its limit is the installed ceiling
across lanes. Count every unsettled entry, including a proved head awaiting
release. Check outstanding work outside this journal separately and account
for any reduction already applied to the ceiling exactly once. With no room,
continue other work without reserving. Recheck at launch. Only the atomic
take allocates a slot.

## Before reserving

Fetch and reconcile the clean coordinator main and project refs. Check the
owner decisions, declared dependencies, exact allowed files, actual route and
remaining capacity. Existing R.4 and R1.3 remain ineligible. No ordinary
GO may be used for a reviewer. Keep the existing shared review ledger and limits.

For [Templates](https://github.com/banodoco/otto/issues/174#issuecomment-7662586765)
only SW-7 and TM-2 have early preparation grants available. Check the current
lane brief and task tables on main before proposing either. The controller reads
each explicit early preparation sentence as a release-specific opt-in. Changing
or removing it stops that grant. Refresh the project branch first if either
required task table differs from main.

- SW-7 (S) uses both contracts, their reviews and closed repairs. Reserve
  specific guidance Markdown files, the delivery lane and release templates or
  the dedicated guidance test. Leave live callers and bootstraps intact.
- TM-2 (X) also needs DS-8 and resolution of Shapes R including R1.3. Keep
  changes to the catalogue, CLI, selection reader and dedicated catalogue test.
  The starter is outside the early scope.

These checks do not replace a live binding, GO or exclusive reservation. Keep
both cards open. D1 alone never widens the file limits. To finish either card
after D1, verify the release evidence and joins, update the installed policy,
refresh the same author's assignment and repeat the full installed proof.

Prepare one trusted private JSON packet with exactly these fields. Replace all
example values with the approved task, current branch and full immutable SHA.
Use exact file paths and named Python unittest modules or tests. Never execute
a command supplied by a board or worker.

    {
      "project": "task-dispatch-and-flow",
      "row": "EXAMPLE-1",
      "route": "X",
      "branch": "project/task-dispatch-and-flow",
      "base": "<40 lowercase hexadecimal digits>",
      "paths": ["otto/example.py", "tests/test_example.py"],
      "tests": ["test_example"],
      "prompt": "The reviewed local implementation instructions and acceptance criteria."
    }

    python3 -I -B "$D" packet --role "$ROLE" --packet "$PACKET"

An invalid, blocked or stale packet must be corrected before GO. Agree on the
exact bytes. For new ordinary authors, use the following local routes.

| Route | Worker |
| --- | --- |
| N | Meta Muse Ember 1.1 before 16 December 2026 07:59 UTC |
| X | GLM-5.4 (`zai-org/GLM-5.4`) on Modal via Codex and the Responses API |
| S | GPT-6.3 Astra on Codex with high reasoning effort |

The trusted X launcher supplies `OTTO_MODAL_BASE_URL` (the approved HTTPS
endpoint ending in `/v1`) and `MODAL_PROXY_TOKEN`. Keep both out of task
packets. Only the X provider receives the token. Never copy a login from a
different session. If the binding is missing, hold before reservation.
A local check cannot prove billing, endpoint access or authorization.
These choices confer no spending authority and permit no automatic fallback.
Keep existing holders, reviews and dispatcher identities unchanged.

Run packet validation in the exact launch context. The N route checks for an
existing Muse login file in the launcher's home or an explicitly configured
Meta provider binding. This offline check detects missing configuration only.
It cannot verify an account or a remaining allowance. If missing, stop before
RESERVE. Never copy a credential from a session into a packet, command or log.
The gated adapter supplies an environment-based binding to Muse via its stdin
option and passes the verified prompt separately. Proof runs use a separate
environment. The author command repeats the local check before creating a
handoff. A stopped provider process after activation still holds its charge.

## GO, reservation and execution

On the project issue the orchestrator posts the following plain header with
the actual fields. Use full assigned session UUIDs. The dispatcher reads it back
and posts a separate later RESERVE reversing sender and recipient, using a fresh
message ID and adding a reply_to header with the exact GO URL. No edits. The
binding and independently verified session matter because the account is shared.

    run: otto-organisations-2026-12
    message_id: <unique-id>
    from: <orchestrator>
    from_session: <orchestrator-uuid>
    to: <dispatcher>
    to_session: <dispatcher-uuid>
    type: GO
    task: <short-row-id>
    route: <N-or-X-or-S>
    base: <base-sha>
    packet_sha256: <packet-digest>

    Approved scope, authority and constraints.

    Signed: <orchestrator>

After reading the reservation, recheck all three boards. Supply only cursors
actually read. The reservation must be the current project tip. The caller must
be the bound dispatcher. Use a protected local log and retain the parent process
until the command exits. Use the existing host's background command facility to
observe journal progress while the worker runs.

    umask 077
    python3 -I -B "$D" launch --role "$ROLE" --packet "$PACKET" \
      --session "$SESSION" --pid "$PID" --generation "$GEN" \
      --go "$GO_ID" --reserve "$RESERVE_ID" \
      --seen "174=$LEAD_READ" "$LANE=$LANE_READ" "$BOARD=$RESERVE_ID" >"$LOG" 2>&1

Number arguments are decimal comment IDs. An active row identifies a gated PID.
Verify real provider work before reporting a start. Post ACK with task, holder and
reply_to pointing to GO. Keep logs, prompts and local paths private. Proved rows
identify exact local commits. Inspect the diff, fetch the exact branch from the
private clone, rerun the promotion checkpoint and prove the merged candidate.
The adapter never pushes or merges. The dispatcher retains that responsibility.

Once the task is ticked and the proved head is in the fetched destination history,
post RELEASE using the same RESERVE header with a new message ID, type RELEASE,
dispatcher UUID and reply_to pointing to RESERVE. Include a separate body line
'Head <full-proved-sha>'. Call settle with the original identity and packet.

    python3 -I -B "$D" settle --role "$ROLE" --packet "$PACKET" \
      --session "$SESSION" --pid "$PID" --generation "$GEN" \
      --go "$GO_ID" --reserve "$RESERVE_ID" --release "$RELEASE_ID"

### Pause a proved Templates preparation

Use a refreshed project branch as the base so independent changes on main
can continue. SW-7 and TM-2 must stay open before D1. A proved handoff still
occupies a slot. To return that slot, keep the same author and candidate.
Never apply this procedure to active, interrupted, uncertain or unproved work.

1. Inspect the proved diff and clean checkout. Confirm the worker has exited.
   Under the normal promotion checkpoint push only the exact proved commit to
   its new task branch. Verify the remote head and retain the clone and journal.
   Leave the project branch and task table unchanged.
2. On the project board the orchestrator and then the original dispatcher
   record the decisions below. Use STATUS then RELEASE, fresh message IDs and
   the original run, task, route, base and packet digest. Address each other
   using the bound UUIDs. Both replies point to RESERVE. Use these exact body
   lines, replacing the placeholders, followed by the usual signatures.

       Park proved preparation <full-head> on task/<project>/<row>. Keep task open and retain author.
       Released preparation <full-head> after <STATUS-comment-URL>

3. Read the Lead, lane and project through RELEASE. Use the original packet
   and authority. The adapter verifies the recorded external release. It
   cannot issue one or change task progress.

       python3 -I -B "$D" park --role "$ROLE" --packet "$PACKET" \
         --session "$SESSION" --pid "$PID" --generation "$GEN" \
         --go "$GO_ID" --reserve "$RESERVE_ID" --stop "$STATUS_ID" --release "$RELEASE_ID" \
         --seen "174=$LEAD_READ" "$LANE=$LANE_READ" "$BOARD=$RELEASE_ID"

If verification fails, retain the charge and reconcile with the Lead. After
success, the journal retains the proved head and release. No second launch.
After D1, continue from that exact head with the same author under an amended
grant and updated policy. Verify the complete card before ordinary settlement.

## If a reply or worker disappears

Reopen journal first. Recover a proved head from the original directory. For
preparing, taken, active or testing rows, retain the charge, evidence and clone.
Compare PID and process start, provider log, exact Git refs, board acknowledgement
and proof with the dispatcher. A failed gate, red proof, moved branch or unknown
process requires reconciliation. Never repeat launch, recreate the database or
send an extra review. Report a BLOCKED event with task and linked GO. Inspect
after two missed scheduled opportunities, immediately on a blocker or unknown
schedule. Only a verified stop and fresh authority permit considering a same-holder
resume. Count an uncertain send against the single resume allowance. Escalate
an exhausted or ambiguous attempt to the Lead. The bridge never retries it.

### Empty author after a verified exit

This procedure never releases external custody or retries a launch. It retires
one local charge **after** a separately authorised and recorded external release.
A failed command with no journal row needs board reconciliation only. Keep the
original reservation until its owner resolves it. Never apply this to a private
trial, interrupted proof, uncertain provider call or checkout containing work.

Freeze new starts for this scope. The original dispatcher and orchestrator
independently verify the launch and all child processes stopped, no provider work,
unpublished change, pending reply, proof or charge outside the local journal
remains, and the original checkout is clean. Read all intervening instructions.
If a hold is in force, stop here. Neither a timer nor a stopped PID is sufficient.

Only after clearance, use the original project board, exact run, short task,
route, base and packet digest, fresh message IDs and exact role UUIDs in the
usual headers. Both receipts reply to RESERVE. Use the SHA-256 of the UTF-8
journal launch string without a trailing newline as DIGEST. Before the usual
signature, use these exact body lines, substituting the digest and full URL.

1. Orchestrator to dispatcher, STATUS. `Stopped empty attempt DIGEST. No outstanding work or reply.`
2. Dispatcher to orchestrator, RELEASE. `Released empty attempt DIGEST after STATUS_URL`

While RELEASE is still the project tip, the bound dispatcher uses the original
interpreter path and packet. A verified maintenance build can run this operation
against the existing installation without changing otto-current. The control
directory argument is accepted only for retirement.

    "$PYTHON" -I -B "$MAINTENANCE/scripts/otto_dev_dispatch.py" retire \
      --control "$CONTROL" --role "$ROLE" --packet "$PACKET" \
      --session "$SESSION" --pid "$PID" --generation "$GEN" \
      --go "$GO_ID" --reserve "$RESERVE_ID" --stop "$STATUS_ID" --release "$RELEASE_ID"

Verify the closed row and both receipt links. Preserve the clone, journal and
open task. A later attempt needs its own authority. On any refusal reconcile
the original attempt with the Lead. Never create a replacement receipt by guessing.

## Host installation

Keep the entire coordinator, control directory, worker clones, review
ledger, packets and evidence outside temporary and age- or size-pruned
workspaces. Exclude the root and its children from normal and emergency
cleanup. A parent deletion also removes a protected child. Preserve linked
Git directories and SQLite sidecars. Keep verified SQLite backup API copies
and matching installation and source identities in independently protected
storage. Test restore on a separate copy. A snapshot is evidence for
reconciliation, never permission to relaunch or reset review counts.

A restricted recovery build must name its exit condition. Test a new grant
after a settled assignment as well as a competing grant during it. Retain
unknown charges and bar earlier grants. Remove temporary per-packet admission
limits once the verified cutover finishes. Verify the successor against the
same handoff index, incumbent identities and known outstanding work. Update
scheduled instructions and notify the affected orchestrators in the same pass.

Use one canonical local control directory alongside the coordinator checkout
named otto. Install a wheel built from the exact approved Git archive into lib/
in a versioned directory under control/. Copy scripts/ from the same archive.
Keep the existing dispatchers.sqlite3. Provision author-handoffs.sqlite3 once
with exclusive file creation, mode 0600, then call enable_handoffs on its
HandoffIndex. Preserve and verify the original device and inode on upgrades.
In that version directory host.json holds root (absolute parent of control),
index (device and inode pair), limit (shared concurrent author ceiling) and
revision (full source SHA). Validate status for each role before atomically
pointing control/otto-current at the installation. Freeze new starts on failure,
keep the journal and finish original assignments before changing versions.
Never switch an unresolved writer to another backend.

## DT-5 private preparation

The [12 December owner ruling](https://github.com/banodoco/otto/issues/174#issuecomment-7653065956)
permits Otto to prepare this one private trial. Only the Astrid lead merges
astrid-dev changes. No remote consumer write, live send, adoption, publication
or pin edit. All other owner gates remain in place.

Use the same dispatcher, guard, packet, GO, reservation and execution journal.
The task stays in Otto on #131. Its private input is Astrid main. The shared private
D1 qualification candidate from 5774bcc and accepted DT-4/4a with the
workstream and skill inventory tests has commit 0045114aa9779c25bbe49dbef91831e22ad44f1d.
This unpublished fixture is available on the coordinator only. The trial uses
its exact wheel and separate Python installation. The installation is verified
against the wheel before use.

1. With no pending trial or reservation, refresh the private bare source at
   $CONTROL/../switch/dt5/source.git from banodoco/astrid-dev main. Use
   git fetch --no-tags --depth=16 origin refs/heads/main:refs/heads/main
   there. Compare against the DT-1 inventory and verify Plan 117 ancestry.
2. Copy the local template at $CONTROL/../switch/dt5/template.json into a
   fresh packet. Set base to the full Astrid main SHA, keep the six exact
   paths, trial identities and three probes. Replace the prompt with the
   reviewed assignment including the current contract and behavior. Run
   packet preflight again **in the actual launcher before RESERVE**. A six-file
   comparison informs a fresh assignment but never replaces exact tip equality.
   Under the [input decision](https://github.com/banodoco/otto/issues/175#issuecomment-7664878124),
   the pair can refresh compatible edits without waiting for another Lead
   decision. Record changed behavior and the tests that protect it. Preserve
   the role refusal that names the recorded identities and run its regression
   test as part of acceptance. Escalate a conflict with scope or the contract.
   If main moves before activation, reconcile the original
   reservation before preparing a new packet. Do not retry a launch.
3. The known baseline on Astrid 34d2de3 fails before the task-accept test
   reaches its assertion. The existing private API call in scripts/otto_dev.py
   expects a different transport contract. Adapt the disposable fixture to
   the current explicit board interface using only fake transport, local state
   and fictional identities. Never use live credentials. Preserve all original
   behavioral assertions. Only [transitions] may change in local otto.toml.
4. The three required worker probes cover close, two-repository accept and
   claiming after acceptance. They must run without skips. These are an early
   check only. Carry out the full DT-5 task inventory, both command paths,
   refusal and restart checks, RS1.3 and cross-repository replay before
   accepting evidence. Report remaining counterexamples to the orchestrator.
   Recheck DT-6 on the same wheel before integrated review.
5. Keep the trial clone private with no writable remote. If repeat_comparison
   is true, the result covers only the original dispatched SHA. Reconcile
   changes before acceptance. Never promote or push this trial branch. Record
   the private head, Astrid input, Otto fixture and wheel digest in Otto's
   dev/projects/declared-transitions/evidence/dt-5.md. Settlement requires
   that evidence on Otto main, the checked task and an exact RELEASE receipt.
