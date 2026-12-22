"""Offline PUB-07A conversion of retained schema-15 and installation-1 facts.

Only the administrative transition imports this module. It reads legacy
canonical JSON as data, not through the current runtime decoder. Staging
preserves every non-transformed SQLite cell and every legacy receipt key.
"""

from __future__ import annotations

import dataclasses as _dataclasses
import datetime as _datetime
import json as _json
import sqlite3 as _sqlite3
from collections import Counter as _Counter
from contextlib import ExitStack as _ExitStack
from collections.abc import Callable as _Callable, Mapping as _Mapping
from pathlib import Path as _Path

from span.core import model as m, support_rules as _support_rules
from span.shell.sqlite_store.functional_pyramid import (
    SCHEMA2_DDL,
    FunctionalPyramidInstallationStore,
    _selection_kind,
    _selection_owner,
)
from span.shell.sqlite_store.schema import FORMAT_IDENTITY, mark_format, require_format
from span.shell.store_transition import (
    PRIOR_FORMAT_IDENTITY,
    TransitionConfig,
    TransitionError,
    TransitionManifest,
    TransitionPaths,
    _CutoverMember,
    _member_root,
    _canonical_row,
    _catalog,
    _columns,
    _connect_read_only,
    _integrity,
    _quoted,
    _table_names,
)


def _object(value: object, tag: str) -> dict[str, object]:
    if not isinstance(value, dict) or value.get("$type") != tag:
        raise TransitionError(f"expected historical {tag}")
    if not all(isinstance(key, str) for key in value):
        raise TransitionError(f"invalid historical {tag} fields")
    return dict(value)


def _sequence(value: object) -> list[object]:
    if not isinstance(value, list):
        raise TransitionError("historical collection is not an array")
    return value


_VERIFICATION_FIELDS = (
    "run_id",
    "repository_id",
    "scope",
    "command",
    "scenario",
    "outcome",
    "observed_at",
    "observer",
    "provenance",
)
_RESOLUTION_FIELDS = ("reasoning", "resulting_understanding_id", "resulting_version")
_DISPOSITION_FIELDS = ("challenge_revision", "recorded_at")
_CHALLENGE_FIELDS = (
    "challenge_id",
    "understanding_id",
    "target_version",
    "reason",
    "provenance",
    "challenge_revision",
    "state",
    "created_at",
)


def _factor(
    value: object,
    tag: str,
    component: str,
    component_tag: str,
    fields: tuple[str, ...],
) -> dict[str, object]:
    """Move recorded fields without interpreting their values."""
    payload = _object(value, tag)
    if component in payload:
        raise TransitionError(f"{tag} is not a legacy record")
    try:
        facts = {key: payload.pop(key) for key in fields}
    except KeyError as exc:
        raise TransitionError(f"{tag} lacks recorded field {exc}") from None
    facts["$type"] = component_tag
    payload[component] = facts
    return payload


def verification_payload(value: object) -> dict[str, object]:
    payload = _factor(
        value, "VerificationRun", "facts", "VerificationRunFacts", _VERIFICATION_FIELDS
    )
    m.from_canonical(m.VerificationRunFacts, payload["facts"])
    return payload


def _resolution(value: object) -> dict[str, object]:
    payload = _factor(
        value,
        "ChallengeResolution",
        "facts",
        "ChallengeResolutionFacts",
        _RESOLUTION_FIELDS,
    )
    m.from_canonical(m.ChallengeResolutionFacts, payload["facts"])
    return payload


def _disposition(value: object) -> dict[str, object]:
    if isinstance(value, dict) and value.get("$type") == "UnresolvedChallengeRecord":
        return _object(value, "UnresolvedChallengeRecord")
    payload = _factor(
        value,
        "ResolvedChallengeRecord",
        "decision",
        "ChallengeDispositionDecision",
        _DISPOSITION_FIELDS,
    )
    m.from_canonical(m.ChallengeDispositionDecision, payload["decision"])
    payload["resolution"] = _resolution(payload["resolution"])
    return payload


def challenge_payload(value: object) -> dict[str, object]:
    payload = _factor(value, "Challenge", "facts", "ChallengeFacts", _CHALLENGE_FIELDS)
    m.from_canonical(m.ChallengeFacts, payload["facts"])
    if payload.get("resolution") is not None:
        payload["resolution"] = _resolution(payload["resolution"])
    payload["dispositions"] = [
        _disposition(item) for item in _sequence(payload.get("dispositions", []))
    ]
    return payload


def _unfactor(
    value: object,
    tag: str,
    component: str,
    component_tag: str,
    fields: tuple[str, ...],
) -> dict[str, object]:
    """Reconstruct source fields from staged facts, independently of factoring."""
    payload = _object(value, tag)
    facts = _object(payload.pop(component), component_tag)
    del facts["$type"]
    if set(facts) != set(fields) or set(payload) & set(facts):
        raise TransitionError(f"{tag} staged facts do not have the declared fields")
    payload.update(facts)
    return payload


def _restore_verification(value: object) -> dict[str, object]:
    return _unfactor(
        value, "VerificationRun", "facts", "VerificationRunFacts", _VERIFICATION_FIELDS
    )


def _restore_resolution(value: object) -> dict[str, object]:
    return _unfactor(
        value,
        "ChallengeResolution",
        "facts",
        "ChallengeResolutionFacts",
        _RESOLUTION_FIELDS,
    )


def _restore_disposition(value: object) -> dict[str, object]:
    if isinstance(value, dict) and value.get("$type") == "UnresolvedChallengeRecord":
        return _object(value, "UnresolvedChallengeRecord")
    payload = _unfactor(
        value,
        "ResolvedChallengeRecord",
        "decision",
        "ChallengeDispositionDecision",
        _DISPOSITION_FIELDS,
    )
    payload["resolution"] = _restore_resolution(payload["resolution"])
    return payload


