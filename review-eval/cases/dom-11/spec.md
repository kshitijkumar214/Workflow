# Linked issue: [4/4] Ops CLI (install, doctor, session management) and global per-harness routing skills

> **Stack:** Issue 4 of 4 — Depends on #2 (Provider CLI Adapters) and #3 (Local Stdio MCP Server). Completes v1 of `dom`.

## Problem Statement

Even with a complete MCP server and provider adapters, users still need an effortless, reliable way to wire `dom` into Claude Code and Antigravity (including GUI Desktop apps whose stripped `PATH` often misses user-installed binaries), diagnose missing CLIs or broken logins before delegating tasks, inspect or cancel sessions directly from a terminal, and equip both harnesses with clear routing skills so models choose accurately between native subagents and cross-provider delegation.

## Solution

Add the human-facing operations CLI subcommands (`install`, `uninstall`, `doctor`, `sessions`, `logs`, `cancel`, `prune`) to the `dom` binary alongside embedded global routing skills for Claude Code and Antigravity, and verify v1 across all supported Claude Code and Antigravity surfaces (CLI, Desktop/IDE, and Remote Control). The installer resolves the absolute executable path of `dom`, idempotently registers `dom mcp` and installs global routing skills without disturbing existing harness configs, while `dom doctor` checks CLI readiness, auth, MCP wiring, and configuration health end to end.

## User Stories

1. As a first-time user installing `dom`, I want `dom install` to idempotently register `dom mcp` (using the resolved absolute path to the `dom` binary) and install global routing skills in Claude Code and Antigravity, plus create a commented default user config if none exists, so that `dom` works across CLI, Desktop, IDE, and Remote Control immediately.
2. As a user cautious about automated edits to my harness configurations, I want `dom install --dry-run` and `dom uninstall --dry-run` to preview exact planned changes without modifying any files, and real runs to preserve all unrelated MCP servers, settings, and existing user `dom` configs untouched.
3. As a user targeting only one harness, I want flags (`--claude`, `--agy`) on `install` and `uninstall`, so that I can opt into or remove specific harnesses individually.
4. As a user uninstalling `dom`, I want `dom uninstall` to cleanly remove `dom`'s MCP registration and routing skills without touching unrelated configurations or deleting my session history unless I explicitly pass `--purge`, so that removal is safe and reversible.
5. As a user troubleshooting why a model call or surface failed, I want `dom doctor` to check `claude`, `agy`, and `codex` binary discovery, version/read-only capability, authentication readiness, `dom` MCP registration (including verifying the registered binary path exists and is executable), routing skill presence, user config/alias validity, and data directory permissions, printing clear pass/warn/fail checks with exact remediation steps.
6. As a user checking past or running delegations from my terminal, I want `dom sessions` (with filters for `cwd`, `status`, `provider`, and `--json` output) and `dom logs <session-id>` (showing metadata, per-turn details, clean outputs, or `--raw` CLI streams), so that I can inspect everything out of band.
7. As a user recovering from a runaway or unwanted background run, I want `dom cancel <session-id|turn-id>` (cascading to active child turns by default, with `--no-cascade` option), so that I can stop active runs directly from the shell.
8. As a user reclaiming disk space or cleaning old artifacts, I want `dom prune` (honoring configured TTL or explicit `--older-than` / `--session` flags, while refusing to delete active sessions unless forced), so that storage stays tidy.
9. As a Claude Code user asking for Claude, Gemini, or Codex models (e.g., *"launch a Neon on medium"*), I want an automatically installed global Claude Code routing skill telling Claude Code to use native subagents for Claude models and `dom` for Antigravity/Gemini and Codex/OpenAI, defaulting to `read-only`, passing workspace `cwd`, and paginating large outputs cleanly via `get_session`, so that routing works consistently across repos and ad-hoc tasks.
10. As an Antigravity user asking for different Gemini models/efforts or for Claude/Codex models, I want an automatically installed global Antigravity routing skill telling Antigravity to use native subagents only when the requested model and effort match the active session, and to use `dom` otherwise, so that requesting a different Gemini model or effort never silently runs on the wrong inherited model.
11. As a user running workflows like the Engineering plugin on Claude Code or Antigravity, I want `dom` to behave as a clean generic delegation primitive with zero workflow-specific logic, so that structured workflows can store returned `session_id`s and orchestrate multi-round cross-family reviews seamlessly.
12. As a future Codex-as-caller adopter, I want clear documentation showing how to add `dom mcp` (with `DOM_*` `env_vars` forwarding) and routing instructions to Codex's configuration later with zero changes to `dom` core.
13. As a user running Claude Code Remote Control (mobile/web) or Antigravity Remote Control, I want `dom` delegations initiated from remote sessions to run locally using my local subscriptions, complete reliably across reconnects, and return readable outputs cleanly, so that my cross-model workflow works away from my desk.
14. As a user with existing harness setups and custom `dom` preferences, I want `dom install` and `dom uninstall` to preserve all unrelated MCP servers, settings, and my existing `dom` config file intact, so that running setup or removal never disrupts my environment.

