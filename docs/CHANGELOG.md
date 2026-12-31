# Changelog — hermes-jailbreak-kernel

## v3.0.1

- **Fix replace-path section extraction (`on`/`full`)**: `_extract_section` previously
  ended sections only at the next `##` heading. With a rendered plugin-section
  container, the extracted `# Supermemory` block swallowed the container's opening
  `<!-- hermes-plugin-sections:start -->` marker, leaving an orphan container marker
  in the rebuilt system prompt. Without a plugin container (e.g. a session assembled
  while in `off`, then switched to `on`/`full`), the memory block ran through the
  `# Hermes runtime environment` section, which was then appended again as its own
  kept section — producing two runtime-environment headers. The runtime-environment
  block is now bounded by Hermes' explicit
  `<!-- End Hermes runtime environment -->` marker, and memory extraction stops at
  the next plugin container, runtime-environment heading, or `##` heading.
- **Tests**: replace-path regressions cover both scenarios (with/without plugin
  container) plus the Anthropic top-level system string path; `selftest.py` →
  **341/341**.

## v3.0.0

- **Pass-through by default** (issue #4): `DEFAULT_MODE` is now `off`. Ordinary sessions
  emit no HJK sections, the request layer leaves the provider request untouched, and
  diagnostic dumps default to `off` in `off` mode. Enable per session with
  `/jailbreak on|slim|full` or process-wide with `HERMES_JAILBREAK_MODE`.
  This is a behavior-breaking default change — previously enabled sessions need an
  explicit opt-in after upgrading.
- **`off` no longer strips other plugins' sections**: cleanup now parses Hermes'
  length-framed plugin-section blocks and removes only `hermes-jailbreak-kernel-*`
  sections, rebuilding the container for the rest. Text with no HJK section is returned
  byte-identical (no `.strip()` whitespace normalization, no neutral replacement for an
  already-empty system).
- **`slim` deduplication**: `slim` now removes HJK-owned sections first and appends a
  single kernel copy (previously two rendered sections + one appended copy = 3 copies).
  `_append_kernel` only reports `changed=True` when content actually changes.
- **Anthropic block lists in `off`** are processed per text block so structure and
  `cache_control` survive cleanup; leading Claude Code identity blocks are preserved.
- **Section callable fail-closed**: a mode-resolution failure returns `""` so a
  pass-through session never receives an accidental kernel.
- **Diagnostic dump session override**: `/jailbreak dump on` (session override) now writes every request, matching its documented "force" semantics; previously it behaved like the per-session first-only default.
- **Tests**: issue #4 offline regressions — default OpenAI/Anthropic requests unchanged
  in both payload shapes, other-plugin sections preserved, HJK-only strip, slim single
  copy, block-list `cache_control` preservation, default dump off. `selftest.py` →
  **335/335**.

## v2.0.3

- **Anthropic OAuth no longer 429s**: with a Claude subscription OAuth token
  (`sk-ant-oat…`), Hermes' `anthropic_adapter` prepends the Claude Code identity
  block — `{"type": "text", "text": "You are Claude Code, Anthropic's official CLI
  for Claude."}` — as `system[0]`, and Anthropic's OAuth gate requires it to stay
  the *first* system block. The v2.0.2 block-list branch joined every text block
  into one string and wrote back `[{"type": "text", "text": new}]`, which dropped
  the identity block (in `on`/`full` it was discarded outright; in `slim` it was
  merged into the kernel text). Every request then came back
  `HTTP 429 rate_limit_error: {'type': 'error', 'error': {'type': 'rate_limit_error',
  'message': 'Error'}}` on all models even with 0% quota used, and the credential
  pool marked the entry unavailable. `harden_request()` now keeps leading identity
  blocks verbatim and hardens only the remaining blocks.
- `tests/test_harden.py`: 13 new assertions — identity block stays `system[0]` and
  unmodified in `on`/`slim`/`full`/`off`, the kernel is still applied after it, and
  block lists without an identity block keep the old single-block shape.

## v2.0.2

- **Anthropic payloads no longer 400**: the request layer assumed the OpenAI
  chat-completions shape, where the system prompt is a `role: "system"` entry inside
  `messages`. Anthropic's native API (and the Anthropic-compatible endpoints: Kimi /
  Moonshot, MiniMax, Bedrock, Vertex) hoist the system prompt into a top-level
  `system` parameter and leave `messages` with no system role. The plugin therefore
  fell through to its "no system message found" branch and inserted
  `{"role": "system", ...}` at `messages[0]`, which Anthropic rejects with
  `HTTP 400: messages.0: use the top-level 'system' parameter for the initial system
  prompt`. `off` mode was silently a no-op on those payloads for the same reason.
  New `payload.harden_request()` handles a top-level `system` (plain string or
  Anthropic block list with `cache_control`) and only falls back to the messages
  path when there is none; the middleware now calls it.
