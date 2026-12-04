"""Operational readiness verification (stdlib only)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from span.shell.install.host_inspect import (
    inspect_claude_registration,
    inspect_codex_registration,
    inspect_opencode_plugin_state,
    inspect_opencode_registration,
)
from span.shell.install.hosts import (
    _same_path,
    inspect_hook_wiring,
    inspect_plugin_identity,
    opencode_global_config_path,
    receipt_opencode_mcp_config,
    receipt_opencode_plugin_config,
    receipt_opencode_scope,
)
from span.shell.install.paths import (
    expected_span_command,
    exposed_console_script,
)
from span.shell.install.receipt import (
    read_receipt,
)
from span.shell.install.skills import (
    check_skills,
    inspect_guidance_identity,
    inspect_skill_identity,
)


def verify_installation(
    venv_python, data_dir, repos, dry_run=False, strict=False, pending_setup=False
):
    """Observational readiness via a helper module under the installed interpreter.

    Never initializes, migrates, rebuilds or invokes a semantic operation.
    An absent or old store reports the explicit setup/transition action.
    ``strict`` returns a non-zero process outcome when structural or provenance
    acceptance fails; install-time observation leaves it false so an authorised
    cutover may be transiently DEGRADED.
    """
    cmd = [
        str(venv_python),
        "-m",
        "span.shell.install_verify",
        "--data-dir",
        str(data_dir),
    ]
    if strict:
        cmd.append("--strict")
    if pending_setup:
        cmd.append("--pending-setup")
    for repo in repos:
        cmd += ["--repo", str(repo)]
    import logging

    print("+ verify installed Span")
    if dry_run:
        return {"dry_run": True}
    log = logging.getLogger(__name__)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
    except OSError:
        log.debug("Runtime verification could not start", exc_info=True)
        raise SystemExit(
            "Span verification could not start; reinstall the requested build and verify again."
        ) from None
    try:
        report = json.loads(result.stdout)
    except ValueError:
        log.debug("Invalid verification response: %s", result.stderr, exc_info=True)
        raise SystemExit(
            "Span verification could not complete; reinstall the requested build and verify again."
        ) from None
    if not isinstance(report, dict):
        raise SystemExit(
            "Span verification could not complete; verify the installation again."
        )
    if result.returncode:
        log.debug("Runtime verification failed: %s", result.stderr)
        if strict and result.returncode == 1 and report.get("acceptance_ok") is False:
            print(json.dumps(report, sort_keys=True))
            raise SystemExit(
                "Span verification found an unresolved installation problem. Follow the reported action."
            )
        raise SystemExit(
            "Span verification could not complete; verify the installation again."
        )
    return report


def _requested_effect(entry: object) -> bool:
    return isinstance(entry, dict) and entry.get("required") is True


def verify_integration_effects(
    registration: dict[str, object],
    data_dir: Path,
    bin_dir: Path,
    repos: tuple[Path, ...],
    *,
    venv_python: Path,
) -> dict[str, object]:
    """Compose observed requested effects, not native connection claims."""
    issues: list[str] = []
    span_mcp = exposed_console_script(bin_dir, "span-mcp")
    hook_bin = str(exposed_console_script(bin_dir, "span-hooks"))
    if (
        not span_mcp.is_file()
        or span_mcp.resolve() != (venv_python.parent / "span-mcp").resolve()
    ):
        issues.append("Span MCP executable: configured runtime not verified")
    hooks = registration.get("hooks")
    if isinstance(hooks, dict) and any(
        _requested_effect(hooks.get(host))
        for host in ("codex", "claude", "opencode_plugin")
    ):
        hook_path = Path(hook_bin)
        if (
            not hook_path.is_file()
            or hook_path.resolve() != (venv_python.parent / "span-hooks").resolve()
        ):
            issues.append("Span hooks executable: configured runtime not verified")
    for host, inspect in (
        ("codex", inspect_codex_registration),
        ("claude", inspect_claude_registration),
    ):
        effect = registration.get(host)
        if not isinstance(effect, dict) or type(effect.get("required")) is not bool:
            issues.append(f"{host}: requested integration decision unavailable")
        if not _requested_effect(effect):
            continue
        expected = expected_span_command(
            span_mcp, data_dir, repos, host="codex" if host == "codex" else None
        )
        observed = inspect(expected)
        if (
            not isinstance(effect, dict)
            or effect.get("status") not in ("registered", "converged")
            or observed.get("status") != "matched"
            or observed.get("config") != effect.get("config")
        ):
            issues.append(f"{host} registration: configured command not verified")
    opencode = registration.get("opencode")
    if not isinstance(opencode, dict) or type(opencode.get("required")) is not bool:
        issues.append("OpenCode: requested registration decision unavailable")
    if _requested_effect(opencode) and isinstance(opencode, dict):
        observed = inspect_opencode_registration(
            opencode.get("config"),
            expected_span_command(span_mcp, data_dir, repos, host="opencode"),
        )
        if (
            opencode.get("status") not in ("merged", "converged")
            or observed.get("status") != "matched"
        ):
            issues.append("OpenCode registration: configured command not verified")
    issues.extend(_verify_hook_effects(hooks, data_dir, hook_bin, repos))
    for family, inspector in (
        ("agents", inspect_guidance_identity),
        ("skills", inspect_skill_identity),
    ):
        entries = registration.get(family)
        if not isinstance(entries, dict):
            issues.append(f"{family}: requested artifact decisions unavailable")
            continue
        if family == "agents":
            for repo in repos:
                if not _requested_effect(entries.get(str(repo))):
                    issues.append(
                        f"agents: required guidance decision unavailable at {repo}"
                    )
        for path, entry in entries.items():
            if not isinstance(entry, dict) or type(entry.get("required")) is not bool:
                issues.append(f"{family}: artifact decision unavailable at {path}")
            elif entry["required"] and not inspector(path, entry):
                issues.append(f"{family}: required artifact not verified at {path}")
    return {
        "acceptance_ok": not issues,
        "issues": issues,
        "native_connection": "not_observed",
    }


def _verify_hook_effects(
    hooks: object, data_dir: Path, hook_bin: str, repos: tuple[Path, ...]
) -> list[str]:
    issues: list[str] = []
    if isinstance(hooks, dict):
        for host in ("codex", "claude"):
            effect = hooks.get(host)
            if not isinstance(effect, dict) or type(effect.get("required")) is not bool:
                issues.append(f"{host}: requested hook decision unavailable")
            if _requested_effect(effect) and isinstance(effect, dict):
                if (
                    effect.get("status") not in ("wired", "converged")
                    or effect.get("hook_bin") != hook_bin
                    or effect.get("data_dir") != str(data_dir)
                    or not inspect_hook_wiring(
                        host, hook_bin, data_dir, str(effect.get("config"))
                    )
                ):
                    issues.append(f"{host} hooks: required wiring not verified")
        plugin = hooks.get("opencode_plugin")
        if not isinstance(plugin, dict) or type(plugin.get("required")) is not bool:
            issues.append("OpenCode: requested plugin decision unavailable")
        if _requested_effect(plugin) and isinstance(plugin, dict):
            scope = plugin.get("scope")
            config = plugin.get("config")
            directory = plugin.get("plugin")
            if not isinstance(config, str) or not isinstance(directory, str):
                issues.append("OpenCode plugin: selected scope identity unavailable")
            else:
                observed = inspect_opencode_plugin_state(
                    config, data_dir.parent, directory, repos
                )
                verdict = _opencode_plugin_report(scope, observed, directory)
                if scope == "global":
                    if (
                        plugin.get("status") != "wired"
                        or verdict["status"] != "wired"
                        or plugin.get("data_dir") != str(data_dir)
                        or Path(directory) != data_dir.parent / "opencode-plugin"
                        or not inspect_plugin_identity(plugin)
                    ):
                        issues.append(
                            "OpenCode plugin: global integration not verified"
                        )
                elif verdict["status"] not in ("absent", "external", "disabled"):
                    issues.append("OpenCode plugin: selected scope not verified")
    else:
        issues.append("Lifecycle hooks: requested decisions unavailable")
    return issues


def _opencode_plugin_report(scope, state, canonical_dir) -> dict[str, object]:
    """The doctor's limited plugin verdict: duplicate, mismatch, unknown, absent."""
    entries = state["entries"]
    unreadable = state["unreadable"]
    if unreadable:
        return {
            "scope": scope,
            "status": "unreadable",
            "reason": "; ".join(
                str(item.get("reason", "unreadable")) for item in unreadable
            ),
            "observed": [item.get("path") for item in entries],
        }
    user = [item for item in entries if item["artifact"] in ("global-user", "target")]
    managed = [item for item in entries if item["artifact"] == "global-managed"]
    stale_managed = [
        item for item in managed if not _same_path(item["path"], canonical_dir)
    ]
    if scope is None:
        return {
            "scope": None,
            "status": "scope_unknown",
            "reason": (
                "the install receipt records no OpenCode plugin scope; rerun "
                "span-install --opencode-plugin-scope global|local|none"
            ),
            "observed": [item["path"] for item in entries],
        }
    if scope == "global":
        duplicates = [*stale_managed, *user]
        if duplicates:
            return {
                "scope": scope,
                "status": "conflict",
                "reason": (
                    "Span-owned plugin outside the canonical global registration"
                ),
                "observed": [item["path"] for item in duplicates],
            }
        if len(managed) != 1 or not state.get("canonical_exists"):
            return {
                "scope": scope,
                "status": "missing",
                "reason": "required global registration or plugin directory not verified",
                "observed": [item["path"] for item in managed],
            }
        return {"scope": scope, "status": "wired", "observed": []}
    global_present = bool(managed) or bool(state.get("canonical_exists"))
    if global_present:
        return {
            "scope": scope,
            "status": "conflict",
            "reason": (
                "scope mismatch: a Span-managed global plugin remains while the "
                f"configured scope is {scope}"
            ),
            "observed": [
                *[item["path"] for item in managed],
                *([str(canonical_dir)] if state.get("canonical_exists") else []),
            ],
        }
    if len(user) > 1:
        return {
            "scope": scope,
            "status": "conflict",
            "reason": ("more than one user-managed Span plugin declares span-hooks"),
            "observed": [item["path"] for item in user],
        }
    if scope == "local":
        status = "external" if user else "absent"
    else:
        status = "external" if user else "disabled"
    return {
        "scope": scope,
        "status": status,
        "observed": [item["path"] for item in user],
    }


