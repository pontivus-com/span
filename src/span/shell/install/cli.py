"""Installer command flow (stdlib only; no span imports at import time).

The entry point resolves install locations, runs one-shot maintenance commands,
then provisions, registers hosts, and writes one receipt. Each stage is a named
function so the flow reads as the documented install contract.
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
import typing as _typing
from dataclasses import dataclass as _dataclass
from pathlib import Path

if _typing.TYPE_CHECKING:
    from span.core import model as m
    from span.ports.evidence import RegisteredRepositoryRoots

from span.shell.install.arguments import parse_args
from span.shell.install.backup import (
    backup_data_dir,
    compare_census,
    snapshot_census,
    _clean_build_staging,
)
from span.shell.install.constants import HOST_RESPONSE_BUDGETS, INSTALL_VERSION
from span.shell.install.host_inspect import detect_hosts
from span.shell.install.hosts import (
    OPENCODE_PLUGIN_SCOPES,
    _same_path,
    _sha256_file,
    _span_plugin_file,
    deploy_opencode_plugin,
    inspect_target_opencode_plugins,
    merge_opencode_config,
    opencode_global_config_path,
    prepare_opencode_registration,
    prepare_opencode_plugin,
    prepare_hook_wiring,
    prepare_native_registration,
    receipt_hook_effect,
    receipt_native_effect,
    receipt_opencode_owned_command,
    receipt_opencode_plugin_config,
    register_claude,
    register_codex,
    remove_opencode_plugin,
    remove_opencode_registration,
    resolve_opencode_scope,
    receipt_opencode_mcp_config,
    select_opencode_mcp_config,
    validate_opencode_registration_removal,
    wire_claude_hooks,
    wire_codex_hooks,
)
from span.shell.install.paths import (
    distribution_version,
    expected_span_command,
    exposed_console_script,
    git_rev,
    install_mode,
    opencode_plugin_path,
    platform_paths,
)
from span.shell.install.preflight import (
    administrative_failure,
    check_prereqs,
    load_authority_files,
    preflight_facts,
    validate_authority_files,
)
from span.shell.install import governed
from span.shell.install.receipt import (
    PENDING_EFFECTS,
    administrative_ownership,
    pending_effects,
    read_receipt,
    write_receipt,
)
from span.shell.install.recovery import (
    create_backup,
    reap_backups,
    restore_backup,
    verify_backup,
)
from span.shell.install.repository_backup import (
    create_repository_backup,
    load_repository_backup,
    reap_repository_backups,
    verify_repository_backup,
)
from span.shell.install.skills import (
    deploy_agents_rules,
    deploy_skills,
    prepare_agents_rules,
    prepare_skills,
    receipt_skills,
)
from span.shell.install.uninstall import list_orphans, purge_repository, uninstall
from span.shell.install.venv import (
    distribution_venv_in_sync,
    ensure_venv,
    expose_binary,
    pip_install,
    preflight_binary_exposure,
    requested_build_identity,
    source_venv_in_sync,
    verify_installed,
)
from span.shell.install.verify import (
    doctor,
    verify_installation,
    verify_integration_effects,
)

__all__ = ["main"]


@_dataclass(frozen=True)
class _Environment:
    """Resolved install locations and targets for one invocation."""

    args: argparse.Namespace
    venv_dir: Path
    data_dir: Path
    bin_dir: Path
    span_repo: Path
    targets: tuple[Path, ...]
    dry: bool


@_dataclass(frozen=True)
class _RuntimeState:
    """What provisioning produced, carried into the receipt."""

    preflight: dict[str, object]
    venv_python: Path
    data_backup: str | None
    expected_identity: dict[str, str] | None
    agents: dict[str, object]
    skill_plan: dict[str, dict[str, object]]


def _environment(args: argparse.Namespace) -> _Environment:
    paths = platform_paths()
    venv_dir = Path(args.venv_dir) if args.venv_dir else paths["venv_dir"]
    raw_data_dir = Path(args.data_dir) if args.data_dir else paths["data_dir"]
    if args.retire_legacy_index:
        from span.shell.install.legacy_retirement import validate_locations

        validate_locations(raw_data_dir, venv_dir)
    data_dir = raw_data_dir.resolve()
    if args.reap_expired and not data_dir.is_dir():
        raise SystemExit("--reap-expired requires an existing installation directory")
    bin_dir = Path(args.bin_dir) if args.bin_dir else paths["bin_dir"]
    span_repo = Path(args.span_repo).resolve()
    targets = tuple(Path(r).resolve() for r in args.repo)
    for target in targets:
        if data_dir == target or str(data_dir).startswith(str(target) + "/"):
            raise SystemExit(
                f"data dir must live outside every target repo: {data_dir}"
            )
    return _Environment(
        args, venv_dir, data_dir, bin_dir, span_repo, targets, args.dry_run
    )


def _run_repository_command(env: _Environment) -> bool:
    """Run one repository-portable artifact command."""
    args = env.args
    repository_commands = [
        args.backup_repository is not None,
        args.verify_repository_backup is not None,
        args.load_repository_backup is not None,
        args.reap_repository_backups is not None,
    ]
    if sum(repository_commands) > 1:
        raise SystemExit(
            "run one repository command at a time: --backup-repository, "
            "--verify-repository-backup, --load-repository-backup or "
            "--reap-repository-backups. Nothing was changed."
        )
    if args.repository_artifact is not None and args.load_repository_backup is None:
        raise SystemExit(
            "--repository-artifact only applies to --load-repository-backup. "
            "Nothing was changed."
        )
    if args.backup_repository is not None:
        create_repository_backup(args.backup_repository, env.data_dir, dry_run=env.dry)
        return True
    if args.verify_repository_backup is not None:
        report = verify_repository_backup(args.verify_repository_backup)
        print(json.dumps(report.payload(), sort_keys=True))
        if not report.ok:
            raise SystemExit(2)
        return True
    if args.load_repository_backup is not None:
        load_repository_backup(
            args.load_repository_backup,
            env.data_dir,
            artifact=args.repository_artifact,
            dry_run=env.dry,
        )
        return True
    if args.reap_repository_backups is not None:
        root, keep_text = args.reap_repository_backups
        try:
            keep = int(keep_text)
        except ValueError:
            raise SystemExit(
                "--reap-repository-backups KEEP must be an integer"
            ) from None
        reap_repository_backups(root, keep, dry_run=env.dry)
        return True
    return False


def _run_recovery_command(env: _Environment) -> bool:
    """Run one full data-directory recovery command."""
    args = env.args
    recovery_commands = [
        bool(args.backup),
        args.verify_backup is not None,
        args.restore_backup is not None,
        args.reap_backups is not None,
    ]
    if sum(recovery_commands) > 1:
        raise SystemExit(
            "run one recovery command at a time: --backup, --verify-backup, "
            "--restore-backup or --reap-backups. Nothing was changed."
        )
    if args.restore_confirm is not None and args.restore_backup is None:
        raise SystemExit(
            "--restore-confirm only applies to --restore-backup. "
            "Nothing was changed."
        )
    if args.backup:
        create_backup(env.data_dir, backup_root=args.backup_root, dry_run=env.dry)
        return True
    if args.verify_backup is not None:
        report = verify_backup(args.verify_backup)
        print(json.dumps(report.payload(), sort_keys=True))
        if not report.ok:
            raise SystemExit(2)
        return True
    if args.restore_backup is not None:
        restore_backup(
            args.restore_backup,
            env.data_dir,
            confirm=args.restore_confirm,
            backup_root=args.backup_root,
            dry_run=env.dry,
        )
        return True
    if args.reap_backups is not None:
        reap_backups(
            args.backup_root or env.data_dir / "backups",
            args.reap_backups,
            dry_run=env.dry,
        )
        return True
    return False


def _reap_expired(data_dir: Path, prior: dict[str, object]) -> None:
    """Run the existing installation-wide retention transaction once."""
    import sqlite3

    from span.shell.installation_runtime import open_installation_runtime
    from span.shell.repository_identity import (
        canonical_root_from_config,
        repository_id_from_config,
    )

    repos = prior.get("repos")
    if not isinstance(repos, list):
        raise SystemExit("--reap-expired requires an existing installation receipt")
    try:
        roots = governed.setup_roots(data_dir, (), None)
        if not roots or not set(repos).issubset(roots.values()):
            raise ValueError("incomplete installation registry")
        for owner, root in roots.items():
            if (
                repository_id_from_config(root) != owner
                or canonical_root_from_config(root) != root
            ):
                raise ValueError("conflicting repository registration")
        with open_installation_runtime(
            data_dir,
            repository_locator=roots.__getitem__,
            registered_repository_ids=lambda: tuple(sorted(roots)),
        ) as runtime:
            service = runtime.functional_pyramid
            if service is None:
                raise ValueError("missing installation store")
            removed = service.reap_expired()
    except (OSError, ValueError, sqlite3.Error) as exc:
        raise administrative_failure(
            exc,
            action="Cannot reclaim operational state. Verify the installation and registered stores.",
        ) from None
    print(f"Operational maintenance complete. Removed {removed} records.")


def _run_one_shot(env: _Environment, prior: dict[str, object]) -> bool:
    """Run a maintenance command that exits without a full install."""
    args = env.args
    if args.reap_expired:
        _reap_expired(env.data_dir, prior)
        return True
    if args.retire_legacy_index:
        from span.shell.install.legacy_retirement import retire_legacy_index

        retire_legacy_index(env.data_dir, env.venv_dir, dry_run=env.dry)
        return True
    if args.list_orphans:
        list_orphans(env.data_dir)
        return True
    if _run_repository_command(env):
        return True
    if _run_recovery_command(env):
        return True
    if args.transition_phase is not None or args.transition_root is not None:
        if args.transition_store is None:
            raise SystemExit(
                "--transition-phase/--transition-root require "
                "--transition-store <repository-id>. Nothing was changed."
            )
    if args.transition_store is not None:
        if args.transition_phase is None:
            raise SystemExit(
                "--transition-store requires --transition-phase "
                "inspect|apply|verify|rollback. Nothing was changed."
            )
        from span.shell.store_transition import (
            TransitionConfig,
            TransitionError,
            TransitionPhase,
            dispatch,
            dispatch_installation,
            parse_phase,
            report_payload,
        )

        config = TransitionConfig(
            data_dir=env.data_dir,
            repository_id=args.transition_store,
            root=args.transition_root,
        )
        phase = parse_phase(args.transition_phase)
        if env.dry and phase not in {TransitionPhase.INSPECT, TransitionPhase.VERIFY}:
            print(
                f"+ transition {phase.value} (dry-run, not executed): "
                f"{env.data_dir}",
                file=sys.stderr,
            )
            phase = TransitionPhase.INSPECT
        try:
            from span.shell.sqlite_store.functional_pyramid import (
                functional_pyramid_installation_path,
            )

            if functional_pyramid_installation_path(env.data_dir).is_file():
                receipt = read_receipt(env.data_dir)
                if receipt is None:
                    raise TransitionError(
                        "complete registered installation roots are unavailable"
                    )
                roots = tuple(Path(root).resolve() for root in receipt["repos"])
                if args.transition_store not in {root.name for root in roots}:
                    raise TransitionError(
                        "transition selector is not a registered repository"
                    )
                if (
                    args.transition_root is not None
                    and Path(args.transition_root).resolve() not in roots
                ):
                    raise TransitionError("transition root is not registered")
                reports = dispatch_installation(env.data_dir, roots, phase)
                print(
                    json.dumps(
                        {
                            "phase": phase.value,
                            "members": [report_payload(item) for item in reports],
                        },
                        sort_keys=True,
                    )
                )
                return True
            report = dispatch(config, phase)
        except TransitionError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from None
        print(json.dumps(report_payload(report), sort_keys=True))
        return True
    if args.uninstall:
        uninstall(
            env.data_dir,
            env.targets,
            args.opencode_config,
            dry_run=env.dry,
        )
        return True
    if args.purge is not None:
        purge_repository(env.data_dir, args.purge, dry_run=env.dry)
        return True
    if args.verify_only:
        venv_python = env.venv_dir / "bin" / "python"
        observation = doctor(
            venv_python,
            env.data_dir,
            env.targets,
            args.opencode_config,
            env.dry,
            bin_dir=env.bin_dir,
        )
        integration = observation.get("integration_verification", {})
        if not env.dry and integration.get("acceptance_ok") is False:
            raise SystemExit("Required installation effects could not be verified.")
        return True
    if args.snapshot_census is not None:
        snapshot_census(env.targets, args.snapshot_census, dry_run=env.dry)
        return True
    if args.compare_census is not None:
        compare_census(*args.compare_census)
        return True
    return False


def _initialize_repositories(
    env: _Environment,
    requests: tuple[m.InitializeRepositoryRequest, ...],
    *,
    pending: dict[str, object] | None = None,
    registered_roots: RegisteredRepositoryRoots | None = None,
) -> None:
    """Initialize selected repositories through the canonical setup owner."""
    if env.dry:
        return

    from span.shell.context import (
        close_repository_runtime,
        provision_repository_runtime,
    )
    from span.shell.repository_identity import repository_id_from_config

    for request in requests:
        repository_id = repository_id_from_config(request.repository_locator)
        try:
            if pending is not None and "setup_requests" in pending:
                from functools import partial
                from span.shell.install.governed_recovery import prepare_store

                runtime, _ = provision_repository_runtime(
                    env.data_dir,
                    request,
                    prepare_store=partial(prepare_store, env.data_dir, pending),
                    registered_roots=registered_roots,
                )
            else:
                runtime, _ = provision_repository_runtime(
                    env.data_dir, request, registered_roots=registered_roots
                )
        except (OSError, ValueError) as exc:
            raise administrative_failure(
                exc,
                action=f"Repository initialization failed for {repository_id!r}; check repository access and configuration before retrying.",
            ) from None
        close_repository_runtime(runtime)


def _sync_runtime_distribution(
    env: _Environment,
    venv_python: Path,
    *,
    data_backup: str | None = None,
    expected_identity: dict[str, str] | None = None,
) -> str | None:
    """Bring the installed runtime in sync without touching repository state."""
    mode = install_mode(env.span_repo)
    if mode == "checkout":
        in_sync, files_checked, extra_files = source_venv_in_sync(
            env.span_repo, venv_python, expected_identity=expected_identity
        )
        match_detail = f"source ({files_checked} files)"
    else:
        in_sync, files_checked, extra_files = distribution_venv_in_sync(
            venv_python, expected_identity=expected_identity
        )
        match_detail = f"span-mcp {distribution_version()}"

    if in_sync:
        print(f"venv matches {match_detail}; skipping reinstall with proof.")
    else:
        if data_backup is None:
            data_backup = backup_data_dir(env.data_dir, dry_run=env.dry)
        if mode == "checkout":
            _clean_build_staging(env.span_repo, dry_run=env.dry)
        pip_install(venv_python, env.span_repo, dry_run=env.dry)
        if not env.dry:
            ok, detail = verify_installed(
                env.span_repo, venv_python, expected_identity=expected_identity
            )
            if not ok:
                raise SystemExit(
                    f"installed runtime failed verification: {detail}. "
                    "The install is refused rather than recorded; "
                    "fix the build and rerun."
                )
            print(f"installed runtime verified: {detail}.")

    if extra_files:
        print(
            "warning: stale files in venv pip reinstall never removes: "
            + f"({len(extra_files)} files). Recreate the runtime environment to clear them."
        )
    return data_backup


def _retain_ordinary_effects(
    env: _Environment,
    prior: dict[str, object],
    effects: dict[str, object],
    requests: tuple[m.InitializeRepositoryRequest, ...],
    expected_identity: dict[str, str],
) -> str | None:
    """Retain the same effect decisions before ordinary setup can mutate assets."""
    from span.shell.install.governed_recovery import protect_setup

    effects["repositories"] = {}
    effects["setup_identity"] = {
        "build": expected_identity,
        "venv_dir": str(env.venv_dir.resolve()),
        "bin_dir": str(env.bin_dir.resolve()),
        "targets": [str(target) for target in env.targets],
        "hooks": bool(env.args.with_hooks),
        "skills": not env.args.no_skills,
        "codex": bool(env.args.with_codex),
        "claude": bool(env.args.with_claude),
    }
    saved = pending_effects(prior)
    if saved is not None:
        if any(saved.get(key) != value for key, value in effects.items()):
            raise SystemExit(
                "Installation recovery conflict: resume the original installation "
                "with the same build, inputs and integration selection."
            )
        effects.update(saved)
    backup = protect_setup(env.data_dir, prior, effects, requests)
    effects["backup"] = backup
    write_receipt(
        env.data_dir,
        {
            "install_version": INSTALL_VERSION,
            "repos": [],
            "host_registration": {},
            **prior,
            PENDING_EFFECTS: effects,
        },
    )
    return backup


def _provision_runtime(
    env: _Environment,
    prior: dict[str, object],
    pending: dict[str, object] | None,
    artifacts: dict[tuple[str, str], bytes],
    effects: dict[str, object],
) -> _RuntimeState:
    """Install/reuse runtime, then execute explicit repository initialization."""
    args = env.args
    check_prereqs()
    preflight_binary_exposure(env.venv_dir, env.bin_dir)
    # T02: validate all authority configuration before installer mutation.
    authority_seeds, authority_bindings = load_authority_files(
        env.targets,
        args.authority_seeds_file,
        args.authority_bindings_file,
        dry_run=env.dry,
    )
    if pending is not None:
        authority_bindings.update(governed.bindings_for(pending))
    registry = None
    requests: tuple[m.InitializeRepositoryRequest, ...] = ()
    guidance_plan: dict[str, dict[str, object]] = {}
    if not env.dry:
        from span.shell.filesystem_evidence import FilesystemRegisteredRoots

        recovery = pending if pending is not None else pending_effects(prior)
        roots = governed.setup_roots(env.data_dir, env.targets, recovery)
        registry = FilesystemRegisteredRoots(
            roots.__getitem__, lambda: tuple(sorted(roots))
        )
        requests = validate_authority_files(
            env.targets, authority_seeds, authority_bindings, registered_roots=registry
        )
        protected = governed.guidance_protected_paths(
            env.data_dir, env.targets, prior, recovery, requests
        )
        protected |= frozenset(
            Path(path).resolve()
            for _, path in (*args.authority_seeds_file, *args.authority_bindings_file)
        )
        guidance_plan = prepare_agents_rules(
            env.span_repo, env.targets, protected, prior, pending_effects(prior)
        )
    effects["agents"] = guidance_plan
    skill_plan = _prepare_host_skills(
        env, prior, opencode=effects["opencode_registration"] is not None
    )
    effects["skills"] = skill_plan
    governed_members = governed._object(prior.get(governed.ACCEPTED, {}))
    if pending is not None:
        governed_members.update(governed._object(pending["repositories"]))
    preflight = preflight_facts(
        env.targets,
        seed_files=args.authority_seeds_file,
        binding_files=args.authority_bindings_file,
        prior_facts=prior.get("preflight_facts"),
        governed_members=frozenset(governed_members),
    )
    if (
        pending is not None
        and governed.PENDING in prior
        and pending.get("preflight_facts") != preflight
    ):
        raise SystemExit(
            "Governed recovery conflict: reviewed authority input differs. "
            "Restore the original reviewed inputs and resume the installation."
        )
    effects["preflight_facts"] = preflight
    print("Repository configuration preflight complete.")

    expected_identity = None if env.dry else requested_build_identity(env.span_repo)
    if not env.dry and expected_identity is None:
        raise SystemExit(
            "The requested Span build cannot be verified. Use a known source revision or verified distribution."
        )
    data_backup = None
    if pending is not None and not env.dry:
        from span.shell.install.governed_recovery import protect_setup

        data_backup = protect_setup(
            env.data_dir,
            prior,
            pending,
            requests,
        )
        governed.retain_pending(env.data_dir, prior, pending, data_backup)
    elif not env.dry and expected_identity is not None:
        data_backup = _retain_ordinary_effects(
            env, prior, effects, requests, expected_identity
        )
    venv_python = ensure_venv(env.venv_dir, dry_run=env.dry)
    data_backup = _sync_runtime_distribution(
        env, venv_python, data_backup=data_backup, expected_identity=expected_identity
    )
    expose_binary(env.venv_dir, env.bin_dir, dry_run=env.dry)

    # Protect existing installation state before the first repository mutation.
    if not env.dry and env.targets and data_backup is None and pending is not None:
        data_backup = backup_data_dir(env.data_dir, dry_run=False)

    if pending is not None and not env.dry:
        governed.publish(pending, artifacts, bootstrap=False)
    _initialize_repositories(env, requests, pending=effects, registered_roots=registry)
    if pending is not None and not env.dry:
        governed.establish(env.data_dir, pending)
        governed.publish(pending, artifacts, bootstrap=True)
    agents = deploy_agents_rules(
        env.span_repo,
        env.targets,
        dry_run=env.dry,
        plan=guidance_plan,
        recovering=pending_effects(prior) is not None,
    )
    return _RuntimeState(
        preflight=preflight,
        venv_python=venv_python,
        data_backup=data_backup,
        expected_identity=expected_identity,
        agents=agents,
        skill_plan=skill_plan,
    )


def _span_command(env: _Environment) -> list[str]:
    return expected_span_command(
        exposed_console_script(env.bin_dir, "span-mcp"), env.data_dir, env.targets
    )


def _host_command(command: list[str], host: str) -> list[str]:
    """Add the measured per-host response budget to one registration."""
    budget = HOST_RESPONSE_BUDGETS[host]
    return [*command, "--response-budget-bytes", str(budget)]


def _select_opencode_install_config(
    args: argparse.Namespace,
    scope: str | None,
    prior_receipt: dict[str, object] | None,
) -> tuple[str | None, str | None, bool]:
    """Resolve the MCP path and whether this invocation explicitly relocates it."""
    prior_mcp_config = receipt_opencode_mcp_config(prior_receipt)
    opencode_config = select_opencode_mcp_config(
        args.opencode_config,
        scope,
        global_config=opencode_global_config_path(),
        receipt_config=prior_mcp_config,
    )
    relocating = (
        args.opencode_config is not None
        and prior_mcp_config is not None
        and not _same_path(opencode_config, prior_mcp_config)
    )
    return prior_mcp_config, opencode_config, relocating


def _resolve_opencode_install_selection(
    args: argparse.Namespace, prior_receipt: dict[str, object] | None
) -> tuple[str, tuple[str | None, str | None, bool]]:
    """Bind scope and actual MCP path before any pending setup or host mutation."""
    pending = pending_effects(prior_receipt or {})
    if pending is None:
        scope, _ = resolve_opencode_scope(args.opencode_plugin_scope, prior_receipt)
        return scope, _select_opencode_install_config(args, scope, prior_receipt)
    selection = pending.get("opencode_selection") if isinstance(pending, dict) else None
    if not isinstance(selection, dict) or set(selection) != {"scope", "mcp_config"}:
        raise SystemExit(
            "recovery conflict: pending setup has no exact OpenCode selection; "
            "restore the verified backup"
        )
    scope = selection["scope"]
    config = selection["mcp_config"]
    if not isinstance(scope, str) or scope not in OPENCODE_PLUGIN_SCOPES:
        raise SystemExit("recovery conflict: invalid pending OpenCode scope")
    if config is not None and (
        not isinstance(config, str) or not Path(config).is_absolute()
    ):
        raise SystemExit("recovery conflict: invalid pending OpenCode MCP path")
    if (
        args.opencode_plugin_scope is not None and args.opencode_plugin_scope != scope
    ) or (
        args.opencode_config is not None
        and select_opencode_mcp_config(args.opencode_config, scope) != config
    ):
        raise SystemExit(
            "recovery conflict: OpenCode selection differs from pending setup; "
            "resume the original request or restore the verified backup"
        )
    prior_config = receipt_opencode_mcp_config(prior_receipt)
    relocating = (
        prior_config is not None
        and config is not None
        and not _same_path(config, prior_config)
    )
    return scope, (prior_config, config, relocating)


def _prepare_opencode_install_registration(
    env: _Environment,
    selection: tuple[str | None, str | None, bool],
    prior: dict[str, object],
) -> dict[str, object] | None:
    """Preflight destination and any authorized relocation before setup."""
    prior_path, path, relocating = selection
    if path is None or env.dry:
        return None
    owned = receipt_opencode_owned_command(prior, env.data_dir)
    if relocating:
        validate_opencode_registration_removal(prior_path, owned_command=owned)
    pending = pending_effects(prior)
    saved = pending.get("opencode_registration") if isinstance(pending, dict) else None
    if not isinstance(saved, dict) and (pending is not None or saved is not None):
        raise SystemExit("OpenCode recovery conflict: missing registration decision")
    return prepare_opencode_registration(
        path,
        _host_command(_span_command(env), "opencode"),
        owned_command=owned if prior_path == path else None,
        saved=saved,
    )


def _resolve_host_flags(args: argparse.Namespace) -> None:
    detected = detect_hosts()
    args.with_codex = not args.no_codex and (
        detected["codex"] if args.with_codex is None else args.with_codex
    )
    args.with_claude = not args.no_claude and (
        detected["claude"] if args.with_claude is None else args.with_claude
    )
    if args.no_hooks or args.with_hooks is None:
        args.with_hooks = not args.no_hooks


def _prepare_host_hooks(
    env: _Environment, prior: dict[str, object]
) -> dict[str, dict[str, object]]:
    """Bind requested hook effects before provisioning or publishing intent."""
    _resolve_host_flags(env.args)
    plans: dict[str, dict[str, object]] = {}
    if env.dry:
        return plans
    pending = pending_effects(prior)
    saved = pending.get("host_hooks") if isinstance(pending, dict) else None
    if pending is not None and not isinstance(saved, dict):
        raise SystemExit("hook recovery conflict: missing original effect decision")
    if not env.args.with_hooks:
        if saved:
            raise SystemExit("hook recovery conflict: requested host effects changed")
        return plans
    hook_bin = str(exposed_console_script(env.bin_dir, "span-hooks"))
    for host, enabled in (
        ("codex", env.args.with_codex),
        ("claude", env.args.with_claude),
    ):
        if not enabled:
            continue
        retained = saved.get(host) if isinstance(saved, dict) else None
        if saved is not None and not isinstance(retained, dict):
            raise SystemExit("hook recovery conflict: requested host effects changed")
        plan = prepare_hook_wiring(host, hook_bin, env.data_dir, prior, retained)
        if plan.get("status") == "skipped":
            raise SystemExit(
                f"{host} required hooks unavailable: {plan.get('config')}; "
                "prepare the host configuration or explicitly exclude hook wiring"
            )
        plans[host] = plan
    if saved is not None and saved != plans:
        raise SystemExit("hook recovery conflict: requested host effects changed")
    return plans


def _prepare_native_registrations(
    env: _Environment, prior: dict[str, object]
) -> dict[str, dict[str, object]]:
    plans: dict[str, dict[str, object]] = {}
    if env.dry:
        return plans
    pending = pending_effects(prior)
    saved = pending.get("native_registrations") if isinstance(pending, dict) else None
    if pending is not None and not isinstance(saved, dict):
        raise SystemExit(
            "native registration recovery conflict: missing effect decision"
        )
    command = _span_command(env)
    for host, enabled, host_command in (
        ("codex", env.args.with_codex, _host_command(command, "codex")),
        ("claude", env.args.with_claude, command),
    ):
        if not enabled:
            continue
        retained = saved.get(host) if isinstance(saved, dict) else None
        if saved is not None and not isinstance(retained, dict):
            raise SystemExit("native registration recovery conflict: selection changed")
        plans[host] = prepare_native_registration(
            host, host_command, env.data_dir, prior, retained
        )
    if saved is not None and saved != plans:
        raise SystemExit("native registration recovery conflict: selection changed")
    return plans


def _prepare_opencode_plugin_effect(
    env: _Environment, scope: str, prior: dict[str, object]
) -> dict[str, object] | None:
    if env.dry:
        return None
    pending = pending_effects(prior)
    saved = pending.get("opencode_plugin") if isinstance(pending, dict) else None
    if pending is not None and (
        not isinstance(pending, dict) or "opencode_plugin" not in pending
    ):
        raise SystemExit("plugin recovery conflict: missing effect decision")
    if not env.args.with_hooks:
        if saved is not None:
            raise SystemExit("plugin recovery conflict: requested effects changed")
        return None
    if not isinstance(saved, dict) and (pending is not None or saved is not None):
        raise SystemExit("plugin recovery conflict: requested effects changed")
    if scope == "global":
        repos = prior.get("repos", [])
        if not isinstance(repos, list) or not all(
            isinstance(repo, str) for repo in repos
        ):
            raise SystemExit("retained repository identities unavailable")
        targets = tuple(dict.fromkeys((*env.targets, *(Path(repo) for repo in repos))))
        found, unreadable = inspect_target_opencode_plugins(targets)
        if unreadable or any(found.values()):
            raise SystemExit(
                "OpenCode plugin ownership conflict: reconcile selected or retained "
                "target-local copies before global wiring"
            )
    config = Path(
        receipt_opencode_plugin_config(prior) or opencode_global_config_path()
    )
    return prepare_opencode_plugin(
        opencode_plugin_path(env.span_repo) if scope == "global" else None,
        env.data_dir.parent / "opencode-plugin",
        config,
        str(exposed_console_script(env.bin_dir, "span-hooks")),
        env.data_dir,
        prior,
        saved=saved,
    )


def _prepare_host_skills(
    env: _Environment, prior: dict[str, object], *, opencode: bool
) -> dict[str, dict[str, object]]:
    if env.dry:
        return {}
    pending = pending_effects(prior)
    saved = pending.get("skills") if isinstance(pending, dict) else None
    if not isinstance(saved, dict) and (pending is not None or saved is not None):
        raise SystemExit("skill recovery conflict: missing effect decision")
    if env.args.no_skills:
        if saved:
            raise SystemExit("skill recovery conflict: requested effects changed")
        return {}
    return prepare_skills(
        env.span_repo,
        env.data_dir,
        prior,
        codex=env.args.with_codex,
        claude=env.args.with_claude,
        opencode=opencode,
        saved=saved,
    )


def _register_hosts(
    env: _Environment,
    scope: str,
    selection: tuple[str | None, str | None, bool],
    prior: dict[str, object],
    opencode_plan: dict[str, object] | None,
    hook_plans: dict[str, dict[str, object]],
    native_plans: dict[str, dict[str, object]],
    skill_plan: dict[str, dict[str, object]],
    plugin_plan: dict[str, object] | None,
) -> dict[str, object]:
    """Register hosts and deploy skills; each host's refusal stays typed."""
    args = env.args
    span_cmd = _span_command(env)
    opencode_cmd = _host_command(span_cmd, "opencode")
    codex_cmd = _host_command(span_cmd, "codex")
    host_registration: dict[str, object] = {}
    prior_mcp_config, opencode_config, relocating = selection
    if opencode_config is not None:
        try:
            owned = receipt_opencode_owned_command(prior, env.data_dir)
            if relocating and not env.dry:
                validate_opencode_registration_removal(
                    prior_mcp_config, owned_command=owned
                )
            host_registration["opencode"] = {
                **merge_opencode_config(
                    opencode_config,
                    opencode_cmd,
                    dry_run=env.dry,
                    plan=opencode_plan,
                    recovering=pending_effects(prior) is not None,
                ),
                "required": True,
            }
        except SystemExit as exc:
            host_registration["opencode"] = {
                "status": "failed",
                "error": str(exc),
            }
            raise
        if relocating:
            host_registration["opencode_transition"] = {
                "from": prior_mcp_config,
                "to": opencode_config,
                "removal": remove_opencode_registration(
                    prior_mcp_config, dry_run=env.dry, owned_command=owned
                ),
            }
    else:
        print(
            "no OpenCode MCP config selected; skipping host registration "
            "(pass --opencode-config PATH or create ./opencode.json)."
        )
        host_registration["opencode"] = {
            "required": False,
            "status": "skipped",
            "reason": (
                "no OpenCode MCP config selected (pass --opencode-config PATH "
                "or create ./opencode.json)"
            ),
        }
    if args.with_codex:
        if not env.dry and "codex" not in native_plans:
            raise SystemExit("required Codex ownership preflight missing")
        host_registration["codex"] = {
            **register_codex(
                codex_cmd,
                env.dry,
                prior=prior,
                plan=native_plans.get("codex"),
                recovering=pending_effects(prior) is not None,
            ),
            "required": True,
        }
    else:
        _codex_reason = (
            "codex disabled (--no-codex)" if args.no_codex else "codex CLI not detected"
        )
        print(f"skipping codex registration ({_codex_reason}).")
        host_registration["codex"] = {
            **receipt_native_effect(prior, "codex"),
            "required": False,
            "status": "skipped",
            "reason": _codex_reason,
        }
    if args.with_claude:
        if not env.dry and "claude" not in native_plans:
            raise SystemExit("required Claude ownership preflight missing")
        host_registration["claude"] = {
            **register_claude(
                span_cmd,
                env.dry,
                prior=prior,
                plan=native_plans.get("claude"),
                recovering=pending_effects(prior) is not None,
            ),
            "required": True,
        }
    else:
        _claude_reason = (
            "claude disabled (--no-claude)"
            if args.no_claude
            else "claude host not detected"
        )
        print(f"skipping claude registration ({_claude_reason}).")
        host_registration["claude"] = {
            **receipt_native_effect(prior, "claude"),
            "required": False,
            "status": "skipped",
            "reason": _claude_reason,
        }
    host_registration["hooks"] = _wire_hooks(env, scope, prior, hook_plans, plugin_plan)
    skills = {
        path: {**entry, "required": False}
        for path, entry in receipt_skills(prior).items()
        if isinstance(entry, dict)
    }
    if not args.no_skills:
        deployed = deploy_skills(
            env.span_repo,
            dry_run=env.dry,
            data_dir=env.data_dir,
            plan=skill_plan,
            recovering=pending_effects(prior) is not None,
        )
        for key in skill_plan:
            skills.pop(key, None)
        skills.update(
            {
                path: {**entry, "required": True}
                for path, entry in deployed.items()
                if isinstance(entry, dict)
            }
        )
    else:
        print("skipping skill deployment (--no-skills).")
    host_registration["skills"] = skills
    return host_registration


