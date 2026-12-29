# Linked issue: Dynamic model discovery, convention-based routing, and catalog-driven effort resolution

## Problem Statement

Users and calling agents (Claude Code, Antigravity, Codex) rely on `dom` to delegate turns across local provider CLIs (`agy`, `claude`, `codex`) using friendly model names or exact model IDs. Today, `dom` hardcodes versioned model aliases and per-model effort allowlists/clamping tables inside each provider adapter.

Whenever an upstream provider CLI ships a new model or changes supported effort tiers (for example, `gemini-helium`, `gemini-pro-orchestrator*`, `gpt-6.3-astra`, `gpt-6.2-sol`, `claude-opus-5-6`, or `claude-fable-5-2`), users hit unknown-alias errors, silently downgraded reasoning effort (such as new Codex models clamped from `max` to `xhigh`), or invalid `--effort` flags on models that do not accept effort levels — until `dom` itself is updated and re-released. In addition, calling agents have no way to inspect which models and effort tiers are currently available across installed providers.

## Solution

Replace hardcoded versioned model lists and static effort allowlists with a unified model catalog and hybrid resolution pipeline:

- **Dynamic catalog discovery with caching:** Discover available models and their supported effort levels directly from provider CLIs that expose them (`agy models` and, on a best-effort basis, `codex debug models`), cached in memory and on disk with a 1-hour TTL and automatic invalidation when a CLI binary changes. `dom mcp` warms this catalog asynchronously on startup so the MCP handshake stays instant and subsequent `start_session` calls resolve with zero probe latency.
- **Hybrid resolution order with zero hardcoded versioned models:** Resolve requests cleanly through explicit provider / `provider:model` prefix → user `config.toml` aliases → evergreen CLI-native aliases (`opus`, `sonnet`, `haiku`, `fable` for `claude`; `codex` for `codex`) → discovered catalog exact IDs and dynamically derived short aliases (`neon`, `carbon`, `hydrogen`, `helium`, `astra`, `sol`, `terra`, `luna`, etc.) → prefix conventions (`claude-*`, `gemini-*`, `gpt-*`, `o1*`, `o3*`, `o4*`, `codex*`) → a single rate-limited live catalog refresh on unknown-alias miss.
- **Native-provider precedence for cross-provider overlap:** Models offered by multiple CLIs (such as `claude-*` models also listed by `agy`) always route to their native provider (`claude`) unless the caller explicitly selects `provider: "agy"`, uses `agy:<model>`, or defines a user config alias.
- **Catalog-driven effort resolution:** Resolve and clamp effort for `agy` and `codex` using discovered model metadata (including omitting `--effort` for no-effort `agy` models and passing `max` through by default for uncached `codex` models), while keeping the small legacy denylist for older `claude` models that reject `--effort`.
- **Discoverability for humans and agents:** Expose the unified catalog through both a `dom models` CLI command (`--refresh`, `--json`) and a `list_models` MCP tool, and update the bundled `dom-routing` skills and MCP tool descriptions so calling agents know how to inspect available models and use `provider:model`.

## User Stories