def doctor(venv_python, data_dir, repos, opencode_config, dry_run=False, *, bin_dir):
    """Re-verify an existing installation without changing anything."""
    print("== span install doctor ==")
    exposed = exposed_console_script(bin_dir, "span-mcp")
    expected = Path(venv_python).parent / "span-mcp"
    if not dry_run and (
        not exposed.is_file() or exposed.resolve() != expected.resolve()
    ):
        raise SystemExit(
            "configured Span executable does not identify the requested runtime; "
            "reinstall with the intended --bin-dir and --venv-dir"
        )
    resolved = str(exposed)
    print(f"configured Span executable: {resolved}")
    receipt_path = Path(data_dir) / "install.json"
    receipt = read_receipt(data_dir) or {}
    receipt_targets = tuple(
        Path(repo) for repo in receipt.get("repos", []) if isinstance(repo, str)
    )
    effective_repos = tuple(repos) or receipt_targets
    if receipt_path.exists() and not dry_run:
        print(f"receipt: {receipt_path}")
    else:
        print(f"no receipt at: {receipt_path}")
    check_skills(dry_run=dry_run)
    # Read-only host-registration inspection: file inspection only, no
    # MCP registry/process enumeration and no host configuration writes.
    selected_config = opencode_config or receipt_opencode_mcp_config(receipt)
    if selected_config is None and Path("opencode.json").exists():
        selected_config = "opencode.json"
    opencode_state = inspect_opencode_registration(
        selected_config,
        expected_span_command(
            resolved,
            data_dir,
            effective_repos,
            host="opencode",
        ),
    )
    codex_state = inspect_codex_registration(
        expected_span_command(resolved, data_dir, effective_repos, host="codex")
    )
    claude_state = inspect_claude_registration(
        expected_span_command(
            resolved,
            data_dir,
            effective_repos,
        )
    )
    print(f"opencode registration: {opencode_state['status']}")
    if opencode_state.get("reason"):
        print(f"  {opencode_state['reason']}")
    print(
        f"codex registration: {codex_state['status']} "
        f"({codex_state.get('reason', '')})"
    )
    print(
        f"claude registration: {claude_state['status']} "
        f"({claude_state.get('config', '')})"
    )
    inspection_targets = tuple(dict.fromkeys([*effective_repos, *receipt_targets]))
    span_root = Path(data_dir).parent
    canonical_dir = span_root / "opencode-plugin"
    plugin_config = (
        receipt_opencode_plugin_config(receipt) or opencode_global_config_path()
    )
    configs = tuple(
        dict.fromkeys(
            str(path) for path in (selected_config, plugin_config) if path is not None
        )
    )
    states = [
        inspect_opencode_plugin_state(
            path, span_root, canonical_dir, inspection_targets if index == 0 else ()
        )
        for index, path in enumerate(configs)
    ]
    plugin_state = {
        "entries": [item for state in states for item in state["entries"]],
        "unreadable": [item for state in states for item in state["unreadable"]],
        "canonical_exists": Path(canonical_dir).is_dir(),
    }
    scope = receipt_opencode_scope(receipt) if receipt else None
    plugin_report = _opencode_plugin_report(scope, plugin_state, canonical_dir)
    print(f"opencode plugin scope: {scope if scope is not None else 'unknown'}")
    print(f"opencode plugin: {plugin_report['status']}")
    if plugin_report.get("reason"):
        print(f"  {plugin_report['reason']}")
    report = verify_installation(
        venv_python, data_dir, effective_repos, dry_run, strict=True
    )
    print("runtime verification complete")
    identity = report.get("build_identity")
    if isinstance(identity, dict):
        print(f"installed Span revision: {identity.get('source_revision', 'unknown')}")
    readiness = report.get("repos", []) if isinstance(report, dict) else []
    for repo in readiness:
        print(
            f"verified repository: {repo['canonical_root']} "
            f"({repo['functional_pyramid']['participation']['state']})"
        )
    registration = receipt.get("host_registration", {})
    integrations = (
        verify_integration_effects(
            registration,
            Path(data_dir).resolve(),
            Path(bin_dir),
            tuple(Path(repo) for repo in (receipt_targets or effective_repos)),
            venv_python=Path(venv_python),
        )
        if isinstance(registration, dict) and not dry_run
        else {"acceptance_ok": False, "issues": [], "native_connection": "not_observed"}
    )
    print("native host connection: not observed; reconnect after configuration changes")
    if not dry_run:
        print(
            "required integration verification: "
            + ("verified" if integrations["acceptance_ok"] else "incomplete")
        )
    issues = integrations.get("issues")
    if isinstance(issues, list):
        for issue in issues:
            print(issue)
    return {
        "integration_verification": integrations,
        "runtime_verification": {
            "span_mcp": resolved,
            "dry_run": bool(dry_run),
        },
        "store_readiness": report,
        "opencode_registration": opencode_state,
        "opencode_plugin": plugin_report,
        "codex_registration": codex_state,
        "claude_registration": claude_state,
    }
