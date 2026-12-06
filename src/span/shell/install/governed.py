"""Governed initialization within the existing installation receipt owner (FD-88A).

No second setup store or writer: all pending data is administrative provenance
in install.json. The canonical participation service remains the only writer.
"""

from __future__ import annotations

import contextlib
import hashlib
import typing
from pathlib import Path

from span.shell.install.constants import INSTALL_VERSION
from span.shell.install.preflight import _repository_mapping
from span.shell.install.receipt import (
    PENDING_EFFECTS,
    publish_install_bytes,
    read_receipt,
    retained_input_facts,
    write_receipt,
)

if typing.TYPE_CHECKING:
    from span.core import model as m
    from span.shell.sqlite_store.functional_pyramid import (
        FunctionalPyramidInstallationStore,
    )

PENDING = "pending_governed_initialization"
ACCEPTED = "governed_initialization"
BOOTSTRAP = ".span/functional-pyramid.json"


def _object(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(key, str) for key in value):
        raise ValueError("invalid governed initialization receipt object")
    return dict(value)


def _array(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ValueError("invalid governed initialization receipt array")
    return list(value)


def _string(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError("invalid governed initialization receipt identity")
    return value


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_bindings(value: object) -> tuple[m.AuthorityBinding, ...]:
    from span.core import model as m

    return tuple(m.from_canonical(m.AuthorityBinding, item) for item in _array(value))


def pending_participation(
    data_dir: Path,
    receipt_for: typing.Callable[[m.RequestId], m.FunctionalPyramidReceipt | None],
    members_for: typing.Callable[
        [m.FunctionalPyramidId, m.FunctionalPyramidVersion],
        tuple[m.FunctionalPyramidMemberView, ...],
    ],
) -> tuple[bool, m.FunctionalPyramidReceiptSelector | None]:
    """Read the administrative handoff under the caller's installation lock."""
    from span.core import model as m
    from span.core.identity import (
        functional_pyramid_candidate_coordinate,
        functional_pyramid_record_digest,
    )

    try:
        receipt = read_receipt(data_dir)
        if receipt is None:
            return False, None
        if PENDING not in receipt:
            return True, None
        pending = _object(receipt[PENDING])
        if "restore_intent" in pending:
            return False, None
        members = tuple(
            m.from_canonical(m.FunctionalPyramidMemberIntent, item)
            for item in _array(pending["members"])
        )
        repositories = _object(pending["repositories"])
        if (
            not members
            or len(members) != len(repositories)
            or {member.repository_id for member in members} != set(repositories)
        ):
            return False, None
        raw, request = pending["candidate"], pending["request_id"]
        prior_id, prior_version = pending["prior_pyramid_id"], pending["prior_version"]
        if raw is None and request is None:
            if (
                not isinstance(prior_id, str)
                or not prior_id
                or type(prior_version) is not int
                or prior_version < 1
            ):
                return False, None
            return True, None
        candidate = m.from_canonical(m.FunctionalPyramidCandidateSelector, raw)
        candidate_id = (
            None if candidate.pyramid_id is None else candidate.pyramid_id.value
        )
        candidate_version = (
            None
            if candidate.expected_version is None
            else candidate.expected_version.value
        )
        if (
            candidate.members != members
            or candidate_id != prior_id
            or candidate_version != prior_version
        ):
            return False, None
        selector = m.FunctionalPyramidReceiptSelector(m.RequestId(_string(request)))
        accepted = receipt_for(selector.request_id)
        accepted_id, accepted_version = functional_pyramid_candidate_coordinate(
            selector.request_id, candidate
        )
        historical = members_for(accepted_id, accepted_version)
        if "participation_receipt" in pending and (
            pending["participation_receipt"] != m.to_canonical(selector)
        ):
            return False, None
        if accepted is not None:
            digest = functional_pyramid_record_digest(
                action=candidate.action,
                members=candidate.members,
                pyramid_id=candidate.pyramid_id,
                expected_version=candidate.expected_version,
                repository_id=None,
            )
            if (
                accepted.request_id != selector.request_id
                or accepted.content_digest != digest
                or accepted.action is not candidate.action
                or {member.repository_id for member in accepted.members}
                != set(repositories)
                or accepted.pyramid_id != accepted_id
                or accepted.version != accepted_version
                or accepted.members != historical
            ):
                return False, None
            if (
                "accepted_pyramid_id" in pending
                and pending["accepted_pyramid_id"] != accepted.pyramid_id.value
            ) or (
                "accepted_version" in pending
                and pending["accepted_version"] != accepted.version.value
            ):
                return False, None
        elif historical or any(
            key in pending
            for key in (
                "accepted_pyramid_id",
                "accepted_version",
                "participation_result",
                "participation_receipt",
            )
        ):
            return False, None
        return True, selector
    except (OSError, ValueError, TypeError, KeyError, SystemExit):
        return False, None


def _existing_roots(
    data_dir: Path, pending: dict[str, object] | None = None
) -> dict[str, str]:
    from span.shell.readiness import probe_store
    from span.shell.install.governed_recovery import owned_empty_repository_store

    roots: dict[str, str] = {}
    for path in sorted(data_dir.glob("*.db")):
        readiness = probe_store(data_dir, path.stem)
        if not readiness.ready or readiness.bound_root is None:
            if pending is not None and owned_empty_repository_store(
                data_dir, pending, path.stem
            ):
                continue
            raise ValueError(f"registered repository store is unavailable: {path.stem}")
        roots[path.stem] = readiness.bound_root
    return roots


def setup_roots(
    data_dir: Path, targets: tuple[Path, ...], pending: dict[str, object] | None
) -> dict[str, str]:
    """Use the existing registry plus every selected root before setup effects."""
    from span.shell.repository_identity import (
        canonical_root_from_config,
        repository_id_from_config,
    )

    roots = _existing_roots(data_dir, pending)
    selected: set[str] = set()
    for target in targets:
        owner = repository_id_from_config(str(target))
        root = canonical_root_from_config(str(target))
        if owner in selected or (owner in roots and roots[owner] != root):
            raise ValueError(f"repository root conflict: {owner}")
        selected.add(owner)
        roots[owner] = root
    return roots


def _bindings(
    data_dir: Path, repository_id: str, pending: dict[str, object] | None = None
) -> tuple[m.AuthorityBinding, ...]:
    from span.shell.readiness import installed_authority_bindings
    from span.shell.install.governed_recovery import owned_empty_repository_store

    if not (data_dir / f"{repository_id}.db").exists():
        return ()
    raw = installed_authority_bindings(data_dir, repository_id)
    if raw is None:
        if pending is not None and owned_empty_repository_store(
            data_dir, pending, repository_id
        ):
            return ()
        raise ValueError(f"registered authority unavailable: {repository_id}")
    return _canonical_bindings(raw)


def guidance_protected_paths(
    data_dir: Path,
    targets: tuple[Path, ...],
    prior: dict[str, object],
    pending: dict[str, object] | None = None,
    requests: tuple[m.InitializeRepositoryRequest, ...] = (),
) -> frozenset[Path]:
    """Resolve canonical input identities using the existing registered-root owner."""
    from span.core import model as m
    from span.shell.filesystem_evidence import FilesystemRegisteredRoots
    from span.shell.install.governed_recovery import owned_empty_repository_store
    from span.shell.readiness import installed_authority_seeds

    if not targets:
        return frozenset()
    roots = setup_roots(data_dir, targets, pending)
    registry = FilesystemRegisteredRoots(
        roots.__getitem__, lambda: tuple(sorted(roots))
    )
    refs: list[m.EvidenceRef] = []
    for repository_id in roots:
        refs.extend(
            binding.evidence_ref
            for binding in _bindings(data_dir, repository_id, pending)
        )
        if (data_dir / f"{repository_id}.db").exists():
            raw = installed_authority_seeds(data_dir, repository_id)
            if raw is None:
                if pending is not None and owned_empty_repository_store(
                    data_dir, pending, repository_id
                ):
                    continue
                raise ValueError(
                    f"registered authority seeds unavailable: {repository_id}"
                )
            refs.extend(m.from_canonical(m.EvidenceRef, item) for item in raw)
    for request in requests:
        refs.extend(request.authority_seeds or ())
        refs.extend(
            binding.evidence_ref for binding in request.authority_bindings or ()
        )

    paths: set[Path] = set()

    def protect(repository_id: str, locator: str) -> None:
        owner, relative = registry.resolve(repository_id, locator)
        paths.add(Path(roots[owner]) / relative)

    for ref in refs:
        protect(ref.repository_id, ref.locator)
    for root, entry in retained_input_facts(prior.get("preflight_facts")).items():
        owner = _string(entry["repository_id"])
        if owner in roots and roots[owner] != root:
            raise ValueError(
                f"retained governance input location conflicts for {owner}"
            )
        paths.update(
            (Path(root) / _string(_object(item)["locator"])).resolve()
            for item in _array(entry["governed_inputs"])
        )
    entries = [_object(prior.get(ACCEPTED, {}))]
    if pending is not None and PENDING_EFFECTS not in prior:
        entries.append(_object(pending["repositories"]))
    for group in entries:
        for repository_id, raw_entry in group.items():
            entry = _object(raw_entry)
            classification = Path(_string(entry["classification"]))
            paths.add(classification.resolve())
            for locator in _object(entry["documents"]):
                protect(repository_id, locator)
    for target in targets:
        target_owner = next(
            (owner for owner, root in roots.items() if Path(root) == target), None
        )
        if target_owner is None or registry.resolve(target_owner, "AGENTS.md") != (
            target_owner,
            "AGENTS.md",
        ):
            raise ValueError(f"guidance target ownership is unavailable: {target}")
    return frozenset(paths)


@contextlib.contextmanager
def _state(
    data_dir: Path,
) -> typing.Iterator[FunctionalPyramidInstallationStore | None]:
    from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
    from span.shell.sqlite_store.functional_pyramid import (
        FunctionalPyramidInstallationStore,
        functional_pyramid_installation_path,
    )

    path = functional_pyramid_installation_path(data_dir)
    if not path.exists():
        yield None
        return
    with contextlib.closing(
        FunctionalPyramidInstallationStore(
            path, retention=DEFAULT_LIFECYCLE_RETENTION, read_only=True
        )
    ) as state:
        yield state


def _governance_conflict(root: Path, detail: str) -> ValueError:
    from span.core.rejection import Rejection

    return Rejection(
        detail,
        public_identity=str(root),
        public_cause="Existing governance content conflicts with the requested classification; preserve it and resolve the installation conflict before retrying.",
    )


def _artifact_path(root: Path, locator: str) -> Path:
    path = root
    for part in locator.split("/"):
        if part in ("", ".", ".."):
            raise _governance_conflict(
                root, f"noncanonical generated locator: {locator}"
            )
        path = path / part
        if path.is_symlink():
            raise _governance_conflict(
                root, f"symlink in generated artifact path: {path}"
            )
    if path.exists() and not path.is_file():
        raise _governance_conflict(
            root, f"generated artifact is not a regular file: {path}"
        )
    return path


def _inspect_artifact(
    root: Path,
    locator: str,
    digest: str,
    known: dict[str, object],
    *,
    recovering: bool = False,
) -> None:
    path = _artifact_path(root, locator)
    if not path.exists():
        return
    actual = _digest(path.read_bytes())
    if known.get(locator) != actual and not (recovering and actual == digest):
        raise _governance_conflict(
            root, f"unowned or modified generated artifact: {path}"
        )
    if locator != BOOTSTRAP and actual != digest:
        raise _governance_conflict(
            root, f"immutable generated declaration collision: {path}"
        )


def _classify(roots: dict[str, Path], mapped: dict[str, str]) -> tuple[
    m.FunctionalPyramidClassification,
    dict[str, dict[str, object]],
    dict[m.FunctionalDocumentIdentity, str],
]:
    from span.core import functional_pyramid as fp
    from span.core import model as m
    from span.shell.filesystem_evidence import (
        FilesystemEvidenceSource,
        FilesystemRegisteredRoots,
    )

    registry = FilesystemRegisteredRoots(
        lambda owner: str(roots[owner]), lambda: tuple(sorted(roots))
    )

    rows: list[m.FunctionalPyramidClassificationRow] = []
    entries: dict[str, dict[str, object]] = {}
    from span.core.rejection import Rejection

    for repository_id, raw_path in sorted(mapped.items()):
        try:
            path = Path(raw_path).resolve(strict=True)
            raw = path.read_bytes()
            classification = fp.decode_functional_pyramid_classification(
                raw.decode("utf-8"), repository_id=repository_id
            )
        except (OSError, ValueError) as exc:
            raise Rejection(
                f"classification rejected: {exc}",
                public_identity=f"{repository_id}: {raw_path}",
                public_cause="The classification is unreadable or invalid; check the supplied document and retry.",
            ) from exc
        rows.extend(classification.rows)
        entries[repository_id] = {
            "root": str(roots[repository_id]),
            "classification": str(path),
            "classification_digest": _digest(raw),
        }
    combined = m.FunctionalPyramidClassification(rows=tuple(rows))
    fingerprints: dict[m.FunctionalDocumentIdentity, str] = {}
    for row in combined.rows:
        if row.repository_id not in mapped:
            raise ValueError(
                "canonical document owner is not a selected governed member"
            )
        identity = m.FunctionalDocumentIdentity(row.repository_id, row.document_ref)
        if identity not in fingerprints:
            source = FilesystemEvidenceSource(
                row.repository_id,
                str(roots[row.repository_id]),
                registered_roots=registry,
            )
            result = source.read_exact(
                row.repository_id, m.EvidenceRequest(row.document_ref), None
            )
            if isinstance(result, m.EvidenceSourceFailure):
                raise Rejection(
                    f"classified document unavailable: {identity}",
                    public_identity=f"{row.repository_id}/{row.document_ref}",
                    public_cause="The classified document is unavailable; restore it or correct its reference and retry.",
                )
            fingerprints[identity] = result.content_fingerprint
        for coverage in row.coverage:
            for coordinate in (coverage.scope, *coverage.excluded_subtrees):
                scope = (roots[row.declaring_repository_id] / coordinate).resolve()
                if (
                    not scope.is_relative_to(roots[row.declaring_repository_id])
                    or not scope.is_dir()
                ):
                    raise Rejection(
                        f"declared directory unavailable: {scope}",
                        public_identity=f"{row.declaring_repository_id}/{coordinate}",
                        public_cause="The classified directory is unavailable; correct the scope and retry.",
                    )
    return combined, entries, fingerprints


def _artifacts(
    classification: m.FunctionalPyramidClassification,
    *,
    member_ids: frozenset[str],
    roots: dict[str, str],
) -> tuple[tuple[m.FunctionalPyramidMemberIntent, ...], dict[tuple[str, str], bytes]]:
    from span.core import functional_pyramid as fp
    from span.core import model as m

    derived = fp.derive_functional_pyramid_declarations(
        classification, member_ids=member_ids, roots=roots
    )
    members = fp.derive_functional_pyramid_member_intents(derived, roots=roots)
    artifacts = {
        (
            repository_id,
            fp.functional_pyramid_declaration_request(
                repository_id, declaration
            ).locator,
        ): fp.encode_functional_pyramid_declaration(repository_id, declaration)
        for repository_id, declaration in derived.declarations
    }
    for member in members:
        artifacts[(member.repository_id, BOOTSTRAP)] = (
            fp.encode_functional_pyramid_bootstrap(
                m.FunctionalPyramidBootstrap(
                    version=2, declaration_sources=member.declaration_sources
                )
            )
        )
    return members, artifacts


def _configuration(
    data_dir: Path,
    entries: dict[str, dict[str, object]],
    classification: m.FunctionalPyramidClassification,
    fingerprints: dict[m.FunctionalDocumentIdentity, str],
    accepted: dict[str, object],
    pending: dict[str, object] | None,
) -> None:
    from span.core import functional_pyramid as fp
    from span.core import model as m

    old: list[m.AuthorityBinding] = []
    owned: list[m.AuthorityBinding] = []
    for repository_id in entries:
        prior = _object(accepted.get(repository_id, {}))
        owned.extend(_canonical_bindings(prior.get("owned_bindings", [])))
        if pending is None:
            old.extend(_bindings(data_dir, repository_id))
        else:
            saved = _object(_object(pending["repositories"])[repository_id])
            old.extend(_canonical_bindings(saved["previous_bindings"]))
    bindings, newly_owned = fp.reconcile_functional_pyramid_bindings(
        classification,
        fingerprints=fingerprints,
        registered=tuple(old),
        previously_owned=tuple(owned),
    )
    for repository_id, entry in entries.items():

        def selected(items: typing.Iterable[m.AuthorityBinding]) -> list[object]:
            return [
                m.to_canonical(binding)
                for binding in items
                if binding.evidence_ref.repository_id == repository_id
            ]

        entry["previous_bindings"] = selected(old)
        entry["bindings"] = selected(bindings)
        entry["owned_bindings"] = selected(newly_owned)
        entry["documents"] = {
            identity.document_ref: digest
            for identity, digest in fingerprints.items()
            if identity.repository_id == repository_id
        }
        if pending is not None:
            current = set(_bindings(data_dir, repository_id, pending))
            if current not in (
                set(_canonical_bindings(entry["previous_bindings"])),
                set(_canonical_bindings(entry["bindings"])),
            ):
                raise ValueError(f"recovery authority conflict: {repository_id}")


def _action(
    data_dir: Path,
    members: tuple[m.FunctionalPyramidMemberIntent, ...],
    entries: dict[str, dict[str, object]],
) -> tuple[m.FunctionalPyramidCandidateSelector | None, str | None, int | None]:
    from span.core import model as m

    selected = {member.repository_id for member in members}
    with _state(data_dir) as state:
        active = (
            set()
            if state is None
            else {
                pyramid_id
                for repository_id in selected
                if (pyramid_id := state.active_pyramid_id(repository_id)) is not None
            }
        )
        if not active:
            return (
                m.FunctionalPyramidCandidateSelector(
                    action=m.FunctionalPyramidAction.ACTIVATE, members=members
                ),
                None,
                None,
            )
        if len(active) != 1 or state is None:
            raise ValueError("governed initialization cannot merge active instances")
        pyramid_id = next(iter(active))
        assert pyramid_id is not None
        version = state.pyramid_version(pyramid_id)
        assert version is not None
        retained = state.pyramid_members(pyramid_id, version)
        if {item.repository_id for item in retained} != selected:
            raise ValueError(
                "governed initialization requires the complete active member set"
            )
        retained_refs = {
            (member.repository_id, ref.locator): ref.revision_or_fingerprint
            for member in retained
            for ref in member.declaration_refs
        }
        intended_refs = {
            (member.repository_id, request.locator): _object(
                entries[member.repository_id]["artifacts"]
            )[request.locator]
            for member in members
            for request in member.declaration_sources
        }
        changed = any(
            set(_canonical_bindings(entry["previous_bindings"]))
            != set(_canonical_bindings(entry["bindings"]))
            for entry in entries.values()
        )
        if retained_refs == intended_refs and not changed:
            return None, pyramid_id.value, version.value
        return (
            m.FunctionalPyramidCandidateSelector(
                action=m.FunctionalPyramidAction.REVISE,
                members=members,
                pyramid_id=pyramid_id,
                expected_version=version,
            ),
            pyramid_id.value,
            version.value,
        )


def prepare(
    data_dir: Path,
    targets: tuple[Path, ...],
    mappings: list[list[str]],
    binding_files: list[list[str]],
    prior: dict[str, object],
) -> tuple[dict[str, object], dict[tuple[str, str], bytes]]:
    """Validate exact input and recoverable intent before any setup mutation."""
    import uuid

    from span.core import model as m

    roots = {target.name: target for target in targets}
    if len(roots) != len(targets):
        raise ValueError("selected repositories must have distinct identities")
    mapped = _repository_mapping(
        mappings,
        selected_repository_ids=set(roots),
        label="Functional Pyramid classification",
    )
    if any(repository_id in mapped for repository_id, _ in binding_files):
        raise ValueError(
            "competing ordinary authority binding input for governed member"
        )
    accepted = _object(prior.get(ACCEPTED, {}))
    pending_value = prior.get(PENDING)
    pending = None if pending_value is None else _object(pending_value)
    if pending is not None and "restore_intent" in pending:
        raise ValueError("restore is in progress; resume the authorized restore")
    if any(
        "participation_results" in _object(entry) for entry in accepted.values()
    ) or (pending is not None and "participation_result" in pending):
        raise ValueError("historical participation copies require offline conversion")
    registered = setup_roots(data_dir, targets, pending)
    classification, entries, fingerprints = _classify(
        {owner: Path(root) for owner, root in registered.items()}, mapped
    )
    members, artifacts = _artifacts(
        classification, member_ids=frozenset(mapped), roots=registered
    )
    _configuration(data_dir, entries, classification, fingerprints, accepted, pending)
    for repository_id, entry in entries.items():
        known = _object(
            _object(accepted.get(repository_id, {})).get("owned_artifacts", {})
        )
        planned = {
            locator: _digest(data)
            for (owner, locator), data in artifacts.items()
            if owner == repository_id
        }
        if pending is not None:
            saved = _object(_object(pending["repositories"])[repository_id])
            if saved.get("artifacts") != planned:
                raise ValueError("recovery conflict: derived artifacts differ")
        for locator, digest in planned.items():
            _inspect_artifact(
                roots[repository_id],
                locator,
                digest,
                known,
                recovering=pending is not None,
            )
        entry["artifacts"] = planned
        entry["prior_artifacts"] = known
        entry["owned_artifacts"] = {**known, **planned}
    if pending is not None:
        if pending.get("repositories") != entries or pending.get(
            "members"
        ) != m.to_canonical(members):
            raise ValueError("recovery conflict: pending governed input differs")
        _check_pending_participation(data_dir, pending, members)
        return pending, artifacts
    candidate, pyramid_id, version = _action(data_dir, members, entries)
    return {
        "repositories": entries,
        "members": m.to_canonical(members),
        "candidate": m.to_canonical(candidate),
        "request_id": f"governed:{uuid.uuid4().hex}" if candidate is not None else None,
        "prior_pyramid_id": pyramid_id,
        "prior_version": version,
    }, artifacts


def _check_pending_participation(
    data_dir: Path,
    pending: dict[str, object],
    members: tuple[m.FunctionalPyramidMemberIntent, ...],
) -> None:
    from span.core import model as m

    from span.core.identity import (
        functional_pyramid_candidate_coordinate,
        functional_pyramid_record_digest,
    )

    selected = {member.repository_id for member in members}
    with _state(data_dir) as state:
        raw = pending.get("request_id")
        accepted = (
            state.receipt(m.RequestId(_string(raw)))
            if state is not None and raw is not None
            else None
        )
        expected_id = pending.get("prior_pyramid_id")
        expected_version = pending.get("prior_version")
        if raw is not None:
            candidate = m.from_canonical(
                m.FunctionalPyramidCandidateSelector, pending["candidate"]
            )
            accepted_id, accepted_version = functional_pyramid_candidate_coordinate(
                m.RequestId(_string(raw)), candidate
            )
            if candidate.members != members:
                raise ValueError("recovery conflict: candidate membership differs")
            selector = m.FunctionalPyramidReceiptSelector(m.RequestId(_string(raw)))
            if "participation_receipt" in pending and pending[
                "participation_receipt"
            ] != m.to_canonical(selector):
                raise ValueError("recovery conflict: accepted receipt selector differs")
            historical = (
                ()
                if state is None
                else state.pyramid_members(accepted_id, accepted_version)
            )
            if accepted is not None:
                digest = functional_pyramid_record_digest(
                    action=candidate.action,
                    members=candidate.members,
                    pyramid_id=candidate.pyramid_id,
                    expected_version=candidate.expected_version,
                    repository_id=None,
                )
                if (
                    accepted.pyramid_id != accepted_id
                    or accepted.version != accepted_version
                    or accepted.content_digest != digest
                    or accepted.action is not candidate.action
                    or {member.repository_id for member in accepted.members} != selected
                    or accepted.members != historical
                ):
                    raise ValueError(
                        "recovery conflict: accepted participation differs"
                    )
                expected_id, expected_version = (
                    accepted_id.value,
                    accepted_version.value,
                )
            elif historical or any(
                key in pending
                for key in (
                    "accepted_pyramid_id",
                    "accepted_version",
                    "participation_result",
                    "participation_receipt",
                )
            ):
                raise ValueError("recovery conflict: accepted receipt unavailable")
        if state is None:
            if expected_id is not None:
                raise ValueError("recovery conflict: installation state unavailable")
            return
        for repository_id in selected:
            actual = state.active_pyramid_id(repository_id)
            if (None if actual is None else actual.value) != expected_id:
                raise ValueError("recovery conflict: participation changed")
            if actual is not None:
                version = state.pyramid_version(actual)
                if version is None or version.value != expected_version:
                    raise ValueError("recovery conflict: participation version changed")
                if {
                    member.repository_id
                    for member in state.pyramid_members(actual, version)
                } != selected:
                    raise ValueError("recovery conflict: membership changed")


def retain_pending(
    data_dir: Path,
    prior: dict[str, object],
    pending: dict[str, object],
    backup: str | None,
) -> None:
    if PENDING not in prior:
        pending["backup"] = backup
    receipt = {
        "install_version": INSTALL_VERSION,
        "repos": [],
        "host_registration": {},
        **prior,
        PENDING: pending,
    }
    write_receipt(data_dir, receipt)


def publish(
    pending: dict[str, object],
    artifacts: dict[tuple[str, str], bytes],
    *,
    bootstrap: bool,
) -> None:
    for (repository_id, locator), data in sorted(artifacts.items()):
        if (locator == BOOTSTRAP) != bootstrap:
            continue
        entry = _object(_object(pending["repositories"])[repository_id])
        root = Path(_string(entry["root"]))
        _inspect_artifact(
            root,
            locator,
            _digest(data),
            _object(entry["prior_artifacts"]),
            recovering=True,
        )
        path = _artifact_path(root, locator)
        if path.exists() and path.read_bytes() == data:
            continue
        publish_install_bytes(path, data, replace=bootstrap and path.exists())


def bindings_for(
    pending: dict[str, object],
) -> dict[str, tuple[m.AuthorityBinding, ...]]:
    return {
        repository_id: _canonical_bindings(_object(entry)["bindings"])
        for repository_id, entry in _object(pending["repositories"]).items()
    }


def _changed_authorities(pending: dict[str, object]) -> tuple[m.EvidenceRef, ...]:
    entries = _object(pending["repositories"])
    refs: set[m.EvidenceRef] = set()
    for entry in entries.values():
        item = _object(entry)
        old = set(_canonical_bindings(item["previous_bindings"]))
        new = set(_canonical_bindings(item["bindings"]))
        refs.update(binding.evidence_ref for binding in old ^ new)
    return tuple(
        sorted(
            refs,
            key=lambda ref: (
                ref.repository_id,
                ref.evidence_id.value,
                ref.revision_or_fingerprint or "",
            ),
        )
    )


def establish(data_dir: Path, pending: dict[str, object]) -> None:
    """Use the same runtime and participation writer as MCP, including replay."""
    from span.core import model as m
    from span.shell.installation_runtime import open_installation_runtime

    members = tuple(
        m.from_canonical(m.FunctionalPyramidMemberIntent, item)
        for item in _array(pending["members"])
    )
    _check_pending_participation(data_dir, pending, members)
    roots = _existing_roots(data_dir)
    raw = pending["candidate"]
    with open_installation_runtime(
        data_dir,
        repository_locator=roots.__getitem__,
        registered_repository_ids=lambda: tuple(sorted(roots)),
    ) as runtime:
        service = runtime.functional_pyramid
        if service is None:
            raise ValueError("Functional Pyramid installation store unavailable")
        if raw is not None:
            candidate = m.from_canonical(m.FunctionalPyramidCandidateSelector, raw)
            request_id = m.RequestId(_string(pending["request_id"]))
            existing = service.receipt(m.FunctionalPyramidReceiptSelector(request_id))
            if existing is None:
                validation = service.candidate(candidate)
                if not validation.activation_ready:
                    from span.core.rejection import Rejection

                    findings: tuple[
                        m.FunctionalPyramidValidationFinding
                        | m.FunctionalPyramidPublicFinding,
                        ...,
                    ] = (
                        *validation.validation_findings,
                        *validation.graph_findings,
                    )
                    raise Rejection(
                        f"governed candidate rejected: {validation}",
                        public_cause="Governed installation cannot proceed: "
                        + "; ".join(
                            f"{finding.detail}. {finding.recovery}"
                            for finding in findings
                        ),
                    )
            else:
                for member in members:
                    status = service.status(
                        m.FunctionalPyramidSelector(repository_id=member.repository_id)
                    )
                    if (
                        status.pyramid_id != existing.pyramid_id
                        or status.version != existing.version
                    ):
                        raise ValueError(
                            "recovery conflict: accepted participation changed"
                        )
            selector = m.FunctionalPyramidReceiptSelector(request_id)
            if existing is None:
                recorded = service.record(
                    request_id=request_id,
                    action=candidate.action,
                    members=candidate.members,
                    pyramid_id=candidate.pyramid_id,
                    expected_version=candidate.expected_version,
                    changed_authority_refs=_changed_authorities(pending),
                )
                existing = service.receipt(selector)
                if (
                    existing is None
                    or recorded.receipt_selector != selector
                    or recorded.committed_at != existing.committed_at
                ):
                    raise ValueError("recovery conflict: accepted receipt unavailable")
            _check_pending_participation(data_dir, pending, members)
            pyramid_id, version = existing.pyramid_id, existing.version
            pending["participation_receipt"] = m.to_canonical(selector)
            # Publish acceptance provenance before further verification. The
            # pending handoff remains protected even if detail delivery failed.
            prior = read_receipt(data_dir)
            if prior is None:
                raise ValueError("pending installation receipt unavailable")
            write_receipt(data_dir, {**prior, PENDING: pending})
            print("Governed participation accepted.")
        else:
            pyramid_id = m.FunctionalPyramidId(_string(pending["prior_pyramid_id"]))
            prior_version = pending["prior_version"]
            if type(prior_version) is not int:
                raise ValueError("invalid pending participation version")
            version = m.FunctionalPyramidVersion(prior_version)
        expected = {
            (member.repository_id, request.locator)
            for member in members
            for request in member.declaration_sources
        }
        assert pyramid_id is not None and version is not None
        with _state(data_dir) as state:
            if state is None:
                raise ValueError("Functional Pyramid installation state unavailable")
            actual = {
                (item.repository_id, ref.locator)
                for item in state.pyramid_members(pyramid_id, version)
                for ref in item.declaration_refs
            }
        if actual != expected:
            raise ValueError("governed participation declaration membership differs")
        for member in members:
            status = service.status(
                m.FunctionalPyramidSelector(repository_id=member.repository_id)
            )
            if (
                status.state is not m.FunctionalPyramidParticipationState.ACTIVE
                or status.health is not m.FunctionalPyramidHealth.VALID
                or status.pyramid_id != pyramid_id
                or status.version != version
            ):
                raise ValueError(
                    f"governed participation verification failed: {member.repository_id}"
                )
        pending["accepted_pyramid_id"] = pyramid_id.value
        pending["accepted_version"] = version.value
    prior = read_receipt(data_dir)
    if prior is None:
        raise ValueError("pending installation receipt unavailable")
    write_receipt(data_dir, {**prior, PENDING: pending})


def finalize(
    receipt: dict[str, object],
    prior: dict[str, object],
    pending: dict[str, object] | None,
) -> None:
    """Promote verified administrative provenance, preserving historical ownership."""
    accepted = _object(prior.get(ACCEPTED, {}))
    if pending is not None:
        for repository_id, raw_entry in _object(pending["repositories"]).items():
            entry = _object(raw_entry)
            entry.pop("previous_bindings")
            entry.pop("prior_artifacts")
            old = _object(accepted.get(repository_id, {}))
            selectors = _array(old.get("participation_receipts", []))
            selector = pending.get("participation_receipt")
            if selector is not None and selector not in selectors:
                selectors.append(selector)
            entry["participation_receipts"] = selectors
            # Historical rendered results require the verified offline
            # conversion owner; never erase sole surviving evidence here.
            if "participation_results" in old or "participation_result" in pending:
                raise ValueError(
                    "historical participation copies require offline conversion"
                )
            entry["pyramid_id"] = pending["accepted_pyramid_id"]
            entry["version"] = pending["accepted_version"]
            accepted[repository_id] = entry
    if accepted:
        receipt[ACCEPTED] = accepted
