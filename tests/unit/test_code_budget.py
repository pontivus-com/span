"""Code-budget and duplication gate (plan §6, F8 + D8).

Report raw test lines and concrete carriers against the recorded baseline.
All other metrics retain the regression gate and hard rules.
"""

from __future__ import annotations

import ast
import hashlib
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "src" / "span"
TESTS = ROOT / "tests"
BASELINE = TESTS / "code_budget_baseline.json"
INFORMATIONAL = ("test_lines", "concrete_carriers")


#: The canonical test-factory names (one definition per concept) plus the two
#: provider/adapter harness configurations that are not expressible as a
#: partial. A second definition of any of these is the duplication D7 removed.
HELPER_NAMES = {
    "query_bounds",
    "subject_id",
    "evidence_ref",
    "semantic_harness",
    "candidate_claim",
    "candidate_claim_for",
    "question_decision",
    "proposed_questions",
    "proposed_question",
    "answered_decision",
    "pending_suspension",
    "_harness",
}

TEST_DOUBLES = {"FixtureEvidenceSource", "FixtureCandidates", "FixtureAgent"}
MAPPING_SYMBOLS = (
    "CandidateTargetInventoryAccount",
    "mapping_mode",
    "mapping_mode=",
    "exclusion_basis",
)


def _python_files(base: pathlib.Path) -> list[pathlib.Path]:
    return [path for path in base.rglob("*.py") if "__pycache__" not in path.parts]


def _relative(path: pathlib.Path, base: pathlib.Path) -> str:
    return str(path.relative_to(base))


def _branches(node: ast.AST) -> int:
    return sum(
        isinstance(child, (ast.If, ast.For, ast.While, ast.Try, ast.BoolOp, ast.IfExp))
        for child in ast.walk(node)
    )


def _body_key(node: ast.AST) -> str | None:
    """Structural hash of a function body, ignoring docstrings and stubs."""
    body = [
        child
        for child in node.body
        if not (
            isinstance(child, ast.Expr)
            and isinstance(child.value, ast.Constant)
            and isinstance(child.value.value, str)
        )
    ]
    if not body:
        return None
    if all(
        isinstance(child, ast.Pass)
        or (
            isinstance(child, ast.Expr)
            and isinstance(child.value, ast.Constant)
            and child.value.value is Ellipsis
        )
        for child in body
    ):
        return None
    if len(body) == 1 and isinstance(body[0], ast.Expr):
        call = body[0].value
        if isinstance(call, ast.Call):
            # A single delegation to another function. The logic lives in the
            # callee; the call site is not a second copy of it.
            return None
    payload = "\n".join(
        ast.dump(child, annotate_fields=False, include_attributes=False)
        for child in body
    )
    return hashlib.sha1(payload.encode()).hexdigest()


def _is_enum(node: ast.ClassDef) -> bool:
    return any(
        (isinstance(base, ast.Name) and base.id == "Enum")
        or (isinstance(base, ast.Attribute) and base.attr == "Enum")
        for base in node.bases
    )


def _carrier_fields(node: ast.ClassDef) -> int:
    return sum(
        1
        for child in node.body
        if isinstance(child, ast.AnnAssign)
        or (isinstance(child, ast.Assign) and not isinstance(child, ast.Name))
    )


def _imports(tree: ast.Module) -> list[str]:
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
        elif isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
    return found