## Implementation Decisions

- **Single Binary Subcommand Dispatch:** Extend the root `dom` CLI entry point to dispatch cleanly between `mcp` (Issue 3), `_run-turn` (Issue 1), and human ops commands (`install`, `uninstall`, `doctor`, `sessions`, `logs`, `cancel`, `prune`, `version`), returning descriptive exit codes and supporting `--json` where appropriate for automation/scripting.
- **Installer & Uninstaller (`install` / `uninstall`):**
  - Embed the global Claude Code and Antigravity routing skill contents directly into the compiled Go binary so `install` works offline from a single binary with zero external asset dependencies.
  - Resolve the absolute executable path of the running `dom` binary (resolving symlinks safely) and write that absolute command path into harness MCP configs so GUI Desktop apps succeed regardless of minimal shell `PATH`.
  - Support Claude Code's user-level MCP configuration and global skills directory (preferring documented native CLI registration or safe atomic JSON updates preserving all unrelated keys/servers) and Antigravity's global MCP configuration and global skills directory (handling empty/missing config files cleanly).
  - Create a commented default TOML configuration in the XDG user config directory only if absent; never overwrite an existing config.
  - Ensure `install` is idempotent across repeated invocations, supports `--dry-run` and harness selector flags (`--claude`, `--agy`), and ensures `uninstall` removes only `dom`-owned entries/skill artifacts (preserving session data unless `--purge` is passed).
- **Diagnostics Command (`doctor`):** Run non-destructive checks across:
  - `dom` binary and version/config parse validity (including validating configured aliases resolve cleanly).
  - XDG config and data directory readability/writability.
  - Harness MCP registration and routing skill presence for Claude Code and Antigravity, verifying registered binary paths exist and match an executable `dom` binary.
  - Provider CLI availability, version/read-only support, and authentication readiness via Issue 2's adapter readiness probes for `claude`, `agy`, and `codex` (reporting missing/unauthenticated providers with actionable user login commands without failing the whole report silently).
- **Session Inspection, Cancel, and Prune Commands (`sessions`, `logs`, `cancel`, `prune`):** Wrap Issue 1's store, coordinator, cancellation, and pruning APIs for terminal use (`sessions` table + filters + `--json`; `logs` supporting turn selection, clean vs. `--raw` output, and pagination/full streaming; `cancel` cascading by default with `--no-cascade`; `prune` supporting dry-run, `--older-than`, and `--session` while protecting active sessions).
- **Global Per-Harness Routing Skills:** Author concise, focused skills for Claude Code and Antigravity specifying:
  - Advisory same-provider vs. cross-provider routing rules (Claude Code: native subagents for Claude models, `dom` for Antigravity/Codex; Antigravity: native subagents only when active model and effort match, `dom` for different Gemini models/efforts or Claude/Codex).
  - Permission discipline (`read-only` default, `workspace-write` only when edits/tests are needed, `max_child_permission` only when launching read-only orchestrators that spawn writable children).
  - Async wait pattern (`wait_seconds` default, `wait_seconds: 0` for parallel fan-out, `wait_turn` for long-running turns) and `get_session` pagination when responses exceed the inline cap.
  - Explicit session reuse via `continue_session` for follow-ups and multi-round tasks.
