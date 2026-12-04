"""Skill and AGENTS.md deployment (stdlib only)."""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from span.shell.install.constants import (
    AGENTS_END,
    AGENTS_START,
)
from span.shell.install.paths import (
    agents_snippet_path,
    canonical_skills_dir,
    distribution_version,
    install_mode,
)


def _guidance_digest(content: bytes | None) -> str | None:
    return None if content is None else hashlib.sha256(content).hexdigest()


def _guidance_bytes(path: Path) -> bytes | None:
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise SystemExit(f"guidance ownership conflict: {path} is not a regular file")
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _guidance_block(span_repo) -> bytes:
    src = agents_snippet_path(span_repo)
    snippet = src.read_bytes().rstrip(b"\n") + b"\n"
    if b"## Span lifecycle" not in snippet:
        raise SystemExit(f"agents snippet source malformed: {src}")
    return AGENTS_START.encode() + b"\n" + snippet + AGENTS_END.encode()


def _guidance_matches(existing: bytes, block: bytes) -> bool:
    return (
        existing.count(AGENTS_START.encode()) == 1
        and existing.count(AGENTS_END.encode()) == 1
        and block in existing
    )


def _owned_guidance_digest(receipt: dict[str, object], path: Path) -> object:
    registration = receipt.get("host_registration")
    agents = registration.get("agents") if isinstance(registration, dict) else None
    entry = agents.get(str(path.parent)) if isinstance(agents, dict) else None
    if isinstance(entry, dict) and entry.get("path") == str(path):
        return entry.get("owned_digest")
    return None


def prepare_agents_rules(
    span_repo,
    targets,
    protected: frozenset[Path],
    prior: dict[str, object],
    pending: dict[str, object] | None = None,
) -> dict[str, dict[str, object]]:
    """Preflight guidance bytes and selected-installation ownership (FD-88A)."""
    from span.shell.install import governed

    block = _guidance_block(span_repo)
    plan: dict[str, dict[str, object]] = {}
    saved = None if pending is None else pending.get("agents")
    if governed.PENDING in prior and not isinstance(saved, dict):
        raise SystemExit(
            "guidance recovery conflict: missing original ownership decision"
        )
    for target in targets:
        path = Path(target) / "AGENTS.md"
        existing = _guidance_bytes(path)
        actual = _guidance_digest(existing)
        canonical = path in protected
        owned = (
            actual is not None
            and actual == _owned_guidance_digest(prior, path)
            and not canonical
        )
        if isinstance(saved, dict):
            entry = saved.get(str(target))
            if (
                not isinstance(entry, dict)
                or set(entry) != {"path", "before", "digest", "owned"}
                or entry["path"] != str(path)
                or type(entry["owned"]) is not bool
                or not isinstance(entry["digest"], str)
                or actual not in (entry["before"], entry["digest"])
                or (canonical and entry["owned"])
            ):
                raise SystemExit(f"guidance recovery conflict: {path}")
            if entry["owned"]:
                before = entry["before"]
                if before is not None and before != _owned_guidance_digest(prior, path):
                    raise SystemExit(f"guidance recovery ownership conflict: {path}")
                if entry["digest"] != _guidance_digest(block + b"\n"):
                    raise SystemExit(f"guidance recovery build changed: {path}")
            elif (
                actual != entry["digest"]
                or existing is None
                or not _guidance_matches(existing, block)
            ):
                raise SystemExit(f"owner preparation required: {path}")
            plan[str(target)] = entry
            continue
        if existing is not None and _guidance_matches(existing, block):
            desired = existing
        elif canonical or (existing is not None and not owned):
            raise SystemExit(
                f"owner preparation required: {path}; "
                "prepare the published Span lifecycle snippet before retrying"
            )
        else:
            desired = block + b"\n"
            owned = True
        plan[str(target)] = {
            "path": str(path),
            "before": actual,
            "digest": _guidance_digest(desired),
            "owned": owned,
        }
    if saved is not None and saved != plan:
        raise SystemExit("guidance recovery conflict: selected targets changed")
    return plan