def measure() -> tuple[dict[str, int], tuple[tuple[str, ...], ...]]:
    """Read and parse each file once, retaining duplicate locations for failures."""
    metrics: dict[str, int] = {}
    longest_function = most_branches = most_parameters = 0
    mutable_tables = service_shell_imports = core_layer_violations = 0
    evidence_select_implementations = untyped_defs = 0
    source_bodies: dict[str, list[str]] = {}
    carrier_fields: list[int] = []
    sources: list[str] = []
    for path in _python_files(SRC):
        source = path.read_text()
        sources.append(source)
        tree = ast.parse(source, filename=str(path))
        relative = _relative(path, SRC)
        if relative.startswith(("core/", "service/")):
            mutable_tables += sum(
                isinstance(node, (ast.Assign, ast.AnnAssign))
                and isinstance(node.value, ast.Dict)
                for node in tree.body
            )
            for module in _imports(tree):
                if relative.startswith("service/"):
                    service_shell_imports += (
                        module == "span.shell" or module.startswith("span.shell.")
                    )
                elif module.startswith(("span.ports", "span.service", "span.shell")):
                    core_layer_violations += 1

        model = path.parent == SRC / "core" / "model"
        for node in ast.walk(tree):
            if model and isinstance(node, ast.ClassDef) and not _is_enum(node):
                carrier_fields.append(_carrier_fields(node))
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if node.name == "select_evidence" and not relative.startswith("ports/"):
                    evidence_select_implementations += 1
                if node.returns is None and not (
                    node.name.startswith("__") and node.name.endswith("__")
                ):
                    untyped_defs += 1
                length = node.end_lineno - node.lineno + 1
                longest_function = max(longest_function, length)
                most_branches = max(most_branches, _branches(node))
                params = (
                    len(node.args.posonlyargs)
                    + len(node.args.args)
                    + len(node.args.kwonlyargs)
                )
                most_parameters = max(most_parameters, params)
                key = _body_key(node)
                if key:
                    source_bodies.setdefault(key, []).append(
                        f"{relative}:{node.lineno}:{node.name}"
                    )

    duplicates = tuple(
        sorted(
            tuple(sorted(group)) for group in source_bodies.values() if len(group) > 1
        )
    )
    metrics["longest_function"] = longest_function
    metrics["most_branches"] = most_branches
    metrics["most_parameters"] = most_parameters
    metrics["longest_module"] = max(len(source.splitlines()) for source in sources)
    metrics["duplicate_source_groups"] = len(duplicates)
    metrics["concrete_carriers"] = len(carrier_fields)
    metrics["max_carrier_fields"] = max(carrier_fields, default=0)
    metrics["mutable_module_tables"] = mutable_tables
    metrics["service_shell_imports"] = service_shell_imports
    metrics["core_layer_violations"] = core_layer_violations
    metrics["evidence_select_implementations"] = evidence_select_implementations
    metrics["untyped_defs"] = untyped_defs

    source_text = "\n".join(sources)
    metrics["inline_addendum_refs"] = len(re.findall(r"Addendum", source_text))
    # The legacy semantic runtime is gone; the gate now measures the shipped
    # surface directly, with no migration exemption.
    metrics["mapping_symbols"] = sum(
        source_text.count(symbol) for symbol in MAPPING_SYMBOLS
    )

    metrics["test_doubles_in_src"] = sum(
        1 for name in TEST_DOUBLES if re.search(rf"^class {name}\b", source_text, re.M)
    )
    test_files = _python_files(TESTS)
    metrics["test_files"] = len(test_files)
    metrics["test_lines"] = 0
    metrics["test_helper_definitions"] = 0
    helper_bodies: dict[str, int] = {}
    for path in test_files:
        source = path.read_text()
        metrics["test_lines"] += len(source.splitlines())
        for node in ast.walk(ast.parse(source, filename=str(path))):
            if (
                isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                and node.name in HELPER_NAMES
            ):
                metrics["test_helper_definitions"] += 1
                key = _body_key(node)
                if key:
                    helper_bodies[key] = helper_bodies.get(key, 0) + 1
    metrics["duplicate_helper_bodies"] = sum(
        1 for count in helper_bodies.values() if count > 1
    )

    metrics["provider_paging_helpers"] = len(
        re.findall(r"^    def _versioned_page\b", source_text, re.M)
    )
    metrics["provider_edge_helpers"] = len(
        re.findall(r"^    def edges\(", source_text, re.M)
    )

    metrics["any_count"] = len(re.findall(r"\bAny\b", source_text))
    metrics["type_ignore"] = source_text.count("type: ignore")
    metrics["bare_generics"] = len(
        re.findall(r"(?:->|:)\s*(?:dict|list)\s*(?!\[)", source_text)
    )
    metrics["getattr"] = source_text.count("getattr(")
    metrics["broad_excepts"] = source_text.count("except Exception")
    return metrics, duplicates


class CodeBudgetGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        baseline = json.loads(BASELINE.read_text())
        cls.baseline = baseline
        cls.metrics, cls.duplicates = measure()

    def test_no_metric_regresses(self) -> None:
        for metric in INFORMATIONAL:
            print(
                f"{metric} (informational) {self.metrics[metric]} (baseline {self.baseline[metric]})"
            )
        regressions = {
            metric: (self.baseline[metric], value)
            for metric, value in self.metrics.items()
            if metric not in INFORMATIONAL
            and metric in self.baseline
            and value > self.baseline[metric]
        }
        detail = (
            f"; duplicate source groups: {self.duplicates}"
            if "duplicate_source_groups" in regressions
            else ""
        )
        self.assertEqual(
            regressions,
            {},
            "budget regression (baseline, now)" + detail,
        )

    def test_baseline_covers_every_metric(self) -> None:
        missing = sorted(set(self.metrics) - set(self.baseline))
        self.assertEqual(missing, [], "record the new metric in the baseline")

    def test_hard_rules_hold(self) -> None:
        self.assertEqual(self.metrics["core_layer_violations"], 0)
        self.assertEqual(self.metrics["mutable_module_tables"], 0)
