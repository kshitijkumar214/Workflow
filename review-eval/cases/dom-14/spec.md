# Linked issue: Structured activity tracking, child rollups, and MCP inline visibility

**Depends on:** #1, #2, #3

## Problem Statement

When a user delegates work across model families through `dom` (for example, Claude Code delegating a Developer step to Gemini through agy), the delegated turn is opaque. The human cannot see at a glance **who** is working (role, provider, model, effort) or **what** it is doing.

Today, `start_session.label` is stored but never shown in `TurnResponse` or `dom wait`. Each adapter keeps a single overwritten `progress` string, and tool and subagent events from provider streams are discarded. dom sends no MCP progress notifications, and whether hosts would render them is unknown.

The fix must cost zero extra LLM calls or tokens. It must work with or without a workflow, including a plain ad-hoc delegation with no label.

## Solution

Visibility is delivered through the existing interactive path. When a turn is still running, the caller runs `<dom> wait <turn_id>` as a background shell task.

1. **Who: an identity line on every turn.**
   - With a label: `<label> · <provider> <effective model id> <effort>` (e.g. `Developer · agy gemini-3-pro high`).
   - Without a label: `<provider> <effective model id> <effort> · "<first ~40 chars of the prompt>"`.
   - The effective model id is shown on its own; there is no alias field.
   - `start_session`, `continue_session`, `wait_turn` and `dom wait --json` return `label` and `identity`.
   - The routing skill, server instructions and `running_hint` tell callers to use `identity` as the background task's title (the Bash `description`). The collapsed task row then shows who is working.
2. **What: a low-noise activity stream in `dom wait`'s text output** (the expanded task view):
   ```
   ▶ Developer · agy gemini-3-pro high · turn t_abc
   00:05 explored 12 files (internal/engine, internal/store)
   01:10 edited internal/engine/start.go
   01:42 ran go test ./... ✗
   02:10 ↳ child Reviewer · codex gpt-5 high started
   03:15 edited internal/engine/start.go (+3 more edits)
   03:50 ran go test ./... ✓
   04:30 ↳ child Reviewer completed (2m20s)
   06:00 still running · 41 tool uses
   ✓ completed in 7m · 52 tool uses · 2 files edited · tests passed
   ```
   - Timestamps are the time elapsed since the turn started.
   - **Milestones**, printed at once:
     - the first edit to a file
     - test, build or lint command runs, with ✓ or ✗
     - failed tools or commands
     - provider-native subagent start (and finish where the provider reports it)
     - direct dom child turn start and finish
   - **Folded lines:** routine activity (reads, searches, other commands, repeat edits) is counted and printed as one summary line, at most once per 15s. The 15s value is a fixed internal constant.
   - **Heartbeat:** `still running · N tool uses` after ~2 min with nothing printed.
   - **Footer:** status, duration, tool uses, files edited and test result, followed by the response as today.
   - Full detail stays available through `dom logs <session-id>`.

All of this is deterministic Go code inside dom.

## User Stories

1. As a developer delegating to another model family, I want the background task row to say who is working (role, provider, model, effort), so that I can tell delegated runs apart at a glance.
2. As a developer delegating an ad-hoc task with no label, I want a sensible identity (provider, model, effort and the start of my prompt), so that the row is still meaningful outside a workflow.
3. As a developer, I want to expand the task and see milestones and short summary lines of what the agent is doing, so that I know it is making progress.
4. As a developer on a long run, I want routine activity folded, a cap on how often summary lines appear, and a heartbeat when it is quiet, so that the view does not become noise.
5. As a developer whose delegated agent starts its own dom child turns, I want to see when each direct child starts and finishes, so that I know when it is waiting on others.
6. As a privacy-conscious developer, I want only tool names, repo-relative paths and short command prefixes shown, never tool output, file contents or full commands.
7. As an existing client reading `TurnResponse.progress`, I want that field unchanged.

## Implementation Decisions

- **Activity model (provider package):**
  - New `Activity{Kind, Tool, Target, Failed, End, At}`. Kinds are read, search, edit, command, subagent and tool.
  - The `claude`, `agy` and `codex` parsers implement a new optional `ActivitySource` interface (`DrainActivity()`). `OutputParser` is unchanged.
