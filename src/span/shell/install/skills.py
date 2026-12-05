"""Skill and AGENTS.md deployment (stdlib only)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
from pathlib import Path

from span.shell.install.constants import (
    AGENTS_END,
    AGENTS_START,
)
from span.shell.install.paths import (
    agents_snippet_path,
    canonical_skills_dir,
    distribution_version,
    git_rev,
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
    from span.shell.install.receipt import pending_effects

    block = _guidance_block(span_repo)
    plan: dict[str, dict[str, object]] = {}
    saved = None if pending is None else pending.get("agents")
    if pending_effects(prior) is not None and not isinstance(saved, dict):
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
        observed = _guidance_bytes(path)
        if _guidance_digest(observed) != expected:
            raise SystemExit(f"guidance verification failed: {path}")
        result: dict[str, object] = {
            "status": status,
            "path": str(path),
            "guidance_digest": _guidance_digest(desired.rstrip(b"\n")),
        }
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


def _skill_roots(
    *, codex: bool = True, claude: bool = True, opencode: bool = True
) -> tuple[Path, ...]:
    from span.shell.install.hosts import _codex_home, opencode_global_config_path

    roots = [opencode_global_config_path().parent] if opencode else []
    if codex:
        roots.append(_codex_home())
    if claude:
        roots.append(Path(os.path.expanduser("~")) / ".claude")
    return tuple(root.absolute() / "skills" for root in roots)


def _skill_inventory(path: Path) -> dict[str, str] | None:
    """Fingerprint exact relative directory/file identities without following links."""
    if path.resolve() != path:
        raise SystemExit(f"skill ownership conflict: {path}")
    if not path.exists():
        return None
    if not path.is_dir():
        raise SystemExit(f"skill ownership conflict: {path}")
    inventory: dict[str, str] = {}
    for child in sorted(path.rglob("*")):
        key = child.relative_to(path).as_posix()
        if child.is_symlink():
            raise SystemExit(f"skill ownership conflict: {child}")
        if child.is_dir():
            inventory[key] = "directory"
        elif child.is_file():
            inventory[key] = hashlib.sha256(child.read_bytes()).hexdigest()
        else:
            raise SystemExit(f"skill ownership conflict: {child}")
    return inventory


def _skill_digest(inventory: dict[str, str] | None) -> str | None:
    if inventory is None:
        return None
    return hashlib.sha256(json.dumps(inventory, sort_keys=True).encode()).hexdigest()


def _skill_origin(span_repo: Path, data_dir: Path, name: str) -> bytes:
    mode = install_mode(span_repo)
    try:
        revision = git_rev(span_repo)
    except OSError:
        revision = "unknown"
    return (
        json.dumps(
            {
                "skill": name,
                "install_mode": mode,
                "span_repo": str(span_repo) if mode == "checkout" else None,
                "distribution_version": (
                    distribution_version() if mode == "distribution" else None
                ),
                "span_rev": revision,
                "data_dir": str(data_dir),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n"
    ).encode()


def _skill_desired(span_repo: Path, data_dir: Path, name: str) -> tuple[str, bytes]:
    source = canonical_skills_dir(span_repo) / name
    inventory = _skill_inventory(source.absolute())
    if inventory is None or ".span-origin.json" in inventory:
        raise SystemExit(f"invalid canonical skill: {source}")
    marker = _skill_origin(span_repo, data_dir, name)
    inventory[".span-origin.json"] = hashlib.sha256(marker).hexdigest()
    digest = _skill_digest(inventory)
    assert digest is not None
    return digest, marker


def receipt_skills(prior: dict[str, object]) -> dict[str, object]:
    hosts = prior.get("host_registration")
    entries = hosts.get("skills") if isinstance(hosts, dict) else None
    return dict(entries) if isinstance(entries, dict) else {}


def _owned_skill(prior: dict[str, object], path: Path, data_dir: Path) -> str | None:
    entry = receipt_skills(prior).get(str(path))
    if not isinstance(entry, dict):
        return None
    digest = entry.get("owned_digest")
    if entry.get("data_dir") == str(data_dir) and isinstance(digest, str):
        return digest
    return None


def prepare_skills(
    span_repo: Path,
    data_dir: Path,
    prior: dict[str, object],
    *,
    codex: bool,
    claude: bool,
    opencode: bool = False,
    saved: dict[str, dict[str, object]] | None = None,
) -> dict[str, dict[str, object]]:
    """Preflight every selected effect; a product marker is not ownership."""
    span_repo = span_repo.absolute()
    data_dir = data_dir.resolve()
    opencode_root = _skill_roots(codex=False, claude=False)[0]
    detected = (
        opencode_root.parent.is_dir()
        if saved is None
        else any(Path(key).parent == opencode_root for key in saved)
    )
    roots = _skill_roots(codex=codex, claude=claude, opencode=opencode or detected)
    source = canonical_skills_dir(span_repo)
    if not source.is_dir():
        raise SystemExit(f"canonical skill directory unavailable: {source}")
    names = sorted(p.name for p in source.iterdir() if p.is_dir())
    digests = {name: _skill_desired(span_repo, data_dir, name)[0] for name in names}
    desired = {
        str(root / name): digest
        for root in roots
        for name, digest in digests.items()
    }
    stale = {
        key
        for key in receipt_skills(prior)
        if Path(key).parent in roots
        and key not in desired
        and _owned_skill(prior, Path(key), data_dir) is not None
    }
    plan: dict[str, dict[str, object]] = {}
    for key in sorted(set(desired) | stale):
        path = Path(key)
        actual = _skill_digest(_skill_inventory(path))
        owned = _owned_skill(prior, path, data_dir)
        target = desired.get(key)
        if saved is not None:
            entry = saved.get(key)
            if (
                not isinstance(entry, dict)
                or set(entry) != {"before", "digest", "owned"}
                or entry["digest"] != target
                or type(entry["owned"]) is not bool
                or (entry["owned"] and entry["before"] not in (None, owned))
                or (not entry["owned"] and actual != target)
                or actual not in (entry["before"], target, None)
            ):
                raise SystemExit(f"skill recovery conflict: {path}")
            plan[key] = entry
            continue
        if actual is not None and actual != target and actual != owned:
            raise SystemExit(f"skill ownership conflict: {path}")
        plan[key] = {
            "before": actual,
            "digest": target,
            "owned": actual is None or actual == owned,
        }
    if saved is not None and saved != plan:
        raise SystemExit("skill recovery conflict: selected effects changed")
    return plan


def deploy_skills(
    span_repo,
    dry_run=False,
    *,
    data_dir: Path,
    plan: dict[str, dict[str, object]],
    recovering: bool = False,
) -> dict[str, object]:
    """Publish only preflighted skill effects, without merging foreign bytes."""
    if dry_run:
        return {}
    span_repo = Path(span_repo).absolute()
    data_dir = data_dir.resolve()
    results: dict[str, object] = {}
    for key, effect in plan.items():
        path = Path(key)
        current = _skill_digest(_skill_inventory(path))
        target = effect["digest"]
        if current != effect["before"] and not (
            recovering and effect["owned"] and current in (target, None)
        ):
            raise SystemExit(f"skill changed after preflight: {path}")
        if current != target:
            if not effect["owned"]:
                raise SystemExit(f"skill ownership conflict: {path}")
            if target is None:
                shutil.rmtree(path)
                continue
            expected, marker = _skill_desired(span_repo, data_dir, path.name)
            if expected != target:
                raise SystemExit(f"canonical skill changed: {path.name}")
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=path.parent) as temp:
                staged = Path(temp) / path.name
                shutil.copytree(canonical_skills_dir(span_repo) / path.name, staged)
                (staged / ".span-origin.json").write_bytes(marker)
                if (
                    _skill_digest(_skill_inventory(staged)) != target
                    or _skill_digest(_skill_inventory(path)) != current
                ):
                    raise SystemExit(f"skill changed during staging: {path}")
                if current is not None:
                    shutil.rmtree(path)
                staged.rename(path)
        if target is not None:
            if _skill_digest(_skill_inventory(path)) != target:
                raise SystemExit(f"skill verification failed: {path}")
            results[key] = {
                "status": "converged" if current == target else "wired",
                "data_dir": str(data_dir),
                ("owned_digest" if effect["owned"] else "digest"): target,
            }
    return results


def inspect_guidance_identity(root: str, effect: dict[str, object]) -> bool:
    path = effect.get("path")
    expected = effect.get("guidance_digest")
    if path != str(Path(root) / "AGENTS.md") or not isinstance(expected, str):
        return False
    try:
        content = _guidance_bytes(Path(root) / "AGENTS.md")
    except (OSError, SystemExit):
        return False
    if content is None:
        return False
    start, end = AGENTS_START.encode(), AGENTS_END.encode()
    if content.count(start) != 1 or content.count(end) != 1:
        return False
    first = content.index(start)
    last = content.index(end)
    if last < first:
        return False
    return _guidance_digest(content[first : last + len(end)]) == expected


def inspect_skill_identity(path: str, effect: dict[str, object]) -> bool:
    digest = effect.get("owned_digest", effect.get("digest"))
    if not isinstance(digest, str):
        return False
    try:
        return _skill_digest(_skill_inventory(Path(path))) == digest
    except (OSError, SystemExit):
        return False


def check_skills(dry_run=False):
    """Doctor helper: report deployed skills and origin drift."""
    for dest_root in _skill_roots():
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


def prepare_skill_removal(data_dir: Path, prior: dict[str, object]) -> dict[str, str]:
    """Prove the complete removal set before any host-side mutation."""
    data_dir = data_dir.resolve()
    plan: dict[str, str] = {}
    for key in receipt_skills(prior):
        path = Path(key)
        owned = _owned_skill(prior, path, data_dir)
        if owned is None:
            continue
        if path.parent not in _skill_roots():
            raise SystemExit(f"skill removal scope changed: {path}")
        current = _skill_digest(_skill_inventory(path))
        if current is None:
            continue
        if current != owned:
            raise SystemExit(f"skill ownership conflict: {path}")
        plan[key] = owned
    return plan


def remove_deployed_skills(
    dry_run=False, *, plan: dict[str, str] | None = None
) -> dict[str, object]:
    """Remove only exact receipt-proven artifacts; preserve host directories."""
    removed: list[str] = []
    for key, digest in (plan or {}).items():
        path = Path(key)
        if _skill_digest(_skill_inventory(path)) != digest:
            raise SystemExit(f"skill changed before removal: {path}")
        if not dry_run:
            shutil.rmtree(path)
        removed.append(key)
    return {"status": "removed" if removed else "absent", "removed": removed}
