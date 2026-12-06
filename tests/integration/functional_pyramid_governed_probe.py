#!/usr/bin/env python3
"""Black-box installed Functional Pyramid governance journey.

Runs under the isolated installed interpreter, imports no span module and
drives only the public three-tool MCP surface. The fixture deliberately uses two
physical repository databases and cross-repository rule authority.
"""

from __future__ import annotations

import asyncio
import datetime
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import traceback

from lifecycle_probe import _call


async def _select(session, kind, **fields):
    return await _call(session, "ask", {"selector": {"$type": kind, **fields}})


async def _reference(session, repository, locator):
    return await _call(
        session, "ask", {"repository_id": repository, "reference": locator}
    )


def _value(value):
    return value.get("value") if isinstance(value, dict) and "value" in value else value


def _dicts(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from _dicts(child)
    elif isinstance(value, list):
        for child in value:
            yield from _dicts(child)


def _has_route_support(value) -> bool:
    return any(
        item.get("$type") == "GovernanceSupportBasis"
        and "scope" in item
        and "pyramid_id" in item
        and "route_identity" not in item
        for item in _dicts(value)
    )


def _authority_locators(value, repository_id):
    found = set()
    for item in _dicts(value):
        if item.get("$type") != "AuthoritySupportBasis":
            continue
        evidence = item.get("evidence")
        if not isinstance(evidence, dict):
            continue
        if evidence.get("repository_id") != repository_id:
            continue
        locator = evidence.get("locator")
        if locator:
            found.add(locator)
    return sorted(found)


def _reasons(candidate, field):
    return sorted(
        {item.get("reason") for item in candidate.get(field, []) if item.get("reason")}
    )


def _context_for(result, repository_id):
    return next(
        item
        for item in result.get("reestablishment_contexts", [])
        if item.get("repository_id") == repository_id
    )


def _surface_repositories(result):
    repositories = []
    for item in result.get("surfaces", []):
        surface = item.get("surface", {})
        repository_id = surface.get("repository_id")
        if repository_id:
            repositories.append(repository_id)
    return sorted(set(repositories))


def _install(command, data_dir, repository_id):
    result = subprocess.run(command, capture_output=True, text=True, timeout=600)
    if result.returncode:
        raise RuntimeError(
            "governed install failed: " + (result.stderr or result.stdout)[-8000:]
        )
    receipt = json.loads((pathlib.Path(data_dir) / "install.json").read_text())
    entry = receipt["governed_initialization"][repository_id]
    assert "participation_results" not in entry
    assert "pending_governed_initialization" not in receipt
    return entry["participation_receipts"][-1]


async def _curate(session, repository, request, uid, version, cid, reasoning):
    return await _call(
        session,
        "record",
        {
            "repository_id": repository,
            "request_id": request,
            "kind": "understanding",
            "understanding_id": uid,
            "expected_version": version,
            "actions": {"curate": [{"conclusion_id": cid, "reasoning": reasoning}]},
            "provenance": "installed governed reviewer",
        },
    )


async def _cross_repository_dispute(session, owner, dependent, answer, version):
    reference = answer["conclusions"][0]["ref"]
    premise = {
        key: _value(reference[key])
        for key in ("understanding_id", "conclusion_id", "revision")
    }
    created, error = await _call(
        session,
        "record",
        {
            "repository_id": dependent,
            "request_id": "cross-premise-create",
            "kind": "understanding",
            "question": "What follows from the retained alpha conclusion?",
            "scope_paths": ["README.md"],
            "conclusion": "This repository relies on the established alpha meaning.",
            "support": [
                {"$type": "source", "locator": "README.md"},
                {"$type": "premise", **premise},
            ],
        },
    )
    assert not error and created["$type"] == "UnderstandingRecorded", created
    uid = _value(created["understanding_id"])
    ref = created["revision_effects"][0]["effect"]["ref"]
    curated, error = await _curate(
        session,
        dependent,
        "cross-premise-curate",
        uid,
        _value(created["version"]),
        _value(ref["conclusion_id"]),
        "reviewed the premise and the local evidence",
    )
    assert not error and curated["$type"] == "UnderstandingRecorded", curated

    async def observe(challenge_id=None):
        result, failed = await _select(
            session,
            "CurrentUnderstandingSelector",
            repository_id=dependent,
            understanding_id=uid,
        )
        assert not failed and result["$type"] == "Answer", result
        view = result["conclusions"][0]
        assert view["ref"] == ref and view["support"]["state"] == "CURRENT", view
        limits = view["support"]["limitations"]
        if challenge_id is None:
            assert not limits, limits
        else:
            assert any(
                challenge_id in item and owner in item for item in limits
            ), limits

    await observe()
    challenged, error = await _call(
        session,
        "reconsider",
        {
            "repository_id": owner,
            "challenge": {
                "request_id": "cross-premise-dispute",
                "understanding_id": premise["understanding_id"],
                "target_version": version,
                "target_conclusions": [premise],
                "reason": "The retained alpha meaning needs review.",
                "evidence": [],
            },
        },
    )
    assert not error and challenged["$type"] == "Challenged", challenged
    facts = challenged["challenge"]["facts"]
    cid = _value(facts["challenge_id"])
    await observe(cid)
    direct, error = await _select(
        session,
        "CurrentUnderstandingSelector",
        repository_id=owner,
        understanding_id=premise["understanding_id"],
    )
    assert not error and direct["$type"] == "Gap" and direct["reason"] == "disputed"
    settled, error = await _call(
        session,
        "record",
        {
            "repository_id": owner,
            "request_id": "cross-premise-settle",
            "kind": "understanding",
            "understanding_id": premise["understanding_id"],
            "expected_version": version,
            "actions": {},
            "challenge_dispositions": [
                {
                    "$type": "resolved",
                    "challenge_id": cid,
                    "expected_challenge_revision": _value(facts["challenge_revision"]),
                    "reasoning": "The evidence supports the unchanged meaning.",
                }
            ],
        },
    )
    assert not error and settled["$type"] == "UnderstandingRecorded", settled
    await observe()


async def _real_source_journey(session, root, owner):
    locator = "src/release_identity.py"
    surface = {"repository_id": owner, "reference": locator}
    cold, error = await _call(session, "ask", surface)
    assert not error and cold["$type"] == "Gap", cold
    assert cold["functional_pyramid"]["status"] == "RESOLVED", cold
    source = root / locator
    before = source.read_text()
    command = [
        sys.executable,
        str(source),
        "--package-version",
        "1.0.0b5",
        "--field",
        "registry_version",
    ]
    assert subprocess.check_output(command, text=True).strip() == "1.0.0-beta.5"
    request = {
        **surface,
        "request_id": "release-admit",
        "evidence": [{"locator": locator, "ranges": []}],
    }
    admitted, error = await _call(session, "ask", request)
    assert not error and "admission" in admitted, admitted
    admission = admitted["admission"]
    assert "PEP440_RELEASE" in before and "PEP440_RELEASE" not in json.dumps(admitted)
    observation = admission["outcomes"][0]["observation_id"]
    create = {
        "context": admission["context"],
        "request_id": "release-capture",
        "kind": "understanding",
        "question": "How is the prerelease registry version serialized?",
        "scope_paths": [locator],
        "conclusion": "The beta label and number are separated by a dot.",
        "observation_id": _value(observation),
    }
    accepted, error = await _call(session, "record", create)
    assert not error and accepted["$type"] == "UnderstandingRecorded", accepted
    uid, version = _value(accepted["understanding_id"]), _value(accepted["version"])
    ref = accepted["revision_effects"][0]["effect"]["ref"]
    cid = _value(ref["conclusion_id"])
    pending, error = await _call(session, "ask", surface)
    assert not error and pending["reason"] == "pending_curation", pending
    curated, error = await _curate(
        session,
        owner,
        "release-review",
        uid,
        version,
        cid,
        "Reviewed actual serializer.",
    )
    assert not error and curated["$type"] == "UnderstandingRecorded", curated
    verification, error = await _call(
        session,
        "record",
        {
            "repository_id": owner,
            "request_id": "release-verification",
            "kind": "verification",
            "run": {
                "scope_description": "Registry serialization",
                "scope_paths": [locator],
                "evidence": [{"locator": locator, "ranges": []}],
                "command": " ".join(command),
                "scenario": "Beta prerelease registry serialization",
                "outcome": "PASS",
                "observed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "observer": "installed acceptance driver",
            },
        },
    )
    assert not error and verification["$type"] == "VerificationRecorded", verification
    assert verification["qualification"]["state"] == "CURRENT"
    selector = {"selector": verification["receipt_selector"]}
    receipt, error = await _call(session, "ask", selector)
    assert not error and receipt["$type"] == "RetrievedReceipt", receipt
    warm, error = await _call(session, "ask", surface)
    assert not error and warm["$type"] == "Answer", warm
    assert warm["verification"][0]["facts"]["run_id"] == verification["run_id"]
    anchor = 'registry_version += "-" + ".".join(semver_parts)'
    assert before.count(anchor) == 1
    source.write_text(before.replace(anchor, anchor.replace('"."', '"-"')))
    assert subprocess.check_output(command, text=True).strip() == "1.0.0-beta-5"
    changed, error = await _call(
        session, "reconsider", {"repository_id": owner, "changed_paths": [locator]}
    )
    assert not error and changed["$type"] == "Changed", changed
    effects = [
        item for item in _dicts(changed) if item.get("$type") == "ChangedConclusion"
    ]
    assert [item["ref"] for item in effects] == [ref], effects
    assert effects[0]["support"]["state"] == "REASSESSMENT_REQUIRED", effects
    replay, error = await _call(session, "ask", request)
    assert not error and replay["admission"] == admission, replay
    correction = {
        "context": _context_for(changed, owner),
        "request_id": "release-correct",
        "kind": "understanding",
        "understanding_id": uid,
        "expected_version": _value(curated["version"]),
        "actions": {
            "correct": [
                {
                    "conclusion_id": cid,
                    "locator": locator,
                    "conclusion": "The beta label and number are separated by a hyphen.",
                }
            ]
        },
    }
    corrected, error = await _call(session, "record", correction)
    assert not error and corrected["$type"] == "UnderstandingRecorded", corrected
    repeated, error = await _call(session, "record", correction)
    assert not error and repeated["receipt_selector"] == corrected["receipt_selector"]
    correction_selector = {"selector": repeated["receipt_selector"]}
    correction_receipt, error = await _call(session, "ask", correction_selector)
    assert not error and correction_receipt["$type"] == "RetrievedReceipt"
    pending, error = await _call(session, "ask", surface)
    assert not error and pending["reason"] == "pending_curation", pending
    reviewed, error = await _curate(
        session,
        owner,
        "release-review-correction",
        uid,
        _value(corrected["version"]),
        cid,
        "Reviewed actual changed serialization.",
    )
    assert not error and reviewed["$type"] == "UnderstandingRecorded", reviewed
    answer, error = await _call(session, "ask", surface)
    assert not error and answer["$type"] == "Answer", answer
    assert answer["groups"][0]["conclusions"][0]["statement"] == (
        "The beta label and number are separated by a hyphen."
    )
    recovered, error = await _call(session, "ask", selector)
    assert not error and recovered == receipt, recovered
    recovered_correction, error = await _call(session, "ask", correction_selector)
    assert not error and recovered_correction == correction_receipt
    assert answer["verification"][0]["qualification"]["state"] != "CURRENT"


async def _field_scale(session, params, owner, expected):
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    selector = {
        "$type": "FunctionalPyramidDirectorySelector",
        "repository_id": owner,
        "directory": "rules",
    }
    first, error = await _call(session, "ask", {"selector": selector})
    assert not error and first["$type"] == "FunctionalPyramidView", first
    assert first["status"] == "RESOLVED" and first["truncated"], first
    token = first["next_after"]
    assert token and first["selection_id"]
    items = list(first["placements"])
    for invalid in (
        {"selector": {**selector, "directory": ".", "after": token}},
        {"continuation": "cur-srv-forged"},
    ):
        rejected, error = await _call(session, "ask", invalid)
        assert not error and rejected["$type"] == "Rejected", rejected
    page, error = await _call(
        session, "ask", {"selector": {**selector, "after": token}}
    )
    assert not error and page["$type"] == "ResultPage", page
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as fresh:
            await fresh.initialize()
            same, error = await _call(fresh, "ask", {"continuation": token})
            assert not error and same == page, same
            while True:
                assert page["selection_id"] == first["selection_id"]
                assert page["result_kind"] == "FunctionalPyramidView"
                for part in page["parts"]:
                    assert part["$type"] == "PlacementsPart"
                    assert part.get("parent") is None
                    assert part["start"] == len(items)
                    assert part["total"] == len(expected)
                    items.extend(part["items"])
                token = page["continuation"]
                if token is None:
                    assert not page["truncated"]
                    break
                page, error = await _call(fresh, "ask", {"continuation": token})
                assert not error and page["$type"] == "ResultPage", page
    assert len(items) == len(expected)
    assert {item["document"]["path"] for item in items} == set(expected)
    assert all(
        item["document_repository_id"] == item["document"]["repository_id"] == owner
        for item in items
    )
    return {"reassembled": len(items)}


async def _run(exe, repo_a, repo_b, data_dir, repo_a_id, repo_b_id, command):
    from mcp import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    params = StdioServerParameters(
        command=exe,
        args=[
            "--data-dir",
            str(data_dir),
            "--repo",
            str(repo_a),
            "--repo",
            str(repo_b),
        ],
        env=env,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listed = (await session.list_tools()).tools
            specs = [tool.model_dump(by_alias=True) for tool in listed]
            schemas = {
                "input": {spec["name"]: spec["inputSchema"] for spec in specs},
                "output": {spec["name"]: spec["outputSchema"] for spec in specs},
            }
            digest = hashlib.sha256(
                json.dumps(schemas, sort_keys=True).encode()
            ).hexdigest()
            receipt = json.loads((pathlib.Path(data_dir) / "install.json").read_text())
            assert digest[:16] == receipt["verify"]["build_identity"]["schema_digest"]
            if isinstance(command, dict):
                return await _field_scale(
                    session, params, repo_b_id, command["expected"]
                )

            unknown_repository, unknown_repository_error = await _select(
                session,
                "FunctionalPyramidSelector",
                repository_id="repo-not-registered",
            )
            unknown_pyramid, unknown_pyramid_error = await _select(
                session,
                "FunctionalPyramidSelector",
                pyramid_id={"value": "fp-not-active"},
            )

            pre_status, pre_status_error = await _select(
                session, "FunctionalPyramidSelector", repository_id=repo_a_id
            )

            invalid_source = {
                "locator": "docs/invalid-functional-pyramid.json",
                "ranges": [],
            }
            ordinary_source = {"locator": "docs/functional-pyramid.json", "ranges": []}
            mixed_candidate, mixed_candidate_error = await _call(
                session,
                "ask",
                {
                    "selector": {
                        "$type": "FunctionalPyramidCandidateSelector",
                        "action": "activate",
                        "members": [
                            {
                                "repository_id": repo_a_id,
                                "declaration_sources": [invalid_source],
                            },
                            {
                                "repository_id": "repo-not-registered",
                                "declaration_sources": [ordinary_source],
                            },
                        ],
                    }
                },
            )

            manual_activation, _ = await _call(
                session,
                "record",
                {
                    "request_id": "manual-activation-forbidden",
                    "kind": "functional_pyramid",
                    "action": "activate",
                    "members": [
                        {
                            "repository_id": repo_a_id,
                            "declaration_sources": [invalid_source],
                        }
                    ],
                },
            )
            pre_created, pre_created_error = await _call(
                session,
                "record",
                {
                    "repository_id": repo_a_id,
                    "request_id": "preactivation-normative-create",
                    "kind": "understanding",
                    "question": "What constrains alpha before adoption?",
                    "scope_paths": ["src/alpha.py"],
                    "conclusion": "Alpha has a normative pre-adoption constraint.",
                    "locator": "src/alpha.py",
                    "assertion_nature": "NORMATIVE",
                    "provenance": "installed preactivation probe",
                },
            )
            pre_understanding_id = _value(pre_created.get("understanding_id"))
            pre_version = _value(pre_created.get("version"))
            pre_affected = [
                item["effect"]["ref"]
                for item in pre_created.get("revision_effects", [])
            ]
            pre_conclusion_id = (
                _value(pre_affected[0].get("conclusion_id")) if pre_affected else None
            )

            accepted_selector = _install(command, data_dir, repo_a_id)
            activation_id = _value(accepted_selector["request_id"])
            activation_receipt_before, activation_receipt_before_error = await _select(
                session,
                "FunctionalPyramidReceiptSelector",
                request_id={"value": activation_id},
            )
            members = [
                {
                    "repository_id": member,
                    "declaration_sources": [
                        {"locator": ref["locator"], "ranges": []}
                        for ref in activation_receipt_before["member_declaration_refs"]
                        if ref["repository_id"] == member
                    ],
                }
                for member in activation_receipt_before["member_repository_ids"]
            ]
            candidate, candidate_error = await _select(
                session,
                "FunctionalPyramidCandidateSelector",
                action="revise",
                members=members,
                pyramid_id=activation_receipt_before["pyramid_id"],
                expected_version=activation_receipt_before["version"],
            )

            activation_args = {
                "request_id": activation_id,
                "kind": "functional_pyramid",
                "action": "activate",
                "members": members,
            }
            activation_replay_before, activation_replay_before_error = await _call(
                session, "record", activation_args
            )
            activated = activation_replay_before
            activated_error = activation_replay_before_error
            activation_context_a = _context_for(activated, repo_a_id)
            pre_reestablished, pre_reestablished_error = await _call(
                session,
                "record",
                {
                    "request_id": "preactivation-normative-reestablish",
                    "context": activation_context_a,
                    "kind": "understanding",
                    "understanding_id": pre_understanding_id,
                    "expected_version": pre_version,
                    "actions": {
                        "confirm": [
                            {
                                "conclusion_id": pre_conclusion_id,
                                "locator": "src/alpha.py",
                            }
                        ]
                    },
                },
            )
            activation_receipt_after, activation_receipt_after_error = await _call(
                session, "ask", {"selector": activated["receipt_selector"]}
            )
            activation_replay_after, activation_replay_after_error = await _call(
                session, "record", activation_args
            )

            ask_a, ask_a_error = await _reference(session, repo_a_id, "src/alpha.py")
            if pathlib.Path(repo_a).parent == pathlib.Path(repo_b):
                alias, failed = await _reference(
                    session, repo_b_id, f"{repo_a_id}/src/alpha.py"
                )
                assert not failed, alias
                assert alias["surface"] == ask_a["surface"], alias
                assert alias["surface"]["repository_id"] == repo_a_id, alias
                assert alias["functional_pyramid"] == ask_a["functional_pyramid"], alias
            owner_ask, owner_ask_error = await _reference(
                session, repo_b_id, "rules/p2s.md"
            )

            directory_src, directory_src_error = await _select(
                session,
                "FunctionalPyramidDirectorySelector",
                repository_id=repo_a_id,
                directory="src",
            )
            directory_root, directory_root_error = await _select(
                session,
                "FunctionalPyramidDirectorySelector",
                repository_id=repo_a_id,
                directory=".",
            )

            created, created_error = await _call(
                session,
                "record",
                {
                    "repository_id": repo_a_id,
                    "request_id": "governed-normative-create",
                    "kind": "understanding",
                    "question": "What governing rule constrains alpha?",
                    "scope_paths": ["src/alpha.py"],
                    "conclusion": "Alpha is governed by the cross-repository P0 rule.",
                    "locator": "src/alpha.py",
                    "assertion_nature": "NORMATIVE",
                    "provenance": "installed governed probe",
                },
            )
            understanding_id = _value(created.get("understanding_id"))
            version = _value(created.get("version"))
            affected = [
                item["effect"]["ref"] for item in created.get("revision_effects", [])
            ]
            conclusion_id = (
                _value(affected[0].get("conclusion_id")) if affected else None
            )
            captured_ask, captured_ask_error = await _select(
                session,
                "CurrentUnderstandingSelector",
                repository_id=repo_a_id,
                understanding_id=understanding_id,
            )
            pending, pending_error = await _select(
                session, "PendingCurationSelector", repository_id=repo_a_id
            )
            pending_contains_created = any(
                _value(item.get("ref", {}).get("understanding_id")) == understanding_id
                and _value(item.get("ref", {}).get("conclusion_id")) == conclusion_id
                for item in pending.get("items", [])
            )

            curated, curated_error = await _curate(
                session,
                repo_a_id,
                "governed-normative-curate",
                understanding_id,
                version,
                conclusion_id,
                "reviewed cross-repository normative conclusion",
            )
            version = _value(curated.get("version"))
            async with stdio_client(params) as (fresh_read, fresh_write):
                async with ClientSession(fresh_read, fresh_write) as fresh_session:
                    await fresh_session.initialize()
                    fresh_reuse, fresh_reuse_error = await _select(
                        fresh_session,
                        "CurrentUnderstandingSelector",
                        repository_id=repo_a_id,
                        understanding_id=understanding_id,
                    )
            snapshot_before, snapshot_before_error = await _select(
                session,
                "UnderstandingSnapshotSelector",
                repository_id=repo_a_id,
                understanding_id=understanding_id,
            )

            # Change the repository-owned classification, never a generated source.
            for repository in (repo_a, repo_b):
                classification_path = (
                    pathlib.Path(repository) / "docs/classification.json"
                )
                classification = json.loads(classification_path.read_text())
                for row in classification["rows"]:
                    locator = row["document_ref"]
                    if locator == "rules/p0-v1.md":
                        row["document_ref"] = "rules/p0-v2.md"
                    elif locator == "rules/p0-v2.md":
                        row["document_ref"] = "rules/p0-v1.md"
                    for coverage in row.get("coverage", []):
                        for parent in coverage["governing_documents"]:
                            if (
                                isinstance(parent, dict)
                                and parent["document_ref"] == "rules/p0-v1.md"
                            ):
                                parent["document_ref"] = "rules/p0-v2.md"
                classification_path.write_text(
                    json.dumps(classification, sort_keys=True) + "\n"
                )
            revision_selector = _install(command, data_dir, repo_a_id)
            revision_id = _value(revision_selector["request_id"])
            revision_receipt, receipt_error = await _call(
                session,
                "ask",
                {"selector": revision_selector},
            )
            assert not receipt_error
            revision_members = [
                {
                    "repository_id": member,
                    "declaration_sources": [
                        {"locator": ref["locator"], "ranges": []}
                        for ref in revision_receipt["member_declaration_refs"]
                        if ref["repository_id"] == member
                    ],
                }
                for member in revision_receipt["member_repository_ids"]
            ]
            revision_result, changed_error = await _call(
                session,
                "record",
                {
                    "request_id": revision_id,
                    "kind": "functional_pyramid",
                    "action": "revise",
                    "members": revision_members,
                    "pyramid_id": _value(activated["pyramid_id"]),
                    "expected_version": _value(activated["version"]),
                },
            )
            assert (
                revision_result.get("$type") == "FunctionalPyramidRecorded"
            ), revision_result
            changed = {
                "surfaces": revision_result["dependent_effects"],
                "reestablishment_contexts": revision_result["reestablishment_contexts"],
            }
            context_a = _context_for(changed, repo_a_id)
            reestablished, reestablished_error = await _call(
                session,
                "record",
                {
                    "request_id": "governed-normative-reestablish",
                    "context": context_a,
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": version,
                    "actions": {
                        "confirm": [
                            {
                                "conclusion_id": conclusion_id,
                                "locator": "src/alpha.py",
                            }
                        ]
                    },
                },
            )
            snapshot_after, snapshot_after_error = await _select(
                session,
                "UnderstandingSnapshotSelector",
                repository_id=repo_a_id,
                understanding_id=understanding_id,
            )
            ask_after, ask_after_error = await _reference(
                session, repo_a_id, "src/alpha.py"
            )

            version = _value(reestablished.get("version"))
            corrected, corrected_error = await _call(
                session,
                "record",
                {
                    "repository_id": repo_a_id,
                    "request_id": "governed-normative-correct",
                    "kind": "understanding",
                    "understanding_id": understanding_id,
                    "expected_version": version,
                    "actions": {
                        "correct": [
                            {
                                "conclusion_id": conclusion_id,
                                "conclusion": (
                                    "Alpha is governed by the corrected cross-repository "
                                    "P0 rule."
                                ),
                                "locator": "src/alpha.py",
                            }
                        ]
                    },
                    "provenance": "installed governed correction",
                },
            )
            corrected_version = _value(corrected.get("version"))
            corrected_affected = [
                item["effect"]["ref"] for item in corrected.get("revision_effects", [])
            ]
            corrected_conclusion_id = (
                _value(corrected_affected[0].get("conclusion_id"))
                if corrected_affected
                else conclusion_id
            )
            corrected_ask, corrected_ask_error = await _select(
                session,
                "CurrentUnderstandingSelector",
                repository_id=repo_a_id,
                understanding_id=understanding_id,
            )
            corrected_pending, corrected_pending_error = await _select(
                session, "PendingCurationSelector", repository_id=repo_a_id
            )
            corrected_pending_contains_target = any(
                _value(item.get("ref", {}).get("understanding_id")) == understanding_id
                and _value(item.get("ref", {}).get("conclusion_id"))
                == corrected_conclusion_id
                for item in corrected_pending.get("items", [])
            )
            recurated, recurated_error = await _curate(
                session,
                repo_a_id,
                "governed-normative-recurate",
                understanding_id,
                corrected_version,
                corrected_conclusion_id,
                "reviewed corrected governed meaning",
            )
            final_ask, final_ask_error = await _select(
                session,
                "CurrentUnderstandingSelector",
                repository_id=repo_a_id,
                understanding_id=understanding_id,
            )

            assert not final_ask_error and final_ask["$type"] == "Answer", final_ask
            await _cross_repository_dispute(
                session, repo_a_id, repo_b_id, final_ask, _value(recurated["version"])
            )
            await _real_source_journey(session, pathlib.Path(repo_a), repo_a_id)
            errors = {
                key: value for key, value in locals().items() if key.endswith("_error")
            }
            assert not any(errors.values()), errors
            assert unknown_repository["$type"] == unknown_pyramid["$type"] == "Rejected"
            assert {"UNREGISTERED_MEMBER", "DECLARATION_INVALID"}.issubset(
                _reasons(mixed_candidate, "validation_findings")
            )
            assert not _reasons(mixed_candidate, "graph_findings")
            assert pre_status["state"] == "UNCONFIGURED"
            assert manual_activation["$type"] == "Rejected"
            assert candidate["activation_ready"]
            assert activated["$type"] == "FunctionalPyramidRecorded"
            for result in (pre_created, pre_reestablished, created, reestablished):
                assert (
                    result["revision_effects"][0]["qualification"]["state"] == "CURRENT"
                )
            for result in (activated, activation_replay_before):
                assert repo_a_id in _surface_repositories(
                    {"surfaces": result["dependent_effects"]}
                )
            refs = activation_receipt_before["dependency_effects"]["effects"]
            assert len(refs) == 1
            assert activation_receipt_after["dependency_effects"]["effects"] == refs
            dispositions = [
                item
                for surface in activation_replay_after["dependent_effects"]
                for item in surface["conclusions"]
            ]
            assert not any(
                item["$type"] == "ChangedConclusion" for item in dispositions
            )
            assert [
                item["state"]
                for item in dispositions
                if item["$type"] == "EffectDisposition"
            ] == ["SUPERSEDED"]
            assert not activation_replay_after["reestablishment_contexts"]

            fp_a = ask_a["functional_pyramid"]
            owner_fp = owner_ask["functional_pyramid"]
            for view in (fp_a, directory_src, owner_fp):
                assert view["status"] == "RESOLVED", view
            root_docs = ["rules/p0-v1.md", "rules/p1.md"]
            expected = [*root_docs, "rules/p2s.md", "rules/p2w.md"]
            for view, documents in (
                (fp_a, expected),
                (directory_src, expected),
                (directory_root, root_docs),
            ):
                assert [
                    item["document"]["path"] for item in view["placements"]
                ] == documents
            nested = pathlib.Path(repo_a).parent == pathlib.Path(repo_b)
            for placement in directory_src["placements"]:
                assert placement["document_repository_id"] == repo_b_id
                assert placement["document"]["repository_id"] == repo_b_id
                scope = "." if placement["document"]["path"] in root_docs else "src"
                if nested:
                    scope = (
                        pathlib.Path(repo_a).relative_to(repo_b) / scope
                    ).as_posix()
                assert [
                    (
                        witness["declaring_repository_id"],
                        witness["scope"]["repository_id"],
                        witness["scope"]["path"],
                        witness["excluded_subtrees"],
                    )
                    for witness in placement["coverage"]
                ] == [(repo_a_id, repo_b_id if nested else repo_a_id, scope, [])]
            assert not {"routes", "provenance", "health"}.intersection(owner_fp)

            for gap in (captured_ask, corrected_ask):
                assert (
                    gap["$type"] == "Gap" and gap["reason"] == "pending_curation"
                ), gap
            assert pending["$type"] == "PendingCuration" and pending_contains_created
            assert corrected_pending_contains_target
            for result in (curated, corrected, recurated):
                assert result["$type"] == "UnderstandingRecorded", result
            for result in (fresh_reuse, ask_after, final_ask):
                assert result["$type"] == "Answer", result
            for snapshot, locator in (
                (snapshot_before, "rules/p0-v1.md"),
                (snapshot_after, "rules/p0-v2.md"),
            ):
                assert _has_route_support(snapshot)
                assert locator in _authority_locators(snapshot, repo_b_id)
            assert repo_a_id in _surface_repositories(changed)
            assert context_a["repository_id"] == repo_a_id
            return {"governance": "passed", "real_source": "passed", "nested": nested}


def _print_exception_tree(error):
    children = getattr(error, "exceptions", ())
    if children:
        for child in children:
            _print_exception_tree(child)
        return
    traceback.print_tb(error.__traceback__, file=sys.stderr)
    message = str(error)
    if len(message) > 2000:
        message = message[:2000] + "...<truncated>"
    print(f"{type(error).__name__}: {message}", file=sys.stderr)


def main(argv):
    if len(argv) != 8:
        print(
            "usage: functional_pyramid_governed_probe.py "
            "<span-mcp> <repo-a> <repo-b> <data-dir> <repo-a-id> <repo-b-id>",
            file=sys.stderr,
        )
        return 2
    try:
        result = asyncio.run(
            _run(
                argv[1],
                argv[2],
                argv[3],
                argv[4],
                argv[5],
                argv[6],
                json.loads(argv[7]),
            )
        )
    except BaseException as exc:
        _print_exception_tree(exc)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
