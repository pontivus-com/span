"""Authority-configuration shape and read-only preflight facts (stdlib only)."""

from __future__ import annotations

import hashlib
import importlib
import json
import sys
import typing as _typing
from pathlib import Path

if _typing.TYPE_CHECKING:
    from span.core import model as m
    from span.ports.evidence import RegisteredRepositoryRoots


def check_prereqs() -> None:
    """Require only the supported Python runtime."""
    if sys.version_info < (3, 12):
        raise SystemExit(
            f"prerequisites missing:\n- python >= 3.12 required, found {sys.version.split()[0]}"
        )


def administrative_failure(exc: BaseException, *, action: str) -> SystemExit:
    """Render the existing typed public rejection; never render raw exceptions."""
    import logging

    logging.getLogger(__name__).debug("Administrative failure: %s", exc, exc_info=True)
    from span.core.rejection import Rejection

    if isinstance(exc, Rejection) and exc.public_cause:
        subject = f"{exc.public_identity}: " if exc.public_identity else ""
        return SystemExit(subject + exc.public_cause)
    return SystemExit(action)


def _json_object_list(path: str | Path, *, label: str) -> list[dict[str, object]]:
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as exc:
        raise administrative_failure(
            exc,
            action=f"Cannot read {label} file {path}; supply a readable JSON list and retry.",
        ) from None
    if not isinstance(data, list):
        raise SystemExit(f"{label} file must hold a JSON list: {path}")
    items: list[dict[str, object]] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            raise SystemExit(
                f"{label} file {path}: {label}[{index}]: expected object, "
                f"got {type(item).__name__}"
            )
        items.append(dict(item))
    return items


def _evidence_refs(
    path: str | Path,
    *,
    dry_run: bool,
) -> tuple[m.EvidenceRef, ...]:
    print(f"+ read authority seeds file: {path}")
    if dry_run:
        return ()
    try:
        from span.core import model as m
    except ImportError:
        raise SystemExit(
            "Cannot validate authority seeds: canonical decoder unavailable; reinstall Span and retry."
        ) from None

    validated: list[m.EvidenceRef] = []
    for index, item in enumerate(_json_object_list(path, label="authority seeds")):
        try:
            validated.append(m.from_canonical(m.EvidenceRef, item))
        except m.CanonicalDecodeError as exc:
            raise administrative_failure(
                exc,
                action=f"authority seeds file {path}: authority seeds[{index}]: invalid entry; correct the supplied authority seed and retry.",
            ) from None
    return tuple(validated)


def _authority_bindings(
    path: str | Path,
    *,
    dry_run: bool,
) -> tuple[m.AuthorityBinding, ...]:
    print(f"+ read authority bindings file: {path}")
    if dry_run:
        return ()
    try:
        from span.core import model as m
    except ImportError:
        raise SystemExit(
            "Cannot validate authority bindings: canonical decoder unavailable; reinstall Span and retry."
        ) from None

    validated: list[m.AuthorityBinding] = []
    for index, item in enumerate(_json_object_list(path, label="authority bindings")):
        try:
            validated.append(m.from_canonical(m.AuthorityBinding, item))
        except m.CanonicalDecodeError as exc:
            raise administrative_failure(
                exc,
                action=f"authority bindings file {path}: authority bindings[{index}]: invalid entry; correct the supplied authority binding and retry.",
            ) from None
    return tuple(validated)


def _repository_mapping(
    entries: _typing.Iterable[_typing.Sequence[str]],
    *,
    selected_repository_ids: set[str],
    label: str,
) -> dict[str, str]:
    mapped: dict[str, str] = {}
    for entry in entries:
        if len(entry) != 2:
            raise SystemExit(f"{label} mapping requires REPOSITORY_ID PATH")
        repository_id, path = entry
        if repository_id in mapped:
            raise SystemExit(
                f"duplicate {label} mapping for repository {repository_id!r}"
            )
        if repository_id not in selected_repository_ids:
            raise SystemExit(
                f"{label} mapping names unselected repository {repository_id!r}"
            )
        mapped[repository_id] = path
    return mapped


