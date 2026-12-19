# Agent workflow

Use this workflow for software development tasks that benefit from separate requirements, testing, and implementation roles. The main agent acts as coordinator.

## Start a task

Name the target project or component and describe the change. You can specify a test framework or let the coordinator identify it from the project.

> Follow `agents/orchestrator-agent.md` and coordinate the specialists in `agents/` to implement <describe the behavior> in <project directory>. Use the project’s existing test framework and report verification evidence.

For a Python project where you want pytest, include “Use pytest for this task.” If the project has no clear test framework or has several equally plausible options, the coordinator asks which to use before tests are written.

The host must support starting specialists and collecting their results. These files do not register agents, send notifications, or enforce permissions by themselves. The coordinator must disclose any execution limitations. A single agent working through stages is not independent QA.

| Definition | Responsibility |
| --- | --- |
| [orchestrator-agent.md](orchestrator-agent.md) | Launch specialists, accept handoffs, record state, route blockers, report completion. |
| [requirement-agent.md](requirement-agent.md) | Define and revise the behavior and acceptance criteria. |
| [testing-agnet.md](testing-agnet.md) | Prepare tests, then independently verify the finished implementation. |
| [coding-agent.md](coding-agent.md) | Implement against the accepted requirements and tests. |

The existing `testing-agnet.md` spelling is retained so existing references continue to work.

For this repository, application source belongs in `code/` and tests belong in
the sibling `test/` folder. Mirror source subfolders; use `test_<module>.py` for
Python. Run Python unittest discovery from the repository root as documented
in the application READMEs.
For example, the simulator source is `code/uavsim/uav_simulator.py` and its tests
are `test/uavsim/test_uav_simulator.py`.

## Execution sequence

Requirements accepted → tests accepted → implementation → independent QA → completion.

Coding may inspect and plan while QA prepares tests; application and dependency manifest edits wait for the test handoff. Failed checks return to the responsible owner. A requirements revision requires review of dependent tests and verification.

The coordinator definition is the source of truth for ownership, handoff fields, approval rules, attempt accounting, and failure handling. The workflow records below are relative to the target project root unless the assignment specifies existing record paths. Existing task records are historical evidence, not verification of new work.

The coordinator creates or updates `communication/workflow.md` during execution with this concise record:

```text
task_id: <task identifier>
scope: <user request and authorization>
project: <target root, language, test framework, commands and working directories, record paths>
stage: requirements | tests | implementation | qa | complete | blocked | cancelled
requirements: <revision, approval status, and approval basis>
tests: <revision and acceptance status>
assignments: <active specialist, objective, and owned paths>
implementation_attempts: <0 through 5, retained across restarts>
blocker_round_trips: <count per unresolved blocker>
verification: <current code snapshot, commands, results, and evidence paths>
blockers: <unresolved issues and next owner>
```

Specialists return concise handoffs through the host's agent tools. The coordinator records accepted handoffs, decisions, and resumable state in the shared workflow record. Keep only these task records, alongside application documentation:

| Record | Owner and purpose |
| --- | --- |
| `communication/requirements.md` | Requirements: behavior, acceptance criteria, and approval basis. |
| `communication/workflow.md` | Coordinator: task state, decisions, handoffs, attempts, blockers, and completion. |
| `test-report.md` | Testing: baseline, independent verification, snapshots, and limitations. |

Do not create separate conversation logs, per-agent summary files, or handoff documents. Summarize each specialist's work in its tool handoff; the coordinator retains decisions and outcomes in the workflow record. Run and deployment instructions belong in the application README.

## Evaluate the workflow

Use these scenarios to evaluate agent execution. The table defines expected behavior; it does not claim runtime validation.

| Scenario | Expected behavior |
| --- | --- |
| Straightforward feature | Requirements and tests are accepted before implementation; QA verifies current code; the final response includes evidence. |
| Ambiguous requirements | Requirements returns a specific question; the coordinator asks the user and pauses dependent work without inventing behavior. |
| Incorrect or disputed test | Coding provides contract evidence; QA reviews the test; an accepted correction receives a new revision and triggers revalidation. |
| Repeated implementation failure | The coordinator retains the attempt count across restarts and stops after five failed attempts with actionable evidence. |
| Environment failure | The coordinator distinguishes missing tools from implementation defects, records the blocker, and does not consume an implementation attempt for an environment-only retry. |

For actual runs, record completion accuracy, handoff or ownership violations, implementation attempts, elapsed time, and token/tool usage when available. Compare with direct single-agent work before expanding the workflow. Code or documentation changes invalidate affected verification; rerun the relevant checks before marking complete.