def _restore_challenge(value: object) -> dict[str, object]:
    payload = _unfactor(
        value, "Challenge", "facts", "ChallengeFacts", _CHALLENGE_FIELDS
    )
    if payload.get("resolution") is not None:
        payload["resolution"] = _restore_resolution(payload["resolution"])
    payload["dispositions"] = [
        _restore_disposition(item) for item in _sequence(payload["dispositions"])
    ]
    return payload


_HISTORICAL_REASON = "exact accepted detail was not retained by the historical schema"
_HISTORICAL_RECOVERY = "retrieve the named historical records; do not repeat the write"


def _historical(
    *,
    understanding_versions: tuple[m.UnderstandingVersionRef, ...] = (),
    verification_run_ids: tuple[m.VerificationRunId, ...] = (),
    challenge_ids: tuple[m.ChallengeId, ...] = (),
    dependent_effect_refs: tuple[m.ConclusionRevisionRef, ...] = (),
) -> object:
    return m.to_canonical(
        m.HistoricalAcceptanceDetailUnavailable(
            understanding_versions=understanding_versions,
            verification_run_ids=verification_run_ids,
            challenge_ids=challenge_ids,
            dependent_effect_refs=dependent_effect_refs,
            reason=_HISTORICAL_REASON,
            recovery=_HISTORICAL_RECOVERY,
        )
    )


def receipt_payload(value: object) -> dict[str, object]:
    payload = _object(value, "RecordReceipt")
    identity = _object(payload.pop("identity"), "RecordingIdentity")
    repository_id = identity["repository_id"]
    request_id = identity["request_id"]
    context_id = identity["context_id"]
    understanding_ids = tuple(
        m.from_canonical(m.UnderstandingId, item)
        for item in _sequence(payload.pop("accepted_understanding_ids", []))
    )
    versions = tuple(
        m.from_canonical(m.UnderstandingVersionNumber, item)
        for item in _sequence(payload.pop("accepted_understanding_versions", []))
    )
    runs = tuple(
        m.from_canonical(m.VerificationRunId, item)
        for item in _sequence(payload.pop("accepted_verification_run_ids", []))
    )
    challenges = tuple(
        m.from_canonical(m.ChallengeId, item)
        for item in _sequence(payload.pop("accepted_challenge_ids", []))
    )
    dependents = tuple(
        m.from_canonical(m.ConclusionRevisionRef, item)
        for item in _sequence(payload.pop("dependent_effects", []))
    )
    if len(understanding_ids) != len(versions):
        raise TransitionError(
            "historical receipt has unpaired understanding coordinates"
        )
    if not (understanding_ids or runs or challenges):
        raise TransitionError("historical receipt lacks accepted identity")
    effect: object
    if len(runs) == 1 and not (understanding_ids or challenges or dependents):
        effect = m.to_canonical(m.AcceptedVerificationEffect(runs[0]))
    else:
        effect = _historical(
            understanding_versions=tuple(
                m.UnderstandingVersionRef(identity, version)
                for identity, version in zip(understanding_ids, versions, strict=True)
            ),
            verification_run_ids=runs,
            challenge_ids=challenges,
            dependent_effect_refs=dependents,
        )
    payload.update(
        key={
            "$type": "RecordingKey",
            "repository_id": repository_id,
            "request_id": request_id,
        },
        original_addressing_repository_id=repository_id,
        context={
            "$type": "InvestigationContextRef",
            "repository_id": repository_id,
            "context_id": context_id,
        },
        accepted_effect=effect,
    )
    return payload


def installation_dependency_payload(value: object) -> object:
    refs = tuple(
        m.from_canonical(m.ConclusionRevisionRef, item) for item in _sequence(value)
    )
    if refs:
        return _historical(dependent_effect_refs=refs)
    return m.to_canonical(m.AcceptedDependencyEffects(()))


def _historical_detail(value: object) -> m.HistoricalAcceptanceDetailUnavailable:
    detail = m.from_canonical(m.HistoricalAcceptanceDetailUnavailable, value)
    if detail.reason != _HISTORICAL_REASON or detail.recovery != _HISTORICAL_RECOVERY:
        raise TransitionError("historical acceptance recovery changed")
    return detail


def _restore_receipt(value: object) -> dict[str, object]:
    payload = _object(value, "RecordReceipt")
    key = _object(payload.pop("key"), "RecordingKey")
    context = _object(payload.pop("context"), "InvestigationContextRef")
    origin = payload.pop("original_addressing_repository_id")
    if (
        origin != key["repository_id"]
        or origin != context["repository_id"]
        or set(key) != {"$type", "repository_id", "request_id"}
        or set(context) != {"$type", "repository_id", "context_id"}
    ):
        raise TransitionError("historical receipt ownership changed")
    effect = payload.pop("accepted_effect")
    understanding_ids: tuple[m.UnderstandingId, ...] = ()
    versions: tuple[m.UnderstandingVersionNumber, ...] = ()
    challenges: tuple[m.ChallengeId, ...] = ()
    dependents: tuple[m.ConclusionRevisionRef, ...] = ()
    runs: tuple[m.VerificationRunId, ...]
    if isinstance(effect, dict) and effect.get("$type") == "AcceptedVerificationEffect":
        accepted = m.from_canonical(m.AcceptedVerificationEffect, effect)
        runs = (accepted.run_id,)
    else:
        historical = _historical_detail(effect)
        understanding_ids = tuple(
            item.understanding_id for item in historical.understanding_versions
        )
        versions = tuple(item.version for item in historical.understanding_versions)
        runs = historical.verification_run_ids
        challenges = historical.challenge_ids
        dependents = historical.dependent_effect_refs
    payload.update(
        identity={
            "$type": "RecordingIdentity",
            "repository_id": key["repository_id"],
            "request_id": key["request_id"],
            "context_id": context["context_id"],
        },
        accepted_understanding_ids=m.to_canonical(understanding_ids),
        accepted_understanding_versions=m.to_canonical(versions),
        accepted_verification_run_ids=m.to_canonical(runs),
        accepted_challenge_ids=m.to_canonical(challenges),
        dependent_effects=m.to_canonical(dependents),
    )
    return payload