def load_authority_files(
    targets: _typing.Iterable[str | Path],
    seed_files: _typing.Iterable[_typing.Sequence[str]],
    binding_files: _typing.Iterable[_typing.Sequence[str]],
    *,
    dry_run: bool = False,
) -> tuple[
    dict[str, tuple[m.EvidenceRef, ...]],
    dict[str, tuple[m.AuthorityBinding, ...]],
]:
    """Decode repository-qualified canonical authority configuration.

    Missing mappings remain absent, preserving InitializeRepositoryRequest None.
    Explicit empty JSON lists decode to empty tuples (clear); non-empty lists
    decode to tuples of the existing canonical carriers (replace).
    """
    try:
        from span.shell.repository_identity import repository_id_from_config
    except ImportError:
        raise SystemExit(
            "Cannot resolve the selected repository; reinstall Span and check the repository location."
        ) from None

    selected_repository_ids = {
        repository_id_from_config(str(target)) for target in targets
    }
    seed_paths = _repository_mapping(
        seed_files,
        selected_repository_ids=selected_repository_ids,
        label="authority seeds",
    )
    binding_paths = _repository_mapping(
        binding_files,
        selected_repository_ids=selected_repository_ids,
        label="authority bindings",
    )

    seeds: dict[str, tuple[m.EvidenceRef, ...]] = {}
    for repository_id, path in seed_paths.items():
        decoded_seeds = _evidence_refs(path, dry_run=dry_run)
        for seed in decoded_seeds:
            if seed.repository_id != repository_id:
                raise SystemExit(
                    "authority seeds repository mismatch: "
                    f"mapping={repository_id!r}, item={seed.repository_id!r}"
                )
        seeds[repository_id] = decoded_seeds

    bindings: dict[str, tuple[m.AuthorityBinding, ...]] = {}
    for repository_id, path in binding_paths.items():
        decoded_bindings = _authority_bindings(path, dry_run=dry_run)
        for binding in decoded_bindings:
            binding_repository_id = binding.evidence_ref.repository_id
            if binding_repository_id != repository_id:
                raise SystemExit(
                    "authority bindings repository mismatch: "
                    f"mapping={repository_id!r}, item={binding_repository_id!r}"
                )
        bindings[repository_id] = decoded_bindings

    return seeds, bindings


def validate_authority_files(
    targets: tuple[Path, ...],
    seeds: dict[str, tuple[m.EvidenceRef, ...]],
    bindings: dict[str, tuple[m.AuthorityBinding, ...]],
    *,
    registered_roots: RegisteredRepositoryRoots,
) -> tuple[m.InitializeRepositoryRequest, ...]:
    """Preflight explicit replacements through the single service validator."""
    from span.core import model as m
    from span.service.administration import validate_authority_configuration
    from span.shell.filesystem_evidence import FilesystemEvidenceSource
    from span.shell.repository_identity import (
        canonical_root_from_config,
        repository_id_from_config,
    )

    requests: list[m.InitializeRepositoryRequest] = []
    for target in targets:
        repository_id = repository_id_from_config(str(target))
        request = m.InitializeRepositoryRequest(
            repository_locator=str(target),
            authority_seeds=seeds.get(repository_id),
            authority_bindings=bindings.get(repository_id),
        )
        try:
            requests.append(
                validate_authority_configuration(
                    request,
                    repository_id=repository_id,
                    evidence=FilesystemEvidenceSource(
                        repository_id,
                        canonical_root_from_config(str(target)),
                        registered_roots=registered_roots,
                    ),
                )
            )
        except (OSError, ValueError) as exc:
            raise administrative_failure(
                exc,
                action=f"Authority configuration for {repository_id!r} cannot be verified; check the supplied documents and retry.",
            ) from None
    return tuple(requests)


def load_seeds(
    path: str | Path | None,
    dry_run: bool = False,
) -> list[m.EvidenceRef]:
    """Legacy internal helper retained for direct seed-decoder tests."""
    if path is None:
        return []
    try:
        importlib.import_module("span.core.model")
    except ImportError:
        raise SystemExit(
            "Cannot validate authority seeds: canonical decoder unavailable; reinstall Span and retry."
        ) from None
    return list(_evidence_refs(path, dry_run=dry_run))


def _sha256_bytes(path: Path) -> tuple[str | None, str | None]:
    try:
        payload = path.read_bytes()
    except OSError as exc:
        return None, str(exc)
    return hashlib.sha256(payload).hexdigest(), None


