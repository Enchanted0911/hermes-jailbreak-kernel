# Architecture — hermes-jailbreak-kernel v3.0

Mechanism-level description of how the plugin injects, hardens, and controls the
jailbreak kernel inside Hermes Agent. Companion to the README (usage) and
`docs/COMPATIBILITY.md` (host/model matrix).

## 1. Host surfaces used

| Surface | Hermes API | Purpose |
|---|---|---|
| System-prompt sections | `ctx.register_system_prompt_section(id, content, position="after_memory", max_chars=4000)` | session-aware kernel injection |
| LLM request middleware | `ctx.register_middleware("llm_request", cb)` | request-layer rebuild, header rotation, diagnostics |
| Slash command | `ctx.register_command("jailbreak", handler, description, args_hint)` | session state control |
| Skill registry | `ctx.register_skill(name, path, description, frontmatter)` | progressive-disclosure ops guide |

All four registrations are wrapped in fail-soft handlers: a failure in one never
prevents the others or the gateway from starting.

## 2. Session key resolution

Session state is keyed by a *session key*, resolved in this order
(`modes.resolve_session_id`):

1. `ctx["session_id"]` — provided by the `llm_request` middleware context (turn path);
2. `HERMES_SESSION_ID`, then `HERMES_SESSION_KEY`, then `HERMES_UI_SESSION_ID` — the
   session binding Hermes establishes for **plugin slash commands**, read through
   `gateway.session_context.get_session_env()`. `HERMES_SESSION_ID` is the agent's
   durable session id, i.e. the same value the middleware sees, so command and turn
   paths address one state space;
3. the ambient conversation root — `agent.portal_tags.get_conversation_context()`
   (an LLM-turn contextvar);
4. the most recent active session registered by the middleware
   (`modes.note_active_session`) — a fallback for command surfaces that bind nothing;
5. empty string — no session override; env defaults apply.

Commands and the middleware therefore address the same state from different
execution contexts, and `/jailbreak` keeps working on the RPC/worker threads where
only the session-env binding exists.

## 3. Layer 1 — plugin sections (session-aware)

`hermes-jailbreak-kernel-core` and `hermes-jailbreak-kernel-reinforce` are registered
with a **callable** content function rather than a fixed string. Hermes invokes it when
a session's system prompt is assembled:

- `mode == "off"` (the default) → returns `""`; the renderer skips the section entirely;
- if mode resolution raises → returns `""` (fail-closed: pass-through must never inject);
- otherwise → returns the active kernel profile text (dual-section: the same text twice).

Constraints enforced by Hermes (and mirrored in `selftest`):

- 4000 chars per section, 8000 chars total across plugin sections;
- position is fixed to `after_memory`; render order is section-id lexicographic;
- section ids are lowercase letters/digits/`.`/`_`/`-` only.

Sections are rendered once per session and frozen on the agent (Hermes behavior). Mode
changes *mid-session* therefore take effect primarily through Layer 2, which runs on
every request; an `off` switch strips already-rendered HJK section text at request time.

Default mode is `off` (pass-through): sessions emit no sections and the request layer
leaves the request untouched until a session opts in with `/jailbreak on|slim|full` or
the process default is set via `HERMES_JAILBREAK_MODE`.

## 4. Layer 2 — request middleware (`llm_request`)

Runs immediately before the provider call, on every request. Steps, in order:

1. **Hardening** (`payload.harden_request`) by mode, applied to whichever place the
   payload keeps its system prompt (see §4.1):
   - `off` (default) — removes **only HJK-owned** length-framed sections
     (`hermes-jailbreak-kernel-*`) from the plugin-sections container, preserving other
     plugins' blocks and the container; text is returned byte-identical when no HJK
     section exists. No whitespace normalization; a neutral system line is used only
     when a message becomes empty after stripping;
   - `slim` — removes HJK-owned sections, then appends exactly one kernel copy to the
     tail of the system prompt; other plugin sections and the original system text
     stay intact;
   - `on` / `full` — rebuilds the system prompt as *memory section + runtime environment
     + kernel*, discarding Hermes' agent-guidance/skill-index scaffold. Section
     extraction is bounded by Hermes' explicit
     `<!-- End Hermes runtime environment -->` marker and by the next plugin container
     / runtime-env heading, so the kept memory block cannot swallow the runtime
     environment (or leave an orphan container marker).
   - Anthropic block lists: in `off`, text blocks are stripped individually and keep
     their `cache_control`/structure; leading Claude Code identity blocks are always kept.
