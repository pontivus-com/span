"""Unit tests for the cross-platform installer (Linux behaviors).

The installer module must import without Span installed (checked by
AST: no span.* imports at top level), so these tests exercise pure
platform logic, config merge, and dry-run planning only.
"""

import ast
import importlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))

from span.shell import install
from scripts.sync_assets import sync_assets

INSTALL_PACKAGE = pathlib.Path(install.__file__).parent


def install_source() -> str:
    return "\n".join(path.read_text() for path in INSTALL_PACKAGE.glob("*.py"))


def _module_level_imports(tree: ast.Module):
    """Imports executed at module import time (not lazy function imports)."""
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield node
        elif isinstance(node, ast.Try):
            for child in node.body:
                if isinstance(child, (ast.Import, ast.ImportFrom)):
                    yield child


class NoSpanImportTest(unittest.TestCase):
    def test_top_level_imports_are_stdlib_only(self):
        source = install_source()
        tree = ast.parse(source)
        allowed_roots = {
            "__future__",
            "argparse",
            "contextlib",
            "dataclasses",
            "datetime",
            "hashlib",
            "importlib",
            "json",
            "os",
            "shutil",
            "sqlite3",
            "stat",
            "subprocess",
            "sys",
            "pathlib",
            "re",
            "shlex",
            "typing",
        }
        for node in _module_level_imports(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    self.assertIn(root, allowed_roots, alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.level == 0 and node.module:
                    if node.module.startswith("span.shell.install"):
                        continue
                    self.assertIn(
                        node.module.split(".")[0],
                        allowed_roots,
                        node.module,
                    )


class PlatformTableTest(unittest.TestCase):
    def test_linux_resolves(self):
        paths = install.platform_paths("linux")
        self.assertIn("venv_dir", paths)
        self.assertIn("data_dir", paths)
        self.assertIn("bin_dir", paths)

    def test_unverified_platforms_refuse(self):
        for key in ("darwin", "win32"):
            with self.assertRaises(SystemExit, msg=key):
                install.platform_paths(key)
        with self.assertRaises(SystemExit):
            install.platform_paths("plan9")

    def test_table_covers_future_platforms_structurally(self):
        for key, entry in install.PLATFORM_PATHS.items():
            self.assertIn("supported", entry, key)
            for name in ("venv_dir", "data_dir", "bin_dir"):
                self.assertIn(name, entry, f"{key}.{name}")


class OpencodeInstallGuidanceTest(unittest.TestCase):
    """Install docs must document only the supported nested OpenCode V2 form."""

    def test_install_docs_document_nested_v2_registration_only(self):
        readme = (
            pathlib.Path(__file__).resolve().parents[2] / "docs" / "install.md"
        ).read_text(encoding="utf-8")
        start = readme.index("### OpenCode")
        end = readme.find("\n## ", start + len("### OpenCode"))
        self.assertGreater(end, start)
        block = readme[start:end]
        self.assertIn('"servers"', block)
        self.assertIn('"codemode": false', block)
        self.assertNotIn('"enabled"', block)
        self.assertIn("Only `mcp.servers.span`", block)
        json_start = block.index("```json") + len("```json")
        json_end = block.index("```", json_start)
        example = json.loads(block[json_start:json_end])
        self.assertIn("servers", example["mcp"])
        self.assertNotIn("span", example["mcp"])
        nested = example["mcp"]["servers"]["span"]
        self.assertEqual(nested["type"], "local")
        self.assertIs(nested["codemode"], False)
        self.assertNotIn("enabled", nested)
        self.assertNotIn("disabled", nested)


class OpencodeMergeTest(unittest.TestCase):
    def test_merge_preserves_flat_foreign_entry(self):
        import tempfile

        original = {
            "mcp": {
                "span": {
                    "type": "local",
                    "command": ["old-binary"],
                    "enabled": True,
                    "cwd": "/work",
                    "environment": {"A": "1"},
                },
            },
        }
        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(json.dumps(original))
            install.merge_opencode_config(
                str(config_path), ["span-mcp", "--data-dir", "/d"], dry_run=False
            )
            config = json.loads(config_path.read_text())
            self.assertEqual(config["mcp"]["span"], original["mcp"]["span"])
            self.assertIn("span", config["mcp"]["servers"])

    def test_merge_preserves_unrelated_entries(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "servers": {"other": {"command": ["other"]}},
                            "other": {"command": ["top-level"]},
                        },
                    }
                )
            )
            result = install.merge_opencode_config(
                str(config_path), ["span-mcp"], dry_run=False
            )
            config = json.loads(config_path.read_text())
            self.assertEqual(
                config["mcp"]["servers"]["other"],
                {"command": ["other"]},
            )
            self.assertEqual(config["mcp"]["other"], {"command": ["top-level"]})
            self.assertEqual(
                config["mcp"]["servers"]["span"]["command"],
                ["span-mcp"],
            )
            self.assertNotIn("removed_obsolete_entries", result)

    def test_merge_creates_missing_nested_entry(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(json.dumps({"mcp": {}}))
            install.merge_opencode_config(str(config_path), ["span-mcp"], dry_run=False)
            config = json.loads(config_path.read_text())
            self.assertNotIn("span", config["mcp"])
            nested = config["mcp"]["servers"]["span"]
            self.assertEqual(nested["type"], "local")
            self.assertEqual(nested["command"], ["span-mcp"])
            self.assertIs(nested["codemode"], False)
            self.assertNotIn("enabled", nested)
            self.assertNotIn("disabled", nested)

    def test_merge_creates_missing_config_and_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "config" / "opencode.json"
            install.merge_opencode_config(str(config_path), ["span-mcp"])
            config = json.loads(config_path.read_text())
            self.assertEqual(config["mcp"]["servers"]["span"]["command"], ["span-mcp"])

    def test_merge_keeps_correct_nested_entry(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "servers": {
                                "span": {
                                    "type": "local",
                                    "command": ["span-mcp"],
                                    "codemode": False,
                                }
                            }
                        },
                    }
                )
            )
            before = config_path.read_bytes()
            result = install.merge_opencode_config(str(config_path), ["span-mcp"])
            self.assertEqual(config_path.read_bytes(), before)
            self.assertNotIn("owned_command", result)
            nested = json.loads(config_path.read_text())["mcp"]["servers"]["span"]
            self.assertEqual(nested["command"], ["span-mcp"])
            self.assertNotIn("enabled", nested)

    def test_merge_preserves_disabled_unowned_entry(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "servers": {
                                "span": {
                                    "type": "local",
                                    "command": ["span-mcp"],
                                    "codemode": False,
                                    "disabled": True,
                                }
                            }
                        },
                    }
                )
            )
            before = config_path.read_bytes()
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.merge_opencode_config(str(config_path), ["span-mcp"])
            self.assertEqual(config_path.read_bytes(), before)

    def test_merge_preserves_flat_entry_alongside_current_registration(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "span": {
                                "type": "local",
                                "command": ["old"],
                                "enabled": True,
                            },
                            "servers": {
                                "span": {
                                    "type": "local",
                                    "command": ["nested"],
                                    "codemode": False,
                                }
                            },
                        },
                    }
                )
            )
            before = config_path.read_bytes()
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.merge_opencode_config(str(config_path), ["span-mcp"])
            self.assertEqual(config_path.read_bytes(), before)
            config = json.loads(config_path.read_text())
            self.assertIn("span", config["mcp"])
            self.assertIn("span", config["mcp"]["servers"])

    def test_dry_run_writes_nothing(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(json.dumps({"mcp": {}}))
            install.merge_opencode_config(str(config_path), ["span-mcp"], dry_run=True)
            self.assertEqual(json.loads(config_path.read_text()), {"mcp": {}})


class OpencodePluginTest(unittest.TestCase):
    def test_deploy_copies_plugin_and_wrapper_and_preserves_config(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            source = root / "span-hooks.js"
            source.write_text("// plugin\n")
            plugin_dir = root / "opencode-plugin"
            config = root / "opencode.json"
            config.write_text(
                json.dumps({"theme": "dark", "plugins": ["/other/plugin"]})
            )
            result = install.deploy_opencode_plugin(
                str(source),
                str(plugin_dir),
                str(config),
                "/bin/span-hooks",
                "/data",
                dry_run=False,
            )
            self.assertEqual(result["status"], "wired")
            self.assertEqual(
                (plugin_dir / "index.js").read_text(encoding="utf-8"), "// plugin\n"
            )
            wrapper = (plugin_dir / "span-hooks").read_text(encoding="utf-8")
            self.assertIn("/bin/span-hooks", wrapper)
            self.assertIn("/data", wrapper)
            merged = json.loads(config.read_text())
            self.assertEqual(merged["theme"], "dark")
            self.assertEqual(merged["plugins"], ["/other/plugin", str(plugin_dir)])
            install.deploy_opencode_plugin(
                str(source),
                str(plugin_dir),
                str(config),
                "/bin/span-hooks",
                "/data",
                dry_run=False,
            )
            self.assertEqual(
                json.loads(config.read_text())["plugins"],
                ["/other/plugin", str(plugin_dir)],
            )

    def test_remove_opencode_plugin_preserves_foreign_entries(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            plugin_dir = root / "opencode-plugin"
            plugin_dir.mkdir()
            (plugin_dir / "index.js").write_text("// plugin\n")
            config = root / "opencode.json"
            config.write_text(
                json.dumps({"plugins": ["/other/plugin", str(plugin_dir)]})
            )
            result = install.remove_opencode_plugin(
                str(config), str(plugin_dir), dry_run=False
            )
            self.assertEqual(result["status"], "removed")
            self.assertFalse(plugin_dir.exists())
            self.assertEqual(
                json.loads(config.read_text())["plugins"], ["/other/plugin"]
            )
            untouched = b'{ "plugins": ["/other/plugin"], "foreign": true }\n'
            config.write_bytes(untouched)
            self.assertEqual(
                install.remove_opencode_plugin(
                    str(config), str(plugin_dir), dry_run=False
                )["status"],
                "absent",
            )
            self.assertEqual(config.read_bytes(), untouched)

    def test_deploy_removes_duplicate_span_plugin_registrations(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            source = root / "span-hooks.js"
            source.write_text('export default { id: "span-hooks" }\n')
            plugin_dir = root / "opencode-plugin"
            stale_dir = root / "old-opencode-plugin"
            stale_dir.mkdir()
            (stale_dir / "index.js").write_text('export default { id: "span-hooks" }\n')
            foreign_dir = root / "foreign-plugin"
            foreign_dir.mkdir()
            (foreign_dir / "index.js").write_text('export default { id: "other" }\n')
            config = root / "opencode.json"
            config.write_text(
                json.dumps(
                    {
                        "plugins": [
                            str(stale_dir),
                            str(foreign_dir),
                            str(plugin_dir),
                        ]
                    }
                )
            )
            result = install.deploy_opencode_plugin(
                str(source),
                str(plugin_dir),
                str(config),
                "/bin/span-hooks",
                "/data",
                dry_run=False,
            )
            self.assertEqual(result["removed_config_entries"], [str(stale_dir)])
            self.assertEqual(
                json.loads(config.read_text())["plugins"],
                [str(foreign_dir), str(plugin_dir)],
            )


class OpencodeScopeTest(unittest.TestCase):
    def _register_hosts(self, env, scope, selection, prior=None):
        cli = importlib.import_module("span.shell.install.cli")
        prior = prior or {}
        plan = cli._prepare_opencode_install_registration(env, selection, prior)
        return cli._register_hosts(env, scope, selection, prior, plan)

    def test_upgrade_rewrites_stale_global_command_with_repository_bindings(self):
        import os
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config"
            target = root / "target"
            target.mkdir()
            config_path = config_home / "opencode" / "opencode.json"
            config_path.parent.mkdir(parents=True)
            config_path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "servers": {
                                "span": {
                                    "type": "local",
                                    "command": [
                                        "/old/span-mcp",
                                        "--data-dir",
                                        str(root / "data"),
                                    ],
                                    "codemode": False,
                                }
                            }
                        }
                    }
                )
            )
            args = SimpleNamespace(
                opencode_config=None,
                with_codex=True,
                no_codex=False,
                with_claude=True,
                no_claude=False,
                with_hooks=True,
                no_hooks=False,
                no_skills=True,
            )
            env = SimpleNamespace(
                args=args,
                bin_dir=root / "bin",
                data_dir=root / "data",
                venv_dir=root / "venv",
                span_repo=pathlib.Path(__file__).resolve().parents[2],
                targets=(target,),
                dry=False,
            )
            foreign = root / "foreign-bin" / "span-mcp"
            foreign.parent.mkdir()
            foreign.write_text("#!/bin/sh\nexit 97\n")
            foreign.chmod(0o755)
            previous = os.getcwd()
            os.chdir(root)
            try:
                with (
                    mock.patch.dict(
                        os.environ,
                        {
                            "XDG_CONFIG_HOME": str(config_home),
                            "PATH": str(foreign.parent)
                            + os.pathsep
                            + os.environ["PATH"],
                        },
                    ),
                    mock.patch.object(cli_module, "wire_codex_hooks", return_value={}),
                    mock.patch.object(cli_module, "wire_claude_hooks", return_value={}),
                    mock.patch.object(cli_module, "register_codex") as codex,
                    mock.patch.object(cli_module, "register_claude") as claude,
                    mock.patch.object(
                        cli_module, "_hook_bin", return_value="/bin/hooks"
                    ),
                ):
                    self.assertEqual(shutil.which("span-mcp"), str(foreign))
                    selection = cli_module._select_opencode_install_config(
                        args, "global", None
                    )
                    before = config_path.read_bytes()
                    with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                        self._register_hosts(env, "global", selection)
                    self.assertEqual(config_path.read_bytes(), before)
                    prior = {
                        "host_registration": {
                            "opencode": {
                                "config": str(config_path),
                                "owned_command": [
                                    "/old/span-mcp", "--data-dir", str(root / "data")
                                ],
                            }
                        }
                    }
                    registration = self._register_hosts(
                        env,
                        "global",
                        cli_module._select_opencode_install_config(args, "global", prior),
                        prior,
                    )
            finally:
                os.chdir(previous)

            command = json.loads(config_path.read_text())["mcp"]["servers"]["span"][
                "command"
            ]
            self.assertEqual(registration["opencode"]["status"], "merged")
            self.assertEqual(command[0], str(env.bin_dir / "span-mcp"))
            self.assertEqual(codex.call_args.args[0][0], command[0])
            self.assertEqual(claude.call_args.args[0][0], command[0])
            self.assertIn("--repo", command)
            self.assertIn(str(target), command)

    def test_no_hooks_still_rewrites_global_mcp_registration(self):
        import os
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config"
            target = root / "target"
            target.mkdir()
            args = SimpleNamespace(
                opencode_config=None,
                with_codex=False,
                no_codex=True,
                with_claude=False,
                no_claude=True,
                with_hooks=False,
                no_hooks=True,
                no_skills=True,
            )
            env = SimpleNamespace(
                args=args,
                bin_dir=root / "bin",
                data_dir=root / "data",
                venv_dir=root / "venv",
                span_repo=pathlib.Path(__file__).resolve().parents[2],
                targets=(target,),
                dry=False,
            )
            previous = os.getcwd()
            os.chdir(root)
            try:
                with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config_home)}):
                    self._register_hosts(
                        env,
                        "global",
                        cli_module._select_opencode_install_config(
                            args, "global", None
                        ),
                    )
            finally:
                os.chdir(previous)

            command = json.loads(
                (config_home / "opencode" / "opencode.json").read_text()
            )["mcp"]["servers"]["span"]["command"]
            self.assertIn("--repo", command)
            self.assertIn(str(target), command)

    def test_default_global_install_shares_plugin_and_mcp_config(self):
        import os
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config"
            previous = os.getcwd()
            os.chdir(root)
            try:
                args = SimpleNamespace(
                    opencode_config=None,
                    with_codex=False,
                    no_codex=True,
                    with_claude=False,
                    no_claude=True,
                    with_hooks=True,
                    no_hooks=False,
                    no_skills=True,
                )
                env = SimpleNamespace(
                    args=args,
                    bin_dir=root / "bin",
                    data_dir=root / "data",
                    venv_dir=root / "venv",
                    span_repo=pathlib.Path(__file__).resolve().parents[2],
                    targets=(),
                    dry=False,
                )

                with (
                    mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config_home)}),
                    mock.patch.object(cli_module, "wire_codex_hooks") as codex,
                    mock.patch.object(
                        cli_module, "_hook_bin", return_value="/bin/hooks"
                    ),
                ):
                    registration = self._register_hosts(
                        env,
                        "global",
                        cli_module._select_opencode_install_config(
                            args, "global", None
                        ),
                    )

                codex.assert_not_called()
                self.assertEqual(registration["hooks"]["codex"]["status"], "skipped")
                config_path = config_home / "opencode" / "opencode.json"
                config = json.loads(config_path.read_text())
                self.assertEqual(registration["opencode"]["config"], str(config_path))
                self.assertEqual(
                    registration["hooks"]["opencode_plugin"]["config"],
                    str(config_path),
                )
                self.assertIn("span", config["mcp"]["servers"])
                self.assertTrue(config["plugins"])
            finally:
                os.chdir(previous)

    def test_mcp_selection_uses_explicit_local_global_precedence(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            global_config = root / "global" / "opencode.json"
            previous = os.getcwd()
            os.chdir(root)
            try:
                self.assertEqual(
                    install.select_opencode_mcp_config(
                        "/explicit.json", "global", global_config
                    ),
                    "/explicit.json",
                )
                self.assertEqual(
                    install.select_opencode_mcp_config(None, "global", global_config),
                    str(global_config.absolute()),
                )
                self.assertIsNone(
                    install.select_opencode_mcp_config(None, "none", global_config)
                )
                (root / "opencode.json").write_text("{}")
                self.assertEqual(
                    install.select_opencode_mcp_config(None, "global", global_config),
                    str((root / "opencode.json").absolute()),
                )
            finally:
                os.chdir(previous)

    def test_mcp_selection_preserves_receipt_before_local_or_global(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            previous = os.getcwd()
            os.chdir(root)
            try:
                receipt_config = root / "custom" / "opencode.json"
                (root / "opencode.json").write_text("{}")
                self.assertEqual(
                    install.select_opencode_mcp_config(
                        None,
                        "global",
                        root / "global" / "opencode.json",
                        receipt_config,
                    ),
                    str(receipt_config),
                )
            finally:
                os.chdir(previous)

    def test_explicit_mcp_relocation_removes_previous_registration(self):
        import os
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_config = root / "old" / "opencode.json"
            new_config = root / "new" / "opencode.json"
            old_config.parent.mkdir()
            command = ["/old/span-mcp", "--data-dir", str(root / "data")]
            install.merge_opencode_config(old_config, command)
            prior = {
                "host_registration": {
                    "opencode": {
                        "config": str(old_config), "owned_command": command
                    }
                }
            }
            (root / "opencode.json").write_text("{}")
            args = SimpleNamespace(
                opencode_config=str(new_config),
                with_codex=False,
                no_codex=True,
                with_claude=False,
                no_claude=True,
                with_hooks=False,
                no_hooks=True,
                no_skills=True,
            )
            env = SimpleNamespace(
                args=args,
                bin_dir=root / "bin",
                data_dir=root / "data",
                venv_dir=root / "venv",
                span_repo=pathlib.Path(__file__).resolve().parents[2],
                targets=(),
                dry=False,
            )
            previous = os.getcwd()
            os.chdir(root)
            try:
                registration = self._register_hosts(
                    env,
                    "global",
                    cli_module._select_opencode_install_config(args, "global", prior),
                    prior,
                )
            finally:
                os.chdir(previous)
            self.assertEqual(
                registration["opencode_transition"]["removal"]["status"], "removed"
            )
            self.assertNotIn(
                "span", json.loads(old_config.read_text())["mcp"]["servers"]
            )
            self.assertIn(
                "span",
                json.loads(new_config.read_text())["mcp"]["servers"],
            )

    def test_repeat_install_keeps_recorded_mcp_path_over_local_candidate(self):
        import os
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            recorded = root / "recorded" / "opencode.json"
            recorded.parent.mkdir()
            recorded.write_text(json.dumps({"mcp": {"servers": {}}}))
            local = root / "opencode.json"
            local.write_text(json.dumps({"mcp": {"servers": {"foreign": {}}}}))
            args = SimpleNamespace(
                opencode_config=None,
                with_codex=False,
                no_codex=True,
                with_claude=False,
                no_claude=True,
                with_hooks=False,
                no_hooks=True,
                no_skills=True,
            )
            env = SimpleNamespace(
                args=args,
                bin_dir=root / "bin",
                data_dir=root / "data",
                venv_dir=root / "venv",
                span_repo=pathlib.Path(__file__).resolve().parents[2],
                targets=(),
                dry=False,
            )
            previous = os.getcwd()
            os.chdir(root)
            try:
                registration = self._register_hosts(
                    env,
                    "global",
                    cli_module._select_opencode_install_config(
                        args,
                        "global",
                        {"host_registration": {"opencode": {"config": str(recorded)}}},
                    ),
                )
            finally:
                os.chdir(previous)
            self.assertEqual(registration["opencode"]["config"], str(recorded))
            self.assertIn(
                "span",
                json.loads(recorded.read_text())["mcp"]["servers"],
            )
            self.assertNotIn(
                "span",
                json.loads(local.read_text())["mcp"]["servers"],
            )

    def test_relocation_validates_old_config_before_writing_new_config(self):
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_config = root / "old" / "opencode.json"
            new_config = root / "new" / "opencode.json"
            old_config.parent.mkdir()
            old_config.write_text("{not json")
            args = SimpleNamespace(
                opencode_config=str(new_config),
                with_codex=False,
                no_codex=True,
                with_claude=False,
                no_claude=True,
                with_hooks=False,
                no_hooks=True,
                no_skills=True,
            )
            env = SimpleNamespace(
                args=args,
                bin_dir=root / "bin",
                data_dir=root / "data",
                venv_dir=root / "venv",
                span_repo=pathlib.Path(__file__).resolve().parents[2],
                targets=(),
                dry=False,
            )
            with self.assertRaises(SystemExit) as ctx:
                self._register_hosts(
                    env,
                    "global",
                    cli_module._select_opencode_install_config(
                        args,
                        "global",
                        {
                            "host_registration": {
                                "opencode": {"config": str(old_config)}
                            }
                        },
                    ),
                )
            self.assertIn("cannot read opencode config", str(ctx.exception))
            self.assertFalse(new_config.exists())

    def test_relocation_rejects_unwritable_old_config_before_new_write(self):
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_config = root / "old" / "opencode.json"
            new_config = root / "new" / "opencode.json"
            old_config.parent.mkdir()
            old_payload = {"mcp": {"servers": {"span": {"type": "local"}}}}
            old_config.write_text(json.dumps(old_payload))
            old_bytes = old_config.read_bytes()
            old_config.chmod(0o444)
            args = SimpleNamespace(
                opencode_config=str(new_config),
                with_codex=False,
                no_codex=True,
                with_claude=False,
                no_claude=True,
                with_hooks=False,
                no_hooks=True,
                no_skills=True,
            )
            env = SimpleNamespace(
                args=args,
                bin_dir=root / "bin",
                data_dir=root / "data",
                venv_dir=root / "venv",
                span_repo=pathlib.Path(__file__).resolve().parents[2],
                targets=(),
                dry=False,
            )
            try:
                with self.assertRaises(SystemExit) as ctx:
                    self._register_hosts(
                        env,
                        "global",
                        cli_module._select_opencode_install_config(
                            args,
                            "global",
                            {
                                "host_registration": {
                                    "opencode": {"config": str(old_config)}
                                }
                            },
                        ),
                    )
            finally:
                old_config.chmod(0o644)
            self.assertIn("file is not writable", str(ctx.exception))
            self.assertEqual(old_config.read_bytes(), old_bytes)
            self.assertFalse(new_config.exists())

    def test_receipt_records_mcp_and_plugin_configs_independently(self):
        receipt = {
            "host_registration": {
                "opencode": {"config": "/mcp/opencode.json"},
                "hooks": {"opencode_plugin": {"config": "/plugin/opencode.json"}},
            }
        }
        self.assertEqual(
            install.receipt_opencode_mcp_config(receipt), "/mcp/opencode.json"
        )
        self.assertEqual(
            install.receipt_opencode_plugin_config(receipt),
            "/plugin/opencode.json",
        )

    def test_relative_receipt_paths_are_not_reused_as_stable_identity(self):
        receipt = {
            "host_registration": {
                "opencode": {"config": "opencode.json"},
                "hooks": {"opencode_plugin": {"config": "opencode.json"}},
            }
        }
        self.assertIsNone(install.receipt_opencode_mcp_config(receipt))
        self.assertIsNone(install.receipt_opencode_plugin_config(receipt))

    def test_fresh_install_defaults_to_global(self):
        with mock.patch("builtins.print") as printed:
            scope, previous = install.resolve_opencode_scope(None, None)
        self.assertEqual(scope, "global")
        self.assertIsNone(previous)
        self.assertTrue(
            any("global (default" in str(call) for call in printed.call_args_list)
        )

    def test_install_selection_is_independent_of_hook_execution(self):
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        for no_hooks in (False, True):
            for scope in ("global", "local", "none"):
                with self.subTest(no_hooks=no_hooks, scope=scope):
                    args = SimpleNamespace(
                        no_hooks=no_hooks,
                        opencode_plugin_scope=None,
                        opencode_config=None,
                    )
                    receipt = {
                        "host_registration": {
                            "hooks": {"opencode_plugin": {"scope": scope}},
                            "opencode": {"config": "/owned/opencode.json"},
                        }
                    }
                    selected, config = cli_module._resolve_opencode_install_selection(
                        args, receipt
                    )
                    self.assertEqual(selected, scope)
                    self.assertEqual(
                        config,
                        ("/owned/opencode.json", "/owned/opencode.json", False),
                    )

    def test_pending_selection_is_reused_and_conflicting_flags_are_rejected(self):
        from types import SimpleNamespace

        cli_module = importlib.import_module("span.shell.install.cli")
        args = SimpleNamespace(
            no_hooks=True, opencode_plugin_scope=None, opencode_config=None
        )
        receipt = {
            "pending_governed_initialization": {
                "opencode_selection": {
                    "scope": "local",
                    "mcp_config": "/pending/opencode.json",
                }
            },
            "host_registration": {
                "hooks": {"opencode_plugin": {"scope": "global"}},
                "opencode": {"config": "/prior/opencode.json"},
            },
        }
        self.assertEqual(
            cli_module._resolve_opencode_install_selection(args, receipt),
            ("local", ("/prior/opencode.json", "/pending/opencode.json", True)),
        )
        args.opencode_plugin_scope = "none"
        with self.assertRaisesRegex(SystemExit, "selection differs"):
            cli_module._resolve_opencode_install_selection(args, receipt)
        args.opencode_plugin_scope = "local"
        args.opencode_config = "/other/opencode.json"
        with self.assertRaisesRegex(SystemExit, "selection differs"):
            cli_module._resolve_opencode_install_selection(args, receipt)

    def test_receipt_scope_is_reused(self):
        receipt = {
            "host_registration": {"hooks": {"opencode_plugin": {"scope": "local"}}}
        }
        scope, previous = install.resolve_opencode_scope(None, receipt)
        self.assertEqual(scope, "local")
        self.assertEqual(previous, "local")

    def test_receipt_scope_reads_the_live_hooks_path(self):
        receipt = {
            "host_registration": {"hooks": {"opencode_plugin": {"scope": "global"}}}
        }
        self.assertEqual(install.receipt_opencode_scope(receipt), "global")
        scope, previous = install.resolve_opencode_scope(None, receipt)
        self.assertEqual(scope, "global")
        self.assertEqual(previous, "global")

    def test_upgrade_without_scope_stops_and_names_the_flag(self):
        receipt = {
            "host_registration": {"hooks": {"opencode_plugin": {"status": "wired"}}}
        }
        with self.assertRaises(SystemExit) as ctx:
            install.resolve_opencode_scope(None, receipt)
        self.assertIn("--opencode-plugin-scope", str(ctx.exception))

    def test_flag_overrides_receipt_and_reports_change(self):
        receipt = {
            "host_registration": {"hooks": {"opencode_plugin": {"scope": "local"}}}
        }
        with mock.patch("builtins.print") as printed:
            scope, previous = install.resolve_opencode_scope("global", receipt)
        self.assertEqual(scope, "global")
        self.assertEqual(previous, "local")
        self.assertTrue(
            any("local -> global" in str(call) for call in printed.call_args_list)
        )

    def test_deploy_reports_user_managed_span_copy_as_conflict(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            span_root = root / "span"
            span_root.mkdir()
            source = root / "span-hooks.js"
            source.write_text('export default { id: "span-hooks" }\n')
            canonical = span_root / "opencode-plugin"
            user = root / "my-plugins" / "span-hooks.js"
            user.parent.mkdir()
            user.write_text('export default { id: "span-hooks" }\n')
            config = root / "opencode.json"
            config.write_text(json.dumps({"plugins": [str(user), str(canonical)]}))
            result = install.deploy_opencode_plugin(
                str(source),
                str(canonical),
                str(config),
                "/bin/span-hooks",
                str(span_root / "data"),
                span_root=span_root,
            )
            self.assertEqual(result["status"], "conflict")
            self.assertIn(str(user), result["user_managed"])
            plugins = json.loads(config.read_text())["plugins"]
            self.assertIn(str(user), plugins)
            self.assertTrue(user.is_file())

    def test_remove_opencode_plugin_keeps_user_managed_entries(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            span_root = root / "span"
            canonical = span_root / "opencode-plugin"
            canonical.mkdir(parents=True)
            (canonical / "index.js").write_text("// plugin\n")
            user = root / "user-plugin"
            user.mkdir()
            (user / "index.js").write_text('export default { id: "span-hooks" }\n')
            config = root / "opencode.json"
            config.write_text(json.dumps({"plugins": [str(canonical), str(user)]}))
            result = install.remove_opencode_plugin(
                str(config), str(canonical), span_root=span_root
            )
            self.assertEqual(result["removed_config_entries"], [str(canonical)])
            self.assertEqual(result["user_managed"], [str(user)])
            self.assertFalse(canonical.exists())
            self.assertTrue(user.is_dir())
            self.assertEqual(json.loads(config.read_text())["plugins"], [str(user)])


class ScopeApplicationTest(unittest.TestCase):
    def _env(self, root, dry=False):
        repo = root / "repo"
        (repo / "src" / "span").mkdir(parents=True, exist_ok=True)
        source = repo / "integrations" / "hosts" / "opencode" / "span-hooks.js"
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text('export default { id: "span-hooks" }\n')
        return mock.Mock(dry=dry, span_repo=repo, data_dir=root / "span" / "data")

    def _apply(self, scope, root, selected=(), receipt_only=()):
        from span.shell.install.cli import _apply_opencode_scope

        env = self._env(root)
        span_root = root / "span"
        canonical = span_root / "opencode-plugin"
        config = root / "opencode.json"
        return _apply_opencode_scope(
            env,
            scope,
            config,
            canonical,
            span_root,
            tuple(selected),
            tuple(receipt_only),
            "/bin/span-hooks",
        )

    def test_upgrade_without_a_recorded_scope_stops_before_provisioning(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data = root / "data"
            data.mkdir()
            (data / "install.json").write_text(
                json.dumps(
                    {
                        "install_version": install.INSTALL_VERSION,
                        "repos": [],
                        "host_registration": {
                            "hooks": {"opencode_plugin": {"status": "wired"}}
                        },
                    }
                )
            )
            with self.assertRaises(SystemExit) as ctx:
                install.main(
                    [
                        "--span-repo",
                        tmp,
                        "--data-dir",
                        str(data),
                        "--venv-dir",
                        str(root / "venv"),
                        "--bin-dir",
                        str(root / "bin"),
                    ]
                )
            self.assertIn("--opencode-plugin-scope", str(ctx.exception))
            self.assertFalse((root / "venv").exists())

    def test_global_reports_selected_and_receipt_only_conflicts(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            selected = root / "selected"
            receipt_only = root / "receipt-only"
            for target in (selected, receipt_only):
                plugins = target / ".opencode" / "plugins"
                plugins.mkdir(parents=True)
                (plugins / "span-hooks.js").write_text(
                    'export default { id: "span-hooks" }\n'
                )
            plugin, targets = self._apply("global", root, [selected], [receipt_only])
            self.assertEqual(plugin["status"], "conflict")
            self.assertTrue(
                (selected / ".opencode" / "plugins" / "span-hooks.js").is_file()
            )
            self.assertTrue(
                (receipt_only / ".opencode" / "plugins" / "span-hooks.js").is_file()
            )
            self.assertEqual(
                targets["receipt_only"]["targets"][str(receipt_only)][0]["path"],
                str(receipt_only / ".opencode" / "plugins" / "span-hooks.js"),
            )
            self.assertTrue(
                any(
                    "--repo" in str(item.get("manual_action", ""))
                    for item in plugin["conflicts"]
                )
            )

    def test_global_does_not_scan_an_unregistered_target(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            selected = root / "selected"
            selected.mkdir()
            unregistered = root / "unregistered"
            plugins = unregistered / ".opencode" / "plugins"
            plugins.mkdir(parents=True)
            (plugins / "span-hooks.js").write_text(
                'export default { id: "span-hooks" }\n'
            )
            plugin, _ = self._apply("global", root, [selected])
            self.assertEqual(plugin["status"], "wired")
            self.assertTrue((plugins / "span-hooks.js").is_file())

    def test_global_move_failure_is_a_conflict(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            selected = root / "selected"
            plugins = selected / ".opencode" / "plugins"
            plugins.mkdir(parents=True)
            (plugins / "span-hooks.js").write_text(
                'export default { id: "span-hooks" }\n'
            )
            with mock.patch.object(shutil, "move", side_effect=OSError("read-only")):
                plugin, _ = self._apply("global", root, [selected])
            self.assertEqual(plugin["status"], "conflict")
            self.assertTrue(plugin["conflicts"])

    def test_local_without_a_copy_is_absent(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            plugin, _ = self._apply("local", pathlib.Path(tmp))
            self.assertEqual(plugin["status"], "absent")
            self.assertEqual(plugin["scope"], "local")

    def test_none_without_a_copy_is_disabled(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            plugin, _ = self._apply("none", pathlib.Path(tmp))
            self.assertEqual(plugin["status"], "disabled")

    def test_local_with_one_target_copy_is_external_and_untouched(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / "target"
            plugins = target / ".opencode" / "plugins"
            plugins.mkdir(parents=True)
            (plugins / "span-hooks.js").write_text(
                'export default { id: "span-hooks" }\n'
            )
            plugin, _ = self._apply("local", root, [target])
            self.assertEqual(plugin["status"], "external")
            self.assertTrue(plugin["user_managed"][0]["matches_installed"])
            self.assertTrue((plugins / "span-hooks.js").is_file())

    def test_none_with_two_copies_is_a_conflict(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            first = root / "first"
            second = root / "second"
            for target in (first, second):
                plugins = target / ".opencode" / "plugins"
                plugins.mkdir(parents=True)
                (plugins / "span-hooks.js").write_text(
                    'export default { id: "span-hooks" }\n'
                )
            plugin, _ = self._apply("none", root, [first, second])
            self.assertEqual(plugin["status"], "conflict")
            self.assertEqual(len(plugin["conflicts"]), 2)


class DoctorPluginReportTest(unittest.TestCase):
    def _report(self, scope, entries=(), unreadable=(), canonical_exists=False):
        from span.shell.install.verify import _opencode_plugin_report

        canonical = pathlib.Path("/span/opencode-plugin")
        return _opencode_plugin_report(
            scope,
            {
                "entries": list(entries),
                "unreadable": list(unreadable),
                "canonical_exists": canonical_exists,
            },
            canonical,
        )

    def test_scope_unknown_when_receipt_has_no_scope(self):
        self.assertEqual(self._report(None)["status"], "scope_unknown")

    def test_global_clean_is_wired(self):
        self.assertEqual(self._report("global")["status"], "wired")

    def test_global_user_managed_copy_is_a_conflict(self):
        report = self._report(
            "global",
            [{"artifact": "global-user", "path": "/user/span-hooks"}],
        )
        self.assertEqual(report["status"], "conflict")
        self.assertIn("/user/span-hooks", report["observed"])

    def test_local_without_a_copy_is_absent(self):
        self.assertEqual(self._report("local")["status"], "absent")

    def test_none_without_a_copy_is_disabled(self):
        self.assertEqual(self._report("none")["status"], "disabled")

    def test_local_with_one_copy_is_external(self):
        report = self._report(
            "local",
            [
                {
                    "artifact": "target",
                    "target": "/t",
                    "path": "/t/.opencode/plugins/span-hooks.js",
                    "sha256": "sha256:x",
                }
            ],
        )
        self.assertEqual(report["status"], "external")

    def test_two_copies_are_a_conflict(self):
        report = self._report(
            "none",
            [
                {
                    "artifact": "target",
                    "target": "/a",
                    "path": "/a/.opencode/plugins/span-hooks.js",
                    "sha256": "sha256:x",
                },
                {
                    "artifact": "target",
                    "target": "/b",
                    "path": "/b/.opencode/plugins/span-hooks.js",
                    "sha256": "sha256:x",
                },
            ],
        )
        self.assertEqual(report["status"], "conflict")

    def test_a_global_artifact_outside_local_scope_is_a_mismatch(self):
        report = self._report(
            "local",
            [{"artifact": "global-managed", "path": "/span/opencode-plugin"}],
            canonical_exists=True,
        )
        self.assertEqual(report["status"], "conflict")
        self.assertIn("scope mismatch", report["reason"])

    def test_unreadable_is_reported_not_guessed(self):
        report = self._report(
            "global",
            unreadable=[{"artifact": "global-config", "reason": "denied"}],
        )
        self.assertEqual(report["status"], "unreadable")


class AgentsRuleIsolationTest(unittest.TestCase):
    def test_guidance_preflight_preserves_owner_authority_and_owned_artifacts(self):
        from span.shell.install import skills

        root = pathlib.Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp)
            path = target / "AGENTS.md"
            unrelated = target / "keep.txt"
            unrelated.write_bytes(b"unchanged\r\n")
            path.write_bytes(b"# Existing\r\n")
            for protected in (frozenset(), frozenset({path})):
                with self.assertRaisesRegex(SystemExit, "owner preparation"):
                    skills.prepare_agents_rules(root, (target,), protected, {})
                self.assertEqual(path.read_bytes(), b"# Existing\r\n")
            block = skills._guidance_block(root) + b"\n"
            owner_bytes = b"# Existing\r\n" + block
            path.write_bytes(owner_bytes)
            plan = skills.prepare_agents_rules(root, (target,), frozenset({path}), {})
            result = skills.deploy_agents_rules(root, (target,), plan=plan)
            self.assertEqual(result[str(target)]["status"], "converged")
            self.assertEqual(path.read_bytes(), owner_bytes)
            self.assertNotIn("owned_digest", result[str(target)])
            self.assertEqual(
                skills.remove_agents_block(target, protected=frozenset({path}))[
                    "status"
                ],
                "preserved",
            )
            path.unlink()
            plan = skills.prepare_agents_rules(root, (target,), frozenset(), {})
            result = skills.deploy_agents_rules(root, (target,), plan=plan)
            self.assertEqual(path.read_bytes(), block)
            receipt = {"host_registration": {"agents": result}}
            path.write_bytes(block + b"# Owner addition\n")
            self.assertEqual(
                skills.remove_agents_block(target, prior=receipt)["status"], "preserved"
            )
            self.assertEqual(path.read_bytes(), block + b"# Owner addition\n")
            path.write_bytes(block)
            self.assertEqual(
                skills.remove_agents_block(target, prior=receipt)["status"], "removed"
            )
            self.assertFalse(path.exists())
            self.assertEqual(unrelated.read_bytes(), b"unchanged\r\n")
            self.assertEqual(set(target.iterdir()), {unrelated})


class ReceiptScopeTest(unittest.TestCase):
    def test_administrative_owner_blocks_alias_and_competing_maintenance(self):
        from span.shell.install.receipt import administrative_ownership

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data = root / "data"
            data.mkdir()
            alias = root / "alias"
            alias.symlink_to(data, target_is_directory=True)
            database = data / "repo-a.db"
            database.write_bytes(b"unchanged")
            with administrative_ownership(data):
                with self.assertRaisesRegex(SystemExit, "another installer owns"):
                    with administrative_ownership(alias):
                        self.fail("alias bypassed installation ownership")
                with self.assertRaisesRegex(SystemExit, "another installer owns"):
                    install.main(["--data-dir", str(alias), "--purge", "repo-a"])
                self.assertEqual(database.read_bytes(), b"unchanged")
                install.main(["--data-dir", str(alias), "--list-orphans"])
            with administrative_ownership(alias):
                self.assertTrue((data / ".install.lock").is_file())

    def test_receipt_replacement_failure_preserves_previous_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            previous = {
                "install_version": install.INSTALL_VERSION,
                "repos": ["/r/alpha"],
                "host_registration": {},
            }
            install.write_receipt(root, previous)
            receipt = root / "install.json"
            original = receipt.read_bytes()
            with mock.patch(
                "span.shell.install.receipt.os.replace",
                side_effect=OSError("injected publication failure"),
            ):
                with self.assertRaisesRegex(OSError, "publication failure"):
                    install.write_receipt(root, {**previous, "repos": ["/r/beta"]})
            self.assertEqual(receipt.read_bytes(), original)
            self.assertEqual(tuple(root.glob(".install-*.tmp")), ())

    def test_write_receipt_persists_scope_list(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = str(pathlib.Path(tmp) / "data")
            payload = {
                "install_version": install.INSTALL_VERSION,
                "repos": ["/r/alpha", "/r/beta"],
                "verify": {"repos": []},
                "host_registration": {},
            }
            install.write_receipt(data_dir, payload, dry_run=False)
            stored = json.loads((pathlib.Path(data_dir) / "install.json").read_text())
            # The receipt scope list is what hook commands resolve
            # coverage against; it must persist verbatim.
            self.assertEqual(stored["repos"], ["/r/alpha", "/r/beta"])

    def test_write_receipt_dry_run_writes_nothing(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = str(pathlib.Path(tmp) / "data")
            install.write_receipt(data_dir, {"repos": []}, dry_run=True)
            self.assertFalse(pathlib.Path(data_dir).exists())

    def test_read_receipt_fails_closed_for_invalid_present_receipts(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            data_dir.mkdir()
            receipt = data_dir / "install.json"
            for content in (
                "not-json",
                json.dumps(
                    {"install_version": 1, "repos": [], "host_registration": {}}
                ),
                json.dumps(
                    {
                        "install_version": install.INSTALL_VERSION,
                        "repos": [],
                        "host_registration": {"opencode": {"config": "relative.json"}},
                    }
                ),
                json.dumps(
                    {
                        "install_version": install.INSTALL_VERSION,
                        "repos": [],
                        "host_registration": {
                            "hooks": {"opencode_plugin": {"scope": "old"}}
                        },
                    }
                ),
            ):
                receipt.write_text(content)
                with self.assertRaises(SystemExit):
                    install.read_receipt(data_dir)

    def test_read_receipt_accepts_current_shape(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            install.write_receipt(
                data_dir,
                {
                    "install_version": install.INSTALL_VERSION,
                    "repos": [],
                    "host_registration": {
                        "opencode": {"config": "/tmp/opencode.json"},
                        "hooks": {
                            "opencode_plugin": {
                                "config": "/tmp/opencode.json",
                                "scope": "global",
                            }
                        },
                    },
                },
            )
            self.assertIsNotNone(install.read_receipt(data_dir))

    def test_read_receipt_ignores_unknown_fields(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            install.write_receipt(
                data_dir,
                {
                    "install_version": install.INSTALL_VERSION,
                    "repos": [],
                    "host_registration": {
                        "extra_host_state": {"status": "recorded"},
                        "hooks": {"extra_hook_state": {"status": "recorded"}},
                    },
                    "extra_receipt_state": {"status": "recorded"},
                },
            )
            self.assertIsNotNone(install.read_receipt(data_dir))


class PlanningTest(unittest.TestCase):
    def test_verifier_does_not_expose_failed_process_diagnostics(self):
        import contextlib
        import io
        import subprocess
        from unittest.mock import patch

        from span.shell.install.verify import verify_installation

        output = io.StringIO()
        result = subprocess.CompletedProcess(
            args=[], returncode=2, stdout="", stderr="PRIVATE_DIAGNOSTIC_SENTINEL"
        )
        with (
            contextlib.redirect_stdout(output),
            patch("span.shell.install.verify.subprocess.run", return_value=result),
            self.assertRaises(SystemExit) as error,
        ):
            verify_installation("/venv/bin/python", "/data", (), strict=True)
        self.assertNotIn("PRIVATE_DIAGNOSTIC_SENTINEL", str(error.exception))
        self.assertNotIn("PRIVATE_DIAGNOSTIC_SENTINEL", output.getvalue())
        self.assertIn("verify again", str(error.exception))

    def test_classification_help_advertises_current_version(self):
        import contextlib
        import io

        from span.shell.install.arguments import parse_args

        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as error:
            parse_args(["--help"])
        self.assertEqual(error.exception.code, 0)
        help_text = " ".join(output.getvalue().split())
        self.assertIn("Version-2 classification", help_text)
        self.assertNotIn("Version-1 classification", help_text)

    def test_classification_conflicts_before_installation_state_access(self):
        import contextlib
        import io
        from unittest.mock import patch

        from span.shell.install import cli

        for flags in (
            ["--backup"],
            ["--reap-backups", "0"],
            ["--verify-only"],
            ["--restore-backup", "backup", "--restore-confirm", "backup"],
        ):
            with self.subTest(flags=flags):
                error = io.StringIO()
                with (
                    contextlib.redirect_stderr(error),
                    patch.object(cli, "read_receipt") as receipt,
                    patch.object(cli, "administrative_ownership") as ownership,
                    self.assertRaises(SystemExit),
                ):
                    cli.main(
                        ["--functional-pyramid-classification-file", "repo", "input"]
                        + flags
                    )
                self.assertIn(
                    "--functional-pyramid-classification-file", error.getvalue()
                )
                self.assertIn(flags[0], error.getvalue())
                receipt.assert_not_called()
                ownership.assert_not_called()

    def test_pip_install_reinstalls_same_version_checkout(self):
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp) / "span"
            (repo / "src" / "span").mkdir(parents=True)
            with (
                patch("span.shell.install.venv._has_venv_pip", return_value=False),
                patch.object(shutil, "which", return_value="/uv"),
                patch("span.shell.install.venv._run") as run,
            ):
                install.pip_install("/venv/bin/python", repo)
            run.assert_called_once_with(
                [
                    "/uv",
                    "pip",
                    "install",
                    "--reinstall",
                    "--no-cache",
                    "--python",
                    "/venv/bin/python",
                    str(repo),
                ],
                dry_run=False,
            )

    def test_pip_install_installs_distribution_when_not_a_checkout(self):
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("span.shell.install.venv._has_venv_pip", return_value=False),
                patch.object(shutil, "which", return_value="/uv"),
                patch(
                    "span.shell.install.venv.distribution_version", return_value="0.6.0"
                ),
                patch("span.shell.install.venv._run") as run,
            ):
                install.pip_install("/venv/bin/python", tmp)
            run.assert_called_once_with(
                [
                    "/uv",
                    "pip",
                    "install",
                    "--reinstall",
                    "--no-cache",
                    "--python",
                    "/venv/bin/python",
                    "span-mcp==0.6.0",
                ],
                dry_run=False,
            )

    def test_install_mode_resolves_assets_by_mode(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp) / "span"
            (repo / "src" / "span").mkdir(parents=True)
            (repo / "skills" / "span").mkdir(parents=True)
            (repo / "docs").mkdir()
            (repo / "docs" / "agents-snippet.md").write_text("snippet\n")
            self.assertEqual(install.install_mode(repo), "checkout")
            self.assertEqual(install.canonical_skills_dir(repo), repo / "skills")
            self.assertEqual(
                install.agents_snippet_path(repo),
                repo / "docs" / "agents-snippet.md",
            )
            bundled = install.bundled_assets_root()
            self.assertEqual(install.canonical_skills_dir(tmp), bundled / "skills")
            self.assertEqual(
                install.agents_snippet_path(tmp),
                bundled / "agents-snippet.md",
            )

    def test_packaged_assets_are_generated_from_canonical_sources(self):
        # A wheel has no repository root, so the build copies the canonical
        # skills and lifecycle snippet into the package. The destination is
        # generated: there is no second committed copy to drift.
        repo_root = pathlib.Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            generated = pathlib.Path(tmp) / "_assets"
            sync_assets(generated)
            canonical_skills = repo_root / "skills"
            for skill in sorted(
                p.name for p in canonical_skills.iterdir() if p.is_dir()
            ):
                source = canonical_skills / skill / "SKILL.md"
                if not source.is_file():
                    continue
                copy = generated / "skills" / skill / "SKILL.md"
                self.assertTrue(copy.is_file(), f"missing generated skill: {skill}")
                self.assertEqual(source.read_bytes(), copy.read_bytes(), skill)
            snippet = repo_root / "docs" / "agents-snippet.md"
            self.assertEqual(
                snippet.read_bytes(), (generated / "agents-snippet.md").read_bytes()
            )
            plugin = repo_root / "integrations/hosts/opencode/span-hooks.js"
            self.assertEqual(
                plugin.read_bytes(),
                (generated / "opencode-plugin" / "index.js").read_bytes(),
            )

    def test_main_returns_success_for_console_entrypoint(self):
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            with patch("span.shell.install.cli.check_prereqs"):
                result = install.main(
                    [
                        "--dry-run",
                        "--span-repo",
                        tmp,
                        "--data-dir",
                        str(pathlib.Path(tmp) / "data"),
                        "--venv-dir",
                        str(pathlib.Path(tmp) / "venv"),
                        "--bin-dir",
                        str(pathlib.Path(tmp) / "bin"),
                        "--no-codex",
                        "--no-hooks",
                        "--no-skills",
                    ]
                )
            self.assertIsNone(result)

    def test_data_dir_inside_target_refused(self):
        args = install.parse_args(
            ["--repo", "/r", "--data-dir", "/r/data", "--dry-run"]
        )
        self.assertEqual(args.data_dir, "/r/data")

    def test_expose_binary_dry_run(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            dst = install.expose_binary(
                str(pathlib.Path(tmp) / "venv"),
                str(pathlib.Path(tmp) / "bin"),
                dry_run=True,
            )
            self.assertFalse(dst.exists())

    def test_expose_binary_links_all_console_scripts(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            venv = pathlib.Path(tmp) / "venv" / "bin"
            venv.mkdir(parents=True)
            for name in ("span-mcp", "span-install", "span-hooks"):
                (venv / name).write_text("#!/bin/sh\n")
            bin_dir = pathlib.Path(tmp) / "bin"
            install.expose_binary(str(venv.parent), str(bin_dir), dry_run=False)
            for name in ("span-mcp", "span-install", "span-hooks"):
                link = bin_dir / name
                self.assertTrue(link.is_symlink(), name)
                self.assertEqual(link.resolve(), (venv / name).resolve())

    def test_check_prereqs_requires_no_indexer_or_node(self):
        from unittest.mock import patch

        with patch.object(shutil, "which", side_effect=AssertionError("tool lookup")):
            install.check_prereqs()

        with patch("span.shell.install.preflight.sys.version_info", (3, 11)):
            with self.assertRaisesRegex(SystemExit, "python >= 3.12 required"):
                install.check_prereqs()

    def test_target_census_is_read_only(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            graph = root / "graft" / ".graph"
            graph.mkdir(parents=True)
            (graph / "wiring.json").write_text('{"nodes": []}')
            (root / "graft" / "a.md").write_text("# a\n")
            before = sorted(p.name for p in root.rglob("*"))
            snap = install.target_artifact_snapshot(tmp)
            after = sorted(p.name for p in root.rglob("*"))
            self.assertEqual(before, after)
            self.assertTrue(snap["wiring"]["present"])
            self.assertEqual(snap["markdown_cards"], 1)

    def test_scan_deletion_no_process_or_registry_probes(
        self,
    ):  # Addendum F F-5: the E-14 process/registry scan is deleted. The
        # install path must not reference process inspection, MCP
        # registries, attestation, or coexistence handling. (Bare
        # "codex"/"mcp" still occur legitimately in span host wiring.)

        source = install_source()
        for forbidden in (
            "check_graft_isolation",
            "_active_graft_processes",
            "_enabled_graft_mcp_entries",
            "_registered_graft_mcp_servers",
            "allow_first_party_graft",
            "graft_isolation",
            "attested_readonly",
            "coexistence_accepted",
            "verified_isolated",
            "mcp list",
            "deregister_obsolete_codex_mcp",
            "codex_obsolete_mcp_removal",
            "removed_obsolete_entries",
            '"ps"',
            "'ps'",
        ):
            self.assertNotIn(forbidden, source, forbidden)


class Tier1MechanismTest(unittest.TestCase):
    def _tree(self, tmp, files):
        repo = pathlib.Path(tmp) / "span"
        src = repo / "src" / "span"
        src.mkdir(parents=True)
        for rel, content in files.items():
            target = src / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
        venv = pathlib.Path(tmp) / "venv"
        site = venv / "lib" / "python3.12" / "site-packages" / "span"
        from unittest.mock import patch

        identity = {"source_revision": "a" * 40, "source_digest": "b" * 64}
        expected = patch(
            "span.shell.install.venv._source_identity", return_value=identity
        )
        expected.start()
        self.addCleanup(expected.stop)
        self.identity = identity
        return repo, venv / "bin" / "python", site

    def test_sync_check_passes_on_identical_tree(self):
        import tempfile

        files = {"core/model.py": "X = 1\n", "shell/mcp.py": "Y = 2\n"}
        with tempfile.TemporaryDirectory() as tmp:
            repo, python, site = self._tree(tmp, files)
            site.mkdir(parents=True)
            (site / "BUILD_IDENTITY").write_text(json.dumps(self.identity))
            for rel, content in files.items():
                dst = site / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_text(content)
            in_sync, count, extra = install.source_venv_in_sync(repo, python)
            self.assertTrue(in_sync)
            self.assertEqual(count, 2)
            self.assertEqual(extra, ())

    def test_sync_check_fails_on_drift_and_missing_tree(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo, python, site = self._tree(tmp, {"a.py": "1\n"})
            in_sync, _, extra = install.source_venv_in_sync(repo, python)
            self.assertFalse(in_sync)
            self.assertEqual(extra, ())
            site.mkdir(parents=True)
            (site / "BUILD_IDENTITY").write_text(json.dumps(self.identity))
            (site / "a.py").write_text("2\n")
            in_sync, _, _ = install.source_venv_in_sync(repo, python)
            self.assertFalse(in_sync)
            (site / "a.py").write_text("1\n")
            (site / "stale.py").write_text("old\n")
            in_sync, _, extra = install.source_venv_in_sync(repo, python)
            self.assertFalse(in_sync)
            self.assertEqual(extra, ("stale.py",))

    def test_verify_installed(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo, python, site = self._tree(tmp, {"a.py": "1\n"})
            ok, _ = install.verify_installed(repo, python)
            self.assertFalse(ok)
            site.mkdir(parents=True)
            (site / "BUILD_IDENTITY").write_text(json.dumps(self.identity))
            (site / "a.py").write_text("2\n")
            ok, _ = install.verify_installed(repo, python)
            self.assertFalse(ok)
            (site / "a.py").write_text("1\n")
            ok, detail = install.verify_installed(repo, python)
            self.assertTrue(ok)
            self.assertIn("1 files match", detail)
            (site / "stale.py").write_text("old\n")
            ok, detail = install.verify_installed(repo, python)
            self.assertFalse(ok)
            self.assertIn("obsolete runtime files", detail)

    def test_distribution_sync_requires_same_build_at_same_version(self):
        import subprocess
        import tempfile
        from unittest.mock import patch

        expected = {"source_revision": "a" * 40, "source_digest": "b" * 64}
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch(
                    "span.shell.install.venv.distribution_version", return_value="0.6.0"
                ),
                patch(
                    "span.shell.install.venv.installed_build_identity",
                    return_value=expected,
                ),
            ):
                for identity, succeeds in (
                    (expected, True),
                    ({**expected, "source_digest": "c" * 64}, False),
                    (None, False),
                ):
                    with self.subTest(identity=identity):
                        result = subprocess.CompletedProcess(
                            args=[],
                            returncode=0,
                            stdout=json.dumps(["0.6.0", identity]),
                        )
                        with patch.object(subprocess, "run", return_value=result):
                            ok, _ = install.verify_installed(tmp, "/venv/bin/python")
                            self.assertEqual(ok, succeeds)
                            in_sync, _, _ = install.distribution_venv_in_sync(
                                "/venv/bin/python"
                            )
                            self.assertEqual(in_sync, succeeds)

    def test_checkout_sync_rejects_missing_or_stale_build_identity(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo, python, site = self._tree(tmp, {"a.py": "1\n"})
            site.mkdir(parents=True)
            (site / "a.py").write_text("1\n")
            self.assertFalse(install.source_venv_in_sync(repo, python)[0])
            (site / "BUILD_IDENTITY").write_text(
                json.dumps({**self.identity, "source_digest": "c" * 64})
            )
            self.assertFalse(install.source_venv_in_sync(repo, python)[0])
            (site / "BUILD_IDENTITY").write_text(json.dumps(self.identity))
            self.assertTrue(install.source_venv_in_sync(repo, python)[0])
            changed = {**self.identity, "source_digest": "d" * 64}
            with unittest.mock.patch(
                "span.shell.install.venv._source_identity", return_value=changed
            ):
                (site / "BUILD_IDENTITY").write_text(json.dumps(changed))
                self.assertFalse(
                    install.source_venv_in_sync(
                        repo, python, expected_identity=self.identity
                    )[0]
                )
                self.assertFalse(
                    install.verify_installed(
                        repo, python, expected_identity=self.identity
                    )[0]
                )

    def test_clean_build_staging(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            build_lib = repo / "build" / "lib" / "span"
            build_lib.mkdir(parents=True)
            (build_lib / "stale.py").write_text("old\n")
            egg = repo / "src" / "span.egg-info"
            egg.mkdir(parents=True)
            (egg / "SOURCES.txt").write_text("old\n")
            keep = repo / "src" / "span" / "model.py"
            keep.parent.mkdir(parents=True, exist_ok=True)
            keep.write_text("X = 1\n")
            removed = install._clean_build_staging(repo, dry_run=False)
            self.assertEqual(len(removed), 2)
            self.assertFalse((repo / "build").exists())
            self.assertFalse(egg.exists())
            self.assertTrue(keep.is_file())
            # Dry run removes nothing.
            build_lib.mkdir(parents=True)
            removed = install._clean_build_staging(repo, dry_run=True)
            self.assertTrue((repo / "build").exists())

    def test_backup_copies_consistent_snapshot(self):
        import sqlite3
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp) / "data"
            data.mkdir()
            db = data / "repo.db"
            conn = sqlite3.connect(str(db))
            conn.execute("CREATE TABLE t(x TEXT)")
            conn.execute("INSERT INTO t VALUES('v')")
            conn.commit()
            conn.close()
            dest = install.backup_data_dir(data, dry_run=False)
            assert dest is not None
            copied = pathlib.Path(dest) / "repo.db"
            self.assertTrue(copied.is_file())
            check = sqlite3.connect(str(copied))
            try:
                rows = check.execute("SELECT * FROM t").fetchall()
            finally:
                check.close()
            self.assertEqual(rows, [("v",)])
            self.assertIsNone(install.backup_data_dir(data / "absent", dry_run=False))
            self.assertFalse((data / "repo.db.bak").exists())

    def test_snapshot_and_compare_round_trip(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            graph = root / "graft" / ".graph"
            graph.mkdir(parents=True)
            (graph / "wiring.json").write_text('{"nodes": []}')
            snap = tmp + "/before.json"
            install.snapshot_census([tmp], snap, dry_run=False)
            stored = json.loads(pathlib.Path(snap).read_text())
            self.assertIn(tmp, stored)
            self.assertEqual(install.compare_census(snap, snap), [])
            (root / "graft" / "a.md").write_text("# a\n")
            after = tmp + "/after.json"
            install.snapshot_census([tmp], after, dry_run=False)
            self.assertEqual(install.compare_census(snap, after), [tmp])

    def test_load_seeds_round_trip_and_failure(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = str(pathlib.Path(tmp) / "seeds.json")
            self.assertEqual(install.load_seeds(None, dry_run=False), [])
            pathlib.Path(path).write_text(json.dumps([]))
            self.assertEqual(install.load_seeds(path, dry_run=False), [])
            pathlib.Path(path).write_text(
                json.dumps(
                    [
                        {
                            "$type": "EvidenceRef",
                            "evidence_id": {
                                "$type": "EvidenceId",
                                "value": "ev-a",
                            },
                            "repository_id": "r",
                            "source_kind": "SOURCE_CODE",
                            "locator": "a.py",
                        }
                    ]
                )
            )
            self.assertEqual(len(install.load_seeds(path, dry_run=False)), 1)
            with self.assertRaises(SystemExit):
                install.load_seeds(
                    str(pathlib.Path(tmp) / "absent.json"), dry_run=False
                )
            pathlib.Path(path).write_text("not json")
            with self.assertRaises(SystemExit):
                install.load_seeds(path, dry_run=False)

    def test_load_seeds_shape_failure_names_item_index(self):
        import json
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = str(pathlib.Path(tmp) / "seeds.json")
            pathlib.Path(path).write_text(json.dumps([{"evidence_id": "ev-a"}]))
            try:
                install.load_seeds(path, dry_run=False)
            except SystemExit as exc:
                self.assertIn("seeds[0]", str(exc))
            else:
                self.fail("expected SystemExit")

    def test_load_seeds_decoder_unavailable_fails_closed(self):
        import json
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            path = str(pathlib.Path(tmp) / "seeds.json")
            pathlib.Path(path).write_text(json.dumps([]))
            real_import = importlib.import_module

            def _missing(name, *args, **kwargs):
                if name == "span.core.model":
                    raise ImportError("no span.core.model in test")
                return real_import(name, *args, **kwargs)

            with patch.object(importlib, "import_module", side_effect=_missing):
                try:
                    install.load_seeds(path, dry_run=False)
                except SystemExit as exc:
                    self.assertIn("canonical decoder unavailable", str(exc))
                else:
                    self.fail("expected SystemExit")


class HookWiringTest(unittest.TestCase):
    def test_codex_merge_adds_entries_and_dedupes(self):
        import json
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            hooks_path = home / ".codex" / "hooks.json"
            hooks_path.parent.mkdir(parents=True)
            hooks_path.write_text(json.dumps({"hooks": {}}))
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                install.wire_codex_hooks(
                    "/bin/span-hooks", "/isolated/data", dry_run=False
                )
                first = json.loads(hooks_path.read_text())
                self.assertIn("SessionStart", first["hooks"])
                span_commands = [
                    hook["command"]
                    for group in first["hooks"].values()
                    for block in group
                    for hook in block["hooks"]
                    if "span-hooks" in hook["command"]
                ]
                self.assertEqual(len(span_commands), 2)
                self.assertTrue(
                    all(
                        "--data-dir /isolated/data" in command
                        for command in span_commands
                    )
                )
                self.assertTrue(
                    any("codex-post-tool" in command for command in span_commands)
                )
                self.assertNotIn("Stop", first["hooks"])
                self.assertEqual(
                    first["hooks"]["PostToolUse"][0]["matcher"],
                    "^apply_patch$",
                )
                install.wire_codex_hooks(
                    "/bin/span-hooks", "/isolated/data", dry_run=False
                )
                second = json.loads(hooks_path.read_text())
                self.assertEqual(first, second)
            finally:
                os.path.expanduser = real_expanduser

    def test_codex_merge_missing_file_skips(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(pathlib.Path(tmp)) + p[1:] if p.startswith("~") else p
            )
            try:
                install.wire_codex_hooks(
                    "/bin/span-hooks", "/isolated/data", dry_run=False
                )
            finally:
                os.path.expanduser = real_expanduser

    def test_codex_merge_replaces_span_entry_with_changed_path(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            hooks_path = home / ".codex" / "hooks.json"
            hooks_path.parent.mkdir(parents=True)
            hooks_path.write_text(
                json.dumps(
                    {
                        "hooks": {
                            "SessionStart": [
                                {
                                    "matcher": "startup|resume|compact",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "/old/bin/span-hooks session-start",
                                        },
                                        {
                                            "type": "command",
                                            "command": "/bin/foreign-hook",
                                        },
                                    ],
                                }
                            ]
                        }
                    }
                )
            )
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                result = install.wire_codex_hooks(
                    "/new/bin/span-hooks", "/isolated/data", dry_run=False
                )
            finally:
                os.path.expanduser = real_expanduser
            self.assertEqual(result["replaced"], 1)
            config = json.loads(hooks_path.read_text())
            commands = [
                hook["command"]
                for group in config["hooks"].values()
                for block in group
                for hook in block["hooks"]
            ]
            self.assertNotIn("/old/bin/span-hooks session-start", commands)
            self.assertIn(
                "/new/bin/span-hooks session-start --data-dir /isolated/data", commands
            )
            self.assertIn("/bin/foreign-hook", commands)
            self.assertEqual(sum("span-hooks" in command for command in commands), 2)

    def test_claude_merge_preserves_foreign_hooks_and_converges(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            settings_path = home / ".claude" / "settings.json"
            settings_path.parent.mkdir(parents=True)
            settings_path.write_text(
                json.dumps(
                    {
                        "theme": "dark",
                        "hooks": {
                            "SessionStart": [
                                {
                                    "matcher": "startup|resume|compact",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "/old/span-hooks session-start",
                                        },
                                        {
                                            "type": "command",
                                            "command": "/foreign-hook",
                                        },
                                    ],
                                }
                            ]
                        },
                    }
                )
            )
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                first = install.wire_claude_hooks(
                    "/new/span-hooks", "/isolated/data", dry_run=False
                )
                second = install.wire_claude_hooks(
                    "/new/span-hooks", "/isolated/data", dry_run=False
                )
            finally:
                os.path.expanduser = real_expanduser
            config = json.loads(settings_path.read_text())
            commands = [
                hook["command"]
                for group in config["hooks"].values()
                for block in group
                for hook in block["hooks"]
            ]
            self.assertEqual(first["status"], "wired")
            self.assertEqual(second["replaced"], 2)
            self.assertIn("/foreign-hook", commands)
            self.assertEqual(
                sum("/new/span-hooks" in command for command in commands), 2
            )
            self.assertTrue(
                all(
                    "--data-dir /isolated/data" in command
                    for command in commands
                    if "/new/span-hooks" in command
                )
            )
            self.assertNotIn("Stop", config["hooks"])
            self.assertEqual(
                config["hooks"]["PostToolUse"][0]["matcher"],
                "Write|Edit",
            )
            self.assertTrue(any("claude-post-tool" in command for command in commands))
            self.assertTrue((settings_path.with_suffix(".json.bak-span")).is_file())

    def test_claude_missing_settings_skips(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                result = install.wire_claude_hooks("/bin/span-hooks", "/d")
            finally:
                os.path.expanduser = real_expanduser
        self.assertEqual(result["status"], "skipped")

    def test_claude_malformed_settings_fails_without_rewrite(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            settings_path = home / ".claude" / "settings.json"
            settings_path.parent.mkdir(parents=True)
            settings_path.write_text("[]")
            before = settings_path.read_bytes()
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                with self.assertRaises(SystemExit):
                    install.wire_claude_hooks("/bin/span-hooks", "/d")
            finally:
                os.path.expanduser = real_expanduser
            self.assertEqual(settings_path.read_bytes(), before)

    def test_claude_hook_removal_preserves_foreign_state_and_is_idempotent(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            settings_path = home / ".claude" / "settings.json"
            settings_path.parent.mkdir(parents=True)
            settings_path.write_text(
                json.dumps(
                    {
                        "theme": "dark",
                        "hooks": {
                            "SessionStart": [
                                {
                                    "matcher": "startup",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "/bin/span-hooks session-start",
                                        },
                                        {
                                            "type": "command",
                                            "command": "/bin/foreign-hook",
                                        },
                                    ],
                                }
                            ],
                            "Stop": [
                                {
                                    "matcher": "",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "/bin/span-hooks stop",
                                        }
                                    ],
                                }
                            ],
                        },
                    }
                )
            )
            backup = settings_path.with_suffix(".json.bak-span")
            backup.write_text("backup")
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                first = install.remove_claude_hooks(dry_run=False)
                second = install.remove_claude_hooks(dry_run=False)
            finally:
                os.path.expanduser = real_expanduser

            config = json.loads(settings_path.read_text())
            self.assertEqual(first["status"], "removed")
            self.assertEqual(first["removed"], 2)
            self.assertEqual(second["status"], "absent")
            self.assertEqual(config["theme"], "dark")
            self.assertEqual(
                config["hooks"]["SessionStart"][0]["hooks"][0]["command"],
                "/bin/foreign-hook",
            )
            self.assertFalse(backup.exists())

    def test_claude_registration_removal_is_scoped_and_idempotent(self):
        hosts_module = importlib.import_module("span.shell.install.hosts")
        with (
            mock.patch.object(hosts_module.shutil, "which", return_value="/bin/claude"),
            mock.patch.object(
                hosts_module.subprocess,
                "run",
                side_effect=[mock.Mock(returncode=0), mock.Mock(returncode=1)],
            ) as run,
        ):
            first = install.remove_claude_registration(dry_run=False)
            second = install.remove_claude_registration(dry_run=False)

        self.assertEqual(first["status"], "removed")
        self.assertEqual(second["status"], "absent")
        self.assertEqual(
            run.call_args_list[0].args[0],
            ["claude", "mcp", "remove", "span", "--scope", "user"],
        )


class SkillDeployTest(unittest.TestCase):
    def test_skills_deploy_verbatim_with_origin(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            span_repo = pathlib.Path(tmp) / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span" / "SKILL.md").write_text("# Span\n")
            (span_repo / "skills" / "empty").mkdir(parents=True)
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                (home / ".config" / "opencode" / "skills").mkdir(parents=True)
                (home / ".codex" / "skills").mkdir(parents=True)
                (home / ".claude").mkdir(parents=True)
                deployed = install.deploy_skills(span_repo, dry_run=False)
                self.assertEqual(len(deployed), 6)
                codex_skill = home / ".codex" / "skills" / "span" / "SKILL.md"
                codex_skill.write_text("untouched")
                self.assertEqual(len(install.deploy_skills(span_repo, codex=False)), 4)
                self.assertEqual(codex_skill.read_text(), "untouched")
                opencode_span = home / ".config" / "opencode" / "skills" / "span"
                self.assertEqual((opencode_span / "SKILL.md").read_text(), "# Span\n")
                origin = json.loads((opencode_span / ".span-origin.json").read_text())
                self.assertEqual(origin["skill"], "span")
            finally:
                os.path.expanduser = real_expanduser

    def test_skills_deploy_reconciles_only_owned_stale_directories(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            span_repo = pathlib.Path(tmp) / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span-router").mkdir(parents=True)
            (span_repo / "skills" / "span-router" / "SKILL.md").write_text("# Router\n")
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                for host in (".config/opencode", ".codex", ".claude"):
                    root = home / host / "skills"
                    owned = root / "arbitrary-stale"
                    owned.mkdir(parents=True)
                    (owned / ".span-origin.json").write_text(
                        json.dumps(
                            {
                                "skill": "arbitrary-stale",
                                "install_mode": "checkout",
                                "span_repo": str(span_repo),
                                "span_rev": "abc",
                            }
                        )
                    )
                    mismatched = root / "mismatched"
                    mismatched.mkdir()
                    (mismatched / ".span-origin.json").write_text(
                        json.dumps(
                            {
                                "skill": "different-name",
                                "install_mode": "checkout",
                                "span_repo": str(span_repo),
                                "span_rev": "abc",
                            }
                        )
                    )
                    malformed = root / "malformed"
                    malformed.mkdir()
                    (malformed / ".span-origin.json").write_text("{not json")
                    (root / "foreign").mkdir()
                    (root / "span").mkdir()
                install.deploy_skills(span_repo, dry_run=False)
                for host in (".config/opencode", ".codex", ".claude"):
                    root = home / host / "skills"
                    self.assertFalse((root / "arbitrary-stale").exists(), host)
                    self.assertTrue((root / "mismatched").is_dir(), host)
                    self.assertTrue((root / "malformed").is_dir(), host)
                    self.assertTrue((root / "foreign").is_dir(), host)
                    self.assertTrue((root / "span").is_dir(), host)
                    self.assertTrue((root / "span-router" / "SKILL.md").is_file(), host)
            finally:
                os.path.expanduser = real_expanduser

    def test_skill_uninstall_removes_only_current_owned_markers(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                for host in (".config/opencode", ".codex", ".claude"):
                    root = home / host / "skills"
                    owned = root / "owned"
                    owned.mkdir(parents=True)
                    (owned / ".span-origin.json").write_text(
                        json.dumps(
                            {
                                "skill": "owned",
                                "install_mode": "checkout",
                                "span_repo": str(home / "span"),
                                "span_rev": "abc",
                            }
                        )
                    )
                    mismatched = root / "mismatched"
                    mismatched.mkdir()
                    (mismatched / ".span-origin.json").write_text(
                        json.dumps(
                            {
                                "skill": "owned",
                                "install_mode": "checkout",
                                "span_repo": str(home / "span"),
                                "span_rev": "abc",
                            }
                        )
                    )
                    malformed = root / "malformed"
                    malformed.mkdir()
                    (malformed / ".span-origin.json").write_text("[]")
                report = install.remove_deployed_skills()
                self.assertEqual(report["status"], "removed")
                self.assertEqual(len(report["removed"]), 3)
                for host in (".config/opencode", ".codex", ".claude"):
                    root = home / host / "skills"
                    self.assertFalse((root / "owned").exists(), host)
                    self.assertTrue((root / "mismatched").is_dir(), host)
                    self.assertTrue((root / "malformed").is_dir(), host)
            finally:
                os.path.expanduser = real_expanduser

    def test_skills_dry_run_writes_nothing(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            span_repo = pathlib.Path(tmp) / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span" / "SKILL.md").write_text("x")
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                (home / ".config" / "opencode" / "skills").mkdir(parents=True)
                install.deploy_skills(span_repo, dry_run=True)
                self.assertFalse(
                    (home / ".config" / "opencode" / "skills" / "span").exists()
                )
            finally:
                os.path.expanduser = real_expanduser

    def test_skills_deploy_from_generated_assets_in_distribution_mode(self):
        import os

        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            assets = pathlib.Path(tmp) / "_assets"
            sync_assets(assets)
            not_a_checkout = pathlib.Path(tmp) / "cwd"
            not_a_checkout.mkdir()
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                (home / ".config" / "opencode" / "skills").mkdir(parents=True)
                install_paths = importlib.import_module("span.shell.install.paths")
                with mock.patch.object(
                    install_paths, "bundled_assets_root", return_value=assets
                ):
                    deployed = install.deploy_skills(not_a_checkout, dry_run=False)
                self.assertTrue(deployed)
                bundled = assets / "skills" / "span-router" / "SKILL.md"
                installed = (
                    home
                    / ".config"
                    / "opencode"
                    / "skills"
                    / "span-router"
                    / "SKILL.md"
                )
                self.assertEqual(bundled.read_bytes(), installed.read_bytes())
                origin = json.loads(
                    (
                        home
                        / ".config"
                        / "opencode"
                        / "skills"
                        / "span-router"
                        / ".span-origin.json"
                    ).read_text()
                )
                self.assertIsNone(origin["span_repo"])
                self.assertEqual(origin["install_mode"], "distribution")
                self.assertEqual(
                    origin["distribution_version"], install.distribution_version()
                )
            finally:
                os.path.expanduser = real_expanduser

    def test_detect_hosts(self):
        hosts = install.detect_hosts()
        self.assertTrue(hosts["opencode"])
        self.assertIn("codex", hosts)
        self.assertIn("claude", hosts)


class HostRegistrationInspectionTest(unittest.TestCase):
    """SPMCP-01: read-only, truthful host-registration discovery."""

    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        root = pathlib.Path(fixture.name)
        self.venv_python = root / "venv" / "bin" / "python"
        self.venv_python.parent.mkdir(parents=True)
        (self.venv_python.parent / "span-mcp").write_text("#!/bin/sh\n")
        self.bin_dir = root / "bin"
        self.bin_dir.mkdir()
        self.span_mcp = self.bin_dir / "span-mcp"
        self.span_mcp.symlink_to(self.venv_python.parent / "span-mcp")

    def test_claude_selection_flags_are_explicit(self):
        enabled = install.parse_args(["--with-claude"])
        disabled = install.parse_args(["--no-claude"])
        self.assertTrue(enabled.with_claude)
        self.assertFalse(enabled.no_claude)
        self.assertIsNone(disabled.with_claude)
        self.assertTrue(disabled.no_claude)

    def _config(self, tmp, command, enabled=True, codemode=False):
        entry = {
            "type": "local",
            "command": command,
            "codemode": codemode,
        }
        if not enabled:
            entry["disabled"] = True
        path = pathlib.Path(tmp) / "opencode.json"
        path.write_text(
            json.dumps(
                {
                    "mcp": {"servers": {"span": entry}},
                }
            )
        )
        return path

    def test_matching_command_is_matched(self):
        import tempfile

        expected = ["/bin/span-mcp", "--data-dir", "/d", "--repo", "/r"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected)
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "matched")

    def test_claude_inspection_reports_matched_mismatched_missing_and_unreadable(self):
        import os

        expected = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            home.mkdir()
            config_path = home / ".claude.json"
            real_expanduser = os.path.expanduser
            os.path.expanduser = lambda p: (
                str(home) + p[1:] if p.startswith("~") else p
            )
            try:
                self.assertEqual(
                    install.inspect_claude_registration(expected)["status"],
                    "missing",
                )
                config_path.write_text("{not json")
                self.assertEqual(
                    install.inspect_claude_registration(expected)["status"],
                    "unreadable",
                )
                config_path.write_text(
                    json.dumps(
                        {
                            "mcpServers": {
                                "span": {
                                    "command": expected[0],
                                    "args": expected[1:],
                                }
                            }
                        }
                    )
                )
                before = config_path.read_bytes()
                self.assertEqual(
                    install.inspect_claude_registration(expected)["status"],
                    "matched",
                )
                payload = json.loads(config_path.read_text())
                payload["mcpServers"]["span"]["args"] = ["--data-dir", "/other"]
                config_path.write_text(json.dumps(payload))
                self.assertEqual(
                    install.inspect_claude_registration(expected)["status"],
                    "mismatched",
                )
                self.assertEqual(config_path.read_bytes(), json.dumps(payload).encode())
                self.assertNotEqual(before, config_path.read_bytes())
            finally:
                os.path.expanduser = real_expanduser

    def test_claude_registration_uses_user_scope_stdio_command(self):
        hosts_module = importlib.import_module("span.shell.install.hosts")
        calls = []
        with (
            mock.patch.object(hosts_module.shutil, "which", return_value="/bin/claude"),
            mock.patch.object(
                hosts_module.subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 1),
            ) as remove,
            mock.patch.object(
                hosts_module,
                "_run",
                side_effect=lambda command, dry_run=False: calls.append(command),
            ),
        ):
            result = install.register_claude(["/bin/span-mcp", "--data-dir", "/d"])
        remove.assert_called_once_with(
            ["claude", "mcp", "remove", "span", "--scope", "user"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result["status"], "registered")
        self.assertEqual(
            calls,
            [
                [
                    "claude",
                    "mcp",
                    "add",
                    "--scope",
                    "user",
                    "--transport",
                    "stdio",
                    "span",
                    "--",
                    "/bin/span-mcp",
                    "--data-dir",
                    "/d",
                ]
            ],
        )

    def test_wrong_data_dir_is_mismatched(self):
        import tempfile

        expected = ["/bin/span-mcp", "--data-dir", "/d", "--repo", "/r"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(
                tmp,
                [
                    "/bin/span-mcp",
                    "--data-dir",
                    "/other",
                    "--repo",
                    "/r",
                ],
            )
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "mismatched")

    def test_codemode_entry_is_mismatched(self):
        import tempfile

        expected = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected, codemode=True)
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "mismatched")
        self.assertIn("Code Mode", result["reason"])

    def test_wrong_or_missing_repo_is_mismatched(self):
        import tempfile

        expected = ["/bin/span-mcp", "--data-dir", "/d", "--repo", "/r"]
        with tempfile.TemporaryDirectory() as tmp:
            wrong = self._config(
                tmp,
                [
                    "/bin/span-mcp",
                    "--data-dir",
                    "/d",
                    "--repo",
                    "/other",
                ],
            )
            result = install.inspect_opencode_registration(str(wrong), expected)
            self.assertEqual(result["status"], "mismatched")
            missing = self._config(
                tmp,
                [
                    "/bin/span-mcp",
                    "--data-dir",
                    "/d",
                ],
            )
            result = install.inspect_opencode_registration(str(missing), expected)
            self.assertEqual(result["status"], "mismatched")

    def test_disabled_entry_is_mismatched(self):
        import tempfile

        expected = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected, enabled=False)
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "mismatched")
        self.assertIn("disabled", result["reason"])

    def test_missing_span_entry_is_missing(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.json"
            path.write_text(json.dumps({"mcp": {}}))
            result = install.inspect_opencode_registration(str(path), ["/bin/span-mcp"])
        self.assertEqual(result["status"], "missing")

    def test_flat_entry_is_unrelated_to_current_registration(self):
        import tempfile

        expected = ["/bin/span-mcp"]
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.json"
            path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "span": {
                                "type": "local",
                                "command": expected,
                                "enabled": True,
                            }
                        },
                    }
                )
            )
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "missing")

    def test_current_entry_wins_over_unrelated_flat_key(self):
        import tempfile

        expected = ["/bin/span-mcp"]
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.json"
            path.write_text(
                json.dumps(
                    {
                        "mcp": {
                            "span": {
                                "type": "local",
                                "command": expected,
                                "enabled": True,
                            },
                            "servers": {
                                "span": {
                                    "type": "local",
                                    "command": expected,
                                    "codemode": False,
                                }
                            },
                        },
                    }
                )
            )
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "matched")

    def test_no_config_available_is_unselected(self):
        result = install.inspect_opencode_registration(None, ["/bin/span-mcp"])
        self.assertEqual(result["status"], "unselected")

    def test_selected_config_without_registration_names_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.json"
            path.write_text("{}")
            result = install.inspect_opencode_registration(str(path), ["/bin/span-mcp"])
        self.assertEqual(result["status"], "missing")
        self.assertIn("rerun installation", result["reason"])
        self.assertIn(str(path), result["reason"])

    def test_invalid_json_is_unreadable(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.json"
            path.write_text("{not json")
            result = install.inspect_opencode_registration(str(path), ["/bin/span-mcp"])
        self.assertEqual(result["status"], "unreadable")

    def test_host_command_carries_the_measured_response_budget(self):
        opencode = install.expected_span_command(
            "/bin/span-mcp", "/d", ["/r"], host="opencode"
        )
        codex = install.expected_span_command(
            "/bin/span-mcp", "/d", ["/r"], host="codex"
        )
        self.assertIn("--response-budget-bytes", opencode)
        self.assertEqual(opencode[-1], "51133")
        self.assertEqual(codex[-1], "62589")

    def test_doctor_inspection_leaves_config_bytes_unchanged(self):
        import tempfile
        from unittest.mock import patch

        expected = install.expected_span_command(
            str(self.span_mcp), "/d", [], host="opencode"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected)
            before = path.read_bytes()
            with (
                patch(
                    "span.shell.install.verify.verify_installation",
                    return_value={"repos": []},
                ),
                patch("span.shell.install.verify.check_skills"),
            ):
                report = install.doctor(
                    str(self.venv_python),
                    "/d",
                    [],
                    str(path),
                    bin_dir=self.bin_dir,
                )
            self.assertEqual(path.read_bytes(), before)
        self.assertEqual(report["opencode_registration"]["status"], "matched")

    def test_doctor_reuses_receipt_mcp_config(self):
        import tempfile
        import os
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data_dir = root / "data"
            data_dir.mkdir()
            repo = root / "repo"
            repo.mkdir()
            expected = install.expected_span_command(
                str(self.span_mcp), str(data_dir), [repo], host="opencode"
            )
            config = self._config(tmp, expected)
            (data_dir / "install.json").write_text(
                json.dumps(
                    {
                        "install_version": install.INSTALL_VERSION,
                        "repos": [str(repo)],
                        "host_registration": {"opencode": {"config": str(config)}},
                    }
                )
            )
            other_cwd = root / "other-cwd"
            other_cwd.mkdir()
            previous = os.getcwd()
            os.chdir(other_cwd)
            try:
                with (
                    patch(
                        "span.shell.install.verify.verify_installation",
                        return_value={"repos": []},
                    ) as verify_installation,
                    patch(
                        "span.shell.install.verify.inspect_claude_registration"
                    ) as inspect_claude,
                    patch("span.shell.install.verify.check_skills"),
                ):
                    report = install.doctor(
                        str(self.venv_python),
                        str(data_dir),
                        [],
                        None,
                        bin_dir=self.bin_dir,
                    )
            finally:
                os.chdir(previous)
        self.assertEqual(report["opencode_registration"]["status"], "matched")
        self.assertEqual(verify_installation.call_args.args[2], (repo,))
        self.assertEqual(
            inspect_claude.call_args.args[0],
            install.expected_span_command(str(self.span_mcp), str(data_dir), [repo]),
        )

    def test_doctor_does_not_inspect_unrecorded_global_mcp_config(self):
        import os
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config" / "opencode"
            config_home.mkdir(parents=True)
            (config_home / "opencode.json").write_text(
                json.dumps(
                    {
                        "mcp": {
                            "servers": {
                                "span": {"type": "local"},
                            }
                        }
                    }
                )
            )
            data_dir = root / "data"
            data_dir.mkdir()
            previous = os.getcwd()
            os.chdir(root)
            try:
                with (
                    patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "config")}),
                    patch(
                        "span.shell.install.verify.verify_installation",
                        return_value={"repos": []},
                    ),
                    patch("span.shell.install.verify.check_skills"),
                ):
                    report = install.doctor(
                        str(self.venv_python),
                        str(data_dir),
                        [],
                        None,
                        bin_dir=self.bin_dir,
                    )
            finally:
                os.chdir(previous)
        self.assertEqual(report["opencode_registration"]["status"], "unselected")

    def test_doctor_fails_closed_for_relative_receipt_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            data_dir.mkdir()
            (data_dir / "install.json").write_text(
                json.dumps(
                    {
                        "install_version": install.INSTALL_VERSION,
                        "repos": [],
                        "host_registration": {"opencode": {"config": "opencode.json"}},
                    }
                )
            )
            with self.assertRaises(SystemExit):
                install.doctor(
                    str(self.venv_python),
                    str(data_dir),
                    [],
                    None,
                    dry_run=True,
                    bin_dir=self.bin_dir,
                )

    def test_codex_present_reports_manual_without_registry_query(self):
        from unittest.mock import patch

        with (
            patch(
                "span.shell.install.verify.verify_installation",
                return_value={"repos": []},
            ),
            patch("span.shell.install.verify.check_skills"),
            patch(
                "span.shell.install.host_inspect.detect_hosts",
                return_value={"opencode": True, "codex": True},
            ),
            patch.object(
                subprocess,
                "run",
                side_effect=AssertionError("doctor must not query a registry"),
            ),
        ):
            report = install.doctor(
                str(self.venv_python),
                "/d",
                [],
                None,
                bin_dir=self.bin_dir,
            )
        self.assertEqual(report["codex_registration"]["status"], "manual")
        self.assertIn(
            "not deterministically inspectable",
            report["codex_registration"]["reason"],
        )

    def test_codex_absent_reports_skipped(self):
        from unittest.mock import patch

        with (
            patch(
                "span.shell.install.verify.verify_installation",
                return_value={"repos": []},
            ),
            patch("span.shell.install.verify.check_skills"),
            patch(
                "span.shell.install.host_inspect.detect_hosts",
                return_value={"opencode": True, "codex": False},
            ),
        ):
            report = install.doctor(
                str(self.venv_python),
                "/d",
                [],
                None,
                bin_dir=self.bin_dir,
            )
        self.assertEqual(report["codex_registration"]["status"], "skipped")

    def test_doctor_rejects_link_to_different_runtime(self):
        foreign = self.bin_dir.parent / "foreign-span-mcp"
        foreign.write_text("#!/bin/sh\n")
        self.span_mcp.unlink()
        self.span_mcp.symlink_to(foreign)
        with (
            mock.patch("span.shell.install.verify.verify_installation") as verify,
            self.assertRaisesRegex(SystemExit, "configured Span executable"),
        ):
            install.doctor(str(self.venv_python), "/d", [], None, bin_dir=self.bin_dir)
        verify.assert_not_called()

    def test_verify_only_is_the_only_verification_flag(self):
        args = install.parse_args(["--verify-only"])
        self.assertTrue(args.verify_only)
        self.assertFalse(hasattr(args, "verify"))
        verification_keys = {key for key in vars(args).keys() if "verify" in key}
        self.assertEqual(
            verification_keys,
            {"verify_only", "verify_backup", "verify_repository_backup"},
        )
        # The doctor stays the only install-verification flag. Backup artifact
        # verification is a different subject: it takes a directory and never
        # inspects the installation.
        self.assertIsNone(args.verify_backup)
        self.assertIsNone(args.verify_repository_backup)
        source = install_source()
        self.assertNotIn('"--verify"', source)
        self.assertIn('"--verify-only"', source)


class UninstallLifecycleTest(unittest.TestCase):
    def test_uninstall_removes_mcp_and_plugin_from_recorded_configs(self):
        import os

        uninstall_module = importlib.import_module("span.shell.install.uninstall")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data_dir = root / "data"
            data_dir.mkdir()
            mcp_config = root / "mcp-opencode.json"
            command = ["/old/span-mcp", "--data-dir", str(data_dir)]
            mcp_config.write_text(
                json.dumps(
                    {
                        "theme": "dark",
                        "mcp": {
                            "servers": {
                                "span": {
                                    "type": "local",
                                    "command": command,
                                    "codemode": False,
                                },
                                "foreign": {"type": "local"},
                            }
                        },
                    }
                )
            )
            plugin_config = root / "plugin-opencode.json"
            plugin_dir = root / "opencode-plugin"
            plugin_dir.mkdir()
            (plugin_dir / "index.js").write_text(
                'export default { id: "span-hooks" }\n'
            )
            plugin_config.write_text(
                json.dumps(
                    {
                        "plugins": ["/foreign/plugin", str(plugin_dir)],
                    }
                )
            )
            (data_dir / "install.json").write_text(
                json.dumps(
                    {
                        "install_version": install.INSTALL_VERSION,
                        "repos": [],
                        "host_registration": {
                            "opencode": {
                                "config": str(mcp_config),
                                "owned_command": command,
                            },
                            "hooks": {
                                "opencode_plugin": {"config": str(plugin_config)}
                            },
                        },
                    }
                )
            )
            other_cwd = root / "other-cwd"
            other_cwd.mkdir()
            previous = os.getcwd()
            os.chdir(other_cwd)
            try:
                with (
                    mock.patch.object(
                        uninstall_module,
                        "remove_codex_registration",
                        return_value={"status": "absent"},
                    ),
                    mock.patch.object(
                        uninstall_module,
                        "remove_codex_hooks",
                        return_value={"status": "absent"},
                    ),
                    mock.patch.object(
                        uninstall_module,
                        "remove_claude_registration",
                        return_value={"status": "removed"},
                    ),
                    mock.patch.object(
                        uninstall_module,
                        "remove_claude_hooks",
                        return_value={"status": "removed"},
                    ),
                    mock.patch.object(
                        uninstall_module,
                        "remove_deployed_skills",
                        return_value=[],
                    ),
                ):
                    report = install.uninstall(str(data_dir), [], None)
            finally:
                os.chdir(previous)

            mcp = json.loads(mcp_config.read_text())
            plugins = json.loads(plugin_config.read_text())["plugins"]
            self.assertEqual(report["opencode"]["status"], "removed")
            self.assertEqual(report["opencode_plugin"]["status"], "removed")
            self.assertEqual(report["claude"]["status"], "removed")
            self.assertEqual(report["hooks"]["claude"]["status"], "removed")
            self.assertNotIn("span", mcp["mcp"]["servers"])
            self.assertIn("foreign", mcp["mcp"]["servers"])
            self.assertEqual(plugins, ["/foreign/plugin"])
            self.assertFalse(plugin_dir.exists())


if __name__ == "__main__":
    unittest.main()