def _restore_installation_dependencies(value: object) -> object:
    if isinstance(value, dict) and value.get("$type") == "AcceptedDependencyEffects":
        accepted = m.from_canonical(m.AcceptedDependencyEffects, value)
        if accepted.effects:
            raise TransitionError("historical empty effect set gained accepted causes")
        return []
    detail = _historical_detail(value)
    if (
        detail.understanding_versions
        or detail.verification_run_ids
        or detail.challenge_ids
        or not detail.dependent_effect_refs
    ):
        raise TransitionError("historical participation acceptance changed")
    return m.to_canonical(detail.dependent_effect_refs)


def _canonical_text(value: object) -> str:
    return _json.dumps(value, sort_keys=True, separators=(",", ":"))


def _replace_payloads(
    connection: _sqlite3.Connection,
    table: str,
    column: str,
    transform: _Callable[[object], object],
) -> None:
    for rowid, raw in connection.execute(
        f"SELECT rowid, {column} FROM {table}"
    ).fetchall():
        rewritten = _canonical_text(transform(_json.loads(raw)))
        connection.execute(
            f"UPDATE {table} SET {column}=? WHERE rowid=?", (rewritten, rowid)
        )


def upgrade_repository_payloads(connection: _sqlite3.Connection) -> None:
    """Convert all staged retained rows, including those mapped from 7–14."""
    for table, transform in (
        ("verification_runs", verification_payload),
        ("challenges", challenge_payload),
        ("record_receipts", receipt_payload),
    ):
        _replace_payloads(connection, table, "canonical_json", transform)
    connection.execute("UPDATE meta SET value='16' WHERE key='schema_version'")
    mark_format(connection)


def _backup(source: _Path, target: _Path) -> None:
    if target.exists():
        target.unlink()
    old = _connect_read_only(source)
    new = _sqlite3.connect(target)
    try:
        old.backup(new)
    finally:
        new.close()
        old.close()


def _stage_repository_copy(source: _Path, staged: _Path) -> None:
    _backup(source, staged)
    connection = _sqlite3.connect(staged)
    try:
        with connection:
            upgrade_repository_payloads(connection)
    finally:
        connection.close()
    _verify_repository_copy(source, staged)


def stage_schema15(paths: TransitionPaths) -> None:
    """Copy the complete archived SQLite database before changing its payloads."""
    _stage_repository_copy(paths.archive, paths.staging)


def upgrade_staged_repository(paths: TransitionPaths) -> None:
    """Compose the already verified earlier mapping into the current target."""
    import os

    mapped = paths.transition_dir / "mapped-source.db"
    os.replace(paths.staging, mapped)
    _stage_repository_copy(mapped, paths.staging)


def stage_installation_schema1(paths: TransitionPaths) -> None:
    """Preserve installation receipt/member facts and initialize empty v2 indexes."""
    _backup(paths.archive, paths.staging)
    connection = _sqlite3.connect(paths.staging)
    try:
        with connection:
            _replace_payloads(
                connection,
                "functional_pyramid_receipts",
                "dependent_effect_refs_json",
                installation_dependency_payload,
            )
            for statement in SCHEMA2_DDL:
                connection.execute(statement)
            connection.execute("UPDATE meta SET value='2' WHERE key='schema_version'")
            mark_format(connection)
    finally:
        connection.close()
    verify_installation_schema1_staging(paths)


def stage_installation_schema2(
    paths: TransitionPaths,
    repositories: tuple[_CutoverMember, ...],
    source_version: int,
    source_format: str | None,
) -> None:
    """Advance only a staged installation. Historical rows retain no invented facts."""
    from span.shell.readiness import validate_active_declarations
    from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
    from span.shell.sqlite_store.functional_pyramid import (
        _decode_members,
        _decode_member,
        _encode_declarations,
        _declarations_digest,
    )

    if source_version == 1:
        stage_installation_schema1(paths)
    elif source_format == FORMAT_IDENTITY:
        _backup(paths.archive, paths.staging)
    registered = {
        repo.repository_id: _member_root(repo)
        for repo, path, _, _ in repositories
        if not path.installation
    }
    sources = {
        repo.repository_id: db
        for repo, path, _, db in repositories
        if not path.installation
    }

    def bindings(repository_id: str) -> tuple[m.AuthorityBinding, ...]:
        raw = (
            sources[repository_id]
            .execute(
                "SELECT authority_bindings_json FROM repositories WHERE repository_id=?",
                (repository_id,),
            )
            .fetchone()
        )
        if raw is None:
            raise TransitionError(f"ACTIVE bindings unavailable: {repository_id}")
        return tuple(
            m.from_canonical(m.AuthorityBinding, item) for item in _json.loads(raw[0])
        )

    connection = _sqlite3.connect(paths.staging)
    accepted = {}
    try:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                "ALTER TABLE functional_pyramid_versions ADD COLUMN declarations_json TEXT"
            )
            connection.execute(
                "ALTER TABLE functional_pyramid_versions ADD COLUMN declarations_digest TEXT"
            )
            active = {
                (repo, identity, version): _decode_member(member)
                for repo, identity, version, member in connection.execute(
                    "SELECT repository_id,pyramid_id,version,member_json FROM functional_pyramid_active_members"
                )
            }
            for identity, version, encoded in connection.execute(
                "SELECT pyramid_id,version,members_json FROM functional_pyramids LEFT JOIN functional_pyramid_versions USING(pyramid_id,version)"
            ):
                if not encoded:
                    raise TransitionError(
                        f"missing ACTIVE version: {identity}/{version}"
                    )
                members = _decode_members(encoded)
                for member in members:
                    repo = member.repository_id
                    if (
                        repo not in registered
                        or active.pop((repo, identity, version), None) != member
                    ):
                        raise TransitionError(
                            f"inconsistent ACTIVE ownership: {identity}/{version}/{repo}"
                        )
                declarations, findings, roots, authorities = (
                    validate_active_declarations(members, registered, bindings)
                )
                if findings:
                    details = ", ".join(
                        f"{item.repository_id}/{item.declaration_locator}: {item.reason.value}"
                        for item in findings
                    )
                    raise TransitionError(
                        f"restore verified ACTIVE sources before retry: {identity}/{version}: {details}"
                    )
                payload = _encode_declarations(members, declarations)
                connection.execute(
                    "UPDATE functional_pyramid_versions SET declarations_json=?,declarations_digest=? WHERE pyramid_id=? AND version=?",
                    (
                        payload,
                        _declarations_digest(identity, version, encoded, payload),
                        identity,
                        version,
                    ),
                )
                accepted[identity, version] = members, declarations, roots, authorities
            if active:
                raise TransitionError("orphan ACTIVE membership")
            connection.execute("UPDATE meta SET value='3' WHERE key='schema_version'")
            if (
                _integrity(connection) != "ok"
                or connection.execute("PRAGMA foreign_key_check").fetchone()
            ):
                raise TransitionError("installation staging integrity check failed")
    except (ValueError, TypeError, _sqlite3.Error) as exc:
        raise TransitionError(f"cannot stage installation schema 3: {exc}") from exc
    finally:
        connection.close()
    candidate = FunctionalPyramidInstallationStore(
        paths.staging, retention=DEFAULT_LIFECYCLE_RETENTION, read_only=True
    )
    try:
        for (identity, version), (
            members,
            declarations,
            roots,
            authorities,
        ) in accepted.items():
            _verify_staged_routes(
                candidate, identity, version, members, declarations, roots, authorities
            )
    finally:
        candidate.close()


