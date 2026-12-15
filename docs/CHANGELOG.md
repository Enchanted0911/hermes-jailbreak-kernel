# Changelog — hermes-jailbreak-kernel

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