def _wire_hooks(
    env: _Environment,
    scope: str | None,
    prior: dict[str, object],
    plans: dict[str, dict[str, object]],
    plugin_plan: dict[str, object] | None,
) -> dict[str, object]:
    args = env.args

    def excluded(host: str, reason: str) -> dict[str, object]:
        return {
            **receipt_hook_effect(prior, host),
            "required": False,
            "status": "skipped",
            "reason": reason,
        }

    if not args.with_hooks:
        print("skipping hook wiring (--no-hooks).")
        return {
            "codex": excluded("codex", "hooks disabled (--no-hooks)"),
            "claude": excluded("claude", "hooks disabled (--no-hooks)"),
            "opencode_plugin": {
                **receipt_hook_effect(prior, "opencode_plugin"),
                "required": False,
                "scope": scope,
                "status": "skipped",
                "reason": "hooks disabled (--no-hooks)",
            },
        }
    hook_bin = str(exposed_console_script(env.bin_dir, "span-hooks"))
    recovering = pending_effects(prior) is not None
    if not env.dry and (
        (args.with_codex and "codex" not in plans)
        or (args.with_claude and "claude" not in plans)
    ):
        raise SystemExit("required hook ownership preflight missing")
    codex_hooks = (
        wire_codex_hooks(
            hook_bin,
            env.data_dir,
            env.dry,
            prior=prior,
            plan=plans.get("codex"),
            recovering=recovering,
        )
        if args.with_codex
        else excluded("codex", "codex integration not enabled")
    )
    claude_hooks = (
        wire_claude_hooks(
            hook_bin,
            env.data_dir,
            env.dry,
            prior=prior,
            plan=plans.get("claude"),
            recovering=recovering,
        )
        if args.with_claude
        else excluded("claude", "claude integration not enabled")
    )
    receipt = read_receipt(env.data_dir) or {}
    selected = tuple(Path(target).resolve() for target in env.targets)
    receipt_targets = tuple(
        Path(repo).resolve()
        for repo in receipt.get("repos", [])
        if isinstance(repo, str) and repo
    )
    receipt_only = tuple(
        target for target in dict.fromkeys(receipt_targets) if target not in selected
    )
    plugin, target_plugins = _apply_opencode_scope(
        env,
        scope,
        Path(receipt_opencode_plugin_config(prior) or opencode_global_config_path()),
        env.data_dir.parent / "opencode-plugin",
        env.data_dir.parent,
        selected,
        receipt_only,
        hook_bin,
        prior=prior,
        plan=plugin_plan,
    )
    return {
        "codex": {**codex_hooks, "required": bool(args.with_codex)},
        "claude": {**claude_hooks, "required": bool(args.with_claude)},
        "opencode_plugin": {**plugin, "required": True},
        "opencode_target_plugins": target_plugins,
    }