- **v1 Surface & Integration Acceptance Checklist:** Verify live end-to-end flows (using real authenticated local CLIs) covering: Claude Code CLI, Desktop Code tab, and Remote Control delegating to Neon (`agy`) at medium effort and Codex (`codex`); Antigravity CLI, Desktop/IDE, and Remote Control delegating to a different Gemini model/effort and Claude; 3-layer nested delegation; read-only vs. workspace-write lock behavior; and reconnect survival.

## Testing Decisions

- **What Makes a Good Test:** Automated tests execute the compiled `dom` CLI binary in isolated temporary `HOME` and XDG config/data directories alongside Issue 1's fake-CLI seam, asserting on actual stdout/stderr output, exit codes, and resulting harness/user files on disk without testing internal helper functions.
- **Modules Tested:** `install`, `uninstall`, `doctor`, `sessions`, `logs`, `cancel`, `prune`, embedded global routing skill templates, and live end-to-end surface acceptance (via opt-in live smoke checks).
- **External Behaviors Verified:**
  - `dom install --dry-run` making zero filesystem writes while accurately reporting intended changes.
  - `dom install` registering `dom` with its absolute binary path alongside pre-existing unrelated MCP servers (preserving unrelated JSON keys intact), installing global skills for Claude Code and Antigravity, creating default config if missing while preserving existing config, and remaining idempotent on rerun.
  - `dom uninstall` removing only `dom` MCP entries and skills while keeping unrelated MCP servers and session history intact (and purging session data only with `--purge`).
  - `dom doctor` reporting healthy, missing-binary, unauthenticated-CLI, and missing-MCP-registration states accurately using fake-CLI binaries and controlled isolated harness config directories.
  - `dom sessions`, `dom logs` (clean and `--raw`), `dom cancel` (cascading and `--no-cascade`), and `dom prune` operating accurately against real persisted sessions created through `dom mcp`.
  - Opt-in live manual/smoke acceptance matrix verifying Claude Code (CLI, Desktop Code tab, Remote Control) and Antigravity (CLI, Desktop/IDE, Remote Control) end-to-end.
- **Prior Art:** Reuses the fake-CLI subprocess seam and isolated XDG / `HOME` directory test conventions established in Issues 1, 2, and 3.

## Out of Scope

- Automated `dom install` / `dom uninstall` wiring for Codex-as-caller (documented for post-v1 manual/follow-up adoption; Codex is target-only in v1)
- Non-coding chat tabs (e.g., general Claude Desktop Chat)
- Custom GUI, web dashboard, or workflow-specific plugin modifications
- Windows installer/service registration (v1 targets macOS and Linux)

## Further Notes

- **Grilling Decisions Captured Here:**
  - **Q1/Q4:** Global per-harness routing skills complete the hybrid architecture (MCP + thin CLI + routing skills) with advisory same-provider routing.
  - **Q2/Q3:** Targets macOS and Linux in v1; installs for Claude Code and Antigravity (CLI, Desktop/IDE, Remote Control), leaving Codex-as-caller cleanly addable later via Codex's `config.toml` (`env_vars` forwarding for `DOM_*`) + global instructions with zero changes to `dom` core.
  - **Q21:** Single-binary ops CLI (`install`, `uninstall`, `doctor`, `sessions`, `logs`, `cancel`, `prune`) using absolute binary paths for GUI Desktop `PATH` reliability and never destructively overwriting user config or unrelated MCP entries.
- **Live Acceptance Note:** Because shell execution was unavailable during Discovery, verify live Remote Control and Desktop GUI surface behaviors directly on macOS/Linux during final acceptance testing of Issue 4 (including checking Claude Code and Antigravity MCP config schemas against the installed versions).

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

## Summary

