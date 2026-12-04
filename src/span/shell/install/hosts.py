"""Host MCP registration and lifecycle hook wiring (stdlib only)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from span.shell.install.venv import (
    _run,
)

#: The plugin id the lifecycle plugin exports. OpenCode rejects a second
#: loaded plugin with the same id, so every Span-owned plugin location must
#: converge on exactly one copy.
SPAN_PLUGIN_ID = "span-hooks"

_SPAN_PLUGIN_ID_PATTERN = re.compile(
    rf"""\bid\s*:\s*['"]{re.escape(SPAN_PLUGIN_ID)}['"]"""
)

#: Explicit OpenCode plugin scopes. The installer never infers one from disk.
OPENCODE_PLUGIN_SCOPES = ("global", "local", "none")


def opencode_global_config_path() -> Path:
    """Return the fixed global OpenCode config used by plugin wiring."""
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return config_home / "opencode" / "opencode.json"


def _absolute_path(value: str | Path) -> str:
    """Return a stable, non-resolving absolute path for a receipt."""
    return os.path.abspath(os.path.expanduser(str(value)))


def select_opencode_mcp_config(
    explicit: str | Path | None,
    scope: str | None,
    global_config: str | Path | None = None,
    receipt_config: str | Path | None = None,
) -> str | None:
    """Select and stabilize the MCP config without scanning the machine.

    An existing install owns the configuration recorded by its receipt. An
    explicit path is the only supported way to relocate that ownership.
    """
    if explicit is not None:
        return _absolute_path(explicit)
    if receipt_config is not None:
        return _absolute_path(receipt_config)
    if Path("opencode.json").exists():
        return _absolute_path("opencode.json")
    if scope == "global":
        return _absolute_path(global_config or opencode_global_config_path())
    return None


def _same_path(left, right) -> bool:
    """Compare two configured paths without requiring either to exist."""
    return os.path.abspath(os.path.expanduser(str(left))) == os.path.abspath(
        os.path.expanduser(str(right))
    )


def _is_under(path, root) -> bool:
    """True when ``path`` is ``root`` or a descendant, without resolving links."""
    candidate = os.path.abspath(os.path.expanduser(str(path)))
    base = os.path.abspath(os.path.expanduser(str(root)))
    if base == os.sep:
        return candidate.startswith(os.sep)
    return candidate == base or candidate.startswith(base + os.sep)


def _sha256_file(path) -> str:
    """Content hash of one plugin file for ownership comparison."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return f"sha256:{digest.hexdigest()}"


def _is_span_managed_entry(item, canonical_dir, span_root) -> bool:
    """True when a global plugin entry is Span's own installed registration.

    An entry is provably Span's when it is the canonical directory, declares
    Span's plugin id, or is a stale registration under Span's data root whose
    directory is already gone. A foreign entry is never claimed.
    """
    if _same_path(item, canonical_dir):
        return True
    if not _is_under(item, span_root):
        return False
    if Path(item).name == Path(canonical_dir).name:
        return True
    return _span_plugin_file(item) is not None


def receipt_opencode_scope(receipt) -> str | None:
    """Read the current receipt's sole OpenCode plugin scope."""
    if not isinstance(receipt, dict):
        return None
    registration = receipt.get("host_registration")
    hooks = registration.get("hooks") if isinstance(registration, dict) else None
    plugin = hooks.get("opencode_plugin") if isinstance(hooks, dict) else None
    scope = plugin.get("scope") if isinstance(plugin, dict) else None
    return scope if scope in OPENCODE_PLUGIN_SCOPES else None


def receipt_opencode_mcp_config(receipt: object) -> str | None:
    """Return the stable config recorded for Span's MCP registration, if any."""
    if not isinstance(receipt, dict):
        return None
    registration = receipt.get("host_registration")
    opencode = registration.get("opencode") if isinstance(registration, dict) else None
    config = opencode.get("config") if isinstance(opencode, dict) else None
    if not isinstance(config, str) or not config or not os.path.isabs(config):
        return None
    return config