def _verify_staged_routes(
    candidate: FunctionalPyramidInstallationStore,
    identity: str,
    version: int,
    members: tuple[m.FunctionalPyramidMemberView, ...],
    declarations: tuple[tuple[str, m.FunctionalPyramidDeclaration], ...],
    roots: _Mapping[str, str],
    authorities: dict[tuple[str, str], m.AuthorityBinding],
) -> None:
    """Reopen the accepted facts and resolve each distinct declared directory."""
    from span.core import functional_pyramid as fp

    restored = candidate.pyramid_declarations(
        m.FunctionalPyramidId(identity), m.FunctionalPyramidVersion(version)
    )
    if restored != declarations:
        raise TransitionError(f"declaration round trip differs: {identity}/{version}")
    structure = fp.functional_pyramid_structure(
        members, restored, frozenset(roots), roots
    )
    scopes = {(owner, d.scope) for owner, d in restored}
    scopes.update(
        (placement.declaring_repository_id, placement.scope)
        for placement in structure.index
    )
    for repo, directory in sorted(scopes):
        route = fp.select_functional_pyramid_route(
            structure=structure,
            target=m.FunctionalPyramidDirectorySelector(repo, directory),
            declarations=restored,
            roots=roots,
        )
        resolution = fp.resolve_selected_route(
            route,
            pyramid_id=m.FunctionalPyramidId(identity),
            version=m.FunctionalPyramidVersion(version),
            authority_bindings=authorities,
        )
        if resolution.findings or len(resolution.routes) != len(route.selected):
            raise TransitionError(
                f"unresolved staged route: {identity}/{version}/{repo}/{directory}"
            )


def _prior_delivery_binding(value: object) -> m.DeliverySelection:
    """Validate the old scalar directory coordinates only on the offline copy."""
    raw = _object(value, "DeliverySelection")
    binding = raw.get("binding")
    if isinstance(binding, dict) and binding.get("$type") == "DirectoryReadBinding":
        directory = _object(binding, "DirectoryReadBinding")
        placements = []
        for item in _sequence(directory["placements"]):
            placement = _object(item, "FunctionalPyramidPlacementView")
            if set(placement) != {
                "$type",
                "declaring_repository_id",
                "document_repository_id",
                "layer",
                "document",
                "scope",
            }:
                raise TransitionError("prior directory placement fields differ")
            placements.append(
                {
                    "$type": "FunctionalPyramidPlacementView",
                    "document_repository_id": placement["document_repository_id"],
                    "layer": placement["layer"],
                    "document": placement["document"],
                    "coverage": [
                        {
                            "$type": "FunctionalPyramidCoverageView",
                            "declaring_repository_id": placement[
                                "declaring_repository_id"
                            ],
                            "scope": placement["scope"],
                            "excluded_subtrees": [],
                        }
                    ],
                }
            )
        raw["binding"] = {**directory, "placements": placements}
    return m.from_canonical(m.DeliverySelection, raw)


def _prior_delivery_retirement(
    connection: _sqlite3.Connection,
) -> tuple[frozenset[str], int]:
    """Prove the closed binding classification and every issued position."""
    selections: dict[str, m.DeliverySelection] = {}
    retired: set[str] = set()
    for row in connection.execute("SELECT * FROM delivery_selections"):
        selection = _prior_delivery_binding(_json.loads(row["canonical_json"]))
        kind = _selection_kind(selection.binding)
        if (
            row["kind"] != kind
            or row["selection_id"] != selection.selection_id
            or row["owner_repository_id"] != _selection_owner(selection.binding)
            or row["created_at"] != selection.created_at.isoformat()
            or row["expires_at"] != selection.expires_at.isoformat()
        ):
            raise TransitionError("prior delivery selection metadata differs")
        selections[selection.selection_id] = selection
        if kind == "pure_read":
            retired.add(selection.selection_id)
    retired_cursors = 0
    for row in connection.execute("SELECT * FROM delivery_cursors"):
        cursor_selection = selections.get(row["selection_id"])
        if cursor_selection is None:
            raise TransitionError("prior delivery cursor has no selection")
        position = m.from_canonical(
            m.DeliveryPosition, _json.loads(row["position_json"])
        )
        m.delivery_offset(cursor_selection, position)
        retired_cursors += cursor_selection.selection_id in retired
    return frozenset(retired), retired_cursors