Adds the human ops CLI and the embedded routing skills (issue #4).

- `dom install` / `dom uninstall` register `dom mcp` with Claude Code (`claude mcp add-json/remove --scope user`) and Antigravity (`agy mcp add/remove`) through their own CLIs, using the absolute, symlink-resolved path of the running `dom`. dom never writes the harness config files; it only reads them to see the current entry. With no `--claude` / `--agy` flag only detected harnesses are acted on and the others are reported as skipped. `--dry-run` runs the same flow, prints the exact argv and paths, and writes nothing.
- One dom-owned routing skill (`dom-routing`) per harness is embedded in the binary and written to `<Claude config dir>/skills/dom-routing` (`CLAUDE_CONFIG_DIR` honoured) and `~/.gemini/config/skills/dom-routing`. install rewrites it to the embedded version; uninstall removes only that directory.
- install creates a fully commented default `config.toml` (exclusive create, never overwrites). `uninstall --purge` removes only the data dir, never `config.toml`, and refuses while a turn is running.
- `dom doctor [--json]` checks the dom binary, config, config/data dirs, each detected harness (MCP entry and skill) and each provider CLI. Missing or signed-out providers warn; a broken config, unusable dir, or a missing/broken registration or skill for a detected harness fails (exit 1).
- `dom sessions`, `logs`, `cancel`, `prune` run on the existing engine: `logs` prints full clean output (or `--raw`, or one `--offset/--max-bytes` slice); `cancel` takes a session or turn id (cascades unless `--no-cascade`); `prune` takes `--older-than` (Go duration or `Nd`), `--session`, `--dry-run`, and never removes a session with a running turn (no `--force`).
- `dom version` and the MCP server's implementation version now share one variable, `internal/version.Version` (overridable with `-ldflags -X`).
- Engine: `Prune(ctx)` became `Prune(ctx, PruneRequest) (PruneResult, error)` (older-than, single session, dry run; returns removed and skipped-active ids). The only production caller (`lazyPrune`) is updated. `store.OpenReadOnly` lets `uninstall --dry-run --purge` inspect the data dir without creating it.
- README: "Install & operate", "Using dom from Codex (post-v1, manual)" and the manual v1 acceptance checklist.

## Behaviour changes to disclose

- `dom <anything other than mcp/_run-turn>` used to print `usage: dom mcp` and exit 2; it now dispatches the ops commands. No args, `--help` and unknown commands still print usage and exit 2.
- Flags may follow positionals (`dom logs <sid> --raw`).
- A dry-run prune and `logs`/`sessions`/`cancel`/`prune` use `engine.Open`, so they may settle a crashed runner's turn (same write `ListSessions` already does) and create the data dir if absent. `install`, `uninstall` (including `--dry-run --purge`) and `doctor` never call `engine.Open`.
- `uninstall` on an invalid `config.toml` warns and falls back to defaults so removal is never blocked; `install` fails fast instead.

## Verification

Run locally on this branch (no CI workflow exists in the repo):

- `go build ./...`, `go vet ./...`, `go test ./...`: pass.
- `go test -race ./internal/cli/... ./internal/engine/...`: pass.
- `go test -tags live ./internal/cli -run Live`: pass against the real claude 2.1.288 and agy 1.5.30 in an isolated `HOME` (install, `claude mcp get dom`, `agy mcp list`, skills present, doctor, uninstall).
- Automated tests run the compiled `dom` / `domtest` binaries with isolated `HOME`/XDG and a mock claude/agy/codex (`mockcli` now emulates `mcp add-json/add/remove` on the real file locations and mirrors observed exit codes).

## Not verified / needs a human before merge

- Claude Desktop Code tab / Remote Control and Antigravity IDE / Remote Control reading the same user-scope MCP config and global skills: not run (headless Linux VM). Covered by the README acceptance checklist.
- Claude Code loading skills from `$CLAUDE_CONFIG_DIR/skills` when that variable is set: the path is derived from the claude binary and `claude mcp add-json` honours the variable, but the skill load was not observed. In the checklist.
- 3-layer nesting, write-lock and reconnect through the real harnesses: manual checklist.
- macOS: not run; the code uses the existing platform seams only.
- Antigravity global skills path was verified by a runtime probe with agy 1.5.30; a future agy release could move it (doctor's skill check and the live test would surface that).
- Install depends on the harness CLIs' `add`/`remove` argv and exit codes (claude `add-json --scope user`, "already exists" exit 1); a future CLI change breaks install. The `agy mcp remove` of a missing entry is not exercised by dom (it only removes found entries).