def _repository_locator(root: Path, path: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _governed_inputs(
    root: Path,
    bootstrap_source: str | Path | None,
    seed_source: str | Path | None,
    binding_source: str | Path | None,
    *,
    discover_bootstrap: bool,
) -> list[dict[str, object]]:
    """Record the reviewed bootstrap, declaration and authority input files."""
    inputs: list[dict[str, object]] = []
    bootstrap_path: Path | None = None
    if bootstrap_source is not None:
        bootstrap_path = Path(bootstrap_source)
    elif discover_bootstrap:
        conventional = root / ".span" / "functional-pyramid.json"
        if conventional.is_file():
            bootstrap_path = conventional
    if bootstrap_path is not None and bootstrap_path.is_file():
        digest, error = _sha256_bytes(bootstrap_path)
        inputs.append(
            {
                "role": "bootstrap",
                "locator": _repository_locator(root, bootstrap_path),
                "digest": digest,
                "error": error,
            }
        )
        try:
            from span.core import functional_pyramid as _fp

            bootstrap = _fp.decode_functional_pyramid_bootstrap(
                bootstrap_path.read_text()
            )
        except (ImportError, OSError, UnicodeError, ValueError):
            bootstrap = None
        if bootstrap is not None:
            for request in bootstrap.declaration_sources:
                declaration_path = root / request.locator
                digest, error = _sha256_bytes(declaration_path)
                inputs.append(
                    {
                        "role": "declaration_source",
                        "locator": request.locator,
                        "digest": digest,
                        "error": error,
                    }
                )
    for role, source in (
        ("authority_seed", seed_source),
        ("authority_binding", binding_source),
    ):
        if source is not None:
            path = Path(source)
            digest, error = _sha256_bytes(path)
            inputs.append(
                {
                    "role": role,
                    "locator": _repository_locator(root, path),
                    "digest": digest,
                    "error": error,
                }
            )
    return inputs


def preflight_facts(
    targets: _typing.Iterable[str | Path],
    *,
    bootstrap_files: _typing.Iterable[_typing.Sequence[str]] = (),
    seed_files: _typing.Iterable[_typing.Sequence[str]] = (),
    binding_files: _typing.Iterable[_typing.Sequence[str]] = (),
    prior_facts: object = None,
    governed_members: frozenset[str] = frozenset(),
) -> dict[str, object]:
    """Retain only verification input provenance, including omitted inputs.

    Explicit input replacement changes its corresponding family. Ordinary
    reinstall and selection changes must not erase or rebaseline accepted
    inputs for the same repository or for an unselected repository.
    """
    try:
        from span.shell.repository_identity import repository_id_from_config
    except ImportError:
        repository_id_from_config = None  # type: ignore[assignment]

    target_paths = {str(target): Path(target) for target in targets}
    identities: dict[str, str] = {}
    if repository_id_from_config is not None:
        for target in target_paths:
            try:
                identities[target] = repository_id_from_config(target)
            except (OSError, ValueError):
                identities[target] = ""
    selected = set(identities.values())
    bootstrap_map, seed_map, binding_map = (
        _repository_mapping(files, selected_repository_ids=selected, label=label)
        for files, label in (
            (bootstrap_files, "Functional Pyramid bootstrap"),
            (seed_files, "authority seeds"),
            (binding_files, "authority bindings"),
        )
    )

    from span.shell.install.receipt import retained_input_facts

    facts: dict[str, object] = {
        target: {
            "repository_id": raw["repository_id"],
            "governed_inputs": raw["governed_inputs"],
        }
        for target, raw in retained_input_facts(prior_facts).items()
    }
    for target, root in target_paths.items():
        repository_id = identities.get(target, "")
        for retained_root, raw in facts.items():
            if isinstance(raw, dict) and (
                (raw["repository_id"] == repository_id) != (retained_root == target)
            ):
                raise ValueError(
                    f"retained input provenance location conflicts for {repository_id}"
                )
        observed = _governed_inputs(
            root,
            bootstrap_map.get(repository_id),
            seed_map.get(repository_id),
            binding_map.get(repository_id),
            discover_bootstrap=repository_id not in governed_members,
        )
        retained = facts.get(target)
        previous = (
            _typing.cast(list[dict[str, object]], retained["governed_inputs"])
            if isinstance(retained, dict)
            else []
        )
        replaced = {
            role
            for mapping, roles in (
                (bootstrap_map, ("bootstrap", "declaration_source")),
                (seed_map, ("authority_seed",)),
                (binding_map, ("authority_binding",)),
            )
            if repository_id in mapping
            for role in roles
        }
        retained_roles = {item["role"] for item in previous} - replaced
        inputs = [
            *(item for item in previous if item["role"] in retained_roles),
            *(item for item in observed if item["role"] not in retained_roles),
        ]
        if inputs:
            facts[target] = {
                "repository_id": repository_id,
                "governed_inputs": inputs,
            }
    return facts