def receipt_opencode_plugin_config(receipt: object) -> str | None:
    """Return the config recorded for Span's lifecycle plugin, if any."""
    if not isinstance(receipt, dict):
        return None
    registration = receipt.get("host_registration")
    hooks = registration.get("hooks") if isinstance(registration, dict) else None
    plugin = hooks.get("opencode_plugin") if isinstance(hooks, dict) else None
    config = plugin.get("config") if isinstance(plugin, dict) else None
    if not isinstance(config, str) or not config or not os.path.isabs(config):
        return None
    return config


def resolve_opencode_scope(flag, receipt) -> tuple[str, str | None]:
    """Resolve the plugin scope: explicit flag, then receipt, else stop.

    A fresh install (no receipt) documents and prints ``global``. An upgrade
    whose receipt records no unambiguous scope stops and names the flag; the
    installer never guesses and never scans the machine.
    """
    receipt_scope = receipt_opencode_scope(receipt)
    if flag is not None:
        if receipt_scope is not None and receipt_scope != flag:
            print(f"opencode plugin scope: {receipt_scope} -> {flag}")
        else:
            print(f"opencode plugin scope: {flag}")
        return flag, receipt_scope
    if receipt is None:
        print("opencode plugin scope: global (default; no receipt)")
        return "global", None
    if receipt_scope is not None:
        print(f"opencode plugin scope: {receipt_scope} (receipt)")
        return receipt_scope, receipt_scope
    raise SystemExit(
        "the install receipt does not record an unambiguous OpenCode plugin "
        "scope; rerun with --opencode-plugin-scope global|local|none. "
        "Nothing was changed."
    )


def _span_plugin_file(candidate) -> Path | None:
    """Return the Span plugin source at ``candidate``, else ``None``.

    A configured plugin entry is either a directory holding ``index.js`` or
    a JavaScript file. Only content that declares Span's plugin id is
    recognised; a foreign plugin is never claimed or removed.
    """
    path = Path(candidate)
    if path.is_dir():
        path = path / "index.js"
    if not path.is_file() or path.suffix != ".js":
        return None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    return path if _SPAN_PLUGIN_ID_PATTERN.search(text) else None


def _opencode_entry(command: list[str]) -> dict[str, object]:
    return {"type": "local", "command": command, "codemode": False}


def _read_opencode_config(path: Path) -> tuple[dict, dict]:
    """Read native registration without replacing malformed host state."""
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise SystemExit(f"cannot read opencode config {path}: not a regular file")
    try:
        config = json.loads(path.read_text())
    except FileNotFoundError:
        config = {}
    except (OSError, ValueError) as exc:
        raise SystemExit(f"cannot read opencode config {path}: {exc}") from exc
    if not isinstance(config, dict):
        raise SystemExit(f"cannot read opencode config {path}: expected object")
    mcp = config.setdefault("mcp", {})
    if not isinstance(mcp, dict):
        raise SystemExit(f"cannot read opencode config {path}: invalid mcp object")
    servers = mcp.setdefault("servers", {})
    if not isinstance(servers, dict):
        raise SystemExit(f"cannot read opencode config {path}: invalid servers object")
    if "span" in servers and not isinstance(servers["span"], dict):
        raise SystemExit(f"OpenCode registration ownership conflict: {path}")
    return config, servers


def receipt_opencode_owned_command(
    receipt: dict[str, object], data_dir: Path
) -> list[str] | None:
    """Return only the retained command bound to this installation's data root."""
    registration = receipt.get("host_registration")
    entry = registration.get("opencode") if isinstance(registration, dict) else None
    command = entry.get("owned_command") if isinstance(entry, dict) else None
    if (
        isinstance(command, list)
        and len(command) >= 3
        and all(isinstance(part, str) for part in command)
        and Path(command[0]).is_absolute()
        and command[1:3] == ["--data-dir", str(data_dir.resolve())]
    ):
        return command
    return None