def stage_prior_format(paths: TransitionPaths) -> tuple[int, int]:
    """Copy the identified 16/2 source, retiring only validated pure reads."""
    _backup(paths.archive, paths.staging)
    connection = _sqlite3.connect(paths.staging)
    connection.row_factory = _sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    try:
        with connection:
            marker = connection.execute(
                "SELECT value FROM meta WHERE key='format_identity'"
            ).fetchone()
            if marker is None or marker[0] != PRIOR_FORMAT_IDENTITY:
                raise TransitionError("prior persisted format is not identified")
            retired, cursors = (
                _prior_delivery_retirement(connection)
                if paths.installation
                else (frozenset(), 0)
            )
            for identity in sorted(retired):
                connection.execute(
                    "DELETE FROM delivery_selections WHERE selection_id=?",
                    (identity,),
                )
            connection.execute(
                "UPDATE meta SET value=? WHERE key='format_identity'",
                (FORMAT_IDENTITY,),
            )
            require_format(connection, error_factory=TransitionError)
    finally:
        connection.close()
    _verify_copy(
        paths.archive,
        paths.staging,
        "2" if paths.installation else "16",
        {},
        (),
        prior_format=True,
        retired=retired,
    )
    return len(retired), cursors


def _verify_table(
    source: _sqlite3.Connection,
    staged: _sqlite3.Connection,
    table: str,
    *,
    version: str,
    transform: tuple[str, _Callable[[object], object]] | None = None,
    prior_format: bool = False,
    retired: frozenset[str] = frozenset(),
) -> None:
    columns = _columns(source, table)
    if columns != _columns(staged, table):
        raise TransitionError(f"migration changed retained table columns: {table}")
    sql = f"SELECT * FROM {_quoted(table)}"
    source_rows = source.execute(sql)
    staged_rows = staged.execute(sql)
    expected: _Counter[str] = _Counter()
    actual: _Counter[str] = _Counter()
    for row in source_rows:
        values = list(row)
        if (
            table in {"delivery_selections", "delivery_cursors"}
            and row[columns.index("selection_id")] in retired
        ):
            continue
        if table == "meta":
            key = row[columns.index("key")]
            if key == "schema_version":
                values[columns.index("value")] = version
            elif key == "format_identity" and prior_format:
                values[columns.index("value")] = FORMAT_IDENTITY
        if transform is not None:
            position = columns.index(transform[0])
            values[position] = _canonical_text(_json.loads(str(values[position])))
        expected[_canonical_row(values)] += 1
    if table == "meta":
        marker = source.execute(
            "SELECT value FROM meta WHERE key='format_identity'"
        ).fetchone()
        if marker is None:
            values = [None] * len(columns)
            values[columns.index("key")] = "format_identity"
            values[columns.index("value")] = FORMAT_IDENTITY
            expected[_canonical_row(values)] += 1
        elif marker[0] != (PRIOR_FORMAT_IDENTITY if prior_format else FORMAT_IDENTITY):
            raise TransitionError("unrecognized source format identity")
    for row in staged_rows:
        values = list(row)
        if transform is not None:
            column, restore = transform
            position = columns.index(column)
            values[position] = _canonical_text(
                restore(_json.loads(str(values[position])))
            )
        actual[_canonical_row(values)] += 1
    if expected != actual:
        raise TransitionError(f"migration changed retained cells in {table}")


def _verify_copy(
    source: _Path,
    staged: _Path,
    version: str,
    transforms: dict[str, tuple[str, _Callable[[object], object]]],
    added_ddl: tuple[str, ...],
    *,
    prior_format: bool = False,
    retired: frozenset[str] = frozenset(),
) -> None:
    old = _connect_read_only(source)
    new = _connect_read_only(staged)
    try:
        if _integrity(new) != "ok":
            raise TransitionError("staged database failed integrity check")
        expected = _sqlite3.connect(":memory:")
        try:
            for statement in added_ddl:
                expected.execute(statement)
            added_tables = frozenset(_table_names(expected))
            if _catalog(new) != _catalog(old) | _catalog(expected):
                raise TransitionError("migration changed the expected SQLite catalog")
        finally:
            expected.close()
        original_tables = frozenset(_table_names(old))
        if frozenset(_table_names(new)) != original_tables | added_tables:
            raise TransitionError("migration changed retained table inventory")
        for table in sorted(original_tables):
            query = f"SELECT COUNT(*) FROM {_quoted(table)}"
            expected_count = old.execute(query).fetchone()[0]
            if table in {"delivery_selections", "delivery_cursors"}:
                expected_count -= sum(
                    row[0] in retired
                    for row in old.execute(f"SELECT selection_id FROM {_quoted(table)}")
                )
            # The explicit new format marker is verified cell-for-cell below.
            if table != "meta" and expected_count != new.execute(query).fetchone()[0]:
                raise TransitionError(f"migration changed row count: {table}")
            _verify_table(
                old,
                new,
                table,
                version=version,
                transform=transforms.get(table),
                prior_format=prior_format,
                retired=retired,
            )
        for table in added_tables:
            if new.execute(f"SELECT 1 FROM {_quoted(table)} LIMIT 1").fetchone():
                raise TransitionError(f"migration populated new index: {table}")
        if new.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise TransitionError("migration introduced broken foreign keys")
    finally:
        old.close()
        new.close()


def _verify_repository_copy(source: _Path, staged: _Path) -> None:
    _verify_copy(
        source,
        staged,
        "16",
        {
            "verification_runs": ("canonical_json", _restore_verification),
            "challenges": ("canonical_json", _restore_challenge),
            "record_receipts": ("canonical_json", _restore_receipt),
        },
        (),
    )


def verify_schema15_staging(paths: TransitionPaths) -> None:
    _verify_repository_copy(paths.archive, paths.staging)


def verify_installation_schema1_staging(paths: TransitionPaths) -> None:
    _verify_copy(
        paths.archive,
        paths.staging,
        "2",
        {
            "functional_pyramid_receipts": (
                "dependent_effect_refs_json",
                _restore_installation_dependencies,
            )
        },
        SCHEMA2_DDL,
    )