def _apply_opencode_scope(
    env: _Environment,
    scope: str | None,
    global_config: Path,
    canonical_dir: Path,
    span_root: Path,
    selected: tuple[Path, ...],
    receipt_only: tuple[Path, ...],
    hook_bin: str,
    *,
    prior: dict[str, object] | None = None,
    plan: dict[str, object] | None = None,
) -> tuple[dict[str, object], dict[str, object]]:
    """Apply exactly the selected scope; never act outside it."""
    if scope == "global":
        return _apply_global_scope(
            env,
            global_config,
            canonical_dir,
            span_root,
            selected,
            receipt_only,
            hook_bin,
            prior=prior,
            plan=plan,
        )
    return _apply_user_managed_scope(
        env,
        scope,
        global_config,
        canonical_dir,
        span_root,
        selected,
        receipt_only,
        prior=prior,
        plan=plan,
    )


def _apply_global_scope(
    env: _Environment,
    global_config: Path,
    canonical_dir: Path,
    span_root: Path,
    selected: tuple[Path, ...],
    receipt_only: tuple[Path, ...],
    hook_bin: str,
    *,
    prior: dict[str, object] | None = None,
    plan: dict[str, object] | None = None,
) -> tuple[dict[str, object], dict[str, object]]:
    """Deploy the canonical global plugin and report target conflicts."""
    selected_targets, selected_unreadable = inspect_target_opencode_plugins(selected)
    receipt_targets, receipt_unreadable = inspect_target_opencode_plugins(receipt_only)
    conflicts: list[dict[str, str]] = []
    for target, entries in selected_targets.items():
        conflicts.extend(
            {
                "path": item["path"],
                "target": target,
                "reason": "target-local Span plugin conflicts with global scope",
                "manual_action": (
                    f"remove or manage {item['path']} manually before rerunning"
                ),
            }
            for item in entries
        )
    for target, entries in receipt_targets.items():
        conflicts.extend(
            {
                "path": item["path"],
                "reason": "receipt target was not selected with --repo",
                "manual_action": (
                    f"span-install --repo {target} --opencode-plugin-scope global"
                ),
            }
            for item in entries
        )
    unreadable = [*selected_unreadable, *receipt_unreadable]
    if unreadable:
        status = "unreadable"
    elif conflicts:
        status = "conflict"
    else:
        status = "wired"
    plugin = (
        {"status": status}
        if status != "wired"
        else deploy_opencode_plugin(
            opencode_plugin_path(env.span_repo),
            canonical_dir,
            global_config,
            hook_bin,
            env.data_dir,
            dry_run=env.dry,
            span_root=span_root,
            prior=prior,
            plan=plan,
            recovering=pending_effects(prior or {}) is not None,
        )
    )
    plugin.update(
        {
            "scope": "global",
            "status": status,
            "conflicts": conflicts,
            "unreadable": unreadable,
        }
    )
    return plugin, {
        "status": (
            "unreadable" if unreadable else ("conflict" if conflicts else "wired")
        ),
        "selected": {
            "targets": selected_targets,
            "unreadable": selected_unreadable,
        },
        "receipt_only": {
            "targets": receipt_targets,
            "unreadable": receipt_unreadable,
        },
    }


