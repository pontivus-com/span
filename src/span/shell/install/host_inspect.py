"""Read-only host registration inspection (stdlib only)."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from span.shell.install.hosts import (
    _codex_home,
    _is_span_managed_entry,
    _span_plugin_file,
    inspect_target_opencode_plugins,
    native_registration_command,
    read_native_registration,
)


def detect_hosts():
    """Detect supported agent hosts without changing anything."""
    hosts = {"opencode": True}  # MCP config merge is file-local.
    home = Path(os.path.expanduser("~"))
    hosts["codex"] = shutil.which("codex") is not None or _codex_home().exists()
    hosts["claude"] = (
        shutil.which("claude") is not None
        or (home / ".claude").exists()
        or (home / ".claude.json").exists()
    )
    return hosts


def inspect_opencode_registration(config_path, span_cmd):
    """Read-only OpenCode ``mcp.servers.span`` registration inspection.

    Returns exactly one of ``matched``, ``mismatched``, ``missing``,
    ``unselected``, or ``unreadable``. Never calls ``merge_opencode_config``
    and never writes the config. A missing config path means no OpenCode MCP
    configuration was selected; an explicitly supplied but unreadable path is
    reported as unreadable rather than guessed.
    """
    expected = list(span_cmd)
    result: dict[str, object] = {
        "status": "unselected",
        "config": None if config_path is None else str(config_path),
        "expected_command": expected,
    }
    if config_path is None:
        result["reason"] = (
            "no OpenCode MCP config selected; pass --opencode-config PATH "
            "or rerun installation"
        )
        return result
    path = Path(config_path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        result["status"] = "unreadable"
        result["reason"] = f"cannot read OpenCode config: {exc}"
        return result
    try:
        config = json.loads(text)
    except ValueError as exc:
        result["status"] = "unreadable"
        result["reason"] = f"cannot parse OpenCode config: {exc}"
        return result
    result["status"] = "missing"
    mcp = config.get("mcp") if isinstance(config, dict) else None
    servers = mcp.get("servers") if isinstance(mcp, dict) else None
    nested = servers.get("span") if isinstance(servers, dict) else None
    if not isinstance(nested, dict):
        result["reason"] = (
            "no mcp.servers.span entry; rerun installation with "
            f"--opencode-config {path} to register Span"
        )
        return result
    result["configured_command"] = nested.get("command")
    if nested.get("type") != "local":
        result["status"] = "mismatched"
        result["reason"] = "mcp.servers.span type must be local"
        return result
    if nested.get("disabled") is True:
        result["status"] = "mismatched"
        result["reason"] = "mcp.servers.span entry is disabled"
        return result
    # OpenCode must expose Span's raw tool schemas; Code Mode wraps them
    # and makes the advertised grammar unusable.
    if nested.get("codemode") is not False:
        result["status"] = "mismatched"
        result["reason"] = (
            "mcp.servers.span entry has Code Mode enabled; codemode " "must be false"
        )
        return result
    if nested.get("command") == expected:
        result["status"] = "matched"
        return result
    result["status"] = "mismatched"
    result["reason"] = (
        "mcp.servers.span command does not match the installed invocation"
    )
    return result


def inspect_opencode_plugin_state(
    config_path, span_root, canonical_dir, targets
) -> dict[str, object]:
    """Read-only discovery of Span-owned plugin artifacts for one scope.

    Only the global configuration's ``plugins`` entries and the explicitly
    named targets' ``.opencode/plugins`` directories are inspected.
    """
    entries: list[dict[str, str]] = []
    unreadable: list[dict[str, str]] = []
    if config_path is not None:
        path = Path(config_path)
        if path.is_file():
            try:
                config = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                unreadable.append(
                    {
                        "artifact": "global-config",
                        "path": str(path),
                        "reason": f"cannot read OpenCode config: {exc}",
                    }
                )
                config = {}
            plugins = config.get("plugins") if isinstance(config, dict) else None
            if isinstance(plugins, list):
                for item in plugins:
                    if not isinstance(item, str):
                        continue
                    if _is_span_managed_entry(item, canonical_dir, span_root):
                        entries.append({"artifact": "global-managed", "path": item})
                    elif _span_plugin_file(item) is not None:
                        entries.append({"artifact": "global-user", "path": item})
    targets_state, target_unreadable = inspect_target_opencode_plugins(targets)
    for target, found in targets_state.items():
        entries.extend(
            {
                "artifact": "target",
                "target": target,
                "path": item["path"],
                "sha256": item["sha256"],
            }
            for item in found
        )
    unreadable.extend(target_unreadable)
    return {
        "entries": entries,
        "unreadable": unreadable,
        "canonical": str(canonical_dir),
        "canonical_exists": Path(canonical_dir).is_dir(),
    }


def _inspect_native_registration(
    host: str, span_cmd: list[str]
) -> dict[str, object]:
    """Observe native configured identity without contacting the connected process."""
    try:
        path, entry = read_native_registration(host)
    except SystemExit:
        return {
            "status": "unreadable",
            "reason": f"cannot verify {host} user registration",
        }
    result: dict[str, object] = {"config": str(path), "expected_command": span_cmd}
    if entry is None:
        result.update(status="missing", reason=f"no {host} user-scope Span entry")
        return result
    actual = native_registration_command(entry)
    result.update(
        status="matched" if actual == span_cmd else "mismatched",
        actual_command=actual,
    )
    if actual != span_cmd:
        result["reason"] = (
            f"{host} configured Span command or native shape does not match"
        )
    return result


def inspect_codex_registration(span_cmd) -> dict[str, object]:
    if not detect_hosts()["codex"]:
        return {"status": "skipped", "reason": "codex host not detected"}
    return _inspect_native_registration("codex", list(span_cmd))


def inspect_claude_registration(span_cmd) -> dict[str, object]:
    return _inspect_native_registration("claude", list(span_cmd))