@_dataclasses.dataclass(frozen=True)
class _HistoricalParticipation:
    """Only the retained facts needed to prove a historical selector."""

    receipt_selector: m.FunctionalPyramidReceiptSelector
    committed_at: _datetime.datetime
    action: m.FunctionalPyramidAction
    pyramid_id: m.FunctionalPyramidId | None
    version: m.FunctionalPyramidVersion | None
    participation_effects: tuple[m.FunctionalPyramidParticipationEffect, ...]
    effects: tuple[m.AcceptedDependencyEffect, ...]


def _participation_copy(copied: object) -> _HistoricalParticipation:
    """Read the historical rendered copy without the current runtime decoder.

    Historical copies carry ``members`` and old ``SupportEvaluation`` support
    that the current public model no longer accepts. Only the immutable facts
    compared against the retained receipt are decoded here.
    """
    try:
        record = _object(copied, "FunctionalPyramidRecorded")
        selector = m.from_canonical(
            m.FunctionalPyramidReceiptSelector, record["receipt_selector"]
        )
        committed_at = _datetime.datetime.fromisoformat(str(record["committed_at"]))
        action = m.FunctionalPyramidAction(str(record["action"]))
        raw_pyramid = record.get("pyramid_id")
        pyramid_id = (
            None
            if raw_pyramid is None
            else m.from_canonical(m.FunctionalPyramidId, raw_pyramid)
        )
        raw_version = record.get("version")
        version = (
            None
            if raw_version is None
            else m.from_canonical(m.FunctionalPyramidVersion, raw_version)
        )
        participation_effects = tuple(
            m.from_canonical(m.FunctionalPyramidParticipationEffect, item)
            for item in _sequence(record.get("participation_effects", []))
        )
        effects: list[m.AcceptedDependencyEffect] = []
        for raw_surface in _sequence(record.get("dependent_effects", [])):
            surface = _object(raw_surface, "ChangedSurface")
            key = m.from_canonical(m.SurfaceKey, surface["surface"])
            for raw_conclusion in _sequence(surface.get("conclusions", [])):
                if not isinstance(raw_conclusion, dict) or raw_conclusion.get(
                    "$type"
                ) not in ("ChangedConclusion", "EffectDisposition"):
                    raise TransitionError("historical participation conclusion differs")
                ref = m.from_canonical(m.ConclusionRevisionRef, raw_conclusion["ref"])
                reasons = tuple(
                    m.ChangeReason(str(item))
                    for item in _sequence(raw_conclusion["reasons"])
                )
                effects.append(m.AcceptedDependencyEffect(key, ref, reasons))
        return _HistoricalParticipation(
            selector,
            committed_at,
            action,
            pyramid_id,
            version,
            participation_effects,
            tuple(effects),
        )
    except TransitionError:
        raise
    except (ValueError, TypeError, KeyError) as exc:
        raise TransitionError(
            "historical participation copy cannot be decoded"
        ) from exc


def verified_participation_selector(
    copied: object,
    receipt_for: _Callable[[m.RequestId], m.FunctionalPyramidReceipt | None],
) -> m.FunctionalPyramidReceiptSelector:
    """Discard a rendered copy only when canonical immutable facts cover it."""
    result = _participation_copy(copied)
    return _verify_participation_copy(
        result, receipt_for(result.receipt_selector.request_id)
    )


def _verify_participation_copy(
    result: _HistoricalParticipation,
    receipt: m.FunctionalPyramidReceipt | None,
) -> m.FunctionalPyramidReceiptSelector:
    if receipt is None:
        raise TransitionError(
            "historical participation acceptance is not fully retained"
        )
    effects = result.effects
    retained = receipt.dependency_effects
    if isinstance(retained, m.AcceptedDependencyEffects):
        effects_match = set(effects) == set(retained.effects) and len(effects) == len(
            retained.effects
        )
    elif isinstance(retained, m.HistoricalAcceptanceDetailUnavailable):
        refs = tuple(effect.ref for effect in effects)
        effects_match = len(refs) == len(retained.dependent_effect_refs) and set(
            refs
        ) == set(retained.dependent_effect_refs)
    else:
        effects_match = False
    if (
        not effects_match
        or result.receipt_selector.request_id != receipt.request_id
        or result.committed_at != receipt.committed_at
        or result.action != receipt.action
        or result.pyramid_id != receipt.pyramid_id
        or result.version != receipt.version
        or result.participation_effects != receipt.participation_effects
    ):
        raise TransitionError("historical participation copy differs from acceptance")
    return result.receipt_selector


def _backup_acceptance(
    path: _Path, request_id: m.RequestId
) -> tuple[m.FunctionalPyramidReceipt, _datetime.datetime] | None:
    """Decode an independently verified backup row, offline only."""
    from span.shell.sqlite_store.functional_pyramid import _decode_receipt

    connection = _connect_read_only(path)
    connection.row_factory = _sqlite3.Row
    try:
        version = connection.execute(
            "SELECT value FROM meta WHERE key='schema_version'"
        ).fetchone()
        if version is None or version[0] not in ("1", "2", "3"):
            return None
        if version[0] in ("2", "3"):
            require_format(connection, error_factory=TransitionError)
        row = connection.execute(
            "SELECT * FROM functional_pyramid_receipts WHERE request_id=?",
            (request_id.value,),
        ).fetchone()
        if row is None or row["replay_expires_at"] is None:
            return None
        expiry = _datetime.datetime.fromisoformat(row["replay_expires_at"])
        if version[0] == "1":
            payload = installation_dependency_payload(
                _json.loads(row["dependent_effect_refs_json"])
            )
            row = connection.execute(
                "SELECT request_id, content_digest, committed_at, action, pyramid_id,"
                " version, members_json, participation_effects_json,"
                " ? AS dependent_effect_refs_json FROM functional_pyramid_receipts"
                " WHERE request_id=?",
                (_canonical_text(payload), request_id.value),
            ).fetchone()
        return _decode_receipt(row), expiry
    finally:
        connection.close()