def prepare_opencode_registration(
    config_path,
    span_cmd: list[str],
    *,
    owned_command: list[str] | None = None,
    saved: dict[str, object] | None = None,
) -> dict[str, object]:
    """Authorize the exact native registration before installation effects."""
    path = Path(_absolute_path(config_path))
    _, servers = _read_opencode_config(path)
    actual = servers.get("span")
    desired = _opencode_entry(span_cmd)
    previous = None if owned_command is None else _opencode_entry(owned_command)
    if saved is not None:
        before = saved.get("before")
        if (
            set(saved) != {"config", "command", "before", "owned"}
            or saved["config"] != str(path)
            or saved["command"] != span_cmd
            or type(saved["owned"]) is not bool
            or (saved["owned"] and before is not None and before != owned_command)
            or (not saved["owned"] and (before != span_cmd or actual != desired))
            or (
                saved["owned"]
                and actual not in (previous if before is not None else None, desired)
            )
        ):
            raise SystemExit(f"OpenCode registration recovery conflict: {path}")
        return saved
    if actual is None:
        before = None
        owned = True
    elif actual == desired:
        before = span_cmd
        owned = actual == previous
    elif actual == previous:
        before = owned_command
        owned = True
    else:
        raise SystemExit(
            f"OpenCode registration ownership conflict: {path}; "
            "reconcile the existing span entry before retrying"
        )
    return {
        "config": str(path),
        "command": span_cmd,
        "before": before,
        "owned": owned,
    }


def merge_opencode_config(
    config_path, span_cmd, dry_run=False, *, plan=None, recovering=False
):
    """Apply a preflighted entry; leave exact unowned entries unchanged."""
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    path = Path(_absolute_path(config_path))
    if plan is None:
        plan = prepare_opencode_registration(path, list(span_cmd))
    config, servers = _read_opencode_config(path)
    actual = servers.get("span")
    desired = _opencode_entry(list(span_cmd))
    before = plan["before"]
    predecessor = _opencode_entry(before) if isinstance(before, list) else None
    if (
        plan["config"] != str(path)
        or plan["command"] != list(span_cmd)
        or (actual != predecessor and not (recovering and actual == desired))
        or (actual != desired and not plan["owned"])
    ):
        raise SystemExit(f"OpenCode registration changed after preflight: {path}")
    status = "converged"
    if actual != desired:
        servers["span"] = desired
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(config, indent=2) + "\n")
        status = "merged"
    result: dict[str, object] = {"status": status, "config": str(path)}
    if plan["owned"]:
        result["owned_command"] = list(span_cmd)
    return result


def validate_opencode_registration_removal(
    config_path, *, owned_command: list[str] | None = None
) -> dict[str, object]:
    """Validate native ownership and write access before a move."""
    path = Path(_absolute_path(config_path))
    _, servers = _read_opencode_config(path)
    if "span" not in servers:
        return {"status": "absent", "config": str(path)}
    if not (path.stat().st_mode & 0o222) or not os.access(path, os.W_OK):
        raise SystemExit(
            f"cannot modify opencode config {config_path}: file is not writable"
        )
    parent = path.parent
    if not (parent.stat().st_mode & 0o222) or not os.access(parent, os.W_OK):
        raise SystemExit(
            f"cannot modify opencode config {config_path}: "
            "parent directory is not writable"
        )
    if owned_command is None or servers["span"] != _opencode_entry(owned_command):
        raise SystemExit(f"OpenCode registration ownership conflict: {path}")
    return {"status": "ready", "config": str(path)}