def deploy_agents_rules(
    span_repo,
    targets,
    dry_run=False,
    *,
    plan: dict[str, dict[str, object]] | None = None,
    recovering: bool = False,
) -> dict[str, object]:
    """Apply only the preflighted guidance effects; preserve owner-authored bytes."""
    from span.shell.install.receipt import publish_install_bytes

    if dry_run:
        return {
            str(target): {"status": "skipped", "reason": "dry-run"}
            for target in targets
        }
    if plan is None:
        raise SystemExit("guidance ownership preflight required")
    desired = _guidance_block(span_repo) + b"\n"
    results: dict[str, object] = {}
    for target in targets:
        entry = plan[str(target)]
        path = Path(target) / "AGENTS.md"
        if path.parent.resolve() != path.parent or entry["path"] != str(path):
            raise SystemExit(f"guidance target changed after preflight: {path}")
        existing = _guidance_bytes(path)
        actual = _guidance_digest(existing)
        expected = entry["digest"]
        if actual != entry["before"] and not (recovering and actual == expected):
            raise SystemExit(f"guidance changed after preflight: {path}")
        status = "converged"
        if actual != expected:
            if (
                actual != entry["before"]
                or not entry["owned"]
                or _guidance_digest(desired) != expected
            ):
                raise SystemExit(f"guidance changed after preflight: {path}")
            publish_install_bytes(path, desired, replace=existing is not None)
            status = "wired"
        elif (entry["owned"] and _guidance_digest(desired) != expected) or (
            not entry["owned"]
            and (
                existing is None
                or not _guidance_matches(existing, desired.rstrip(b"\n"))
            )
        ):
            raise SystemExit(f"guidance changed after preflight: {path}")
        result: dict[str, object] = {"status": status, "path": str(path)}
        if entry["owned"]:
            result["owned_digest"] = expected
        results[str(target)] = result
    return results


def ensure_agents_rule(span_repo, target, dry_run=False, *, plan=None):
    """Deploy one preflighted target through the shared guidance owner."""
    return deploy_agents_rules(span_repo, (target,), dry_run, plan=plan)[str(target)]


def remove_agents_block(
    target, dry_run=False, *, protected: frozenset[Path] = frozenset(), prior=None
):
    """Remove only a proven, unchanged artifact created by this installation."""
    from span.shell.install.receipt import durable_unlink

    path = Path(target) / "AGENTS.md"
    if path.parent.resolve() != path.parent:
        raise SystemExit(f"guidance target changed before removal: {path}")
    existing = _guidance_bytes(path)
    status = {"path": str(path), "status": "absent"}
    if existing is None:
        return status
    if path in protected:
        return {**status, "status": "preserved", "reason": "canonical guidance"}
    owned = _owned_guidance_digest(prior or {}, path)
    if owned is None:
        return {**status, "status": "preserved", "reason": "unowned guidance"}
    if _guidance_digest(existing) != owned:
        return {**status, "status": "preserved", "reason": "owner-modified guidance"}
    if not dry_run:
        durable_unlink(path)
    return {**status, "status": "removed", "deleted": True}


def _span_owned_skill(path: Path) -> bool:
    """Prove ownership from the current marker before removing a skill."""
    marker = path / ".span-origin.json"
    if not marker.is_file():
        return False
    try:
        record = json.loads(marker.read_text())
    except (OSError, ValueError):
        return False
    if not isinstance(record, dict):
        return False
    if record.get("skill") != path.name:
        return False
    if record.get("install_mode") not in {"checkout", "distribution"}:
        return False
    if not isinstance(record.get("span_rev"), str) or not record["span_rev"]:
        return False
    if record["install_mode"] == "checkout":
        return isinstance(record.get("span_repo"), str) and bool(record["span_repo"])
    return isinstance(record.get("distribution_version"), str) and bool(
        record["distribution_version"]
    )