- **Parser mapping** (top-level events only; nothing from tool output or file contents):
  - **claude:** `assistant` `tool_use` blocks with `parent_tool_use_id == null`, completed by the matching `user` `tool_result` (`is_error` → failed). The `Agent`/`Task` tools map to subagent start and finish. Events nested inside a subagent are ignored.
  - **agy:** `step_update` tool steps in state `DONE`/`ERROR`. Fields used: `tool_info.parameters.Path` / `CommandLine`, and `output` "exited with code N" for pass or fail. `invoke_subagent` ACTIVE maps to subagent start only, because agy's subagent DONE arrives almost immediately (async) and is not a reliable finish signal.
  - **codex:** `item.completed` for `command_execution` (`command`, `exit_code`), `file_change` (`changes[].path`), `web_search` and `mcp_tool_call`.
- **Storage:**
  - Each turn gets an append-only `activity.jsonl` in its turn directory, written only by the runner after each parsed line. It is removed with the session, so it inherits existing pruning.
  - `ReadActivity(offset)` returns only complete lines.
  - Write failures are ignored and never fail a turn, matching how `progress.json` is handled.
- **Sanitization (runner):**
  - Paths inside the turn's cwd are shown repo-relative. Paths outside it are shown as a basename only (proposed, see Further Notes).
  - Commands: leading `cd …` segments are skipped and the rest is cut to its first 3 words, at most 40 characters.
  - Subagent labels are cut to 40 characters.
- **Identity (engine):** `Identity(turn)` builds the line from the session label, provider, effective model, effective effort and `prompt.txt`.
- **Children (engine):**
  - `ChildTurns(parent)` lists sessions whose `parent_session_id` is the watched session, and their turns started after the parent turn started.
  - It covers direct children only, read from the store, so it works the same for every provider.
- **Renderer (cli):**
  - A pure `activityFeed` with an injected clock produces the milestone, fold, heartbeat and footer lines.
  - With several wait targets, each line gets a `[<label or provider>]` prefix.
- **`dom wait`:**
  - Text mode polls new activity and child turns every ~1s while `WaitTurns` runs. When it finishes, the footer and output are printed as today.
  - `--json` prints no live lines and only adds `label` and `identity` (proposed, see Further Notes).
  - Exit codes and wait behaviour are unchanged.
- **Contracts:**
  - `TurnResponse` gains `label` and `identity`. `progress` is unchanged.
  - The non-nested `running_hint`, server instructions `waitLine` and both skill assets (claude, agy) say to use `identity` as the background task's description.
  - The nested hint is unchanged.

## Testing Decisions

- **Parsers:** table tests per provider, built from fixture lines taken from real stream logs. They cover mapped tools, failure detection, nested-event filtering (claude) and unknown tools.
- **Sanitize:** path inside and outside cwd, `cd x && go test ./... -run Foo` → `go test ./...`, cut length, multibyte safety.
- **Store:** append and read round trip, reading from an offset, a partial trailing line not returned, a missing file read as empty.
- **Identity:** with a label, without a label (snippet cut and whitespace collapsed), empty effort, missing prompt.
- **Renderer** (fake clock):
  - first edit is a milestone, repeat edits are folded
  - a test command ✓/✗ is a milestone
  - the 15s fold cap holds
  - a milestone flushes the pending fold first
  - the heartbeat appears at 2 min and not before
  - a resumed wait prints the catch-up line only
  - footer counts are right
  - the multi-target prefix appears
- **ChildTurns:** a direct child is listed; a grandchild and an earlier child turn are not.
- **Integration:** a `dom wait` run against a stub CLI that emits tool events shows the header, activity lines, footer and response. `--json` has `identity` and no live lines. An MCP `TurnResponse` carries `identity`/`label`, and the existing test that the nested hint does not mention `dom wait` still passes.
- **Manual:**
  - one Claude Code run delegating to agy, to check the task row title and the expanded lines
  - one codex turn, to confirm the codex field names

## Out of Scope

