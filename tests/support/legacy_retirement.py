"""Synthetic historical managed artifacts for isolated retirement tests."""

import json
from pathlib import Path


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def legacy_artifacts(data: Path, venv: Path, repo_id: str) -> tuple[Path, Path, Path]:
    receipt_path = data / "install.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    receipt["structural_indexer"] = {"managed": True, "version": "0.25.0"}
    write_json(receipt_path, receipt)
    cache = data / "structural" / repo_id
    write_json(cache / ".graph/wiring.json", {"nodes": [], "edges": []})
    (cache / "INDEX.md").write_text("# graft — repo map\n", encoding="utf-8")
    (cache / "card.md").write_text("# card.py\n", encoding="utf-8")
    tools = venv.parent / "tools"
    package = tools / "node_modules/@nanonets/graft"
    write_json(
        package / "package.json",
        {
            "name": "@nanonets/graft",
            "version": "0.25.0",
            "files": ["dist"],
            "bin": {"graft": "./dist/bin/graft.js"},
        },
    )
    (package / "dist/bin").mkdir(parents=True)
    (package / "dist/bin/graft.js").write_text("// synthetic\n", encoding="utf-8")
    write_json(tools / "package.json", {"dependencies": {"@nanonets/graft": "0.25.0"}})
    write_json(
        tools / "package-lock.json",
        {"packages": {"node_modules/@nanonets/graft": {"version": "0.25.0"}}},
    )
    binary = tools / "node_modules/.bin/graft"
    binary.parent.mkdir()
    binary.symlink_to("../@nanonets/graft/dist/bin/graft.js")
    write_json(
        data / "structural-indexer.json",
        {"package": "@nanonets/graft", "version": "0.25.0", "binary": str(binary)},
    )
    return cache, package, binary