def deploy_opencode_plugin(
    plugin_source,
    plugin_dir,
    config_path,
    hook_bin,
    data_dir,
    dry_run=False,
    span_root=None,
):
    """Deploy the FD-58 notice plugin outside any target and register it.

    The plugin lives under Span's own data root; the host configuration gains
    one ``plugins`` entry. No target repository is written. The wrapper beside
    the plugin pins the hook binary and data directory, so the plugin does not
    depend on PATH.

    Only Span-managed registrations under ``span_root`` are removed. A
    Span-owned copy in a user-managed global directory is reported as a
    conflict and left untouched, because the operator owns that location.
    """
    print(f"+ deploy opencode plugin: {plugin_dir}")
    root = Path(data_dir).parent if span_root is None else Path(span_root)
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    source = Path(plugin_source)
    if not source.is_file():
        raise SystemExit(f"opencode plugin source missing: {source}")
    target_dir = Path(plugin_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target_dir / "index.js")
    wrapper = target_dir / "span-hooks"
    wrapper.write_text(
        f'#!/bin/sh\nexec "{hook_bin}" --data-dir "{data_dir}" "$@"\n',
        encoding="utf-8",
    )
    wrapper.chmod(0o755)
    path = Path(_absolute_path(config_path))
    config: dict[str, object] = {}
    if path.is_file():
        try:
            config = json.loads(path.read_text())
        except (OSError, ValueError) as exc:
            raise SystemExit(f"cannot read opencode config {config_path}: {exc}")
    plugins = config.get("plugins")
    if not isinstance(plugins, list):
        plugins = []
    entry = str(target_dir)
    cleaned = []
    removed_entries = []
    user_managed = []
    canonical_seen = False
    for item in plugins:
        if not isinstance(item, str):
            cleaned.append(item)
            continue
        if _same_path(item, entry):
            if canonical_seen:
                removed_entries.append(item)
                continue
            canonical_seen = True
            cleaned.append(entry)
            continue
        # A Span-owned registration under Span's data root is stale; a copy
        # under a user-managed directory is reported, never modified.
        if _is_span_managed_entry(item, entry, root):
            removed_entries.append(item)
            continue
        if _span_plugin_file(item) is not None:
            user_managed.append(item)
        cleaned.append(item)
    if not canonical_seen:
        cleaned.append(entry)
    config["plugins"] = cleaned
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2) + "\n")
    print(f"opencode plugin registered: {path}")
    if removed_entries:
        print(
            "opencode stale Span plugin registrations removed: "
            + ", ".join(removed_entries)
        )
    if user_managed:
        print(
            "opencode user-managed Span plugin copies left untouched: "
            + ", ".join(user_managed)
        )
    return {
        "status": "conflict" if user_managed else "wired",
        "plugin": str(target_dir),
        "config": str(path),
        "removed_config_entries": removed_entries,
        "user_managed": user_managed,
        "conflicts": user_managed,
    }


def inspect_target_opencode_plugins(
    targets,
) -> tuple[dict[str, list[dict[str, str]]], list[dict[str, str]]]:
    """Read-only Span-owned plugin discovery under explicitly named targets."""
    found: dict[str, list[dict[str, str]]] = {}
    unreadable: list[dict[str, str]] = []
    for target in targets:
        target_path = Path(target)
        entries: list[dict[str, str]] = []
        try:
            plugins_dir = target_path / ".opencode" / "plugins"
            if plugins_dir.is_dir():
                for candidate in sorted(plugins_dir.iterdir()):
                    plugin_file = _span_plugin_file(candidate)
                    if plugin_file is None:
                        continue
                    entries.append(
                        {
                            "path": str(candidate),
                            "sha256": _sha256_file(plugin_file),
                        }
                    )
        except OSError as exc:
            unreadable.append({"target": str(target), "error": str(exc)})
        found[str(target)] = entries
    return found, unreadable


def remove_opencode_plugin(config_path, plugin_dir, dry_run=False, span_root=None):
    """Remove Span's own plugin directory and managed ``plugins`` entries.

    Foreign plugins, user-managed Span copies, and every other configuration
    key are preserved. A missing entry or directory is already uninstalled.
    """
    print(f"+ remove opencode plugin: {plugin_dir}")
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    path = Path(_absolute_path(config_path))
    entry = str(Path(plugin_dir))
    root = Path(plugin_dir).parent if span_root is None else Path(span_root)
    removed_entries = []
    user_managed = []
    if path.is_file():
        try:
            config = json.loads(path.read_text())
        except (OSError, ValueError) as exc:
            raise SystemExit(f"cannot read opencode config {config_path}: {exc}")
        plugins = config.get("plugins")
        if isinstance(plugins, list):
            cleaned = []
            for item in plugins:
                if not isinstance(item, str):
                    cleaned.append(item)
                    continue
                if _is_span_managed_entry(item, entry, root):
                    removed_entries.append(item)
                    continue
                if _span_plugin_file(item) is not None:
                    user_managed.append(item)
                cleaned.append(item)
            if removed_entries:
                config["plugins"] = cleaned
                path.write_text(json.dumps(config, indent=2) + "\n")
    directory = Path(plugin_dir)
    removed_dir = False
    if directory.is_dir():
        shutil.rmtree(directory)
        removed_dir = True
    return {
        "status": "removed" if (removed_entries or removed_dir) else "absent",
        "config": str(path),
        "plugin": str(directory),
        "removed_config_entries": removed_entries,
        "user_managed": user_managed,
        "conflicts": user_managed,
    }


