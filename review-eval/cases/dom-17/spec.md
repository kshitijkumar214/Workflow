# Linked issue: Show intermediate assistant progress milestones live in dom wait

## Problem Statement

While watching a delegated turn with `dom wait` (live activity feed from #9 / PR #14), agents often emit short intermediate assistant messages between tool calls or while waiting on subagents—for example, summarizing what they just found, explaining the next step, or noting that one reviewer finished while waiting on others.

Today, none of those intermediate assistant messages appear live in `dom wait`:
- Across `agy`, `claude`, and `codex`, intermediate assistant text is streamed live by the provider CLI, but Dom only overwrites the transient `progress.json` snapshot and never records it in the turn's activity stream (`activity.jsonl`).
- On `agy`, the terminal `result.response` concatenates every assistant message from the turn, so all of those intermediate updates dump in bulk at the very end below `✓ completed`, where they are no longer actionable and clutter `output.txt`.
- On `claude` and `codex`, intermediate messages are lost from `dom wait` altogether because `output.txt` only contains the final assistant message.

As a result, someone watching a multi-minute turn sees long stretches of silence (or only generic `1 other tool use` / `still running` lines) instead of the agent's own concise progress updates while the turn is actually running.

## Solution

Surface completed top-level assistant messages as live, single-line milestones in `dom wait` text mode across all three providers (`agy`, `claude`, and `codex`), and align `agy`'s `output.txt` with `claude` and `codex` so intermediate chatter is not repeated at completion.

When an agent finishes an assistant message during a turn:
1. The provider adapter emits a provider-agnostic activity event for that completed top-level message (never mid-stream token deltas, internal reasoning, or subagent-nested chatter).
2. The runner normalizes and truncates the message text (stripping leading code fences, collapsing whitespace to one line, capping at ~140 characters with `…`, and dropping blank/code-only messages) before persisting it to `activity.jsonl`.
3. `dom wait` renders each message immediately as a milestone line prefixed with `› ` and an `mm:ss` elapsed timestamp, flushing any pending folded routine summary first and resetting the 2-minute heartbeat without incrementing `tool uses`.
4. At completion, `agy` writes only its final assistant message step to `output.txt` (falling back to `result.response` if no message step was streamed), matching `claude` and `codex` while keeping `raw.log` completely untouched.

### Reference Examples Across Situations

**1. Workflow / multi-agent coordination (the original Issue #15 scenario):**
```text
▶ Review manager · agy gemini-4-neon-medium medium · turn c403e38e970faf5c09270919-2
00:08 explored 2 files (reviews) · ran 1 command · 1 other tool use
00:56 edited .workflow-runs/issue-9-activity-visibility/reviews/ledger.md
00:56 ↳ subagent Correctness Reviewer R2 started
00:56 ↳ subagent Spec Reviewer R2 started
00:56 ↳ subagent Standards Reviewer R2 started
00:57 › Recorded Round 1 dispositions in ledger.md and launched fresh Correctness, Spec, and Standards reviewers for Round 2. Waiting for their…
02:10 › Standards reviewer (Round 2) finished with no findings. Waiting on the Correctness and Spec reviewers.
02:48 › Spec reviewer (Round 2) finished. Waiting on the Correctness reviewer.
03:45 › All three Round 2 reviewers have finished. Launching the verifier sub-agent to check the surviving findings.
03:45 ↳ subagent Finding Verifier R2 started
05:02 edited .workflow-runs/issue-9-activity-visibility/reviews/round-2.md
05:06 edited .workflow-runs/issue-9-activity-visibility/reviews/ledger.md (+1 more edit) · 1 other tool use
05:13 › Round 2 review is complete with no open Blocker, Major, or Design findings. VERDICT: CLEAN
✓ completed in 5m14s · 15 tool uses · 2 files edited
Round 2 review is complete ... VERDICT: CLEAN
```

**2. General debugging / coding session:**
```text
00:12 explored 4 files (internal/adapters) · 2 searches
00:14 › Found the root cause in the stream parser — the buffer wasn't reset on EOF. Updating it and adding a regression test.
00:29 edited internal/adapters/agy.go
00:41 ran go test ./... ✗
00:44 › TestAgyParser failed on an empty response edge case; fixing the fallback condition now.
00:58 ran go test ./... ✓
```

**3. Codebase exploration / research session:**
```text
00:18 explored 6 files (internal/cli, internal/engine)
00:20 › I've mapped the CLI and engine wait loop; checking the three provider adapters next to see how each streams stdout.
00:35 explored 3 files (internal/adapters)
```

**4. Long multi-line or code-fenced intermediate message (normalized & truncated):**
- Raw assistant message:
  ````markdown
  ```go
  func foo() {}
  ```

  I'm refactoring the parser state machine to track step boundaries cleanly across all providers,
  and I will also update the sanitizer so multi-line drafts never flood the terminal feed while waiting.
  ````
- Rendered live line (leading code fence skipped, whitespace collapsed, capped at ~140 chars with `…`):
  ```text
  01:12 › I'm refactoring the parser state machine to track step boundaries cleanly across all providers, and I will also update the sanitizer so…
  ```

**5. Blank or code-only intermediate message (suppressed):**
- Raw assistant message containing only whitespace or only a fenced code block emits no `› ` line in `dom wait` and is not persisted to `activity.jsonl`.

## User Stories

1. As a developer watching a delegated turn with `dom wait`, I want to see the agent's intermediate assistant messages as soon as each message finishes, so that I understand what the agent is doing during long runs without waiting for completion.
2. As a workflow operator running a multi-agent turn (e.g., a review manager waiting on subagents), I want updates like "Spec reviewer finished, waiting on Correctness" to appear live while waiting, so that I know progress is happening instead of seeing a 2-minute `still running` heartbeat.
3. As a developer using `agy`, `claude`, or `codex`, I want intermediate progress messages to appear consistently in `dom wait` regardless of which provider is running the turn, so that the live feed feels uniform across providers.
4. As a user scanning the `dom wait` feed, I want assistant message lines to be visually distinct (`› <message>`) from tool and subagent lines, so that I can tell at a glance what the agent said versus what tools it invoked.
5. As a user watching a turn where the agent emits a long multi-paragraph draft or code snippet mid-turn, I want the live line normalized to a single prose line (skipping leading code fences) and truncated at ~140 characters with `…`, so that the feed stays compact and readable.
6. As a user watching a turn where the agent emits a blank or code-only intermediate message, I want that empty message suppressed, so that `dom wait` never prints noisy blank `› ` lines.
7. As a user watching a turn with routine reads/searches before an assistant message, I want any buffered routine summary flushed right before the `› <message>` line, so that the live timeline stays in strict chronological order without erasing earlier output.
8. As a user watching a turn that emits intermediate assistant messages, I want those messages to reset the 2-minute `still running` heartbeat, so that I don't get spurious silence warnings when the agent is actively reporting progress.
9. As a user checking the turn summary footer (`✓ completed in ... · N tool uses`) or heartbeat (`still running · N tool uses`), I want assistant messages excluded from the `tool uses` count, so that tool usage metrics remain accurate.
10. As a user reattaching `dom wait` to an already-running turn, I want prior assistant messages absorbed silently into the existing single catch-up line (`resumed at mm:ss · N tool uses so far`), so that reattaching stays concise and consistent with all other activity milestones.
11. As a user waiting on multiple turns simultaneously with `dom wait`, I want assistant message lines to carry the same target prefix (`[label] `) as all other feed lines, so that I can tell which turn emitted each message.
12. As a user reading `dom wait` output at completion (or `dom logs` / MCP `content`) for an `agy` turn, I want `output.txt` to contain only the final assistant response rather than repeating every intermediate progress message already shown live, matching `claude` and `codex`.
13. As a developer debugging a provider run with `dom logs --raw`, I want `raw.log` to remain completely untouched, so that the full unedited provider stream and all intermediate messages are always preserved for inspection.
14. As a user watching a turn that uses subagents (on `claude`) or internal reasoning (on `codex`), I want subagent-nested assistant messages and internal reasoning items excluded from the parent turn's live milestones, so that the feed stays focused on the parent agent's own updates.
15. As a user watching a turn on streaming providers (`agy`, `codex`), I want each assistant message emitted once when completed rather than per partial token delta, so that the feed never prints fragmented or duplicated partial sentences.
16. As a user concerned about disk footprint and payload hygiene in `activity.jsonl`, I want assistant message text normalized and truncated at sanitization time before persistence, so that `activity.jsonl` stays compact and never stores multi-kilobyte dumps.

## Implementation Decisions

- **Provider activity schema:** Extend the provider activity contract with a new activity kind representing a completed top-level assistant message (carrying the message text as its target).
- **Provider adapter emission (all three adapters):**
  - **`agy` adapter:** Accumulate `agent_response` text deltas per step index and emit one assistant message activity event when an `agent_response` step completes (e.g., on step completion state or transition to another step/result), never per partial `text_delta`. Also update `FinalMessage` resolution so that on successful completion it uses the last streamed `agent_response` step (falling back to `result.response` when no `agent_response` step was streamed), matching `claude` and `codex` without touching `raw.log`.
  - **`claude` adapter:** Emit one assistant message activity event for top-level `assistant` events (`parent_tool_use_id == null`) that contain non-empty text blocks, ignoring subagent-nested assistant events (`parent_tool_use_id != null`).
  - **`codex` adapter:** Emit one assistant message activity event on `item.completed` for `agent_message` / `message` items only, ignoring `item.updated` partial deltas and internal `reasoning` items.
- **Runner sanitization & persistence:** Extend the runner sanitizer to handle the new assistant message kind by:
  - Skipping leading fenced code blocks and extracting the first non-empty prose content.
  - Collapsing runs of whitespace/newlines into a single line.
  - Truncating to ~140 runes with a trailing `…` when longer.
  - Dropping the event (do not persist to `activity.jsonl`) if the sanitized text is empty.
- **CLI activity feed (`dom wait` text mode):**
  - Treat assistant message events as immediate milestones: flush any pending folded routine summary first, emit `<prefix><mm:ss> › <text>`, and update `lastPrinted` to reset the 2-minute heartbeat.
  - Exclude assistant message events from `toolUses` counting in both live stepping and reattach baseline absorption.
  - On reattach (`baseline`), absorb prior assistant message events silently without replaying them, preserving the existing single `resumed at ...` catch-up line.
  - Accept that the turn's final assistant message may appear both as a compact `› <text>` live milestone right before the footer and in full below the footer in `output.txt`, so that idle/waiting milestones are never delayed waiting for a subsequent tool call.
- **Unchanged surfaces:** `dom wait --json`, `dom logs` (except benefiting automatically from cleaner `agy` `output.txt`), `raw.log`, and MCP tool schemas remain unchanged.

## Testing Decisions

A good test verifies observable external behavior—raw provider wire events in, drained activity / final message / sanitized `activity.jsonl` / rendered `dom wait` stdout out—without asserting internal parser fields or helper structure.

- **Primary (highest) seam — `dom wait` end-to-end CLI tests:** Using the existing compiled CLI + fake provider test harness, verify live `› <message>` lines appearing before turn completion, fold flushing before a message milestone, reattach catch-up absorbing prior messages silently, multi-target `[label] ` prefixing, and post-footer `output.txt` output.
- **Provider adapter parser tests (existing seam):** Feed raw JSONL event sequences into the `agy`, `claude`, and `codex` parsers to verify:
  - Completed top-level assistant messages emit one activity event each.
  - Partial deltas (`agy` `text_delta`, `codex` `item.updated`), Claude subagent-nested text (`parent_tool_use_id != null`), and Codex `reasoning` items emit nothing.
  - `agy` `Result().FinalMessage` returns only the last `agent_response` step on multi-step turns, and falls back to `result.response` when no `agent_response` step was streamed (while preserving error handling when status is `ERROR`).
- **Runner sanitizer tests (existing seam):** Verify whitespace collapsing, leading fenced-code-block skipping, ~140-rune `…` truncation, and empty/code-only suppression for the new message activity kind.
- **Activity feed unit tests (existing seam):** Drive the pure feed state machine with synthetic timestamps and activity slices to verify `› <text>` formatting, fold flushing, heartbeat reset, `tool uses` exclusion, reattach absorption, and multi-target prefixing.

## Out of Scope

- Adding new tool or provider-specific subagent lifecycle events (e.g., `agy` subagent completion tracking).
- Streaming live intermediate messages in `dom wait --json`, `dom logs`, or MCP tools (`wait_turn`, `get_session`).
- Replaying historical assistant messages on `dom wait` reattach.
- Streaming partial token-by-token assistant text deltas mid-message.
- Suppressing or deduplicating the final assistant message between the live feed and the post-footer `output.txt` printout.

## Further Notes

Decisions settled during the Product Owner grilling session:
- **Milestone scope (Q1):** Scoped specifically to intermediate assistant messages; provider-specific subagent lifecycle gaps are out of scope.
- **Provider coverage (Q2):** Uniform support across all three providers (`agy`, `claude`, `codex`) via one provider-agnostic activity event.
- **Surface scope (Q3):** Scoped to `dom wait` text mode backed by `activity.jsonl`; `--json`, `dom logs`, and MCP stay unchanged.
- **`agy` `output.txt` parity vs `raw.log` (Q4a):** `agy` writes only the final `agent_response` step to `output.txt` (falling back to `result.response`), matching `claude` and `codex` so intermediate chatter isn't repeated at the end; `raw.log` (`dom logs --raw`) stays 100% untouched.
- **Final message overlap (Q4b):** Emit each assistant message as soon as it finishes so waiting/idle milestones appear immediately; brief overlap on the final message between the compact live line and full post-footer response is acceptable.
- **Display format & truncation (Q5):** Single-line `› <text>` prefix, skipping leading code fences / blank chunks, whitespace-collapsed, truncated at ~140 characters with `…`.
- **Feed interaction (Q6):** Immediate milestone (flushes any buffered routine fold first to preserve chronological order without removing prior output, prints with `mm:ss`, resets 2-minute heartbeat, does not increment `tool uses`).
- **Reattach catch-up (Q7):** Keep the existing single catch-up line on reattach; absorb prior messages silently without replay.
- **Sanitization & persistence (Q8):** Normalize and truncate to ~140 characters inside the runner sanitizer before writing to `activity.jsonl`.
- **Top-level completed messages only (Q9):** Emit once per completed top-level assistant message; exclude Claude subagent-nested text, Codex internal reasoning, and partial mid-stream deltas.

Context: #9 / PR #14.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

Closes #15

## Summary

- **Provider activity schema (`internal/provider/provider.go`):** Added `ActivityMessage` (`"message"`) to `ActivityKind` for completed top-level assistant messages.
- **Provider adapters (`internal/adapters/`):**
  - **`agy.go`:** Tracked pending `agent_response` steps and emitted one `ActivityMessage` on step completion (`DONE`/`COMPLETED`), step transition, or non-error `result`, discarding `ERROR` steps/results. Updated `FinalMessage` resolution to use the last completed non-blank `agent_response` step (falling back to `result.response` when none was streamed), matching `claude` and `codex` while leaving `raw.log` untouched.
  - **`claude.go`:** Emitted `ActivityMessage` for top-level `assistant` events (`parent_tool_use_id == nil`) with non-blank text blocks (before `feedTools` so message milestones precede subagent launches), ignoring subagent-nested chatter.
  - **`codex.go`:** Emitted `ActivityMessage` on `item.completed` for non-blank `agent_message` / `message` items, ignoring `item.updated` partial deltas and `reasoning` items.
- **Runner sanitization & persistence (`internal/runner/sanitize.go`, `internal/runner/runner.go`):** Updated `sanitize` to return `(provider.Activity, bool)` and added `sanitizeMessage` to skip leading fenced code blocks (CommonMark ` ``` ` / `~~~` with `<= 3` leading spaces, treating inline backtick spans as prose), rewrite markdown links `[label](url)` to `label`, collapse whitespace to a single line, cap at 140 runes with `…`, and drop blank or code-only messages before writing `activity.jsonl`.
- **CLI `dom wait` feed (`internal/cli/feed.go`):** Rendered `ActivityMessage` as an immediate milestone `<mm:ss> › <text>` (flushing any pending folded routine summary first and resetting the 2-minute heartbeat), excluded `ActivityMessage` from `tool uses` counts in both `step` and `baseline`, and preserved silent absorption on reattach.
- **Documentation & tests:** Updated `README.md` (overview milestone list and `Live activity feed`), `internal/adapters/testdata/mockcli/main.go`, and added/updated tests across `internal/adapters`, `internal/runner`, `internal/engine`, and `internal/cli`.

## Behaviour Notes

- For `agy`, `output.txt` now contains only the final non-blank `agent_response` step (falling back to `result.response`), rather than the concatenated `result.response` of all intermediate messages; `raw.log` (`dom logs --raw`) remains unchanged.
- `dom wait --json`, `dom logs`, and MCP tool schemas (`wait_turn`, `get_session`) are unchanged.

## Verification

- `go vet ./...` — passed (exit 0)
- `go test -count=1 ./...` — passed across all packages (`cmd/dom`, `internal/adapters`, `internal/cli`, `internal/config`, `internal/engine`, `internal/mcpserver`, `internal/platform`, `internal/policy`, `internal/provider`, `internal/runner`, `internal/store`)
- Not run: live smoke run against real `agy` / `claude` / `codex` CLIs (covered via `mockcli` and `fakeprovider` tests).
