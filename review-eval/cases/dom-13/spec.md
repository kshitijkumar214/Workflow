# Linked issue: Wake the calling model when a delegated turn finishes

> **Follows:** #4 (Ops CLI and routing skills), PR #11. Builds on #1 (detached turn runner) and #3 (MCP server).

## Problem Statement

dom runs every delegated turn as a detached `dom _run-turn` process. `start_session` / `continue_session` wait up to `wait_seconds` (max 50 s) and then return `status: "running"` with a handle. After that, the caller only learns the result by calling `wait_turn` or `get_session` itself. Nothing tells the caller the turn has finished:
- dom sends no MCP notification on completion.
- A stdio MCP server cannot start a new model turn in the harness.

We hit this in practice. An orchestrating model started review sessions through dom and then ended its own turn while they ran. The delegated turns completed and their results were saved, but nothing woke the orchestrator. The results sat unread until the human prompted it by hand. Anyone using dom for long or fanned-out delegations can hit the same thing.

PR #11 (#4, plan section 8a) reduces the risk by telling the model about it:
- Both routing skills and the `dom mcp` server instructions now say dom never notifies, and that the model must keep calling `wait_turn` until a turn is done before ending its turn.
- Every `running` turn response carries a `running_hint` with the `turn_id` to poll.

This is guidance only: a model can still end its turn early. This issue is for a real completion wake-up. A secondary question is whether turns orphaned by a caller that is gone should be stopped automatically.

## Options to Evaluate

### Waking the caller
1. **`dom wait <session-id|turn-id>`, run as a harness background task.**
   - A CLI command that blocks until the turn finishes, then prints the final status and output (or a pointer to `dom logs` when large).
   - The model runs it as a background shell task. For example, Claude Code's Bash `run_in_background` invokes the model again when the command exits, so the harness's own mechanism provides the wake-up.
   - Fan-out: one background `dom wait` per handle, or `dom wait --all <ids…>` / `--any`.
   - The routing skills would then recommend this pattern for long turns.
   - To verify: whether Antigravity's CLI, IDE and Remote Control have an equivalent background-task mechanism that wakes the model.
2. **Harness hooks.** For example, a Claude Code `Stop` hook that blocks the model from ending its turn while turns it started are still running, or reminds it to collect them.
   - Needs dom to link turns to the caller's harness session, such as a harness session id passed at `start_session` or taken from the environment.
   - Needs hook installation to fit the constraints below.
3. **MCP notifications or resource subscriptions on completion.**
   - dom would emit a notification, or a resource-updated event for a per-turn resource, when a turn finishes.
   - To verify: whether Claude Code and Antigravity start a model turn when one arrives. If they do not, this option alone does not solve the problem.

### Stopping orphaned turns (secondary)
4. **Owner lease.** `dom mcp` keeps a heartbeat for the turns it started. A runner cancels itself if no `dom mcp` has picked the turn up within a configurable grace period, so turns survive reconnects but orphans are reclaimed.
   - Limitation: it cannot tell "caller ended its turn but the harness session is still open" from "still working".
5. **Opt-in cancel-on-disconnect.** A `start_session` flag such as `cancel_on_disconnect: true`, so a turn that cares more about not running unattended than about surviving a reconnect is cancelled when its `dom mcp` exits.

## Constraints