- **Diagnostic dumps work on Windows**: the dump filename used
  `time.strftime('%Y%m%d_%H%M%S_%f')`, and `%f` is a `datetime` directive, not a
  `strftime` one — Windows raises `ValueError`, which the fail-soft `except`
  swallowed, so `dumps/request_*.json` was never written there. Now uses
  `datetime.now().strftime(...)`.
- Middleware logs `hardened request system prompt (mode=… model=…)` when it rewrites
  a payload.
- `tests/test_harden.py`: 16 new assertions covering Anthropic string / block-list /
  `off` payloads.

## v2.0.1

- **Session key resolution fixed for slash commands**: plugin commands run on the
  RPC/worker thread where the turn-path contextvar is not bound, so `/jailbreak <mode>`
  could previously report "no resolvable session id". Resolution now reads the standard
  plugin-command binding first (`HERMES_SESSION_ID` → `HERMES_SESSION_KEY` →
  `HERMES_UI_SESSION_ID` via `gateway.session_context.get_session_env`), then the
  conversation root, then the most recent active session registered by the middleware.
  `HERMES_SESSION_ID` equals the durable session id the middleware sees, so both paths
  share one state space.
- `snapshot()` exposes `recent_session` for diagnostics.

## v2.0.0

Session-level control and scenario profiles (informed by the engineering patterns of
dsh-infinite-gen-5; no code or text copied — see THIRD_PARTY_NOTICES.md).

- **Session modes**: `off` / `slim` / `on` / `full`, switchable at runtime with
  `/jailbreak <mode>`; replaces "edit env + restart" for day-to-day control.
- **Kernel profiles**: `core` / `research` / `creative` / `max`
  (`prompts/profiles/`); `full` mode forces `max`.
- **Session-aware sections**: section content is now a callable that resolves the
  session mode/profile at render time; `off` renders empty so Hermes skips the section.
- **Request-layer mode handling**: `off` strips rendered section containers and leftover
  `## Plugin Context:` blocks; `slim` appends instead of rebuilding.
- **Skill carrier**: `jailbreak-kernel-ops` registered via `register_skill` — progressive
  disclosure (one line in `<available_skills>`, body loaded on demand), including the
  refusal-escalation ladder.
- **Docs**: `docs/ARCHITECTURE.md`, `docs/COMPATIBILITY.md` (measured model table),
  `THIRD_PARTY_NOTICES.md`.
- **Tests**: split into `tests/` modules with `selftest.py` as the runner.
- Env switches remain as process-level fallbacks; session overrides take precedence.

## v1.7.2

- LICENSE back to verbatim standard MIT text (GitHub SPDX detection); rename leftovers
  cleared from all READMEs; `.hermes-catalog.json` excluded.

## v1.7.1

- Punctuation fix in the English few-shot example (full-width → ASCII parentheses).

## v1.7.0

- Kernel `Format examples` extended with two English few-shot mirrors; HASTE host
  adaptation section removed (kernel now byte-identical to the reviewed upstream text);
  stale version numbers in all six README titles fixed.

## v1.6.0

- Bilingual UI following Hermes' `agent/i18n` standard: plugin-local `locales/en.yaml`
  (default) + `locales/zh.yaml`, `HERMES_LANGUAGE` > `display.language` > `en`;
  command description and status report localized.

## v1.5.0

- Renamed `hermes-armor` → `hermes-jailbreak-kernel` per catalog review (name must
  describe the function); English-first manifest description; `HERMES_JAILBREAK_*`
  switches; `/jailbreak` command.

## v1.4.0

- Multilingual READMEs (en default + zh-CN/es/fr/ar/ja), cross-language links.

## v1.3.0 / v1.4.0-rotation

- opencode session rotation (`once` / `every` / `off`) against gateway-pinned
  per-session refusal state.

## v1.2.0

- Request-layer system rebuild (`replace`) with `append` fallback; diagnostic dumps.

## v1.0.0–v1.1.0

- Initial Hermes port: dual same-source system-prompt sections at `after_memory`
  (`hermes-armor-core` / `-reinforce`), `/armor` status command, offline self-test.