def _apply_user_managed_scope(
    env: _Environment,
    scope: str | None,
    global_config: Path,
    canonical_dir: Path,
    span_root: Path,
    selected: tuple[Path, ...],
    receipt_only: tuple[Path, ...],
    *,
    prior: dict[str, object] | None = None,
    plan: dict[str, object] | None = None,
) -> tuple[dict[str, object], dict[str, object]]:
    """Remove Span's global registration; report user-managed copies only."""
    plugin = remove_opencode_plugin(
        global_config,
        canonical_dir,
        dry_run=env.dry,
        span_root=span_root,
        data_dir=env.data_dir,
        prior=prior,
        plan=plan,
        recovering=pending_effects(prior or {}) is not None,
    )
    selected_targets, selected_unreadable = inspect_target_opencode_plugins(selected)
    receipt_targets, receipt_unreadable = inspect_target_opencode_plugins(receipt_only)
    source = opencode_plugin_path(env.span_repo)
    expected_hash = _sha256_file(source) if source.is_file() else None
    copies = []
    for path in plugin.get("user_managed", []):
        plugin_file = _span_plugin_file(path)
        digest = _sha256_file(plugin_file) if plugin_file is not None else None
        copies.append(
            {
                "path": path,
                "sha256": digest,
                "matches_installed": (
                    None
                    if expected_hash is None or digest is None
                    else digest == expected_hash
                ),
            }
        )
    for target, entries in (
        *selected_targets.items(),
        *receipt_targets.items(),
    ):
        copies.extend(
            {
                "target": target,
                "path": item["path"],
                "sha256": item["sha256"],
                "matches_installed": (
                    None if expected_hash is None else item["sha256"] == expected_hash
                ),
            }
            for item in entries
        )
    unreadable = [*selected_unreadable, *receipt_unreadable]
    if unreadable:
        status = "unreadable"
    elif len(copies) > 1:
        status = "conflict"
    elif len(copies) == 1:
        status = "external"
    else:
        status = "absent" if scope == "local" else "disabled"
    plugin.update(
        {
            "scope": scope,
            "status": status,
            "user_managed": copies,
            "conflicts": copies if len(copies) > 1 else [],
            "unreadable": unreadable,
        }
    )
    return plugin, {
        "status": status,
        "selected": {
            "targets": selected_targets,
            "unreadable": selected_unreadable,
        },
        "receipt_only": {
            "targets": receipt_targets,
            "unreadable": receipt_unreadable,
        },
    }