- **Turns must keep outliving the caller by default.** #3 requires that detached `_run-turn` processes are never terminated when the MCP client disconnects, so harness restarts and Remote Control reconnects never abort in-flight work (also #4 user story 13). Any lifetime binding (options 4 and 5) must be opt-in, or must tolerate reconnects.
- **dom changes harness configuration only through the harness's own CLI** (established in #4). It never edits harness config files directly, because Claude Code rewrites `~/.claude.json` under its own lock. Hook installation (option 2) needs a native CLI path or a deliberate, documented exception.
- **dom stays a generic delegation primitive with no workflow-specific logic** (#4 user story 11).
- **macOS and Linux only**, as for v1.
- Existing MCP tool contracts change only additively.

## Acceptance Criteria

- Choose the wake-up mechanism or mechanisms after verifying each against the installed Claude Code and Antigravity versions. Record which surfaces (CLI, Desktop/IDE, Remote Control) each one wakes and which it does not.
- With the chosen mechanism, a calling model that starts a long delegated turn and ends its own turn is woken when the turn finishes. It can then read the result with no human prompt, on Claude Code CLI at least, and on every other surface where the mechanism is shown to work.
- Fan-out works: a caller that started several turns is woken per turn or once all are done, as designed, and can collect every result.
- Default behaviour is unchanged: with no new flag, a turn still survives MCP client disconnects and Remote Control reconnects. The existing disconnect-resilience tests still pass.
- If orphan stopping is in scope: it is opt-in or reconnect-tolerant, the chosen policy is documented, and tests cover a reconnect within the grace period (the turn survives) and an abandoned turn (it is cancelled).
- Update the routing skills, `dom mcp` server instructions and README to describe the new pattern. The no-notification guidance from #4 is kept for surfaces the mechanism does not cover.
- Automated tests use the fake-CLI seam and isolated XDG/HOME conventions from #1-#4. A manual acceptance row is added for each harness surface.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

Closes #12

## Summary

Adds `dom wait` so interactive Claude Code and Antigravity sessions can launch `dom wait <turn_id>` as a background shell task and be woken automatically by the harness when a delegated turn finishes, while keeping `wait_turn` polling as the fallback for non-interactive surfaces (print modes, Codex, or shell-restricted sessions) and preserving detached turn survival on MCP client disconnect.

### Changes
- **Shared executable resolution (`internal/platform/platform_unix.go`, `internal/cli/harness.go`):** Moved `domExecutable` logic into `platform.SelfExecutable()` so both `cli` and `mcpserver` resolve the absolute `dom` binary path (for Desktop/IDE environments with minimal `PATH`).
- **Multi-target engine wait (`internal/engine/wait.go`):** Added `WaitTarget` and `(*Engine).WaitTurns(ctx, targets, any)` supporting single, `--all`, and `--any` waits, immediate return for already-terminal targets, per-session-per-tick reconciliation, and fast-fail `not_found` on missing/pruned targets. Refactored `(*Engine).WaitTurn` to wrap `WaitTurns`.
- **`dom wait` CLI (`internal/cli/cli.go`, `internal/cli/wait.go`):** Added `parseArgsRange` and `dom wait [--all | --any] [--timeout D] [--json] <session-id|turn-id>...` with target deduplication, `0`/`1`/`2` exit codes (always exiting `0` when a turn reaches any terminal status including `failed`/`timed_out`/`cancelled`), `dom logs` truncation pointers, and `SIGINT`/`SIGTERM` handling that leaves detached turns running.
- **MCP server instructions & `running_hint` (`internal/mcpserver/server.go`, `internal/mcpserver/tools.go`):** Added `Options.DomPath` (defaulting to `platform.SelfExecutable()`), dynamically built `serverInstructions`, and updated `running_hint` to emit the shell-quoted absolute `<dom> wait <turn_id>` command while retaining `wait_turn` fallback guidance.
- **Routing skills & documentation (`internal/cli/assets/claude/SKILL.md`, `internal/cli/assets/agy/SKILL.md`, `README.md`):** Updated both `dom-routing` skills with background `dom wait` single-turn and fan-out instructions plus `wait_turn` fallback; documented `dom wait`, the surface wake-up matrix, and manual acceptance rows in `README.md`.
- **Tests (`internal/engine/basic_test.go`, `internal/cli/sessions_test.go`, `internal/cli/install_test.go`, `internal/mcpserver/server_test.go`):** Added unit and `domtest` CLI tests for `WaitTurns` and `dom wait`, and updated skill and MCP server instruction/`running_hint` assertions.

## Behaviour Notes
- Existing MCP tool input/output schemas and default detached-turn disconnect resilience are unchanged.
- Orphan stopping remains out of scope; detached `_run-turn` processes continue to outlive caller disconnects by default.

## Verification
- Ran `go vet ./...` — passed (exit 0).
- Ran `go test -race ./...` — all packages passed (exit 0), including `internal/engine`, `internal/cli`, `internal/mcpserver`, and `internal/platform`.
- **Not verified in this environment:** Live manual acceptance rows in `README.md` (interactive Claude Code CLI/Desktop/Remote Control, Antigravity CLI/Desktop/IDE/Remote Control, and print-mode fallback) require signed-in harness sessions and a person.
