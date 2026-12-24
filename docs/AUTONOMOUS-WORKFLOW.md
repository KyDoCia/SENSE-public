# Resumable creative and verification workflows

SENSE provides a bounded local workflow runner, not an unrestricted coding agent.
It can route a task, recover relevant historical evidence, optionally request a model
proposal and a separate reviewer proposal, execute an authorized creative build,
and run strict preflight. Model output is text only; it neither runs tools nor
modifies a project. A failed reviewer model call blocks progress; a review's text
is advisory, not a guarantee. Native preflight determines the scoped pass/fail.

## Quickstart (Python 3.10+)

Install from this source checkout with python -m pip install . then create an example:

    python examples/creative-preflight/build_demo.py --out creative-demo
    sense workflow start "Verify the website and animated model" --root creative-demo --manifest sense.preflight.json

The result includes a workflow ID, completed stages and observed verification
report. To resume a failed verification after fixing files:

    sense workflow resume WORKFLOW_ID --root creative-demo
    sense workflow status WORKFLOW_ID --root creative-demo
    sense workflow memory "website" --root creative-demo
    sense workflow evidence EVIDENCE_ID --root creative-demo

A successful run is a historical checkpoint; resuming it does not assert that
files remain unchanged. Start a new run for fresh verification.

## Software test recipe

Execute an explicitly reviewed test command (arguments must come last):

    sense workflow start "Run regression suite" --root . --allow-command --verify-command python -m unittest discover -s tests -q

Resume with --allow-command. The executable is trusted and may modify files or access network; this is not a sandbox. Only its exit status and duration are stored, not its output. Model responses cannot change the command.

## Creative production

Install trusted Sculta and Blender binaries separately, on PATH. Source DSL
must be reviewed; no model-generated DSL is executed automatically.

    sense workflow start "Build and verify a rotating 3D asset" --root . --source examples/sculta/box.sculta --output delivery --spin --allow-blender

An original GLB can also be used as source without Sculta. Stages: plan, build,
verify. Build uses existing strict Sculta export, fixed Blender worker and
no-overwrite delivery; verify independently checks the exported artifact hashes
and re-runs the Blender and GLB gates. The generated output directory is not
deleted on later failures. If a crash happens after build publication but before
its checkpoint, start a fresh workflow with a new output directory, or verify
the existing output separately. No general project rollback is implemented.

## Optional model review

    sense workflow start "Review website delivery" --root creative-demo --manifest sense.preflight.json --target ollama:YOUR_LOCAL_MODEL --allow-model

With a target, proposal and review stages run before actual tool stages.
An optional --review-target provider:model selects a separate reviewer target.
There are at most two calls per successful workflow attempt, each limited by
--max-tokens (default 512 requested tokens, not a billing guarantee). Resume
does not repeat successfully checkpointed stages. Retrying an interrupted model
call may incur another request. External gateways require --allow-gateway;
use approved free routes and local-only settings for confidential data. No
automatic paid fallback. --share-memory explicitly forwards a bounded summary
of relevant historical evidence; otherwise only the explicit task, bundled
instructions and earlier proposal text go to models.

## Persistence and recovery

The project-local .sense/workflows.sqlite3 stores tasks, model drafts,
checkpoints and actual preflight reports. It is excluded from Git by default
in SENSE's own checkout; add .sense/ to other projects' ignore rules. Do not
submit confidential tasks or secrets to model providers. Keep the database
private and back up/delete it according to local needs.

SQLite transactions atomically record each successful checkpoint, or a failed
verification plus its evidence. A running owner prevents a second worker
claiming the same job. After a confirmed worker crash, use resume --recover
only when the old process and subprocesses have stopped. Fencing prevents
stale checkpoint writes; it cannot stop a still-running external executable.
No automatic crash takeover or exactly-once invocation is promised.

Evidence records retain both failed and passed completed preflight checks and explicit command outcomes.
Search ranks bounded samples of the latest 1,000 stored reports by lexical relevance and returns
up to 20 summaries. Full evidence is accessible by ID. SHA-256 covers the
canonical stored report (not a signature, nor proof against database
tampering). A historical result does not establish the current state of
source files, and no model conclusion is recorded as a verified fact.
No autonomous weight training or cross-project memory is implied.

## Verification

    python -m unittest discover -s tests -v

Tested fault cases include missing website dependencies, resuming without
repeating a completed proposal, permission denial, interrupted worker claim,
database symlink rejection, and historical memory retrieval. Live Blender
4.3.2 was used with a GLB source in a full checkpointed workflow. Existing
Sculta/Blender integration is separately reproducible using
scripts/test_creative_chain.py. Actual model inference remains unverified;
model and graph adapters use loopback/mock tests.