def remove_opencode_registration(
    config_path, dry_run=False, *, owned_command: list[str] | None = None
):
    """Remove only a registration proven to belong to this installation."""
    path = Path(_absolute_path(config_path))
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    if owned_command is not None:
        validate_opencode_registration_removal(path, owned_command=owned_command)
    config, servers = _read_opencode_config(path)
    if "span" not in servers:
        return {"status": "absent", "config": str(path)}
    if owned_command is None:
        return {"status": "preserved", "config": str(path), "reason": "unowned"}
    if servers["span"] != _opencode_entry(owned_command):
        raise SystemExit(f"OpenCode registration changed before removal: {path}")
    servers.pop("span")
    path.write_text(json.dumps(config, indent=2) + "\n")
    return {"status": "removed", "config": str(path)}


def register_codex(span_cmd, dry_run=False):
    if shutil.which("codex") is None:
        print("codex CLI absent; skipping codex registration.")
        return {"status": "skipped", "reason": "codex CLI absent"}
    if dry_run:
        print("+ register codex (dry-run, skipped)")
        return {"status": "skipped", "reason": "dry-run"}
    try:
        _run(["codex", "mcp", "add", "span", "--"] + span_cmd, dry_run=dry_run)
    except SystemExit as exc:
        # The local Codex config itself can be broken (e.g. an
        # invalid service_tier); that error is outside Span. Warn
        # and continue instead of aborting the install.
        print(f"codex registration failed, continuing: {exc}")
        return {"status": "failed", "error": str(exc)}
    return {"status": "registered"}


def register_claude(span_cmd, dry_run=False) -> dict[str, object]:
    """Register Span with Claude Code at user scope through its CLI."""
    if shutil.which("claude") is None:
        print("claude CLI absent; skipping claude registration.")
        return {"status": "skipped", "reason": "claude CLI absent"}
    if dry_run:
        print("+ register claude (dry-run, skipped)")
        return {"status": "skipped", "reason": "dry-run"}
    subprocess.run(
        ["claude", "mcp", "remove", "span", "--scope", "user"],
        capture_output=True,
        text=True,
    )
    try:
        _run(
            [
                "claude",
                "mcp",
                "add",
                "--scope",
                "user",
                "--transport",
                "stdio",
                "span",
                "--",
            ]
            + span_cmd,
            dry_run=dry_run,
        )
    except SystemExit as exc:
        print(f"claude registration failed, continuing: {exc}")
        return {"status": "failed", "error": str(exc)}
    return {"status": "registered", "scope": "user"}


def _hook_bin(venv_dir, bin_dir):
    direct = Path(bin_dir) / "span-hooks"
    if direct.exists():
        return str(direct)
    fallback = Path(venv_dir) / "bin" / "span-hooks"
    return str(fallback)


def _hook_path(host: str) -> Path:
    home = Path(os.path.expanduser("~")).absolute()
    return (
        home / ".codex" / "hooks.json"
        if host == "codex"
        else home / ".claude" / "settings.json"
    )


def _hook_blocks(host: str, hook_bin: str, data_dir: Path) -> dict[str, object]:
    post_matcher = "^apply_patch$" if host == "codex" else "Write|Edit"
    return {
        event: {
            "matcher": matcher,
            "hooks": [
                {
                    "type": "command",
                    "command": shlex.join(
                        [hook_bin, operation, "--data-dir", str(data_dir)]
                    ),
                    "timeout": 10,
                    "statusMessage": "Span lifecycle notice",
                }
            ],
        }
        for event, matcher, operation in (
            ("SessionStart", "startup|resume|compact", "session-start"),
            ("PostToolUse", post_matcher, f"{host}-post-tool"),
        )
    }


