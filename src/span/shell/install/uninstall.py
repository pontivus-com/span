"""Uninstall, purge, and orphan reporting (stdlib only)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from span.shell.install.hosts import (
    prepare_hook_removal,
    prepare_native_removal,
    prepare_opencode_plugin,
    receipt_opencode_mcp_config,
    receipt_opencode_owned_command,
    receipt_opencode_plugin_config,
    receipt_opencode_scope,
    remove_claude_hooks,
    remove_claude_registration,
    remove_codex_hooks,
    remove_codex_registration,
    remove_opencode_plugin,
    remove_opencode_registration,
    validate_opencode_registration_removal,
)
from span.shell.install.receipt import (
    durable_unlink,
    read_receipt,
    write_receipt,
)
from span.shell.install.skills import (
    prepare_agents_removal,
    prepare_skill_removal,
    remove_agents_block,
    remove_deployed_skills,
)


def uninstall(data_dir, targets, opencode_config, dry_run=False):
    """Reverse every host-side write install performs.

    Remove only proved owned integration effects. Preserve repository stores,
    structural indexes and required participation/retirement custody.
    Each step tolerates an already-absent owned artifact.
    """
    receipt = read_receipt(data_dir) or {}
    registered = [Path(repo) for repo in receipt.get("repos", [])]
    from span.shell.install import governed
    from span.shell.install.receipt import pending_effects

    if pending_effects(receipt) is not None:
        if governed.PENDING in receipt:
            raise SystemExit(
                "Incomplete governed initialization; resume or restore the verified backup "
                "before uninstall."
            )
        raise SystemExit(
            "Incomplete installation; resume the pending setup before uninstall."
        )
    registration = receipt.get("host_registration", {})
    agents = registration.get("agents", {}) if isinstance(registration, dict) else {}
    retained = (
        [
            Path(target)
            for target, entry in agents.items()
            if isinstance(entry, dict) and entry.get("owned_digest")
        ]
        if isinstance(agents, dict)
        else []
    )
    effective_targets = tuple(
        dict.fromkeys(
            Path(target).resolve() for target in (*targets, *registered, *retained)
        )
    )
    protected, guidance_plan = _prepare_guidance_removal(
        Path(data_dir), effective_targets, receipt
    )
    mcp_config = receipt_opencode_mcp_config(receipt)
    owned_command = receipt_opencode_owned_command(receipt, Path(data_dir))
    if opencode_config is not None and (
        mcp_config is None or Path(opencode_config).absolute() != Path(mcp_config)
    ):
        raise SystemExit("OpenCode removal path differs from retained installation")
    if owned_command is not None and mcp_config is not None and not dry_run:
        validate_opencode_registration_removal(mcp_config, owned_command=owned_command)
    plugin_config = receipt_opencode_plugin_config(receipt)
    hook_plans = (
        {
            host: prepare_hook_removal(host, Path(data_dir), receipt)
            for host in ("codex", "claude")
        }
        if not dry_run
        else {}
    )
    native_plans = (
        {
            host: prepare_native_removal(host, Path(data_dir), receipt)
            for host in ("codex", "claude")
        }
        if not dry_run
        else {}
    )
    skill_plan = prepare_skill_removal(Path(data_dir), receipt)
    plugin_plan = (
        prepare_opencode_plugin(
            None,
            Path(data_dir).parent / "opencode-plugin",
            Path(plugin_config),
            "",
            Path(data_dir),
            receipt,
        )
        if plugin_config is not None and not dry_run
        else None
    )
    report = {
        "opencode": (
            remove_opencode_registration(
                mcp_config, dry_run=dry_run, owned_command=owned_command
            )
            if mcp_config is not None
            else {"status": "absent", "reason": "no opencode config known"}
        ),
        "opencode_plugin": (
            remove_opencode_plugin(
                plugin_config,
                Path(data_dir).parent / "opencode-plugin",
                dry_run=dry_run,
                span_root=Path(data_dir).parent,
                data_dir=data_dir,
                prior=receipt,
                plan=plugin_plan,
            )
            if plugin_config is not None
            else {"status": "absent", "reason": "no opencode config known"}
        ),
        "codex": remove_codex_registration(
            dry_run=dry_run,
            data_dir=data_dir,
            prior=receipt,
            plan=native_plans.get("codex"),
        ),
        "claude": remove_claude_registration(
            dry_run=dry_run,
            data_dir=data_dir,
            prior=receipt,
            plan=native_plans.get("claude"),
        ),
        "hooks": {
            "codex": remove_codex_hooks(
                dry_run=dry_run,
                data_dir=data_dir,
                prior=receipt,
                plan=hook_plans.get("codex"),
            ),
            "claude": remove_claude_hooks(
                dry_run=dry_run,
                data_dir=data_dir,
                prior=receipt,
                plan=hook_plans.get("claude"),
            ),
        },
        "skills": remove_deployed_skills(dry_run=dry_run, plan=skill_plan),
        "agents": {
            str(target): remove_agents_block(
                target,
                dry_run=dry_run,
                protected=protected,
                prior=receipt,
                plan=guidance_plan[str(target)],
            )
            for target in effective_targets
        },
    }
    report["receipt"] = _finish_uninstall_receipt(Path(data_dir), receipt, dry_run)
    print("uninstall plan only." if dry_run else "uninstall complete.")
    return report


def _prepare_guidance_removal(
    data_dir: Path, targets: tuple[Path, ...], receipt: dict[str, object]
) -> tuple[frozenset[Path], dict[str, dict[str, object]]]:
    """Resolve all guidance ownership and removal decisions before host writes."""
    from span.shell.install import governed

    try:
        protected = governed.guidance_protected_paths(data_dir, targets, receipt)
        plan = {
            str(target): prepare_agents_removal(
                target, protected=protected, prior=receipt
            )
            for target in targets
        }
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(
            "guidance ownership unavailable; verify installation first"
        ) from exc
    return protected, plan


def _finish_uninstall_receipt(
    data_dir: Path, receipt: dict[str, object], dry_run: bool
) -> dict[str, object]:
    from span.shell.install import governed

    receipt_path = data_dir / "install.json"
    if not receipt_path.is_file():
        return {"status": "absent"}
    from span.shell.install.receipt import retained_input_facts

    ordinary_provenance = bool(retained_input_facts(receipt.get("preflight_facts")))
    if (
        governed.ACCEPTED in receipt
        or "structural_indexer" in receipt
        or ordinary_provenance
    ):
        # Removal completed: retain configuration selection, not ownership of
        # artifacts that may subsequently be recreated by another operator.
        selection: dict[str, object] = {}
        config = receipt_opencode_mcp_config(receipt)
        if config is not None:
            selection["opencode"] = {"config": config}
        scope = receipt_opencode_scope(receipt)
        config = receipt_opencode_plugin_config(receipt)
        if config is not None or scope is not None:
            selection["hooks"] = {
                "opencode_plugin": {"scope": scope, "config": config}
            }
        if not dry_run and receipt.get("host_registration") != selection:
            write_receipt(data_dir, {**receipt, "host_registration": selection})
        print(f"preserve required custody: {receipt_path}")
        return {
            "status": "preserved",
            "path": str(receipt_path),
            "reason": "participation, input provenance or provider-retirement custody",
        }
    print(f"+ remove receipt: {receipt_path}")
    if not dry_run:
        durable_unlink(receipt_path)
    return {
        "status": "planned" if dry_run else "removed",
        "path": str(receipt_path),
    }


def _valid_repository_id(repository_id):
    """One directory name: no separators, no traversal."""
    if not repository_id or repository_id in (".", ".."):
        return False
    if "/" in repository_id or "\\" in repository_id:
        return False
    if os.sep in repository_id or (
        os.altsep is not None and os.altsep in repository_id
    ):
        return False
    return True


def purge_repository(data_dir, repository_id, dry_run=False):
    """Remove exactly one repository ID's store and structural index.

    Explicit ID only. Nothing else in the data directory is touched, and
    an already-absent artifact is not an error.
    """
    if not _valid_repository_id(repository_id):
        raise SystemExit(
            f"invalid repository id {repository_id!r}: one directory name, "
            "no separators"
        )
    data = Path(data_dir)
    candidates = [
        data / f"{repository_id}.db",
        data / f"{repository_id}.db-wal",
        data / f"{repository_id}.db-shm",
        data / f"{repository_id}.db-journal",
    ]
    index_dir = data / "structural" / repository_id
    removed = []
    for candidate in candidates:
        if not candidate.is_file():
            continue
        print(f"+ purge {candidate}")
        if not dry_run:
            candidate.unlink()
        removed.append(str(candidate))
    if index_dir.is_dir():
        print(f"+ purge {index_dir}")
        if not dry_run:
            shutil.rmtree(index_dir)
        removed.append(str(index_dir))
    print(
        f"purge {repository_id}: {len(removed)} artifact(s) removed."
        if removed
        else f"purge {repository_id}: nothing to remove."
    )
    return {"repository_id": repository_id, "removed": removed}


def _present_repository_ids(data_dir):
    data = Path(data_dir)
    ids = {path.stem for path in data.glob("*.db")}
    structural = data / "structural"
    if structural.is_dir():
        ids |= {path.name for path in structural.iterdir() if path.is_dir()}
    return ids


def list_orphans(data_dir):
    """Report IDs on disk that the receipt does not name. Deletes nothing.

    A repository can be registered through ``--repo`` alone, so absence
    from a receipt is evidence of an unreceipted ID, not proof that the
    data is unused.
    """
    receipt = read_receipt(data_dir)
    registered = (
        {Path(repo).name for repo in receipt.get("repos", [])}
        if receipt is not None
        else set()
    )
    present = sorted(_present_repository_ids(data_dir))
    orphans = sorted(set(present) - registered)
    print(
        f"orphans: {len(orphans)} of {len(present)} id(s) are absent from "
        "the receipt (report only; no deletion)."
    )
    for orphan in orphans:
        print(f"  {orphan}")
    if receipt is None:
        print("no receipt found; every id is unreceipted, not necessarily unused.")
    return {
        "present": present,
        "registered": sorted(registered),
        "orphans": orphans,
        "receipt_present": receipt is not None,
    }