1. As a user, I want newly released `agy` models (such as `gemini-helium`) to work immediately in `dom` without updating `dom`, so that I am never blocked on a new `dom` release.
2. As a user, I want newly released `codex` models (such as `gpt-6.3-astra` and `gpt-6.2-sol`) to work immediately in `dom` without updating `dom`, so that I can use the latest OpenAI models on day one.
3. As a user, I want newly released `claude` models (such as `claude-opus-5-6`, `claude-sonnet-5-6`, and `claude-fable-5-2`) to work immediately without specifying `provider`, so that cross-provider delegation stays ergonomic.
4. As a user, I want to keep using friendly short names like `neon`, `carbon`, `hydrogen`, and `helium` for `agy` models, derived dynamically from `agy models`, so that future Gemini codenames also work automatically as short aliases.
5. As a user, I want to keep using friendly short names like `astra`, `sol`, `terra`, and `luna` for `codex` models, automatically pointing to the highest-priority visible version of each codename from `codex debug models`, so that short aliases never go stale.
6. As a user, I want evergreen Claude aliases (`opus`, `sonnet`, `haiku`, and `fable`) to route directly to `claude`, so that I can always target the latest tier without knowing exact version IDs.
7. As a user, I want the `codex` alias to resolve to the highest-priority visible model when the Codex catalog is available (so session metadata and effort clamping reflect the real model), and fall back to omitting `-m` when discovery is unavailable so Codex CLI picks its own default.
8. As a user, I want to pass `provider:model` syntax (such as `agy:claude-opus-5-5`) as a concise shorthand instead of always passing a separate `provider` field, so that explicit provider routing is easy from both CLI and MCP callers.
9. As a user, I want unqualified `claude-*` model names to always route to the native `claude` provider even when `agy models` also lists them, so that billing and provider routing are predictable and never silently switch providers.
10. As a user, I want to explicitly route a Claude model through `agy` by passing `provider: "agy"`, `agy:<model>`, or a custom `[aliases.*]` entry in `config.toml`, so that cross-provider routing remains possible when intentional.
11. As a user, I want my `[aliases.*]` entries in `~/.config/dom/config.toml` to always take precedence over built-in evergreen and dynamically discovered aliases, so that I stay in full control of my personal shorthands.
12. As a user, I want `dom` to reject conflicting provider specifications (such as `provider: "claude"` combined with `model: "agy:claude-opus-5-5"`) with an `invalid_request` error, and strip redundant matching prefixes (`provider: "agy"` with `model: "agy:claude-opus-5-5"`), so that mistakes fail loudly while harmless redundancy succeeds.
13. As a user, I want `dom` to avoid splitting on colons when the prefix before `:` is not a registered provider name, so that hypothetical raw model IDs containing colons are not mangled.
14. As a user, I want `dom` to derive `agy` short aliases unambiguously (for example, ignoring `gemini-pro-orchestrator*` when deriving `neon`), so that `neon` reliably resolves to `gemini-4-neon` rather than colliding with an orchestrator model.
15. As a user, I want `dom` to omit `--effort` when invoking `agy` models that do not advertise effort variants (such as `gemini-pro-orchestrator-neon`), so that running them with `dom`'s default `medium` effort does not fail.
16. As a user, I want `agy` `max` effort to clamp automatically to each model's discovered upper limit (`xhigh` if supported, otherwise `high`), while preserving explicit effort-suffixed model IDs (such as `gemini-helium-xhigh`), so that effort clamping stays accurate for every new `agy` model.
17. As a user, I want `codex` effort clamping to use `supported_reasoning_levels` from `codex debug models` (for example, clamping `max` to `xhigh` on `gpt-5.5` while passing `max` on `gpt-6.3-astra`), and to pass `max` through by default when discovery is unavailable, so that new Codex models are never silently downgraded.
18. As a user, I want `claude` to keep stripping `--effort` for `haiku` and legacy Claude models (and clamping `max` to `high` on legacy `claude-opus-4-5`) while passing effort straight through for `opus`, `sonnet`, `fable`, and all newer Claude models, so that both legacy and newly released Claude models work cleanly.
19. As a user, I want `dom mcp` to start instantly without blocking its MCP initialization handshake on CLI model probes, warming the catalog asynchronously in the background, so that editor and harness startup stays fast.
20. As a user, I want the discovered catalog cached on disk in `dom`'s data directory with a 1-hour TTL and automatic per-provider invalidation whenever a provider binary's modification time or file size changes, so that lookups are fast across CLI invocations and immediately pick up models after `agy update` or `codex update`.
21. As a user, I want an unknown alias miss to trigger a single rate-limited live catalog refresh (at most once per 60 seconds per provider) before returning `unknown_model`, so that a model released mid-day works without restarting MCP while repeated typos do not spam CLI probes.
22. As a user, I want `dom` to remain fully functional if `agy models` or `codex debug models` fails, times out, returns an unrecognized format, or if a provider is offline/unauthenticated, falling back cleanly to evergreen aliases, prefix conventions, explicit `provider`, and user config aliases.
23. As a user, I want a `dom models` CLI command (with `--refresh` and `--json` flags) that displays configured user aliases, discovered models with their supported efforts and derived aliases, evergreen aliases, and prefix conventions, so that I can inspect what `dom` sees at any time.
24. As a calling agent (such as Claude Code or Antigravity), I want a `list_models` MCP tool returning the same structured catalog, so that I can discover available models and effort tiers before calling `start_session` instead of guessing from stale training data.
25. As a calling agent, I want updated `dom-routing` skill instructions and `start_session` tool descriptions mentioning `list_models` and `provider:model`, so that I know how to discover models and route explicitly across providers.