def deploy_skills(span_repo, dry_run=False, *, codex: bool = True, claude: bool = True):
    """Copy Span skills into enabled, existing host directories.

    Skill directories are copied whole as opaque artifacts; content
    is never parsed or used for decisions here (implementation
    ignores skills as semantic authority). A `.span-origin.json`
    beside each skill records the source rev so doctor can detect
    drift. Nothing is merged into host-owned files.
    """

    skills_dir = canonical_skills_dir(span_repo)
    if not skills_dir.is_dir():
        print(f"no skills directory for {span_repo}; skipping.")
        return []
    names = sorted(p.name for p in skills_dir.iterdir() if p.is_dir())
    if not names:
        print("no skills found; skipping.")
        return []
    home = Path(os.path.expanduser("~"))
    # Readiness is the host's own directory, not the skills subdirectory:
    # a fresh host has no skills directory yet, and skipping there would
    # silently deploy nothing for the host that was just detected. The
    # host root always pre-exists, so this never fabricates a host.
    destinations = [home / ".config" / "opencode"]
    if codex:
        destinations.append(home / ".codex")
    if claude:
        destinations.append(home / ".claude")
    mode = install_mode(span_repo)
    version = distribution_version() if mode == "distribution" else None
    deployed = []
    try:
        rev_proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(span_repo),
            capture_output=True,
            text=True,
        )
        rev = rev_proc.stdout.strip() if rev_proc.returncode == 0 else "unknown"
    except OSError:
        rev = "unknown"
    for host_root in destinations:
        if not host_root.is_dir():
            print(f"host directory absent, skipping: {host_root}")
            continue
        dest_root = host_root / "skills"
        if not dry_run:
            dest_root.mkdir(exist_ok=True)
            for stale in sorted(dest_root.iterdir()):
                if (
                    stale.is_dir()
                    and stale.name not in names
                    and _span_owned_skill(stale)
                ):
                    print(f"- remove stale Span-owned skill {stale}")
                    shutil.rmtree(stale)
        for name in names:
            src = skills_dir / name
            dst_dir = dest_root / name
            print(f"+ deploy skill {name} -> {dst_dir}")
            if dry_run:
                continue
            shutil.copytree(src, dst_dir, dirs_exist_ok=True)
            (dst_dir / ".span-origin.json").write_text(
                json.dumps(
                    {
                        "skill": name,
                        "install_mode": mode,
                        "span_repo": str(span_repo) if mode == "checkout" else None,
                        "distribution_version": version,
                        "span_rev": rev,
                        "installed_at": datetime.datetime.now(
                            datetime.timezone.utc
                        ).isoformat(),
                    },
                    indent=2,
                    sort_keys=True,
                )
                + "\n"
            )
            deployed.append(str(dst_dir))
    return deployed


def check_skills(dry_run=False):
    """Doctor helper: report deployed skills and origin drift."""
    home = Path(os.path.expanduser("~"))
    for dest_root in (
        home / ".config" / "opencode" / "skills",
        home / ".codex" / "skills",
        home / ".claude" / "skills",
    ):
        if not dest_root.is_dir():
            continue
        for skill_dir in sorted(dest_root.iterdir()):
            origin = skill_dir / ".span-origin.json"
            if not origin.exists() or dry_run:
                continue
            try:
                record = json.loads(origin.read_text())
            except ValueError:
                print(f"skills: {skill_dir} has unreadable origin.")
                continue
            source = record.get("span_repo")
            if source is None:
                source = f"span-mcp {record.get('distribution_version')}"
            print(f"skills: {skill_dir} from {source} rev {record.get('span_rev')}")


def remove_deployed_skills(dry_run=False):
    """Remove host skill directories Span deployed, marked by its origin file.

    Only directories carrying Span's own ``.span-origin.json`` marker are
    removed; a user-authored skill of the same name is never touched.
    """
    home = Path(os.path.expanduser("~"))
    removed = []
    for host_root in (
        home / ".config" / "opencode",
        home / ".codex",
        home / ".claude",
    ):
        dest_root = host_root / "skills"
        if not dest_root.is_dir():
            continue
        removed_here = 0
        for candidate in sorted(dest_root.iterdir()):
            if not candidate.is_dir() or not _span_owned_skill(candidate):
                continue
            print(f"+ remove skill {candidate}")
            if not dry_run:
                shutil.rmtree(candidate)
            removed.append(str(candidate))
            removed_here += 1
        if removed_here and not dry_run:
            # Install created this directory when it was absent. Leave a
            # pre-existing one alone, but do not leave an empty artifact.
            try:
                if not any(dest_root.iterdir()):
                    dest_root.rmdir()
            except OSError:
                pass
    return {"status": "removed" if removed else "absent", "removed": removed}
