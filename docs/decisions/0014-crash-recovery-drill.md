# 0014 Crash recovery is tested by killing a process

Status: accepted, 2026-12-29

## Context

"If the server is stopped halfway, the work resumes after restart" is part of Milestone 1's definition of done. Unit tests that run workflows inside the test process cannot show this: nothing is really cut off.

## Decision

- `tests/test_crash_recovery.py` runs approved work in a separate process (`tests/crash_drill.py`) on a database of its own (`ziva_crash_drill`, with its own DBOS system database), using the fake model.
- That process finishes task 1, enters task 2's model call, and is killed without warning (`SIGKILL`), as a power cut would. The test checks the state left behind: task 1 done with its document, task 2 running, its run still marked running.
- A second process starts DBOS, which resumes the interrupted work. The test checks that the objective ends `done`, that the model was called once (for task 2 only), that task 1 has one run and one document, and that the cut-off run is closed as interrupted, with a `run.interrupted` audit entry.
- The drill is part of the normal test run and costs nothing.

## A bug it found

After a crash, the cut-off run stayed marked as running, and the budget counts a running run at its full limit until it times out (ADR 0007). The resumed task was therefore refused for budget for about six minutes. Now each durable step closes the runs of its own task that a crash cut off (`close_interrupted_runs`) before trying again, keeping the cost they had reached. This is safe only inside a durable step: DBOS runs a workflow on one server at a time, so no such run can really still be going. With the fix disabled, the drill fails ("STATUS failed", no model request); with it, the drill passes.

## Consequences

- An interrupted run's recorded cost covers the requests that finished before the crash. A model request in flight when the server died may have been billed by the provider without being recorded. This is rare and small (at most one request), and stays within the task's limit.