## Implementation Decisions

- **Catalog & Discovery Module (provider & adapters):**
  - Introduce a shared model catalog abstraction owned by the provider/engine layer and populated via an optional discovery capability on provider adapters.
  - Persist the cache in `dom`'s existing data directory (next to session data, so purge/isolation behavior stays unified). Key each provider's cached entry by binary path, file modification time, file size, and fetch timestamp, with a 1-hour TTL.
  - Enforce a 60-second per-provider cooldown on miss-triggered live refreshes so repeated invalid requests cannot thrash subprocess execution.
  - `agy` adapter discovery parses `agy models` output (`<id>\t<Display Name>`), grouping effort-suffixed entries (`-low`, `-medium`, `-high`, `-xhigh`) under their base model ID and recording models without effort suffixes as no-effort models. Remove all hardcoded versioned Gemini model constants from the `agy` adapter.
  - `codex` adapter discovery invokes `codex debug models` on a best-effort basis, parsing model slugs, visibility, priority ordering, and `supported_reasoning_levels`. Remove all hardcoded versioned GPT/Codex model constants and the 10-model `max`-effort allowlist from the `codex` adapter.
  - `claude` adapter keeps evergreen CLI-native aliases (`opus`, `sonnet`, `haiku`, `fable`) and its small legacy effort denylist, with no model-listing probe.
- **Dynamic Short-Alias Derivation:**
  - For `agy`: derive short names from `gemini-<major>-<name>` or `gemini-<name>` base models, excluding `gemini-pro-orchestrator*` models and any colliding/ambiguous derived names.
  - For `codex`: for visible models (`visibility == "list"`), extract codename tokens (such as `astra`, `sol`, `terra`, `luna`) and map each codename to the highest-priority (lowest `priority` integer) matching model.
  - Exclude cross-provider `claude-*` models discovered from `agy` from unqualified catalog lookup so native `claude` always wins unless `agy` is explicitly requested.
- **Resolution Pipeline (provider & engine):**
  - Parse `<provider>:<model>` only when the prefix before `:` matches a registered provider name. Strip redundant prefixes when `provider` is also set to the same value; return `invalid_request` when they conflict.
  - Follow the strict precedence order: (1) explicit `provider` / `provider:model`, (2) user config `[aliases.*]`, (3) evergreen aliases (`opus`, `sonnet`, `haiku`, `fable`, `codex`), (4) discovered catalog exact IDs and derived short aliases, (5) prefix conventions (`claude-*` → `claude`, `gemini-*` → `agy`, `gpt-*`/`o1*`/`o3*`/`o4*`/`codex*` → `codex`), (6) one rate-limited live refresh retry of step 4, (7) `unknown_model` error with actionable hints (`provider`, `provider:model`, `[aliases.*]`, `list_models` / `dom models`).
  - When `codex` resolves via fallback without catalog data, emit the command without `-m` so Codex CLI selects its own default model.