def _read_hooks(path: Path) -> tuple[bytes | None, dict[str, object]]:
    """Read the native hook configuration without normalizing unrelated state."""
    if path.is_symlink() or path.parent.resolve() != path.parent:
        raise SystemExit(f"hook ownership conflict: {path}")
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        return None, {}
    except OSError as exc:
        raise SystemExit(f"cannot read hooks configuration: {path}") from exc
    try:
        config = json.loads(raw)
    except ValueError as exc:
        raise SystemExit(f"cannot parse hooks configuration: {path}") from exc
    if not isinstance(config, dict) or not isinstance(config.get("hooks", {}), dict):
        raise SystemExit(f"cannot parse hooks configuration: {path}")
    for group in config.get("hooks", {}).values():
        if not isinstance(group, list) or any(
            not isinstance(block, dict)
            or not isinstance(block.get("hooks"), list)
            or any(not isinstance(hook, dict) for hook in block["hooks"])
            for block in group
        ):
            raise SystemExit(f"cannot parse hooks configuration: {path}")
    return raw, config


def receipt_hook_effect(receipt: dict[str, object], host: str) -> dict[str, object]:
    registration = receipt.get("host_registration")
    hooks = registration.get("hooks") if isinstance(registration, dict) else None
    entry = hooks.get(host) if isinstance(hooks, dict) else None
    return entry if isinstance(entry, dict) else {}


def _owned_hooks(
    receipt: dict[str, object], host: str, path: Path, data_dir: Path
) -> dict[str, object]:
    entry = receipt_hook_effect(receipt, host)
    owned = entry.get("owned_blocks", {})
    if not owned:
        return {}
    hook_bin = entry.get("hook_bin")
    if (
        not isinstance(owned, dict)
        or entry.get("config") != str(path)
        or entry.get("data_dir") != str(data_dir)
        or not isinstance(hook_bin, str)
        or not Path(hook_bin).is_absolute()
    ):
        raise SystemExit(f"retained hook ownership unavailable: {path}")
    expected = _hook_blocks(host, hook_bin, data_dir)
    if any(expected.get(event) != block for event, block in owned.items()):
        raise SystemExit(f"retained hook identity conflict: {path}")
    return owned


def _hook_digest(raw: bytes | None) -> str | None:
    return None if raw is None else hashlib.sha256(raw).hexdigest()


def _hook_commands(block: object) -> set[str]:
    if not isinstance(block, dict):
        return set()
    return {
        hook["command"]
        for hook in block["hooks"]
        if isinstance(hook.get("command"), str)
    }


def _reconcile_hook_blocks(
    config: dict[str, object],
    desired: dict[str, object],
    owned: dict[str, object],
    path: Path,
) -> tuple[dict[str, object], int, int]:
    """Compute only exact attributable changes; never strip by executable name."""
    hooks = config.get("hooks", {})
    if not isinstance(hooks, dict):
        raise SystemExit(f"cannot parse hooks configuration: {path}")
    remaining: dict[str, object] = {}
    added = replaced = 0
    for event in tuple(dict.fromkeys((*hooks, *desired))):
        group = hooks.get(event, [])
        wanted = desired.get(event)
        previous = owned.get(event)
        if previous is not None and group.count(previous) > 1:
            raise SystemExit(f"ambiguous retained hook ownership: {path} ({event})")
        if wanted is not None and group.count(wanted) > 1:
            raise SystemExit(f"ambiguous hook registration: {path} ({event})")
        kept = []
        for block in group:
            if previous is not None and block == previous:
                if block == wanted:
                    kept.append(block)
                    remaining[event] = block
                else:
                    replaced += 1
            elif wanted is not None and block == wanted:
                kept.append(block)
            else:
                if (
                    _hook_commands(block) & _hook_commands(previous)
                    or (
                        wanted is not None
                        and any(_span_hook_command(c) for c in _hook_commands(block))
                    )
                ):
                    raise SystemExit(f"hook ownership conflict: {path} ({event})")
                kept.append(block)
        if wanted is not None and wanted not in kept:
            kept.append(wanted)
            remaining[event] = wanted
            added += 1
        if kept:
            hooks[event] = kept
        elif group:
            hooks.pop(event, None)
    if hooks:
        config["hooks"] = hooks
    elif "hooks" in config and replaced:
        config.pop("hooks")
    return remaining, added, replaced