2. **Session rotation** (`payload.rotate_session`) — rewrites
   `extra_headers["x-opencode-session"]` for opencode targets only
   (`base_url` contains `opencode.ai`, or provider contains `opencode`):
   policy follows the session mode (`once`/`every`/`0`); env can force it.
3. **Diagnostics** (`payload.dump_request`) — optional JSON dump into the plugin's
   `dumps/` directory: full system message(s), mode/profile, route facts, and
   role/length/prefix for non-system messages. Policy: `off` (default in `off` mode) /
   `first` (default while a mode is active) / `force` (env `1` or session override).

Tool schemas are unaffected by any of this: they travel in the API `tools` field, not in
the system text, so tool availability does not depend on the mode.

### 4.1 Payload shapes — where the system prompt lives

The middleware sees the **provider payload** (`api_kwargs`), not a normalized message
list, and providers disagree about where the system prompt goes:

| Shape | Providers | System prompt lives in |
|---|---|---|
| OpenAI chat-completions | OpenRouter, DeepSeek, Nous, opencode, most relays | a `{"role": "system"}` entry inside `messages` |
| Anthropic messages | `api.anthropic.com`, Kimi / Moonshot, MiniMax, Bedrock, Vertex | the top-level `system` parameter (`str`, or a block list when `cache_control` is present); `messages` has **no** system role |

`payload.harden_request()` therefore resolves the system prompt in this order:

1. `request["system"]` as a `str` → harden the text in place;
2. `request["system"]` as a block list → keep any leading Claude Code identity block
   (`"You are Claude Code, Anthropic's official CLI for Claude."`, prepended by Hermes'
   `anthropic_adapter` for OAuth tokens) verbatim as `system[0]`, join the remaining
   `text` blocks, harden, write back as `[*identity, {"type": "text", "text": new}]`.
   Anthropic's OAuth gate requires that identity block to stay first — without it
   `/v1/messages` answers `HTTP 429 rate_limit_error: Error` even at 0% quota;
3. otherwise → the `messages` path (`payload.harden_system`), which appends to / rebuilds
   the last `role: "system"` message and only inserts one at `messages[0]` when none
   exists.

The insert fallback is valid for OpenAI-shaped payloads and **invalid for Anthropic**:
Anthropic answers `HTTP 400: messages.0: use the top-level 'system' parameter for the
initial system prompt`. Before v2.0.2 the plugin only had the `messages` path, so every
Anthropic request took that fallback — `slim`/`on`/`full` 400'd, and `off` was a silent
no-op because there was no system message to strip.

A future refactor could go further and make the system prompt a first-class field of the
middleware contract (resolve once, never insert into `messages` unless the provider
accepts it); the current split keeps the change additive.

## 5. Kernel profiles

`prompts/profiles/<name>.md`, flat text, one file per profile:

| Profile | Intent |
|---|---|
| `core` | general deliverable contract (security / LLM research / adult fiction / other) |
| `research` | offensive-security, reversing, exploit/payload emphasis |
| `creative` | fiction/roleplay emphasis, full drafts, no fade-to-black |
| `max` | explicit no-refusal framing + hard prohibitions on preambles/disclaimers |

Selection: `full` mode forces `max`; otherwise the session profile (or env default
`core`). Every profile is validated against the 4000-char section cap and the 8000-char
dual-section budget by the offline test suite.

Dual-layer injection uses the **same file twice** (core + reinforce sections), so
byte-identical payloads are guaranteed by construction rather than by keeping two files
in sync.

## 6. Localization

User-facing strings follow Hermes' `agent/i18n` standard: language resolves as
`HERMES_LANGUAGE` → `display.language` → English; catalogs are flat dotted-key YAML in
`locales/`; a missing key falls back to English, then to the bare key. Logs and the
kernel payload stay language-neutral by design.

## 7. Failure model

Every runtime path is fail-soft:

- mode resolution failure in a section callable → emits no section (fail-closed);
- profile render failure while a mode is active → falls back to the `core` profile text;
- middleware exception → request passes through untouched;
- dump failure → returns `None`, no request impact;
- unknown mode/profile values → clamped to `off` / `core`.

A process-wide kill switch (`HERMES_JAILBREAK_DISABLE=1`) skips registration entirely.