- **Effort Resolution (adapters):**
  - `agy`: if the model ID already carries an effort suffix, preserve it and omit `--effort`. Otherwise consult the catalog: omit `--effort` for discovered no-effort models; clamp `max` to `xhigh` if supported, else `high`. If the model is uncached, fall back to `max` → `xhigh` and pass other levels through.
  - `codex`: consult the catalog's `supported_reasoning_levels` to clamp `max` (for example, to `xhigh` when `max` is unsupported). If uncached or discovery failed, pass the requested effort straight through.
  - `claude`: keep the existing legacy denylist (`haiku`, `claude-3-*`, `claude-opus-4-0/4-1`, `claude-sonnet-4-5`, `claude-haiku-4-5`, and `claude-opus-4-5` `max` → `high`) and pass all other models through untouched.
- **MCP Server & CLI Surface (mcpserver, cli, assets):**
  - Start an asynchronous background catalog warm-up when `dom mcp` boots so MCP initialization never blocks; an early request that needs the catalog joins the in-flight warm-up once.
  - Add the `list_models` MCP tool and `dom models [--refresh] [--json]` CLI command backed by the same catalog snapshot (including user aliases, discovered models + supported efforts + derived aliases, evergreen aliases, prefix conventions, and per-provider discovery status/staleness metadata).
  - Update the `start_session` MCP tool description and the bundled `dom-routing` skills for both Antigravity and Claude Code to document `list_models` and `provider:model`.

## Testing Decisions

- **Testing philosophy:** Test external behavior through `dom`'s highest existing seams rather than asserting on private cache or parser internals.
- **Primary automated seam (existing fake-CLI harness):** Reuse `dom`'s established pattern of fake `agy`, `codex`, and `claude` CLI binaries on `PATH` with an isolated temporary data directory and injected clock (matching prior art in the adapter integration tests, engine tests, MCP server tests, and CLI tests):
  - **Engine & Provider resolution:** Verify full precedence order (config alias overrides discovered/evergreen aliases; `provider:model` parsing, redundant prefix stripping, and conflict rejection; non-provider colons untouched; native `claude` precedence over `agy`-hosted `claude-*` models; dynamic short-alias derivation and orchestrator collision avoidance; prefix-convention fallback for brand-new/uncached models; `codex` top-priority resolution and `-m`-omission fallback).
  - **Effort resolution:** Verify `agy` no-effort omission, `agy` `max` clamping (`xhigh` vs `high`) and explicit-suffix preservation, `codex` catalog-based clamping (`gpt-5.5` → `xhigh` vs `gpt-6.3-astra` → `max`) and uncached pass-through, and `claude` legacy denylist + pass-through for `fable` and new models.
  - **Cache lifecycle & resilience:** Verify 1-hour TTL reuse, immediate invalidation on binary `mtime`/`size` change, 60-second miss-refresh cooldown, non-blocking MCP startup warm-up, and graceful degradation when `agy models` or `codex debug models` exits non-zero or emits malformed output.
  - **CLI & MCP surface:** Verify `dom models` (human output, `--json`, `--refresh`) and `list_models` MCP tool output.
- **Real-CLI binary verification:** After all fake-CLI unit and integration tests pass, build the updated `dom` binary and run live smoke verification against the real local `agy`, `claude`, and `codex` CLIs (confirming `dom models`, `list_models`, dynamic alias resolution, and effort handling against actual upstream CLI outputs).

## Out of Scope

- Scraping or probing undocumented `claude` CLI internals for model lists (rely on evergreen aliases and `claude-*` pass-through instead).
- Automatic retry-with-degraded-effort when an upstream CLI rejects an `--effort` value at runtime (effort errors from uncached models surface directly to the caller).
- Introducing new provider adapters beyond `agy`, `claude`, and `codex`.
- Changing `dom doctor` output or adding background daemon processes.

## Further Notes

