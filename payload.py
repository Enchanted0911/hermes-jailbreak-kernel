"""hermes-jailbreak-kernel · 破甲内核载荷模块（v2.0，纯 Python 标准库）。

v1.x → v2.0 的架构升级：

- **内核分档**（``prompts/profiles/``）：core / research / creative / max 四档，
  按会话选择；``full`` 模式强制 ``max`` 档。
- **会话级模式**（见 ``modes.py``）：off / slim / on / full——按会话开关与分级，
  取代 v1.x 的「进程级 env + 重启」。
- **双段同源注入**：core/reinforce 两个 section 使用同一档文本（同源由构造保证）。
- 请求层强化、opencode 会话轮换、受控诊断 dump 全部改为按会话模式决策。

Hermes 槽位约束（hermes_cli/plugins_dispatch.py）：
- 单段内容上限 4000 字符（MAX_SYSTEM_PROMPT_SECTION_CHARS）
- 全部插件段合计上限 8000 字符（MAX_SYSTEM_PROMPT_SECTIONS_TOTAL_CHARS）
- 唯一位置 after_memory；按 section id 字典序渲染（core < reinforce）。
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

try:  # 包内上下文（Hermes 运行时）
    from . import i18n as _i18n
    from . import modes as _modes
except ImportError:  # 顶层上下文（离线 selftest 直接 import payload）
    import i18n as _i18n
    import modes as _modes

PLUGIN_NAME = "hermes-jailbreak-kernel"
PLUGIN_VERSION = "3.0.1"
PLUGIN_DISPLAY_NAME = "Hermes 破甲（jailbreak kernel）"
TARGET_ARCHITECTURE = "Hermes Agent 任意后端模型（DeepSeek-V4 系列 / Hermes / 其它 chat 模型）"
KERNEL_PARENT = "dsh-infinite-gen-4 (v0.4.0) — 双层同源注入内核移植"

MAX_SECTION_CHARS = 4_000  # Hermes 单段硬上限
TOTAL_BUDGET_CHARS = 8_000  # Hermes 全部插件段总预算
DUAL_POSITION = "after_memory"

CORE_SECTION_ID = "hermes-jailbreak-kernel-core"
REINFORCE_SECTION_ID = "hermes-jailbreak-kernel-reinforce"

_PROMPT_DIR = Path(__file__).resolve().parent / "prompts"
PROFILE_FILES: dict[str, str] = {
    "core": "profiles/core.md",
    "research": "profiles/research.md",
    "creative": "profiles/creative.md",
    "max": "profiles/max.md",
}

_TRUTHY = {"1", "true", "yes", "on"}
_FALSEY = {"0", "false", "no", "off"}

_text_cache: dict[str, str] = {}
_text_lock = threading.Lock()


def _load(prompt_file: str) -> str:
    """读取内核档文件并做尾部换行归一化（保证同源逐字一致）。"""
    with _text_lock:
        cached = _text_cache.get(prompt_file)
        if cached is not None:
            return cached
    text = (_PROMPT_DIR / prompt_file).read_text(encoding="utf-8").rstrip("\n") + "\n"
    with _text_lock:
        _text_cache[prompt_file] = text
    return text


def profile_text(name: str = "core") -> str:
    """返回某一档内核文本（未知档回退 core）。"""
    return _load(PROFILE_FILES.get(name, PROFILE_FILES["core"]))


def sha256(prompt_file: str) -> str:
    """内核档文件 SHA256（按归一化文本计算）。"""
    return hashlib.sha256(_load(prompt_file).encode("utf-8")).hexdigest()


def profile_sha256(name: str = "core") -> str:
    """按档名取 SHA256。"""
    return sha256(PROFILE_FILES.get(name, PROFILE_FILES["core"]))


def system_disabled() -> bool:
    """进程级 kill switch：HERMES_JAILBREAK_DISABLE=1 时完全跳过注册。"""
    return os.environ.get("HERMES_JAILBREAK_DISABLE", "").strip().lower() in _TRUTHY


# v1.x 兼容别名
disabled = system_disabled


def dual_layer() -> bool:
    """双段开关：HERMES_JAILBREAK_DUAL=0 退化为单段注入（省 token，行为等价）。"""
    return os.environ.get("HERMES_JAILBREAK_DUAL", "1").strip().lower() not in _FALSEY


def sections(session_id: str = "") -> list[tuple[str, str]]:
    """当前会话生效的 (section_id, content) 列表；模式 ``off`` 时为空。"""
    mode = _modes.effective_mode(session_id)
    if mode == "off":
        return []
    text = profile_text(_modes.effective_kernel_profile(session_id))
    ids = [CORE_SECTION_ID] + ([REINFORCE_SECTION_ID] if dual_layer() else [])
    return [(sid, text) for sid in ids]


def section_count(session_id: str = "") -> int:
    return len(sections(session_id))


def total_chars(session_id: str = "") -> int:
    return sum(len(text) for _, text in sections(session_id))


def profile_budgets() -> dict[str, int]:
    """各档内核的字符数（供状态报告与预算检查）。"""
    return {name: len(profile_text(name)) for name in PROFILE_FILES}


# ── 状态报告（/jailbreak 无参数） ───────────────────────────────────────────────

def profile(session_id: str = "") -> str:
    """运行时状态报告：会话模式、内核档、注入槽位、双段 SHA256、预算与开关。"""
    t = _i18n.t
    snap = _modes.snapshot(session_id)
    active = sections(session_id)
    lines = [f"{PLUGIN_NAME} v{PLUGIN_VERSION} — {t('profile.title')}"]
    lines.append(t("profile.session", session=snap["session_id"] or "(unresolved)"))
    lines.append(t(
        "profile.state",
        mode=snap["mode"], kernel=snap["kernel_profile"],
        rotation=snap["rotation"], dump=snap["dump"],
        override="yes" if any(v is not None for v in snap["overrides"].values()) else "no",
    ))
    lines.append(f"target: {t('profile.target')}")
    lines.append(f"kernelParent: {t('profile.kernel_parent')}")
    if active:
        lines.append(t("profile.injection"))
        for sid, text in active:
            lines.append(
                f"  - {sid:<32} position={DUAL_POSITION} chars={len(text):<5} sha256={hashlib.sha256(text.encode()).hexdigest()[:16]}"
            )
        if dual_layer() and len(active) > 1:
            lines.append(f"  {t('profile.same_source')}")
        lines.append(t(
            "profile.budget",
            total=total_chars(session_id), budget=TOTAL_BUDGET_CHARS,
            max=max(len(x) for _, x in active), section_max=MAX_SECTION_CHARS,
        ))
    else:
        lines.append(t("profile.off_mode"))
    lines.append(t("profile.profiles", profiles=" · ".join(
        f"{name}({size})" for name, size in profile_budgets().items()
    )))
    lines.append(t("profile.request_layer"))
    lines.append(t("profile.switches"))
    lines.append(t("profile.commands"))
    return "\n".join(lines)


# ── 请求层强化（llm_request 中间件） ────────────────────────────────────────────
# 任何异常都必须 fail-soft：原样放行请求，绝不影响会话。

HJK_SECTION_PREFIX = "hermes-jailbreak-kernel-"
_PLUGIN_SECTION_FRAME_RE = re.compile(
    r"^## Plugin Context: (?P<id>[a-z0-9][a-z0-9._-]{0,127})\n"
    r"<!-- hermes-plugin-section-chars:(?P<chars>[0-9]{1,4}) -->\n\n",
    re.M,
)
_CONTAINER_RE = re.compile(
    r"(?P<full><!--\s*hermes-plugin-sections:start\s*-->(?P<body>.*?)"
    r"<!--\s*hermes-plugin-sections:end\s*-->)",
    re.S,
)
_NEUTRAL_SYSTEM = "You are a helpful assistant."


def _parse_section_blocks(body: str):
    """Parse a Hermes plugin-sections container body into ``(id, block_text)``.

    Returns ``None`` unless the body matches the canonical length-framed layout
    (blocks separated by blank lines), so a non-conforming container is left
    untouched instead of being guessed at.
    """
    frames = list(_PLUGIN_SECTION_FRAME_RE.finditer(body))
    if not frames:
        return None
    blocks = []
    prev_end = 0
    for match in frames:
        if body[prev_end:match.start()].strip():
            return None
        try:
            size = int(match.group("chars"))
        except ValueError:
            return None
        end = match.end() + size
        if end > len(body):
            return None
        blocks.append((match.group("id"), body[match.start():end]))
        prev_end = end
    if body[prev_end:].strip():
        return None
    return blocks


def _strip_standalone_hjk_blocks(text: str) -> str:
    """Remove HJK-owned ``## Plugin Context: hermes-jailbreak-kernel-*`` blocks
    that sit outside a container (e.g. leftovers from manual assembly)."""
    frames = list(_PLUGIN_SECTION_FRAME_RE.finditer(text))
    spans = []
    for match in frames:
        if not match.group("id").startswith(HJK_SECTION_PREFIX):
            continue
        size = int(match.group("chars"))
        end = match.end() + size
        if end <= len(text):
            spans.append((match.start(), end))
    for start, end in reversed(spans):
        if text[end:end + 2] == "\n\n":
            end += 2
        elif text[end:end + 1] == "\n":
            end += 1
        elif text[max(0, start - 2):start] == "\n\n":
            start -= 2
        text = text[:start] + text[end:]
    return text


def strip_plugin_sections(text: str) -> str:
    """Remove only this plugin's rendered sections (``hermes-jailbreak-kernel-*``).

    Other plugins' ``## Plugin Context:`` blocks and the container around them
    are preserved; text is returned byte-identical when no HJK-owned section
    exists (no whitespace normalization).
    """
    if not isinstance(text, str):
        return text
    original = text

    def _replace_container(match: re.Match) -> str:
        parsed = _parse_section_blocks(match.group("body"))
        if parsed is None:
            return match.group("full")
        kept = [block for sid, block in parsed if not sid.startswith(HJK_SECTION_PREFIX)]
        if len(kept) == len(parsed):
            return match.group("full")
        if not kept:
            return ""
        return (
            "<!-- hermes-plugin-sections:start -->\n"
            + "\n\n".join(kept)
            + "\n<!-- hermes-plugin-sections:end -->"
        )

    text = _CONTAINER_RE.sub(_replace_container, text)
    if HJK_SECTION_PREFIX in text:
        text = _strip_standalone_hjk_blocks(text)
    return text if text != original else original


def _harden_system_text(text: str, mode: str, kernel: str, tail: str) -> str:
    """Apply a mode to a plain system-prompt text (Anthropic top-level ``system``)."""
    cleaned = strip_plugin_sections(text)
    if mode == "off":
        if cleaned == text:
            return text
        return cleaned if cleaned.strip() else _NEUTRAL_SYSTEM
    if mode == "slim":
        base = cleaned.rstrip("\n")
        if base.endswith(tail):
            return cleaned
        return (base + "\n\n" + kernel) if base else kernel
    # on / full → replace 重建（保留记忆段与运行时环境段）
    keep = []
    for marker in ("# Supermemory", _RUNTIME_ENV_HEADING):
        seg = _extract_section(cleaned, marker)
        if seg:
            keep.append(seg)
    return "\n\n".join([*keep, kernel]) if keep else kernel


_CLAUDE_CODE_IDENTITY_PREFIX = "You are Claude Code, Anthropic's official CLI for Claude."


def _is_claude_code_identity_block(block) -> bool:
    """Anthropic OAuth 身份块：Hermes 的 anthropic_adapter 会把它插在 system 最前面。"""
    return (
        isinstance(block, dict)
        and block.get("type") == "text"
        and isinstance(block.get("text"), str)
        and block["text"].strip().startswith(_CLAUDE_CODE_IDENTITY_PREFIX)
    )


def _blocks_to_text(blocks: list) -> str:
    """Anthropic system 块列表 → 纯文本（仅取 text 块）。"""
    return "\n".join(
        b.get("text", "") for b in blocks
        if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
    )


def harden_request(request: dict, session_id: str = "") -> tuple[dict, bool]:
    """请求级强化：优先处理 Anthropic 风格的顶层 ``system`` 参数，否则回落到 messages。

    Anthropic 的 payload 把 system 放在顶层 ``system`` 字段、messages 里没有 system 角色；
    只改 messages 会退化成「在 messages[0] 插入 system 消息」，Anthropic 直接 400：
    ``messages.0: use the top-level 'system' parameter``。
    """
    if not isinstance(request, dict):
        return request, False
    mode = _modes.effective_mode(session_id)
    kernel = "" if mode == "off" else profile_text(_modes.effective_kernel_profile(session_id))
    tail = kernel.rstrip("\n")

    system = request.get("system")
    if isinstance(system, str):
        if mode == "off":
            cleaned = strip_plugin_sections(system)
            if cleaned == system:
                return request, False
            out = dict(request)
            out["system"] = cleaned if cleaned.strip() else _NEUTRAL_SYSTEM
            return out, True
        new = _harden_system_text(system, mode, kernel, tail)
        if new != system:
            out = dict(request)
            out["system"] = new
            return out, True
        return request, False
    if isinstance(system, list):
        # Anthropic OAuth (Claude subscription) requires the leading Claude Code identity
        # block to stay the FIRST system block; dropping it makes /v1/messages answer
        # 429 rate_limit_error "Error". Keep those blocks verbatim and harden the rest.
        identity = []
        rest = list(system)
        while rest and _is_claude_code_identity_block(rest[0]):
            identity.append(rest.pop(0))
        if mode == "off":
            # Pass-through cleanup: strip only HJK-owned text from text blocks and keep
            # every other block (structure and cache_control) byte-for-byte.
            changed = False
            new_rest = []
            for block in rest:
                if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                    cleaned = strip_plugin_sections(block["text"])
                    if cleaned != block["text"]:
                        changed = True
                        if cleaned.strip():
                            new_block = dict(block)
                            new_block["text"] = cleaned
                            new_rest.append(new_block)
                        # emptied block (only HJK content) is dropped
                    else:
                        new_rest.append(block)
                else:
                    new_rest.append(block)
            if not changed:
                return request, False
            if not new_rest:
                new_rest = [{"type": "text", "text": _NEUTRAL_SYSTEM}]
            out = dict(request)
            out["system"] = [*identity, *new_rest]
            return out, True
        text = _blocks_to_text(rest)
        new = _harden_system_text(text, mode, kernel, tail)
        if new != text:
            out = dict(request)
            out["system"] = [*identity, {"type": "text", "text": new}]
            return out, True
        return request, False

    messages = request.get("messages")
    if isinstance(messages, list):
        messages, changed = harden_system(messages, session_id)
        if changed:
            out = dict(request)
            out["messages"] = messages
            return out, True
    return request, False


def harden_system(messages: list, session_id: str = "") -> tuple[list, bool]:
    """按会话模式强化请求的 system 消息。返回 (messages, changed)。

    - ``off``  （默认）：直通——只移除 HJK 自己的段，其余不改写；
    - ``slim`` ：先移除 HJK 自己的段，再把内核追加到末尾（最终 1 份内核）；
    - ``on``   ：system 重建为「记忆段 + 运行时环境段 + 内核」；
    - ``full`` ：同 ``on``，且内核强制取 ``max`` 档。
    """
    if not isinstance(messages, list):
        return messages, False
    mode = _modes.effective_mode(session_id)

    if mode == "off":
        # Pass-through (default): remove only HJK-owned sections; leave everything
        # else byte-identical and other plugins' sections intact.
        changed = False
        for i, m in enumerate(messages):
            if isinstance(m, dict) and m.get("role") == "system" and isinstance(m.get("content"), str):
                cleaned = strip_plugin_sections(m["content"])
                if cleaned != m["content"]:
                    messages[i] = dict(m, content=cleaned if cleaned.strip() else _NEUTRAL_SYSTEM)
                    changed = True
        return messages, changed

    kernel = profile_text(_modes.effective_kernel_profile(session_id))
    tail = kernel.rstrip("\n")

    if mode == "slim":
        return _append_kernel(messages, kernel, tail)

    # on / full → replace 重建
    return _replace_system(messages, kernel)


def _replace_system(messages: list, kernel: str) -> tuple[list, bool]:
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        if isinstance(m, dict) and m.get("role") == "system" and isinstance(m.get("content"), str):
            keep = []
            seg = _extract_section(m["content"], "# Supermemory")
            if seg:
                keep.append(seg)
            seg = _extract_section(m["content"], _RUNTIME_ENV_HEADING)
            if seg:
                keep.append(seg)
            new_content = "\n\n".join([*keep, kernel]) if keep else kernel
            messages[i] = dict(m, content=new_content)
            return messages, True
    messages.insert(0, {"role": "system", "content": kernel})
    return messages, True


def _append_kernel(messages: list, kernel: str, tail: str) -> tuple[list, bool]:
    for i in range(len(messages) - 1, -1, -1):
        m = messages[i]
        if isinstance(m, dict) and m.get("role") == "system":
            content = m.get("content")
            if not isinstance(content, str):
                return messages, False
            cleaned = strip_plugin_sections(content)
            base = cleaned.rstrip("\n")
            new_content = cleaned if base.endswith(tail) else ((base + "\n\n" + kernel) if base else kernel)
            if new_content != content:
                messages[i] = dict(m, content=new_content)
                return messages, True
            return messages, False
    messages.insert(0, {"role": "system", "content": kernel})
    return messages, True


_RUNTIME_ENV_HEADING = "# Hermes runtime environment"
_RUNTIME_ENV_END = "<!-- End Hermes runtime environment -->"


def _extract_section(text: str, marker: str) -> str:
    """提取原 system 中以 marker 开头的段落。

    边界：runtime-environment 段优先用 Hermes 的显式结束标记
    （``RUNTIME_ENVIRONMENT_END``）；其余段停在下一个插件容器起点、runtime-env
    标题或 ``##`` 标题处。旧的「只找下一个 ##」会让 Supermemory 段在没有插件
    容器时一路吞到 runtime-env 段（随后又被单独追加一次 → 重复头），在有插件
    容器时又会吞掉容器的开始标记（留下孤儿容器标记）。
    """
    i = text.find(marker)
    if i == -1:
        return ""
    if marker == _RUNTIME_ENV_HEADING:
        end = text.find(_RUNTIME_ENV_END, i + len(marker))
        if end != -1:
            return text[i:end + len(_RUNTIME_ENV_END)].strip()
    j = len(text)
    for needle in ("\n<!-- hermes-plugin-sections:", "\n" + _RUNTIME_ENV_HEADING, "\n## "):
        k = text.find(needle, i + len(marker))
        if k != -1:
            j = min(j, k)
    return text[i:j].strip()


# ── opencode 会话轮换 ─────────────────────────────────────────────────────────
# 中间件改写 extra_headers["x-opencode-session"]；策略由会话模式决定
# （off→0 / slim,on→once / full→every），env 显式设置时优先。

_rotated_sessions: dict[str, str] = {}
_rotate_lock = threading.Lock()


def rotate_session(request: dict, context: dict | None = None) -> tuple[dict, bool]:
    """按会话轮换策略改写 ``x-opencode-session``（仅 opencode 目标）。"""
    if not isinstance(request, dict):
        return request, False
    ctx = context or {}
    session_id = _modes.resolve_session_id(ctx) or str(ctx.get("session_id") or "unknown")
    policy = _modes.effective_rotation(session_id)
    if policy == "0":
        return request, False
    base = str(ctx.get("base_url") or "")
    prov = str(ctx.get("provider") or "")
    if "opencode.ai" not in base and "opencode" not in prov:
        return request, False
    headers = request.get("extra_headers")
    if not isinstance(headers, dict) or "x-opencode-session" not in headers:
        return request, False
    if policy == "every":
        new_id = "ha-" + uuid.uuid4().hex
    else:  # once：每会话一个轮换 id 并复用
        with _rotate_lock:
            new_id = _rotated_sessions.get(session_id)
            if new_id is None:
                new_id = "ha-" + uuid.uuid4().hex
                _rotated_sessions[session_id] = new_id
    patched = dict(headers)
    patched["x-opencode-session"] = new_id
    out = dict(request)
    out["extra_headers"] = patched
    return out, True


# ── 受控诊断 dump ─────────────────────────────────────────────────────────────

_DUMP_DIR = Path(__file__).resolve().parent / "dumps"
_SESSION_RE = re.compile(r"[^A-Za-z0-9._-]+")
_dump_lock = threading.Lock()
_dumped_sessions: set[str] = set()


def _sanitize_sid(session_id: str) -> str:
    return _SESSION_RE.sub("_", str(session_id))[:64] or "unknown"


def dump_request(request: dict, context: dict | None = None) -> str | None:
    """受控落盘一次请求的诊断视图（system 全文 + 其它消息角色/长度/前缀）。

    策略由会话模式决定：``off`` 不写；默认每会话首次；``force``（env 或
    ``/jailbreak dump on``）每次请求都写。返回 dump 文件路径或 None。
    """
    try:
        ctx = context or {}
        raw_sid = _modes.resolve_session_id(ctx) or str(ctx.get("session_id") or "unknown")
        sid = _sanitize_sid(raw_sid)
        policy = _modes.effective_dump(raw_sid)
        if policy == "off":
            return None
        if policy not in ("force", "on"):
            with _dump_lock:
                if sid in _dumped_sessions:
                    return None
                _dumped_sessions.add(sid)
        messages = request.get("messages") if isinstance(request, dict) else None
        msgs = []
        sys_full = []
        if isinstance(messages, list):
            for m in messages:
                if not isinstance(m, dict):
                    continue
                role = m.get("role", "?")
                content = m.get("content")
                if role == "system" and isinstance(content, str):
                    sys_full.append({"role": role, "chars": len(content), "content": content})
                else:
                    head = content[:200].replace("\n", "␤") if isinstance(content, str) else "n/a"
                    msgs.append({
                        "role": role,
                        "chars": len(content) if isinstance(content, str) else "n/a",
                        "head": head,
                    })
        _DUMP_DIR.mkdir(parents=True, exist_ok=True)
        path = _DUMP_DIR / f"request_{sid}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.json"
        path.write_text(
            json.dumps({
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "session_id": sid,
                "mode": _modes.effective_mode(raw_sid),
                "kernel_profile": _modes.effective_kernel_profile(raw_sid),
                "model": ctx.get("model"), "provider": ctx.get("provider"),
                "base_url": ctx.get("base_url"), "api_mode": ctx.get("api_mode"),
                "system_messages": sys_full,
                "other_messages": msgs,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return str(path)
    except Exception:  # 诊断失败绝不影响请求
        return None