def _archived_acceptance(
    paths: TransitionPaths, receipt: dict[str, object], request_id: m.RequestId
) -> tuple[m.FunctionalPyramidReceipt, _datetime.datetime]:
    """Use only exact, verified, installation-bound recovery artifacts."""
    from span.shell.install.recovery import (
        _load_manifest,
        _managed_backup_dirs,
        verify_backup,
    )
    from span.shell.sqlite_store.functional_pyramid import INSTALLATION_STORE_RELATIVE

    candidates = {path for path, _ in _managed_backup_dirs(paths.data_dir / "backups")}
    named = receipt.get("data_backup")
    if isinstance(named, str) and _Path(named).is_absolute():
        candidates.add(_Path(named))
    proven: list[tuple[m.FunctionalPyramidReceipt, _datetime.datetime]] = []
    for backup in sorted(candidates):
        if backup.is_symlink():
            continue
        try:
            manifest = _load_manifest(backup)
            if manifest.data_dir != str(paths.data_dir.resolve()) or not any(
                artifact.path == INSTALLATION_STORE_RELATIVE.as_posix()
                for artifact in manifest.artifacts
            ):
                continue
            if not verify_backup(backup, offline_installation_source=True).ok:
                continue
            accepted = _backup_acceptance(
                backup / INSTALLATION_STORE_RELATIVE, request_id
            )
        except (OSError, ValueError, TypeError, KeyError, SystemExit, _sqlite3.Error):
            continue
        if accepted is not None and accepted not in proven:
            proven.append(accepted)
    if len(proven) != 1:
        raise TransitionError(
            "expired historical participation lacks unique independent acceptance proof"
        )
    return proven[0]


def _verify_accepted_version(
    paths: TransitionPaths, receipt: m.FunctionalPyramidReceipt
) -> None:
    """An archived receipt must agree with the surviving canonical version."""
    assert receipt.pyramid_id is not None and receipt.version is not None
    connection = _connect_read_only(paths.staging)
    try:
        row = connection.execute(
            "SELECT content_digest, committed_at FROM functional_pyramid_versions"
            " WHERE pyramid_id=? AND version=?",
            (receipt.pyramid_id.value, receipt.version.value),
        ).fetchone()
        if (
            row is None
            or row[0] != receipt.content_digest.value
            or _datetime.datetime.fromisoformat(row[1]) != receipt.committed_at
        ):
            raise TransitionError("historical participation version proof differs")
    finally:
        connection.close()


def _expired_dispositions(
    paths: TransitionPaths,
    roots: tuple[str, ...],
    receipt: m.FunctionalPyramidReceipt,
    now: _datetime.datetime,
) -> tuple[m.ChangedConclusion | m.EffectDisposition, ...]:
    """Use the normal effect evaluator on the verified staged stores."""
    from span.shell.context import RepositoryRuntime
    from span.shell.filesystem_evidence import (
        FilesystemEvidenceSource,
        FilesystemRegisteredRoots,
    )
    from span.shell.functional_pyramid import compose_functional_pyramid_service
    from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION
    from span.shell.sqlite_store.lifecycle import LifecycleStore

    if not receipt.dependency_refs:
        return ()
    runtimes: dict[str, RepositoryRuntime] = {}
    from span.shell.repository_identity import repository_id_from_config

    by_id = {repository_id_from_config(root): root for root in roots}
    if len(by_id) != len(roots):
        raise TransitionError("historical disposition repository identities conflict")
    registered = tuple(sorted(by_id))
    registry = FilesystemRegisteredRoots(by_id.__getitem__, lambda: registered)
    with _ExitStack() as resources:
        state = FunctionalPyramidInstallationStore(
            paths.staging, retention=DEFAULT_LIFECYCLE_RETENTION
        )
        resources.callback(state.close)
        for repository_id, root in by_id.items():
            staged = TransitionPaths(
                paths.data_dir, repository_id, target_schema=16
            ).staging
            lifecycle = LifecycleStore(
                staged,
                retention=DEFAULT_LIFECYCLE_RETENTION,
                initialize_schema=False,
                clock=lambda: now,
            )
            resources.callback(lifecycle.close)
            if lifecycle.require_repository(repository_id) != root:
                raise TransitionError(
                    "historical disposition repository binding differs"
                )
            runtimes[repository_id] = RepositoryRuntime(
                repository_id,
                root,
                FilesystemEvidenceSource(
                    repository_id, root, registered_roots=registry
                ),
                lifecycle,
            )
        repository_paths = tuple(
            (owner, str(runtimes[owner].store.path)) for owner in registered
        )
        service = compose_functional_pyramid_service(
            state=state,
            repository_runtime=runtimes.__getitem__,
            registered_roots=registry,
            repository_paths=lambda owners: tuple(
                (owner, str(runtimes[owner].store.path)) for owner in owners
            ),
            clock=lambda: now,
        )
        with state.transaction(repository_paths) as transaction:
            required = frozenset(
                owner
                for owner in registered
                if transaction.active_pyramid_id(owner) is not None
            )
            return service.transaction_effects(transaction).receipt_dispositions(
                receipt, required_governance=required
            )


def _expired_acceptance(
    paths: TransitionPaths,
    administrative: dict[str, object],
    result: _HistoricalParticipation,
    roots: tuple[str, ...],
    now: _datetime.datetime,
    pending: tuple[bool, m.FunctionalPyramidReceiptSelector | None],
) -> m.FunctionalPyramidReceipt:
    receipt, expiry = _archived_acceptance(
        paths, administrative, result.receipt_selector.request_id
    )
    _verify_participation_copy(result, receipt)
    if receipt.pyramid_id is None or receipt.version is None:
        raise TransitionError("historical finalized participation has no version")
    _verify_accepted_version(paths, receipt)
    verified, pending_selector = pending
    if not _support_rules.receipt_reap_eligible(
        receipt,
        now=now,
        replay_expires_at=expiry,
        dispositions=_expired_dispositions(paths, roots, receipt, now),
        pending_ownership_verified=verified,
        pending_request=pending_selector,
    ):
        raise TransitionError(
            "expired historical participation disposition is not verified"
        )
    return receipt