Decisions captured during the Product Owner grilling session:

- **Routing strategy:** Chose a hybrid pipeline (config aliases → `provider:model` → evergreen aliases → eagerly warmed discovered catalog → prefix conventions → rate-limited miss refresh) rather than strict `provider`-only pass-through.
- **Short aliases:** Chose zero hardcoded versioned model strings in Go code; derive short aliases dynamically for both `agy` (`agy models`) and `codex` (`codex debug models`, best-effort) while keeping evergreen CLI-native aliases for `claude` (`opus`, `sonnet`, `haiku`, `fable`) and `codex` (`codex`).
- **Why `codex` vs `astra`/`sol`/`terra`/`luna` differ from `claude`:** `claude` CLI natively accepts `opus`/`sonnet`/`haiku`/`fable`, whereas `codex` CLI requires full versioned slugs (so codenames resolve via the discovered catalog in step 4, while `codex` stays evergreen with `-m`-omission fallback).
- **Cross-provider ambiguity:** Native provider always wins by convention (`claude-*` → `claude`); routing a Claude model through `agy` requires explicit `provider: "agy"`, `agy:<model>`, or a user config alias.
- **Effort handling:** Confirmed that `xhigh` is the effective max for models capped at `xhigh`. Replaced hardcoded `agy` effort switches and the 10-model `codex` allowlist with catalog-driven resolution (with pass-through fallback for uncached `codex` models), while retaining the small legacy denylist in `claude`.
- **Caching & startup:** Chose non-blocking background warm-up on `dom mcp` start, shared disk cache at `~/.local/share/dom/models-cache.json`, 1-hour TTL, binary `mtime`/`size` invalidation, and a 60-second miss-refresh cooldown.
- **Discovery surface & docs:** Included both `dom models` CLI (`--refresh`, `--json`) and `list_models` MCP tool, plus updating MCP tool descriptions and `dom-routing` skills.
- **Scope & verification:** Confirmed as a single issue updating existing issue #20 in place, verified first via fake-CLI tests and then by building the `dom` binary and testing against the real local `agy`, `claude`, and `codex` CLIs.

# PR description

This is the author's description. It is not the spec, but its claims are checked against the code.

## Summary