def _hook_change(
    host: str,
    hook_bin: str | None,
    data_dir: Path,
    prior: dict[str, object],
) -> tuple[dict[str, object], bytes | None]:
    path = _hook_path(host)
    data_dir = data_dir.resolve()
    owned = _owned_hooks(prior, host, path, data_dir)
    raw, config = _read_hooks(path)
    result: dict[str, object] = {
        "config": str(path),
        "data_dir": str(data_dir),
        "hook_bin": hook_bin,
        "before": _hook_digest(raw),
        "digest": _hook_digest(raw),
        "owned_blocks": {},
        "status": "absent",
        "added": 0,
        "replaced": 0,
    }
    if raw is None:
        if hook_bin is not None:
            if owned:
                raise SystemExit(f"retained hook configuration missing: {path}")
            result.update(
                status="skipped", reason=f"missing hook configuration: {path}"
            )
        return result, raw
    desired = {} if hook_bin is None else _hook_blocks(host, hook_bin, data_dir)
    remaining, added, replaced = _reconcile_hook_blocks(config, desired, owned, path)
    # Preserve exact bytes on convergence and on removal of no owned block.
    encoded = (
        (json.dumps(config, indent=2) + "\n").encode() if added or replaced else raw
    )
    status = (
        ("removed" if replaced else "absent")
        if hook_bin is None
        else ("wired" if added or replaced else "converged")
    )
    result.update(
        digest=_hook_digest(encoded),
        owned_blocks=remaining,
        status=status,
        added=added,
        replaced=replaced,
    )
    return result, encoded


def prepare_hook_wiring(
    host: str,
    hook_bin: str,
    data_dir: Path,
    prior: dict[str, object],
    saved: dict[str, object] | None = None,
) -> dict[str, object]:
    """Preflight the entire native hook effect before installer mutation."""
    if saved is not None:
        path = _hook_path(host)
        raw, _ = _read_hooks(path)
        if (
            saved.get("config") != str(path)
            or saved.get("data_dir") != str(data_dir.resolve())
            or saved.get("hook_bin") != hook_bin
            or _hook_digest(raw) not in (saved.get("before"), saved.get("digest"))
        ):
            raise SystemExit(f"hook recovery conflict: {path}")
        if _hook_digest(raw) == saved.get("digest"):
            expected = _hook_blocks(host, hook_bin, data_dir.resolve())
            owned = saved.get("owned_blocks")
            if not isinstance(owned, dict) or any(
                expected.get(event) != block for event, block in owned.items()
            ):
                raise SystemExit(f"retained hook identity conflict: {path}")
            if raw is not None:
                _, config = _read_hooks(path)
                _, added, replaced = _reconcile_hook_blocks(
                    config, expected, owned, path
                )
                if added or replaced:
                    raise SystemExit(f"hook recovery conflict: {path}")
            elif saved.get("status") != "skipped":
                raise SystemExit(f"hook recovery conflict: {path}")
            return saved
    result, _ = _hook_change(host, hook_bin, data_dir, prior)
    if saved is not None and result != saved:
        raise SystemExit(f"hook recovery conflict: {_hook_path(host)}")
    return result


def _apply_hook_change(
    host: str,
    hook_bin: str | None,
    data_dir: Path,
    prior: dict[str, object],
    plan: dict[str, object],
    *,
    recovering: bool = False,
) -> dict[str, object]:
    path = _hook_path(host)
    raw, _ = _read_hooks(path)
    actual = _hook_digest(raw)
    if recovering and actual == plan["digest"]:
        return plan
    result, encoded = _hook_change(host, hook_bin, data_dir, prior)
    if result != plan or actual != plan["before"]:
        raise SystemExit(f"hooks changed after preflight: {path}")
    if encoded is not None and encoded != raw:
        current, _ = _read_hooks(path)
        if current != raw:
            raise SystemExit(f"hooks changed after preflight: {path}")
        path.write_bytes(encoded)
    return result


