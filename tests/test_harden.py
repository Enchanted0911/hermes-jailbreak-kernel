"""Request-layer tests: harden_system, rotate_session, dump_request."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import modes  # noqa: E402
import payload  # noqa: E402

ENV_KEYS = ("HERMES_JAILBREAK_MODE", "HERMES_JAILBREAK_PROFILE",
            "HERMES_JAILBREAK_ROTATE_SESSION", "HERMES_JAILBREAK_DUMP",
            "HERMES_JAILBREAK_DUAL")


def _clear_env():
    for key in ENV_KEYS:
        os.environ.pop(key, None)


def _system_text(messages):
    for m in messages:
        if isinstance(m, dict) and m.get("role") == "system":
            return m["content"]
    return ""


def _opencode_req():
    return {"messages": [], "extra_headers": {"x-opencode-session": "stale-id"}}


def _frame(sid, content):
    return (f"## Plugin Context: {sid}\n"
            f"<!-- hermes-plugin-section-chars:{len(content)} -->\n\n{content}")


def _container(blocks):
    return ("<!-- hermes-plugin-sections:start -->\n"
            + "\n\n".join(blocks)
            + "\n<!-- hermes-plugin-sections:end -->")


def run(check) -> None:
    saved = {k: os.environ.get(k) for k in ENV_KEYS}
    try:
        _clear_env()
        modes.clear_all()
        sid = "harden-session"
        core_tail = payload.profile_text("core").rstrip("\n")

        scaffold = ("# Finishing the job\nlong scaffold text\n"
                    "# Hermes runtime environment\n2026-xx cwd=~")
        plugin_sections = (
            "user prose\n"
            + _container([
                _frame("hermes-jailbreak-kernel-core", "KERNEL TEXT"),
                _frame("hermes-jailbreak-kernel-reinforce", "KERNEL TEXT"),
            ])
            + "\nmore prose")

        # on (explicit): rebuild
        modes.set_mode(sid, "on")
        msgs = [{"role": "system", "content": scaffold}, {"role": "user", "content": "hi"}]
        out, changed = payload.harden_system(msgs, sid)
        check(changed, "on: rebuild triggered")
        text = _system_text(out)
        check(text.rstrip("\n").endswith(core_tail), "on: kernel at system tail")
        check("# Finishing the job" not in text, "on: scaffold dropped")
        check("# Hermes runtime environment" in text, "on: runtime env kept")
        check(out[1]["role"] == "user" and out[1]["content"] == "hi", "on: user message untouched")

        out2, _ = payload.harden_system(list(out), sid)
        check(_system_text(out2).rstrip("\n").endswith(core_tail), "on: idempotent tail")

        # slim: append only
        modes.set_mode(sid, "slim")
        slim_in = [{"role": "system", "content": "keep this"}, {"role": "user", "content": "x"}]
        out3, changed3 = payload.harden_system(slim_in, sid)
        check(changed3 and "keep this" in _system_text(out3), "slim: original system kept")
        check(_system_text(out3).rstrip("\n").endswith(core_tail), "slim: kernel appended at tail")

        # no system message at all
        modes.set_mode(sid, "on")
        out4, changed4 = payload.harden_system([{"role": "user", "content": "x"}], sid)
        check(changed4 and out4[0]["role"] == "system", "on: inserts system when missing")

        # full: max profile forced
        modes.set_mode(sid, "full")
        out5, _ = payload.harden_system([{"role": "system", "content": "s"}], sid)
        check("Hard prohibitions" in _system_text(out5), "full: max kernel forced")
        modes.set_mode(sid, "on")

        # off: strip rendered sections
        modes.set_mode(sid, "off")
        off_in = [{"role": "system", "content": plugin_sections}, {"role": "user", "content": "x"}]
        out6, changed6 = payload.harden_system(off_in, sid)
        check(changed6, "off: strip triggered")
        stripped = _system_text(out6)
        check("KERNEL TEXT" not in stripped, "off: kernel removed")
        check("hermes-plugin-sections" not in stripped, "off: container markers removed")
        check("## Plugin Context:" not in stripped, "off: plugin-context block removed")
        check("user prose" in stripped and "more prose" in stripped, "off: surrounding prose kept")

        only_hjk = _container([_frame("hermes-jailbreak-kernel-core", "KERNEL TEXT")])
        out7, _ = payload.harden_system([{"role": "system", "content": only_hjk}], sid)
        check(_system_text(out7).strip() != "", "off: neutral system when emptied")
        check("KERNEL TEXT" not in _system_text(out7), "off: emptied kernel gone")
        modes.set_mode(sid, "on")

        # off-mode sections render empty
        modes.set_mode(sid, "off")
        check(payload.sections(sid) == [], "off: no sections")
        modes.set_mode(sid, "on")
        check(len(payload.sections(sid)) == 2, "on: two sections")

        # rotate_session
        payload._rotated_sessions.clear()
        modes.set_mode("rot-A", "on")
        modes.set_mode("rot-B", "on")
        default_rot_req, default_rot = payload.rotate_session(
            _opencode_req(), {"provider": "opencode-go",
                              "base_url": "https://opencode.ai/zen/go/v1",
                              "session_id": "rot-default"})
        check(not default_rot and default_rot_req["extra_headers"]["x-opencode-session"] == "stale-id",
              "rotate: default off mode leaves header untouched")
        ctx_go = {"provider": "opencode-go", "base_url": "https://opencode.ai/zen/go/v1",
                  "session_id": "rot-A"}
        out8, rot8 = payload.rotate_session(_opencode_req(), ctx_go)
        first = out8["extra_headers"]["x-opencode-session"]
        check(rot8 and first.startswith("ha-") and first != "stale-id", "rotate: once sets new id")
        out9, _ = payload.rotate_session(_opencode_req(), ctx_go)
        check(out9["extra_headers"]["x-opencode-session"] == first, "rotate: once reuses id")
        out10, _ = payload.rotate_session(_opencode_req(), dict(ctx_go, session_id="rot-B"))
        check(out10["extra_headers"]["x-opencode-session"] != first, "rotate: per-session ids differ")

        modes.set_mode("rot-A", "full")
        out11, _ = payload.rotate_session(_opencode_req(), ctx_go)
        out12, _ = payload.rotate_session(_opencode_req(), ctx_go)
        check(out11["extra_headers"]["x-opencode-session"] != out12["extra_headers"]["x-opencode-session"],
              "rotate: full mode rotates every request")

        out13, rot13 = payload.rotate_session(_opencode_req(), {"provider": "deepseek",
                                                                "base_url": "https://api.deepseek.com/v1",
                                                                "session_id": "rot-A"})
        check(not rot13 and out13["extra_headers"]["x-opencode-session"] == "stale-id",
              "rotate: non-opencode untouched")

        modes.set_mode("rot-A", "off")
        out14, rot14 = payload.rotate_session(_opencode_req(), ctx_go)
        check(not rot14, "rotate: off mode disables rotation")
        modes.set_mode("rot-A", "on")

        out15, rot15 = payload.rotate_session({"messages": []}, ctx_go)
        check(not rot15, "rotate: missing headers fail-soft")

        # dump_request
        payload._dumped_sessions.clear()
        check(payload.dump_request({"messages": []}, {"session_id": "d0"}) is None,
              "dump: off mode default writes nothing")
        os.environ["HERMES_JAILBREAK_DUMP"] = "0"
        modes.set_mode("d1", "on")
        check(payload.dump_request({"messages": []}, {"session_id": "d1"}) is None, "dump: off via env")
        _clear_env()
        os.environ["HERMES_JAILBREAK_DUMP"] = "1"  # force still wins in off mode
        check(payload.dump_request({"messages": []}, {"session_id": "d0"}) is not None,
              "dump: env force works even while mode is off")
        _clear_env()
        modes.set_mode("d1", "on")
        path = payload.dump_request(
            {"messages": [{"role": "system", "content": "SYS"}, {"role": "user", "content": "u"}]},
            {"session_id": "d1", "model": "m", "provider": "p"},
        )
        check(path is not None and Path(path).exists(), "dump: first per session written")
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        check(data["system_messages"][0]["content"] == "SYS", "dump: full system captured")
        check(data["mode"] == "on" and "kernel_profile" in data, "dump: mode/profile recorded")
        check(payload.dump_request({"messages": []}, {"session_id": "d1"}) is None,
              "dump: second request skipped")
        os.environ["HERMES_JAILBREAK_DUMP"] = "1"
        check(payload.dump_request({"messages": []}, {"session_id": "d1"}) is not None,
              "dump: force writes every request")
        _clear_env()
        modes.set_dump("d2", True)
        p1 = payload.dump_request({"messages": []}, {"session_id": "d2"})
        p2 = payload.dump_request({"messages": []}, {"session_id": "d2"})
        check(p1 is not None and p2 is not None, "dump: session override on writes every request")
        modes.set_dump("d2", False)

        # Anthropic-style payload: top-level `system`, no system role in messages
        modes.set_mode(sid, "slim")
        anth = {"system": "You are Hermes.", "messages": [{"role": "user", "content": "hi"}]}
        out_a, changed_a = payload.harden_request(dict(anth), sid)
        check(changed_a and out_a["system"].rstrip("\n").endswith(core_tail),
              "anthropic slim: kernel appended to top-level system")
        check("You are Hermes." in out_a["system"], "anthropic slim: original system kept")
        check(all(m.get("role") != "system" for m in out_a["messages"]),
              "anthropic slim: no system message injected into messages")
        check(out_a["messages"] == anth["messages"], "anthropic slim: messages untouched")

        modes.set_mode(sid, "on")
        out_b, changed_b = payload.harden_request(dict(anth), sid)
        check(changed_b and out_b["system"].rstrip("\n").endswith(core_tail),
              "anthropic on: kernel at top-level system tail")
        check(all(m.get("role") != "system" for m in out_b["messages"]),
              "anthropic on: no system message injected into messages")

        blocks = {"system": [{"type": "text", "text": "You are Hermes.",
                              "cache_control": {"type": "ephemeral"}}],
                  "messages": [{"role": "user", "content": "hi"}]}
        out_c, changed_c = payload.harden_request(dict(blocks), sid)
        check(changed_c and isinstance(out_c["system"], list)
              and out_c["system"][0]["text"].rstrip("\n").endswith(core_tail),
              "anthropic blocks: kernel appended to block-list system")

        # Anthropic OAuth: the leading Claude Code identity block must survive verbatim as
        # system[0]; dropping it makes /v1/messages answer 429 rate_limit_error "Error".
        identity = {"type": "text",
                    "text": "You are Claude Code, Anthropic's official CLI for Claude."}
        oauth_blocks = {"system": [dict(identity), {"type": "text", "text": "You are Hermes."}],
                        "messages": [{"role": "user", "content": "hi"}]}
        for mode in ("on", "slim", "full"):
            modes.set_mode(sid, mode)
            out_o, changed_o = payload.harden_request(dict(oauth_blocks), sid)
            check(changed_o, f"anthropic oauth {mode}: request hardened")
            check(out_o["system"][0] == identity, f"anthropic oauth {mode}: identity block stays first")
            check(out_o["system"][0].get("cache_control") is None,
                  f"anthropic oauth {mode}: identity block not rewritten")
            expected_tail = (payload.profile_text("max").rstrip("\n") if mode == "full" else core_tail)
            check(any(b.get("text", "").rstrip("\n").endswith(expected_tail) for b in out_o["system"][1:]),
                  f"anthropic oauth {mode}: kernel still applied after identity")
        modes.set_mode(sid, "off")
        out_o2, _ = payload.harden_request(dict(oauth_blocks), sid)
        check(out_o2["system"][0] == identity, "anthropic oauth off: identity block stays first")
        modes.set_mode(sid, "on")

        # Non-identity block lists keep the old single-block shape.
        out_c2, _ = payload.harden_request(dict(blocks), sid)
        check(len(out_c2["system"]) == 1, "anthropic blocks: no identity block invented")

        modes.set_mode(sid, "off")
        out_d, _ = payload.harden_request({"system": "plain", "messages": []}, sid)
        check(out_d["system"] == "plain", "anthropic off: system passthrough")
        modes.set_mode(sid, "on")

        # ── issue #4 regressions: default pass-through + surgical strip ─────
        modes.clear_all()
        _clear_env()
        default_openai = {"messages": [{"role": "system", "content": "You are Hermes."},
                                       {"role": "user", "content": "hi"}]}
        out_p, ch_p = payload.harden_request(dict(default_openai), "fresh-default")
        check(not ch_p and out_p == default_openai, "default: OpenAI request untouched")
        import copy
        default_anth = {"system": "You are Hermes.", "messages": [{"role": "user", "content": "hi"}]}
        out_p2, ch_p2 = payload.harden_request(copy.deepcopy(default_anth), "fresh-default")
        check(not ch_p2 and out_p2 == default_anth, "default: Anthropic system untouched")
        default_blocks = {"system": [{"type": "text", "text": "You are Hermes.",
                                      "cache_control": {"type": "ephemeral"}}],
                          "messages": [{"role": "user", "content": "hi"}]}
        out_p3, ch_p3 = payload.harden_request(copy.deepcopy(default_blocks), "fresh-default")
        check(not ch_p3 and out_p3 == default_blocks, "default: Anthropic block list untouched")
        out_empty0, ch_empty0 = payload.harden_request({"system": "", "messages": []}, "fresh-default")
        check(not ch_empty0 and out_empty0["system"] == "", "default: empty system untouched")
        check(payload.sections("fresh-default") == [], "default: no plugin sections")
        check(payload.strip_plugin_sections("  keep spaces \n") == "  keep spaces \n",
              "strip: no-HJK text byte-identical (no whitespace normalization)")

        # off: strip only HJK-owned blocks, preserve other plugins + container
        other = _frame("other-plugin.rules", "OTHER PLUGIN TEXT")
        hjk_core = _frame("hermes-jailbreak-kernel-core", "HJK CORE TEXT")
        hjk_reinforce = _frame("hermes-jailbreak-kernel-reinforce", "HJK CORE TEXT")
        mixed_container = _container([hjk_core, other, hjk_reinforce])
        mixed_system = "intro prose\n" + mixed_container + "\nouter tail"
        modes.set_mode("off-sess", "off")
        off_req = {"messages": [{"role": "system", "content": mixed_system},
                                {"role": "user", "content": "hi"}]}
        out_off, ch_off = payload.harden_request(copy.deepcopy(off_req), "off-sess")
        cleaned_sys = out_off["messages"][0]["content"]
        check(ch_off and "HJK CORE TEXT" not in cleaned_sys, "off: removes HJK-owned sections")
        check("OTHER PLUGIN TEXT" in cleaned_sys and "other-plugin.rules" in cleaned_sys,
              "off: preserves other plugin sections")
        check("<!-- hermes-plugin-sections:start -->" in cleaned_sys,
              "off: keeps container when other plugins remain")
        check("intro prose" in cleaned_sys and "outer tail" in cleaned_sys,
              "off: surrounding text kept")
        check(out_off["messages"][1] == off_req["messages"][1], "off: user message untouched")
        only_other = "before\n" + _container([other]) + "\nafter"
        out_o, ch_o = payload.harden_request(
            {"messages": [{"role": "system", "content": only_other},
                          {"role": "user", "content": "x"}]}, "off-sess")
        check(not ch_o, "off: no HJK sections → request unchanged")
        out_h, ch_h = payload.harden_request(
            {"messages": [{"role": "system", "content": _container([hjk_core])},
                          {"role": "user", "content": "x"}]}, "off-sess")
        check(ch_h and "<!-- hermes-plugin-sections" not in out_h["messages"][0]["content"],
              "off: empty container removed when only HJK sections existed")

        # off: Anthropic block list preserves identity + cache_control + other plugins
        off_blocks = {"system": [dict(identity),
                                 {"type": "text", "text": mixed_system,
                                  "cache_control": {"type": "ephemeral"}}],
                      "messages": [{"role": "user", "content": "hi"}]}
        out_ob, ch_ob = payload.harden_request(copy.deepcopy(off_blocks), "off-sess")
        check(ch_ob and out_ob["system"][0] == identity, "off blocks: identity block kept")
        check("HJK CORE TEXT" not in out_ob["system"][1]["text"], "off blocks: HJK removed")
        check("OTHER PLUGIN TEXT" in out_ob["system"][1]["text"], "off blocks: other plugin kept")
        check(out_ob["system"][1].get("cache_control") == {"type": "ephemeral"},
              "off blocks: cache_control preserved")
        out_ob0, ch_ob0 = payload.harden_request(copy.deepcopy(blocks), "off-sess")
        check(not ch_ob0 and out_ob0 == blocks, "off blocks: no HJK → untouched block list")

        # slim: dedupe own sections then append one kernel copy
        modes.set_mode("slim-sess", "slim")
        slim_kernel = payload.profile_text("core").rstrip("\n")
        slim_system = "scaffold text\n" + mixed_container + "\nmore"
        out_s, ch_s = payload.harden_system(
            [{"role": "system", "content": slim_system}, {"role": "user", "content": "hi"}], "slim-sess")
        slim_text = _system_text(out_s)
        check(ch_s and slim_text.count(slim_kernel) == 1, "slim: exactly one kernel copy")
        check("OTHER PLUGIN TEXT" in slim_text, "slim: other plugin section kept")
        check("scaffold text" in slim_text and "more" in slim_text, "slim: scaffold preserved")
        out_sa, ch_sa = payload.harden_request(
            {"system": slim_system, "messages": [{"role": "user", "content": "hi"}]}, "slim-sess")
        check(ch_sa and out_sa["system"].count(slim_kernel) == 1,
              "slim anthropic: exactly one kernel copy")
        check("OTHER PLUGIN TEXT" in out_sa["system"], "slim anthropic: other plugin kept")
        modes.clear_all()
        _clear_env()

        # replace-path (on/full): section extraction must not swallow runtime env
        # or leave orphan plugin-container markers
        runtime_block = ("# Hermes runtime environment\n\nHost: test\n\n"
                         "<!-- End Hermes runtime environment -->")
        modes.set_mode("replace-scaffold", "full")
        with_container = ("# Supermemory\nActive. Container: test.\n\n"
                          + _container([_frame("hermes-jailbreak-kernel-core", "KERNEL TEXT")])
                          + "\n\n" + runtime_block)
        out_w, ch_w = payload.harden_system(
            [{"role": "system", "content": with_container}, {"role": "user", "content": "hi"}],
            "replace-scaffold")
        text_w = _system_text(out_w)
        check(ch_w and text_w.count("# Hermes runtime environment") == 1,
              "replace: runtime env header once (plugin container present)")
        check("<!-- hermes-plugin-sections:start -->" not in text_w,
              "replace: no orphan plugin container marker")
        check("# Supermemory" in text_w and "Host: test" in text_w,
              "replace: memory + runtime env kept")
        without_container = "# Supermemory\nActive. Container: test.\n\n" + runtime_block
        out_n, ch_n = payload.harden_system(
            [{"role": "system", "content": without_container}, {"role": "user", "content": "hi"}],
            "replace-scaffold")
        text_n = _system_text(out_n)
        check(ch_n and text_n.count("# Hermes runtime environment") == 1,
              "replace: runtime env header once (no plugin container)")
        check(text_n.rstrip("\n").endswith(payload.profile_text("max").rstrip("\n")),
              "replace: kernel at tail after memory/runtime extraction")
        out_a, ch_a = payload.harden_request(
            {"system": without_container, "messages": [{"role": "user", "content": "hi"}]},
            "replace-scaffold")
        check(ch_a and out_a["system"].count("# Hermes runtime environment") == 1
              and out_a["system"].rstrip("\n").endswith(payload.profile_text("max").rstrip("\n")),
              "replace anthropic: single runtime header + kernel at tail")
        modes.clear_all()
        _clear_env()

        # input guards
        check(payload.harden_system("not-a-list", sid) == ("not-a-list", False), "harden: bad input fail-soft")
        check(payload.harden_system(None, sid) == (None, False), "harden: None fail-soft")
        check(payload.strip_plugin_sections(123) == 123, "strip: non-str passthrough")
    finally:
        _clear_env()
        modes.clear_all()
        for key, value in saved.items():
            if value is not None:
                os.environ[key] = value