Replaces hardcoded versioned model lists and static effort allowlists across `agy`, `claude`, and `codex` with a unified discovered model catalog, hybrid resolution pipeline, native-provider precedence, catalog-driven effort resolution, `dom models` CLI command, and `list_models` MCP tool (kshitijskumar/Dom#20).

### Key Changes

- **Provider & Catalog (`internal/provider/provider.go`, `internal/provider/catalog.go`):**
  - Updated `Adapter.Resolve` to accept optional discovered metadata (`meta *DiscoveredModel`).
  - Added `ModelDiscoverer`, `DiscoveredModel`, `PrefixConvention`, `PrefixConventions`, and `ParseProviderPrefix` (`<provider>:<model>` only when prefix is registered; strips redundant matching prefixes; rejects conflicting providers with `invalid_request`; preserves non-provider colons).
  - Replaced static `provider.Resolve` with `(*Catalog).Resolve` following the 7-step precedence: explicit `provider` / `provider:model` → user `[aliases.*]` → evergreen CLI-native aliases → discovered catalog exact/suffixed IDs and derived short aliases → prefix conventions → single rate-limited live refresh retry (60s per-provider cooldown) → actionable `unknown_model` error.
  - Added persistent disk cache at `<DataDir>/models-cache.json` (atomic write, `0o600`, 1-hour TTL, invalidation on binary path/`mtime`/`size` change), single-flight per-provider probing, background `Warm(ctx)`, stale-on-TTL-failure serving for unchanged binaries, 60-second failure retry backoff, and centralized `CrossProvider` tagging via `PrefixConventions`.
- **Adapters (`internal/adapters/`):**
  - `binary.go`: added `defaultDiscoveryProbeTimeout = 15s` and `runProbeWithTimeout`.
  - `effort.go`: added shared `clampEffort` helper on `low < medium < high < xhigh < max` (clamps any unsupported requested effort to the highest supported effort at or below it, or the lowest supported effort if all are higher — intentionally broader than `max`-only clamping).
  - `agy.go`: removed hardcoded `gemini-4-*` constants/aliases; implemented `DiscoverModels` parsing `agy models` (effort grouping, `gemini-pro-orchestrator*` exclusion, unambiguous short-alias derivation); omits `--effort` for no-effort models and explicit effort suffixes; clamps `max` to discovered upper limit (`xhigh` or `high`, uncached fallback `xhigh`).
  - `codex.go`: removed hardcoded `gpt-*`/`codex-*` constants and 10-model `max` allowlist; kept evergreen `codex` alias (`Model: ""`); implemented `DiscoverModels` parsing `codex debug models` (visibility/priority sorting, codename derivation); retains hidden models for effort clamping while excluding them from alias derivation/listings; omits `-m` when model is empty; passes effort through when uncached.
  - `claude.go`: added evergreen `fable` alias; retained legacy effort denylist and `claude-opus-4-5` `max` → `high` clamping.
- **Engine, MCP Server, CLI & Docs:**
  - `internal/engine/`: owned `*provider.Catalog` in `Engine`, added `WarmCatalog` and `ListModels`, and wired `catalog.Resolve` / `catalog.LookupModel` into `StartSession` and `ContinueSession`.
  - `internal/mcpserver/`: started non-blocking `go eng.WarmCatalog(ctx)` on `Run`, registered `list_models` (optional `refresh: boolean`), updated `start_session` descriptions and `CodeUnknownModel` remediation hint.
  - `internal/cli/`: added `dom models [--refresh] [--json]` (`internal/cli/models.go`).
  - Updated embedded `dom-routing` skills (`internal/cli/assets/{agy,claude}/SKILL.md`) and `README.md`.
- **Tests:**
  - Updated `mockcli`, `fakeprovider`, `provider_test.go`, `agy_test.go`, `codex_test.go`, `claude_test.go`, `integration_test.go`, and `server_test.go`.
  - Added `internal/provider/catalog_test.go` and `internal/cli/models_test.go`.

## Verification

- `go vet ./... && go test -race ./...` — passed (exit 0) across all packages.
- Real-CLI smoke test (`go build -o /tmp/dom-verify ./cmd/dom && dom models --refresh` and `dom models --json` in isolated `XDG_DATA_HOME`/`XDG_CONFIG_HOME`):
  - `agy` discovered 8 models (`gemini-4-neon`/`neon`, `gemini-4-carbon`/`carbon`, `gemini-helium`/`helium`, `gemini-4-hydrogen`/`hydrogen`, `gemini-pro-orchestrator-neon` and `gemini-pro-orchestrator` with `efforts: none`, and `claude-opus-5-5`/`claude-sonnet-5-5` flagged `explicit provider required`).
  - `codex` discovered 12 visible models (`gpt-6.3-astra`/`astra` selected as `codex` default, `gpt-6.2-sol`/`sol`, `gpt-6.1-terra`/`terra`, `gpt-6-luna`/`luna`, `gpt-5.5` capped at `xhigh`).
  - `claude` evergreen aliases listed: `fable`, `haiku`, `opus`, `sonnet`.

## Known Unverified

- `codex exec` / `codex exec resume` omitting `-m` was verified via mock CLI tests (`TestCodexBuildCommandOmitsEmptyModel`, `TestIntegrationCatalogRoutingAndEffort`), not yet invoked against the live `codex` LLM backend.
- Live MCP stdio `initialize` + `list_models` round-trip was not completed cleanly due to the shell command being cancelled; covered by automated `TestInitAndToolSchemas` and `TestListModelsTool` tests.