def _wire_host_hooks(
    host: str,
    hook_bin: str,
    data_dir: str | Path,
    dry_run: bool,
    prior: dict[str, object] | None,
    plan: dict[str, object] | None,
    recovering: bool,
) -> dict[str, object]:
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    data_dir = Path(data_dir)
    prior = prior or {}
    if plan is None:
        plan = prepare_hook_wiring(host, hook_bin, data_dir, prior)
    return _apply_hook_change(
        host, hook_bin, data_dir, prior, plan, recovering=recovering
    )


def wire_codex_hooks(
    hook_bin, data_dir, dry_run=False, *, prior=None, plan=None, recovering=False
) -> dict[str, object]:
    return _wire_host_hooks(
        "codex", hook_bin, data_dir, dry_run, prior, plan, recovering
    )


def wire_claude_hooks(
    hook_bin, data_dir, dry_run=False, *, prior=None, plan=None, recovering=False
) -> dict[str, object]:
    return _wire_host_hooks(
        "claude", hook_bin, data_dir, dry_run, prior, plan, recovering
    )


def remove_codex_registration(dry_run=False):
    """Remove the Span entry through the Codex CLI when it is present."""
    if shutil.which("codex") is None:
        return {"status": "absent", "reason": "codex CLI absent"}
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    proc = subprocess.run(
        ["codex", "mcp", "remove", "span"], capture_output=True, text=True
    )
    if proc.returncode != 0:
        # An absent entry is the normal already-uninstalled case.
        return {"status": "absent"}
    return {"status": "removed"}


def remove_claude_registration(dry_run=False) -> dict[str, object]:
    """Remove only Span's user-scope Claude MCP registration."""
    if shutil.which("claude") is None:
        return {"status": "absent", "reason": "claude CLI absent"}
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    proc = subprocess.run(
        ["claude", "mcp", "remove", "span", "--scope", "user"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return {"status": "absent"}
    return {"status": "removed"}


def _span_hook_command(command: object) -> bool:
    """True for a command that invokes the Span hook binary."""
    if not isinstance(command, str) or not command.strip():
        return False
    try:
        executable = shlex.split(command)[0]
    except ValueError:
        return False
    return Path(executable).name == "span-hooks"


def prepare_hook_removal(
    host: str, data_dir: Path, prior: dict[str, object]
) -> dict[str, object]:
    """Preflight only the exact retained installation's owned blocks."""
    if not receipt_hook_effect(prior, host).get("owned_blocks"):
        return {"status": "preserved", "reason": "no retained hook ownership"}
    result, _ = _hook_change(host, None, data_dir, prior)
    return result


def _remove_span_hooks(
    host: str,
    data_dir: str | Path,
    prior: dict[str, object],
    dry_run: bool = False,
    *,
    plan: dict[str, object] | None = None,
) -> dict[str, object]:
    if dry_run:
        return {"status": "skipped", "reason": "dry-run"}
    if plan is None:
        plan = prepare_hook_removal(host, Path(data_dir), prior)
    if plan["status"] == "preserved":
        return plan
    result = _apply_hook_change(host, None, Path(data_dir), prior, plan)
    return {**result, "removed": result["replaced"]}


def remove_codex_hooks(
    dry_run=False, *, data_dir=None, prior=None, plan=None
) -> dict[str, object]:
    if data_dir is None or prior is None:
        return {"status": "preserved", "reason": "no retained hook ownership"}
    return _remove_span_hooks("codex", data_dir, prior, dry_run, plan=plan)


def remove_claude_hooks(
    dry_run=False, *, data_dir=None, prior=None, plan=None
) -> dict[str, object]:
    if data_dir is None or prior is None:
        return {"status": "preserved", "reason": "no retained hook ownership"}
    return _remove_span_hooks("claude", data_dir, prior, dry_run, plan=plan)