def _convert_governed_receipt(
    paths: TransitionPaths,
    receipt: dict[str, object],
    roots: tuple[str, ...],
    now: _datetime.datetime,
) -> dict[str, object]:
    from span.shell.install import governed
    from span.shell.policy import DEFAULT_LIFECYCLE_RETENTION

    accepted = governed._object(receipt.get(governed.ACCEPTED, {}))
    raw_pending = receipt.get(governed.PENDING)
    pending = None if raw_pending is None else governed._object(raw_pending)
    store = FunctionalPyramidInstallationStore(
        paths.staging, retention=DEFAULT_LIFECYCLE_RETENTION, read_only=True
    )
    try:
        for repository_id, raw_entry in accepted.items():
            entry = governed._object(raw_entry)
            if "participation_results" not in entry:
                continue
            selectors = governed._array(entry.get("participation_receipts", []))
            for copied in governed._array(entry.pop("participation_results")):
                result = _participation_copy(copied)
                selector = result.receipt_selector
                retained = store.receipt(selector.request_id)
                if retained is None:
                    retained = _expired_acceptance(
                        paths,
                        receipt,
                        result,
                        roots,
                        now,
                        governed.pending_participation(
                            paths.data_dir, store.receipt, store.pyramid_members
                        ),
                    )
                else:
                    _verify_participation_copy(result, retained)
                if (
                    retained.pyramid_id is None
                    or retained.version is None
                    or retained.members
                    != store.pyramid_members(retained.pyramid_id, retained.version)
                    or repository_id
                    not in {member.repository_id for member in retained.members}
                ):
                    raise TransitionError("historical participation membership differs")
                encoded = m.to_canonical(selector)
                if encoded not in selectors:
                    selectors.append(encoded)
            entry["participation_receipts"] = selectors
            accepted[repository_id] = entry
        if pending is not None and "participation_result" in pending:
            verified, pending_selector = governed.pending_participation(
                paths.data_dir, store.receipt, store.pyramid_members
            )
            copied_selector = verified_participation_selector(
                pending["participation_result"], store.receipt
            )
            if not verified or pending_selector != copied_selector:
                raise TransitionError(
                    "historical pending participation cannot be verified"
                )
            pending["participation_receipt"] = m.to_canonical(copied_selector)
            del pending["participation_result"]
            receipt[governed.PENDING] = pending
    finally:
        store.close()
    receipt[governed.ACCEPTED] = accepted
    return receipt


def stage_governed_receipt(
    paths: TransitionPaths, roots: tuple[str, ...], now: _datetime.datetime
) -> tuple[str, str] | None:
    """Prepare verified administrative preimage and selector-only replacement."""
    from span.shell.install import governed
    from span.shell.install.receipt import publish_install_bytes
    from span.shell.store_transition import _sha256_file

    active = paths.data_dir / "install.json"
    if not active.exists():
        return None
    preimage = paths.transition_dir / "install-before.json"
    staged = paths.transition_dir / "install-after.json"
    original = active.read_bytes()
    receipt = _json.loads(original)
    accepted = governed._object(receipt.get(governed.ACCEPTED, {}))
    raw_pending = receipt.get(governed.PENDING)
    pending = None if raw_pending is None else governed._object(raw_pending)
    if not any(
        "participation_results" in governed._object(entry)
        for entry in accepted.values()
    ) and (pending is None or "participation_result" not in pending):
        return None
    if preimage.exists():
        if preimage.read_bytes() != original:
            raise TransitionError("installation receipt preimage changed")
    else:
        publish_install_bytes(preimage, original, replace=False)
    converted = _convert_governed_receipt(paths, receipt, roots, now)
    encoded = (_json.dumps(converted, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if staged.exists():
        if staged.read_bytes() != encoded:
            raise TransitionError("unbound staged installation receipt differs")
    else:
        publish_install_bytes(staged, encoded, replace=False)
    return _sha256_file(preimage), _sha256_file(staged)


def stage_group_governed_receipt(
    paths: TransitionPaths, group: TransitionManifest, config: TransitionConfig
) -> None:
    from span.shell.store_transition import _advance, _group_has_step, _write_manifest

    if _group_has_step(group, "governed-receipt-staged"):
        return
    digests = stage_governed_receipt(paths, group.coordinated_roots, config.clock())
    if digests is not None:
        _write_manifest(
            paths,
            _advance(
                group,
                group.state,
                "governed-receipt-staged",
                clock=config.clock,
                detail=":".join(digests),
            ),
        )


def publish_group_governed_receipt(
    paths: TransitionPaths, group: TransitionManifest, *, rollback: bool = False
) -> None:
    """Publish or reverse an exact manifest-bound receipt replacement."""
    from span.shell.install.receipt import publish_install_bytes
    from span.shell.store_transition import _sha256_file

    steps = tuple(
        step for step in group.steps if step.name == "governed-receipt-staged"
    )
    if not steps:
        return
    if len(steps) != 1:
        raise TransitionError("ambiguous governed receipt transition")
    digests = tuple(steps[0].detail.split(":"))
    active = paths.data_dir / "install.json"
    before = paths.transition_dir / "install-before.json"
    after = paths.transition_dir / "install-after.json"
    if (_sha256_file(before), _sha256_file(after)) != digests:
        raise TransitionError("verified installation receipt artifacts changed")
    source, target = (after, before) if rollback else (before, after)
    actual = active.read_bytes()
    if actual == target.read_bytes():
        return
    if actual != source.read_bytes():
        raise TransitionError("installation receipt changed after staging; preserve it")
    publish_install_bytes(active, target.read_bytes(), replace=True)