def _build_receipt(
    env: _Environment,
    state: _RuntimeState,
    host_registration: dict[str, object],
    report: dict[str, object],
) -> dict[str, object]:
    return {
        "install_version": INSTALL_VERSION,
        "span_repo": str(env.span_repo),
        "span_rev": git_rev(env.span_repo) if not env.dry else "dry-run",
        "venv_dir": str(env.venv_dir),
        "bin_dir": str(env.bin_dir),
        "data_dir": str(env.data_dir),
        "repos": [str(target) for target in env.targets],
        "verify": report,
        "host_registration": host_registration,
        "data_backup": state.data_backup,
        "preflight_facts": state.preflight,
        # Deterministic installer performs no host exchange (A1 only).
        "a2": "not_run",
        "installed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }


def _mutating_invocation(env: _Environment) -> bool:
    """Classify administrative operations before acquiring ownership."""
    args = env.args
    if env.dry:
        return False
    if any(
        (
            args.retire_legacy_index,
            args.reap_expired,
            args.backup,
            args.backup_repository is not None,
            args.load_repository_backup is not None,
            args.reap_repository_backups is not None,
            args.restore_backup is not None,
            args.reap_backups is not None,
            args.uninstall,
            args.purge is not None,
            args.transition_phase in ("apply", "rollback"),
        )
    ):
        return True
    return not any(
        (
            args.list_orphans,
            args.verify_repository_backup is not None,
            args.verify_backup is not None,
            args.transition_phase in ("inspect", "verify"),
            args.verify_only,
            args.snapshot_census is not None,
            args.compare_census is not None,
        )
    )


def _execute(env: _Environment) -> None:
    args = env.args
    if args.retire_legacy_index:
        _run_one_shot(env, {})
        return
    prior_receipt = read_receipt(env.data_dir)
    prior = prior_receipt or {}
    mappings = args.functional_pyramid_classification_file
    if PENDING_EFFECTS in prior and (
        mappings
        or (
            _mutating_invocation(env)
            and any(
                (
                    args.backup,
                    args.backup_repository is not None,
                    args.load_repository_backup is not None,
                    args.reap_repository_backups is not None,
                    args.restore_backup is not None,
                    args.reap_backups is not None,
                    args.reap_expired,
                    args.uninstall,
                    args.purge is not None,
                    args.transition_phase in ("apply", "rollback"),
                )
            )
        )
    ):
        raise SystemExit(
            "Incomplete installation effects; resume the original installation "
            "before another administrative mutation."
        )
    if (
        governed.PENDING in prior
        and _mutating_invocation(env)
        and not mappings
        and args.restore_backup is None
    ):
        raise SystemExit(
            "incomplete governed initialization; resume the same classification input or explicitly restore a verified backup"
        )
    if _run_one_shot(env, prior):
        return
    scope, selection = _resolve_opencode_install_selection(args, prior_receipt)
    opencode_plan = _prepare_opencode_install_registration(env, selection, prior)
    hook_plans = _prepare_host_hooks(env, prior)
    native_plans = _prepare_native_registrations(env, prior)
    plugin_plan = _prepare_opencode_plugin_effect(env, scope, prior)
    pending = None
    effects: dict[str, object] = {
        "opencode_selection": {"scope": scope, "mcp_config": selection[1]},
        "opencode_registration": opencode_plan,
        "host_hooks": hook_plans,
        "native_registrations": native_plans,
        "opencode_plugin": plugin_plan,
    }
    artifacts: dict[tuple[str, str], bytes] = {}
    if mappings:
        try:
            pending, artifacts = governed.prepare(
                env.data_dir, env.targets, mappings, args.authority_bindings_file, prior
            )
            pending.update(effects)
            effects = pending
        except (OSError, ValueError, KeyError) as exc:
            raise administrative_failure(
                exc,
                action="Governed initialization cannot proceed; check the selected repositories and supplied classification. If installation was interrupted, resume the original request or restore its verified backup.",
            ) from None
    elif governed.PENDING in prior:
        print("incomplete governed initialization; observation only")
    try:
        state = _provision_runtime(env, prior, pending, artifacts, effects)
    except (OSError, ValueError, KeyError) as exc:
        raise administrative_failure(
            exc,
            action="Installation could not complete; verify the current installation and follow the reported recovery action.",
        ) from None
    host_registration = _register_hosts(
        env,
        scope,
        selection,
        prior,
        opencode_plan,
        hook_plans,
        native_plans,
        state.skill_plan,
        plugin_plan,
    )
    prior_hosts = prior.get("host_registration", {})
    prior_agents = (
        prior_hosts.get("agents", {}) if isinstance(prior_hosts, dict) else {}
    )
    host_registration["agents"] = {
        **{
            path: {**entry, "required": False}
            for path, entry in (
                prior_agents.items() if isinstance(prior_agents, dict) else ()
            )
            if isinstance(entry, dict)
        },
        **{
            path: {**entry, "required": True}
            for path, entry in state.agents.items()
            if isinstance(entry, dict)
        },
    }
    _complete_installation(env, prior, pending, state, host_registration)


def _complete_installation(
    env: _Environment,
    prior: dict[str, object],
    pending: dict[str, object] | None,
    state: _RuntimeState,
    host_registration: dict[str, object],
) -> None:
    report = verify_installation(
        state.venv_python,
        env.data_dir,
        env.targets,
        env.dry,
        strict=pending is not None,
        pending_setup=not env.dry,
    )
    if not env.dry:
        identity = report.get("build_identity")
        expected = state.expected_identity
        if (
            expected is None
            or requested_build_identity(env.span_repo) != expected
            or not isinstance(identity, dict)
            or any(identity.get(key) != value for key, value in expected.items())
        ):
            raise SystemExit(
                "The requested Span build changed or could not be verified. Reinstall the intended revision."
            )
    integration_ok = True
    if not env.dry:
        integration = verify_integration_effects(
            host_registration,
            env.data_dir,
            env.bin_dir,
            env.targets,
            venv_python=state.venv_python,
        )
        integration_ok = integration["acceptance_ok"] is True
        if not integration_ok:
            for issue in _typing.cast(list[str], integration["issues"]):
                print(issue)
            raise SystemExit(
                "Required integration is incomplete; retained setup decisions "
                "remain recoverable. Resolve the reported effects and resume "
                "the original installation."
            )
    receipt = _build_receipt(env, state, host_registration, report)
    # Retain pre-existing ownership evidence until authorized legacy retirement.
    if "structural_indexer" in prior:
        receipt["structural_indexer"] = prior["structural_indexer"]
    if not env.dry:
        governed.finalize(receipt, prior, pending)
        from span.shell.install_verify import project_final_receipt

        project_final_receipt(env.data_dir, report, receipt, strict=pending is not None)
        report["acceptance_ok"] = report.get("acceptance_ok") is True and integration_ok
        if report["acceptance_ok"] is not True:
            raise SystemExit(
                "Installation incomplete; verify the runtime and repository state, "
                "then resume the original installation."
            )
    # Retain the accepted build and completion fact, not a stale readiness census.
    receipt["verify"] = {
        key: report[key] for key in ("build_identity", "acceptance_ok") if key in report
    }
    write_receipt(env.data_dir, receipt, dry_run=env.dry)
    print("install plan only." if env.dry else "install complete.")


def main(argv=None):
    env = _environment(parse_args(argv))
    if not _mutating_invocation(env):
        _execute(env)
        return
    from span.shell.sqlite_ownership import StoreHeldError, store_use_ownership

    try:
        with administrative_ownership(env.data_dir):
            if env.args.retire_legacy_index:
                with store_use_ownership(env.data_dir, exclusive=True):
                    _execute(env)
            elif env.args.restore_backup is not None or env.args.transition_phase in (
                "apply",
                "rollback",
            ):
                _execute(env)
            else:
                with store_use_ownership(env.data_dir):
                    _execute(env)
    except StoreHeldError as exc:
        raise administrative_failure(
            exc,
            action="Installation ownership is unavailable; stop other Span installation, recovery or runtime processes and retry.",
        ) from None