- MCP `notifications/progress` (dom sends none today, and host rendering is unverified).
- `since_seq` / activity cursor deltas and the structured `activity` object in `TurnResponse`.
- A `--verbose` flag on `dom wait` (`dom logs` is the full-detail path).
- `dom ps` / `dom watch` live views (possible follow-up; they can reuse `activity.jsonl`).
- Model aliases (only the effective model id is shown).
- Showing grandchildren (a child's own children); inspect them with `dom logs`.
- LLM-based summarization, raw thinking text, tool outputs, file contents.
- Changing `default_wait_seconds` or `progress.json` / `TurnResponse.progress`.

## Further Notes

**Decisions confirmed by the human during planning:**
1. Show the effective model id only.
2. Visibility through `dom wait`, with the identity line used as the background task's title.
3. No-label fallback: `provider model effort · "<first ~40 chars of prompt>"`.
4. Milestones plus folded lines, with a fixed 15s cap, a ~2 min heartbeat and a footer.
5. No `--verbose` flag.
6. Activity text is the tool name plus its main argument: repo-relative paths, commands cut to their first words, no output or contents.
7. Direct dom children appear only as start and finish milestones; grandchildren are not shown.
8. `dom ps` / `dom watch` is out of scope.

**Proposed, pending the human's yes:**
9. A relaunched `dom wait` mid-turn does not replay history. It prints one catch-up line (`resumed at mm:ss · N tool uses so far`) and continues live.
10. Native agy subagents show a "started" milestone only (no reliable finish event). Claude subagents show both start and finish.
11. `dom wait --json` prints no live lines and only gains `label` and `identity`.
12. Paths outside the turn's cwd are shown as a basename only.

**Assumptions:**
- agy and claude stream shapes: verified against local `raw.log` files (agy 1.5.30, Claude Code 2.1.288).
- codex item type names: verified in the codex-cli 0.160.0 binary.
- codex field names (`command`, `exit_code`, `changes[].path`): unverified. Check with one live codex turn.
- Claude Code showing a background Bash task's `description` as the row title and its stdout when expanded: unverified. Check with one manual run.

**Risks:**
- The `activity.jsonl` line schema becomes an on-disk format that later tools read, so it is expensive to change. Keep it minimal.
- Provider stream formats may change between CLI versions. A change fails safe (no activity lines, turn unaffected) but degrades visibility silently.
- The codex field names may differ. Only the codex mapping would change.
- If the host does not use the description as the row title, identity needs another channel. The stdout lines still work.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

## Summary

Closes #9. Delegated dom turns were opaque: the label was never shown and tool or subagent events were discarded. This adds who (identity) and what (a low-noise activity feed), with deterministic Go code and no extra model calls.

- **Identity.** Every `TurnResponse` (start, continue, wait_turn, get_session, cancel_turn including descendants) and every `dom wait --json` row carries `label` and `identity`, omitted when empty. The identity is `<label> · <provider> <model> <effort>`, or without a label `<provider> <model> <effort> · "<first 40 characters of the prompt>"`. Empty model or effort parts are dropped.
- **Activity capture.** The claude, agy and codex parsers optionally implement `provider.ActivitySource`. The runner sanitizes each event and appends it to `turns/<n>/activity.jsonl` (mode 0600, removed with the session by prune). Only the tool name, the kind, a sanitized target and the failed/end flags are stored: paths become cwd-relative (a basename when outside the cwd or via `..`), commands are cut to their first three words and 40 runes, subagent labels to one line and 40 runes, other tool targets are dropped. Tool output and file contents are never stored. Any failure to open or write the file is ignored and never fails a turn.
- **`dom wait` text output** is now `▶ <identity> · turn <id>`, then live lines, then a footer, then the response and the unchanged truncation notice. The old `session:` / `== turn ==` block is gone in text mode (`dom sessions` and `dom logs` keep it).
  - Milestones print at once: the first edit to a file, test/build/lint command runs with ✓/✗, any failed tool or command, provider-native subagent start (and finish where reported), and direct dom child turn start and finish.
  - Routine activity is folded into one summary line, at most once per 15s. A heartbeat `still running · N tool uses` prints after 2 minutes of silence and repeats.
  - Resuming a wait on a running turn prints one catch-up line (`resumed at mm:ss · N tool uses so far`) instead of replaying history.
  - Footer: `✓|✗ <status> in <dur> · N tool uses · M files edited · tests passed|failed`, with the failure reason and detail when set.
  - Several targets get a `[<label or provider>] ` prefix, with a short turn id suffix only when names collide.
  - `--any` leftovers print one `▶ … · still running (mm:ss · N tool uses)` line in place of the old `[running]` block.
  - `--json` has no live lines; it only gains `label` and `identity`.
- **Wake-up guidance.** The non-nested `running_hint`, the MCP server instructions and the Claude skill tell the caller to set the background task description (Claude Code `Bash` `description`) to the turn's `identity`. The agy skill says the first line of `dom wait` names the turn, because agy `run_command` has no description field (checked in the agy 1.5.31 binary; this deviates from the issue's "both skill assets", decision #12).
- **Docs.** README `wait` bullet and wake-up section.

Design decisions that shaped behaviour (from the run's decision log): agy native subagents show "started" only because agy's stream has no attributable finish event (#2); a Claude `Agent` run in the background shows "started" only and a background `Bash` is never a test/build milestone, because their tool results mark the launch rather than the finish (#11); the test/build/lint list is a fixed internal table (#4).

## Behaviour changes to be aware of

- `dom wait` text output changed layout (scrapers of the old `== turn ==` block will break; use `--json` or `TurnResponse`). `--timeout` in text mode now prints the `▶` header before the timeout error; `--json --timeout` still prints nothing on stdout.
- `TurnResponse` and `dom wait --json` rows gain the optional `label` and `identity` fields.
- `running_hint` (non-nested) gets one extra sentence about the task description. The nested hint is unchanged.

## Not verified (read before merging)

- **Codex activity mapping is unverified against a live stream.** Codex is not logged in on the dev machine. The item type and field names (`command_execution`, `file_change`, `web_search`, `mcp_tool_call`, `command`, `exit_code`, `changes`, `server`) were found in the codex-cli 0.160.0 binary strings, but the JSON shapes (`changes[].path`, the type of `exit_code`, the `bash -lc` / `sh -c` wrapper on `command`, `mcp_tool_call.tool`) are inferred. If they are wrong the failure is safe (no activity lines, the turn is unaffected) and only `internal/adapters/codex.go` needs to change. The codex parser tests use fixtures written from that assumption. (decision #9)
- **Claude Code task row title.** The assumption that Claude Code shows a background `Bash` `description` as the task row title (and the command's stdout when the row is expanded) has not been confirmed. It needs one manual Claude Code run that delegates to agy. If it is wrong, the identity still shows as the `▶` first line of `dom wait`.
- **agy tool parameter names** other than `Path` and `CommandLine` (`TargetFile`, `AbsolutePath`, `SearchPath`, `DirectoryPath`) are unverified. A miss gives an empty target, not an error.
- Claude, agy and the dom store shapes were checked against local `raw.log` files (Claude Code 2.1.288, agy 1.5.31); parser fixtures are written to match them, with prompts and outputs removed.
- Known limitation: a piped command (`go test ./... | tail`) reports the pipeline's exit status.

## Verification

Run on the branch head (the repo has no CI workflows in this change):

- `gofmt -l .` lists only `internal/mcpserver/server_test.go`, which is already unformatted on `origin/main` and not touched by this change except for an appended test.
- `go vet ./...` clean.
- `go test ./...` passes. New tests: parser fixtures for all three providers, sanitize, store round trip / offsets / partial lines, runner activity file (including a turn that still completes when `activity.jsonl` cannot be created), identity, child turn listing, a fake-clock renderer suite (folding, 15s cap, heartbeat, catch-up, children, footer, classifier, formats), `dom wait` integration tests (live feed order, catch-up from a real runner, no heartbeat for an already completed target, `--json`, child turns) and MCP identity tests. Existing wait tests were migrated to the new layout.
- `go test -race` on the new tests for the touched packages passes.
- The built `dom` binary was not installed or run against real Claude Code or agy sessions as part of this PR.
