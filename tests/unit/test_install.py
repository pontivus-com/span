"""Unit tests for the cross-platform installer (Linux behaviors).

The installer module must import without Span installed (checked by
AST: no span.* imports at top level), so these tests exercise pure
platform logic, config merge, and dry-run planning only.
"""

import ast
import contextlib
import importlib
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "src"))

from span.shell import install
from scripts.sync_assets import sync_assets

INSTALL_PACKAGE = pathlib.Path(install.__file__).parent


def _expanduser(home):
    return lambda p: str(home) + p[1:] if p.startswith("~") else p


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
            "tempfile",
            "tomllib",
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
            before = config_path.read_bytes()
            with (
                mock.patch(
                    "span.shell.install.receipt.os.replace", side_effect=OSError
                ),
                self.assertRaises(OSError),
            ):
                install.merge_opencode_config(str(config_path), ["span-mcp"])
            self.assertEqual(config_path.read_bytes(), before)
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
        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            entry = {"type": "local", "command": ["span-mcp"], "codemode": False}
            config_path.write_text(json.dumps({"mcp": {"servers": {"span": entry}}}))
            before = config_path.read_bytes()
            result = install.merge_opencode_config(str(config_path), ["span-mcp"])
            self.assertEqual(config_path.read_bytes(), before)
            self.assertNotIn("owned_command", result)
            nested = json.loads(config_path.read_text())["mcp"]["servers"]["span"]
            self.assertEqual(nested["command"], ["span-mcp"])
            self.assertNotIn("enabled", nested)

    def test_merge_preserves_disabled_unowned_entry(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            entry = {"type": "local", "command": ["span-mcp"], "codemode": False}
            entry["disabled"] = True
            config_path.write_text(json.dumps({"mcp": {"servers": {"span": entry}}}))
            before = config_path.read_bytes()
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.merge_opencode_config(str(config_path), ["span-mcp"])
            self.assertEqual(config_path.read_bytes(), before)

    def test_merge_preserves_flat_entry_alongside_current_registration(self):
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
        with tempfile.TemporaryDirectory() as tmp:
            config_path = pathlib.Path(tmp) / "opencode.json"
            config_path.write_text(json.dumps({"mcp": {}}))
            install.merge_opencode_config(str(config_path), ["span-mcp"], dry_run=True)
            self.assertEqual(json.loads(config_path.read_text()), {"mcp": {}})


class OpencodePluginTest(unittest.TestCase):
    def test_deploy_copies_plugin_and_wrapper_and_preserves_config(self):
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
            before = config.read_bytes()
            prior = {"host_registration": {"hooks": {"opencode_plugin": result}}}
            install.deploy_opencode_plugin(
                str(source),
                str(plugin_dir),
                str(config),
                "/bin/span-hooks",
                "/data",
                dry_run=False,
                prior=prior,
            )
            self.assertEqual(config.read_bytes(), before)
            self.assertEqual(
                json.loads(config.read_text())["plugins"],
                ["/other/plugin", str(plugin_dir)],
            )

    def test_remove_opencode_plugin_preserves_foreign_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            plugin_dir = root / "opencode-plugin"
            source = root / "source.js"
            source.write_text("// plugin\n")
            config = root / "opencode.json"
            config.write_text(json.dumps({"plugins": ["/other/plugin"]}))
            effect = install.deploy_opencode_plugin(
                source, plugin_dir, config, "/bin/span-hooks", root / "data"
            )
            prior = {"host_registration": {"hooks": {"opencode_plugin": effect}}}
            before = config.read_bytes()
            self.assertEqual(
                install.remove_opencode_plugin(config, plugin_dir)["status"],
                "preserved",
            )
            self.assertEqual(config.read_bytes(), before)
            self.assertTrue(plugin_dir.exists())
            wrapper = plugin_dir / "span-hooks"
            original = wrapper.read_bytes()
            wrapper.write_bytes(b"foreign modification")
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.remove_opencode_plugin(config, plugin_dir, prior=prior)
            self.assertEqual(config.read_bytes(), before)
            self.assertEqual(wrapper.read_bytes(), b"foreign modification")
            wrapper.write_bytes(original)
            result = install.remove_opencode_plugin(config, plugin_dir, prior=prior)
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

    def test_deploy_refuses_unowned_duplicate_span_plugin_registrations(self):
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
            plugins = [str(stale_dir), str(foreign_dir), str(plugin_dir)]
            config.write_text(json.dumps({"plugins": plugins}))
            before = config.read_bytes()
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.deploy_opencode_plugin(
                    source, plugin_dir, config, "/bin/span-hooks", root / "data"
                )
            self.assertEqual(config.read_bytes(), before)
            self.assertFalse(plugin_dir.exists())
            self.assertTrue(stale_dir.is_dir())
            self.assertTrue(foreign_dir.is_dir())


class OpencodeScopeTest(unittest.TestCase):
    @staticmethod
    def _environment(root, targets=(), config=None, *, hosts=False, hooks=False):
        args = SimpleNamespace(
            opencode_config=config,
            with_codex=hosts,
            no_codex=not hosts,
            with_claude=hosts,
            no_claude=not hosts,
            with_hooks=hooks,
            no_hooks=not hooks,
            no_skills=True,
        )
        return SimpleNamespace(
            args=args,
            bin_dir=root / "bin",
            data_dir=root / "data",
            venv_dir=root / "venv",
            span_repo=pathlib.Path(__file__).resolve().parents[2],
            targets=targets,
            dry=False,
        )

    def _register_hosts(self, env, scope, selection, prior=None):
        cli = importlib.import_module("span.shell.install.cli")
        prior = prior or {}
        plan = cli._prepare_opencode_install_registration(env, selection, prior)
        hooks = cli._prepare_host_hooks(env, prior)
        native = cli._prepare_native_registrations(env, prior)
        skills = cli._prepare_host_skills(env, prior, opencode=selection[1] is not None)
        plugin = cli._prepare_opencode_plugin_effect(env, scope, prior)
        return cli._register_hosts(
            env, scope, selection, prior, plan, hooks, native, skills, plugin
        )

    def test_upgrade_rewrites_stale_global_command_with_repository_bindings(self):
        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config"
            target = root / "target"
            target.mkdir()
            config_path = config_home / "opencode" / "opencode.json"
            config_path.parent.mkdir(parents=True)
            old_command = ["/old/span-mcp", "--data-dir", str(root / "data")]
            span = {"type": "local", "command": old_command, "codemode": False}
            config_path.write_text(json.dumps({"mcp": {"servers": {"span": span}}}))
            env = self._environment(root, targets=(target,), hosts=True, hooks=True)
            args = env.args
            foreign = root / "foreign-bin" / "span-mcp"
            foreign.parent.mkdir()
            foreign.write_text("#!/bin/sh\nexit 97\n")
            foreign.chmod(0o755)
            with contextlib.chdir(root):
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
                    mock.patch.object(
                        cli_module,
                        "register_codex",
                        return_value={"status": "registered"},
                    ) as codex,
                    mock.patch.object(
                        cli_module,
                        "register_claude",
                        return_value={"status": "registered"},
                    ) as claude,
                    mock.patch.object(
                        cli_module,
                        "_prepare_host_hooks",
                        return_value={"codex": {}, "claude": {}},
                    ),
                    mock.patch.object(
                        cli_module,
                        "_prepare_native_registrations",
                        return_value={"codex": {}, "claude": {}},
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
                                "owned_command": old_command,
                            }
                        }
                    }
                    registration = self._register_hosts(
                        env,
                        "global",
                        cli_module._select_opencode_install_config(
                            args, "global", prior
                        ),
                        prior,
                    )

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
        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config"
            target = root / "target"
            target.mkdir()
            env = self._environment(root, targets=(target,))
            args = env.args
            with contextlib.chdir(root):
                with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config_home)}):
                    self._register_hosts(
                        env,
                        "global",
                        cli_module._select_opencode_install_config(
                            args, "global", None
                        ),
                    )

            command = json.loads(
                (config_home / "opencode" / "opencode.json").read_text()
            )["mcp"]["servers"]["span"]["command"]
            self.assertIn("--repo", command)
            self.assertIn(str(target), command)

    def test_default_global_install_shares_plugin_and_mcp_config(self):
        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config"
            with contextlib.chdir(root):
                env = self._environment(root, hooks=True)
                args = env.args

                with (
                    mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(config_home)}),
                    mock.patch.object(cli_module, "wire_codex_hooks") as codex,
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

    def test_mcp_selection_uses_explicit_local_global_precedence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            global_config = root / "global" / "opencode.json"
            with contextlib.chdir(root):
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

    def test_mcp_selection_preserves_receipt_before_local_or_global(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            with contextlib.chdir(root):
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

    def test_explicit_mcp_relocation_removes_previous_registration(self):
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
                    "opencode": {"config": str(old_config), "owned_command": command}
                }
            }
            (root / "opencode.json").write_text("{}")
            env = self._environment(root, config=str(new_config))
            args = env.args
            with contextlib.chdir(root):
                registration = self._register_hosts(
                    env,
                    "global",
                    cli_module._select_opencode_install_config(args, "global", prior),
                    prior,
                )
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
        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            recorded = root / "recorded" / "opencode.json"
            recorded.parent.mkdir()
            recorded.write_text(json.dumps({"mcp": {"servers": {}}}))
            local = root / "opencode.json"
            local.write_text(json.dumps({"mcp": {"servers": {"foreign": {}}}}))
            env = self._environment(root)
            args = env.args
            with contextlib.chdir(root):
                registration = self._register_hosts(
                    env,
                    "global",
                    cli_module._select_opencode_install_config(
                        args,
                        "global",
                        {"host_registration": {"opencode": {"config": str(recorded)}}},
                    ),
                )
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
        cli_module = importlib.import_module("span.shell.install.cli")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            old_config = root / "old" / "opencode.json"
            new_config = root / "new" / "opencode.json"
            old_config.parent.mkdir()
            old_config.write_text("{not json")
            env = self._environment(root, config=str(new_config))
            args = env.args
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
            env = self._environment(root, config=str(new_config))
            args = env.args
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
            before = config.read_bytes()
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.deploy_opencode_plugin(
                    source, canonical, config, "/bin/span-hooks", span_root / "data"
                )
            self.assertEqual(config.read_bytes(), before)
            self.assertFalse(canonical.exists())
            self.assertTrue(user.is_file())

    def test_remove_opencode_plugin_keeps_user_managed_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            span_root = root / "span"
            canonical = span_root / "opencode-plugin"
            span_root.mkdir()
            source = root / "source.js"
            source.write_text("// plugin\n")
            user = root / "user-plugin"
            user.mkdir()
            (user / "index.js").write_text('export default { id: "span-hooks" }\n')
            config = root / "opencode.json"
            effect = install.deploy_opencode_plugin(
                source, canonical, config, "/bin/span-hooks", span_root / "data"
            )
            config.write_text(json.dumps({"plugins": [str(canonical), str(user)]}))
            prior = {"host_registration": {"hooks": {"opencode_plugin": effect}}}
            result = install.remove_opencode_plugin(config, canonical, prior=prior)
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
        with tempfile.TemporaryDirectory() as tmp:
            plugin, _ = self._apply("local", pathlib.Path(tmp))
            self.assertEqual(plugin["status"], "absent")
            self.assertEqual(plugin["scope"], "local")

    def test_none_without_a_copy_is_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin, _ = self._apply("none", pathlib.Path(tmp))
            self.assertEqual(plugin["status"], "disabled")

    def test_local_with_one_target_copy_is_external_and_untouched(self):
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
        entry = {"artifact": "global-managed", "path": "/span/opencode-plugin"}
        self.assertEqual(self._report("global")["status"], "missing")
        self.assertEqual(self._report("global", [entry])["status"], "missing")
        self.assertEqual(
            self._report("global", [entry], canonical_exists=True)["status"], "wired"
        )
        self.assertNotEqual(
            self._report("global", [entry, entry], canonical_exists=True)["status"],
            "wired",
        )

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
            removal = skills.prepare_agents_removal(
                target, protected=frozenset(), prior=receipt
            )
            path.write_bytes(block + b"# Owner addition\n")
            with self.assertRaisesRegex(SystemExit, "changed after removal preflight"):
                skills.remove_agents_block(target, prior=receipt, plan=removal)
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
    def test_reap_expired_requires_explicit_standalone_command(self):
        from span.shell.install.arguments import parse_args

        for args in (
            [],
            ["--data-dir="],
            ["--data-dir=d", "--dry-run"],
            ["--data-dir=d", "--backup"],
            ["--data-dir=d", "--repo=r"],
        ):
            with self.subTest(args=args), contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    parse_args(["--reap-expired", *args])

    def test_reap_expired_refuses_incomplete_install_and_pending_effects(self):
        from span.shell.install import cli

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(cli, "_provision_runtime") as provision,
        ):
            data = pathlib.Path(tmp) / "data"
            args = ["--data-dir", str(data), "--reap-expired"]
            with self.assertRaisesRegex(SystemExit, "installation"):
                install.main(args)
            self.assertFalse(data.exists())
            data.mkdir()
            with self.assertRaisesRegex(SystemExit, "receipt"):
                install.main(args)
            receipt = {
                "install_version": install.INSTALL_VERSION,
                "repos": ["/r/a"],
                "host_registration": {},
            }
            for field, message in (
                (cli.PENDING_EFFECTS, "Incomplete installation"),
                (cli.governed.PENDING, "incomplete governed"),
            ):
                install.write_receipt(data, {**receipt, field: {}})
                with self.assertRaisesRegex(SystemExit, message):
                    install.main(args)
            install.write_receipt(data, receipt)
            before = (data / "install.json").read_bytes()
            with self.assertRaisesRegex(SystemExit, "reclaim"):
                install.main(args)
            with (
                patch.object(
                    cli.governed, "setup_roots", return_value={"a": "/r/a", "b": "/r/a"}
                ),
                patch(
                    "span.shell.installation_runtime.open_installation_runtime"
                ) as opened,
                self.assertRaisesRegex(SystemExit, "reclaim"),
            ):
                install.main(args)
            opened.assert_not_called()
            with patch.object(cli.governed, "setup_roots", return_value={"a": "/r/a"}):
                with self.assertRaisesRegex(SystemExit, "reclaim"):
                    install.main(args)
            self.assertEqual((data / "install.json").read_bytes(), before)
            self.assertFalse((data / "installation").exists())
            provision.assert_not_called()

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
                with self.assertRaisesRegex(SystemExit, "another installer owns"):
                    install.main(["--data-dir", str(alias), "--reap-expired"])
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
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = str(pathlib.Path(tmp) / "data")
            install.write_receipt(data_dir, {"repos": []}, dry_run=True)
            self.assertFalse(pathlib.Path(data_dir).exists())

    def test_read_receipt_fails_closed_for_invalid_present_receipts(self):
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = pathlib.Path(tmp) / "data"
            data_dir.mkdir()
            receipt = data_dir / "install.json"
            base = {
                "install_version": install.INSTALL_VERSION,
                "repos": [],
                "host_registration": {},
            }
            for content in (
                "not-json",
                json.dumps({**base, "install_version": 1}),
                *(
                    json.dumps({**base, "host_registration": hosts})
                    for hosts in (
                        {"opencode": {"config": "relative.json"}},
                        {"hooks": {"opencode_plugin": {"scope": "old"}}},
                    )
                ),
            ):
                receipt.write_text(content)
                with self.assertRaises(SystemExit):
                    install.read_receipt(data_dir)

    def test_read_receipt_accepts_current_shape(self):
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
        from span.shell.install.arguments import parse_args

        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(SystemExit) as error:
            parse_args(["--help"])
        self.assertEqual(error.exception.code, 0)
        help_text = " ".join(output.getvalue().split())
        self.assertIn("Version-2 classification", help_text)
        self.assertNotIn("Version-1 classification", help_text)

    def test_classification_conflicts_before_installation_state_access(self):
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
        with tempfile.TemporaryDirectory() as tmp:
            dst = install.expose_binary(
                str(pathlib.Path(tmp) / "venv"),
                str(pathlib.Path(tmp) / "bin"),
                dry_run=True,
            )
            self.assertFalse(dst.exists())

    def test_expose_binary_links_all_console_scripts(self):
        with tempfile.TemporaryDirectory() as tmp:
            venv = pathlib.Path(tmp) / "venv" / "bin"
            venv.mkdir(parents=True)
            for name in ("span-mcp", "span-install", "span-hooks"):
                (venv / name).write_text("#!/bin/sh\n")
            bin_dir = pathlib.Path(tmp) / "bin"
            foreign = bin_dir / "span-hooks"
            bin_dir.mkdir()
            foreign.write_text("foreign")
            with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                install.expose_binary(venv.parent, bin_dir)
            self.assertEqual(foreign.read_text(), "foreign")
            self.assertFalse((bin_dir / "span-mcp").exists())
            foreign.unlink()
            install.expose_binary(venv.parent, bin_dir)
            inode = (bin_dir / "span-mcp").lstat().st_ino
            install.expose_binary(venv.parent, bin_dir)
            self.assertEqual((bin_dir / "span-mcp").lstat().st_ino, inode)
            for name in ("span-mcp", "span-install", "span-hooks"):
                link = bin_dir / name
                self.assertTrue(link.is_symlink(), name)
                self.assertEqual(link.resolve(), (venv / name).resolve())

    def test_check_prereqs_requires_no_indexer_or_node(self):
        with patch.object(shutil, "which", side_effect=AssertionError("tool lookup")):
            install.check_prereqs()

        with patch("span.shell.install.preflight.sys.version_info", (3, 11)):
            with self.assertRaisesRegex(SystemExit, "python >= 3.12 required"):
                install.check_prereqs()

    def test_target_census_is_read_only(self):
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

        identity = {"source_revision": "a" * 40, "source_digest": "b" * 64}
        expected = patch(
            "span.shell.install.venv._source_identity", return_value=identity
        )
        expected.start()
        self.addCleanup(expected.stop)
        self.identity = identity
        return repo, venv / "bin" / "python", site

    def test_sync_check_passes_on_identical_tree(self):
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
    def _receipt(self, host, effect):
        return {"host_registration": {"hooks": {host: effect}}}

    def test_hook_merge_converges_and_replaces_only_attributable_blocks(self):
        data = "/isolated/data"
        for host, filename, wire, matcher in (
            ("codex", "hooks.json", install.wire_codex_hooks, "^apply_patch$"),
            ("claude", "settings.json", install.wire_claude_hooks, "Write|Edit"),
        ):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as tmp:
                home = pathlib.Path(tmp)
                path = home / f".{host}" / filename
                path.parent.mkdir()
                foreign = {
                    "matcher": "startup|resume|compact",
                    "hooks": [{"type": "command", "command": "/bin/foreign-hook"}],
                }
                original = {"theme": "dark", "hooks": {"SessionStart": [foreign]}}
                path.write_text(json.dumps(original))
                with mock.patch.object(os.path, "expanduser", _expanduser(home)):
                    first = wire("/old/span-hooks", data)
                    self.assertEqual(first["status"], "wired")
                    prior = self._receipt(host, first)
                    before = path.read_bytes()
                    second = wire("/old/span-hooks", data, prior=prior)
                    self.assertEqual(second["status"], "converged")
                    self.assertEqual(second["owned_blocks"], first["owned_blocks"])
                    self.assertEqual(path.read_bytes(), before)
                    # Matching owner-authored bytes do not confer mutation rights.
                    unowned = wire("/old/span-hooks", data)
                    self.assertEqual(unowned["owned_blocks"], {})
                    for root in (data, "/foreign/data"):
                        with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                            wire("/new/span-hooks", root)
                        self.assertEqual(path.read_bytes(), before)
                    result = wire("/new/span-hooks", data, prior=prior)
                    self.assertEqual(result["replaced"], 2)
                    self.assertEqual(result["added"], 2)
                config = json.loads(path.read_text())
                self.assertEqual(config["theme"], "dark")
                self.assertEqual(config["hooks"]["SessionStart"][0], foreign)
                commands = [
                    hook["command"]
                    for group in config["hooks"].values()
                    for block in group
                    for hook in block["hooks"]
                ]
                self.assertEqual(sum("/new/span-hooks" in c for c in commands), 2)
                self.assertTrue(
                    all(
                        "--data-dir /isolated/data" in c
                        for c in commands
                        if "/new/span-hooks" in c
                    )
                )
                self.assertNotIn("Stop", config["hooks"])
                self.assertEqual(config["hooks"]["PostToolUse"][0]["matcher"], matcher)
                self.assertTrue(any(f"{host}-post-tool" in c for c in commands))
                self.assertFalse(path.with_suffix(".json.bak-span").exists())

    def test_hook_missing_configuration_skips_and_malformed_preserves_bytes(self):
        for host, filename, wire in (
            ("codex", "hooks.json", install.wire_codex_hooks),
            ("claude", "settings.json", install.wire_claude_hooks),
        ):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as tmp:
                home = pathlib.Path(tmp)
                path = home / f".{host}" / filename
                with mock.patch.object(os.path, "expanduser", _expanduser(home)):
                    self.assertEqual(wire("/bin/span-hooks", "/d")["status"], "skipped")
                    self.assertFalse(path.exists())
                    path.parent.mkdir()
                    path.write_bytes(b"[]")
                    with self.assertRaises(SystemExit):
                        wire("/bin/span-hooks", "/d")
                    self.assertEqual(path.read_bytes(), b"[]")

    def test_hook_removal_requires_retained_identity_and_is_idempotent(self):
        for host, filename, wire, remove in (
            (
                "codex",
                "hooks.json",
                install.wire_codex_hooks,
                install.remove_codex_hooks,
            ),
            (
                "claude",
                "settings.json",
                install.wire_claude_hooks,
                install.remove_claude_hooks,
            ),
        ):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as tmp:
                home = pathlib.Path(tmp)
                path = home / f".{host}" / filename
                path.parent.mkdir()
                foreign = {
                    "matcher": "",
                    "hooks": [
                        {"type": "command", "command": "/foreign/span-hooks stop"}
                    ],
                }
                original = {"theme": "dark", "hooks": {"Stop": [foreign]}}
                path.write_text(json.dumps(original))
                backup = path.with_suffix(".json.bak-span")
                backup.write_bytes(b"foreign backup")
                with mock.patch.object(os.path, "expanduser", _expanduser(home)):
                    prior = self._receipt(host, wire("/bin/span-hooks", "/d"))
                    before = path.read_bytes()
                    self.assertEqual(remove()["status"], "preserved")
                    self.assertEqual(path.read_bytes(), before)
                    config = json.loads(before)
                    config["hooks"]["SessionStart"][0]["hooks"][0]["timeout"] = 99
                    path.write_text(json.dumps(config))
                    changed = path.read_bytes()
                    with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                        remove(data_dir="/d", prior=prior)
                    self.assertEqual(path.read_bytes(), changed)
                    path.write_bytes(before)
                    first = remove(data_dir="/d", prior=prior)
                    self.assertEqual(first["status"], "removed")
                    self.assertEqual(first["removed"], 2)
                    after = path.read_bytes()
                    self.assertEqual(json.loads(after), original)
                    second = remove(data_dir="/d", prior=prior)
                    self.assertEqual(second["status"], "absent")
                    self.assertEqual(path.read_bytes(), after)
                    self.assertEqual(backup.read_bytes(), b"foreign backup")

    def test_native_registration_removal_is_scoped_attributable_and_idempotent(self):
        hosts = importlib.import_module("span.shell.install.hosts")
        command = ["/bin/span-mcp", "--data-dir", "/d"]
        for host, register, remove in (
            ("codex", install.register_codex, install.remove_codex_registration),
            ("claude", install.register_claude, install.remove_claude_registration),
        ):
            with self.subTest(host=host), tempfile.TemporaryDirectory() as tmp:
                home = pathlib.Path(tmp)
                with (
                    mock.patch.object(os.path, "expanduser", _expanduser(home)),
                    mock.patch.dict(os.environ, {"CODEX_HOME": str(home / ".codex")}),
                    mock.patch.object(
                        hosts.shutil, "which", return_value=f"/bin/{host}"
                    ),
                ):
                    path = hosts._native_config(host)

                    def native(args, dry_run=False):
                        if args[2] == "remove":
                            path.unlink()
                        else:
                            path.parent.mkdir(parents=True, exist_ok=True)
                            if host == "codex":
                                path.write_text(
                                    '[mcp_servers.span]\ncommand = "/bin/span-mcp"\n'
                                    'args = ["--data-dir", "/d"]\n'
                                )
                            else:
                                span = {
                                    "type": "stdio",
                                    "command": command[0],
                                    "args": command[1:],
                                    "env": {},
                                }
                                path.write_text(
                                    json.dumps({"mcpServers": {"span": span}})
                                )

                    with mock.patch.object(hosts, "_run", side_effect=native) as run:
                        result = register(command)
                        self.assertEqual(result["status"], "registered")
                        before = path.read_bytes()
                        self.assertEqual(remove()["status"], "preserved")
                        self.assertEqual(path.read_bytes(), before)
                        prior = {"host_registration": {host: result}}
                        converged = register(command, prior=prior)
                        self.assertEqual(converged["status"], "converged")
                        self.assertEqual(
                            converged["owned_digest"], result["owned_digest"]
                        )
                        self.assertEqual(path.read_bytes(), before)
                        self.assertEqual(run.call_count, 1)
                        first = remove(data_dir="/d", prior=prior)
                        second = remove(data_dir="/d", prior=prior)
                        self.assertEqual(first["status"], "removed")
                        self.assertEqual(second["status"], "absent")
                        self.assertEqual(run.call_count, 2)
                        expected = [host, "mcp", "remove", "span"]
                        if host == "claude":
                            expected += ["--scope", "user"]
                        self.assertEqual(run.call_args.args[0], expected)


class SkillDeployTest(unittest.TestCase):
    @contextlib.contextmanager
    def _home(self, home):
        with (
            mock.patch.object(os.path, "expanduser", _expanduser(home)),
            mock.patch.dict(
                os.environ,
                {
                    "XDG_CONFIG_HOME": str(home / ".config"),
                    "CODEX_HOME": str(home / ".codex"),
                },
            ),
        ):
            yield

    def _deploy(self, span_repo, *, prior=None, codex=True, claude=True, dry_run=False):
        skills = importlib.import_module("span.shell.install.skills")
        data = span_repo.parent / "data"
        plan = (
            {}
            if dry_run
            else skills.prepare_skills(
                span_repo, data, prior or {}, codex=codex, claude=claude, opencode=True
            )
        )
        return install.deploy_skills(
            span_repo, dry_run=dry_run, data_dir=data, plan=plan
        )

    def test_skills_deploy_verbatim_with_origin(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            span_repo = pathlib.Path(tmp) / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span" / "SKILL.md").write_text("# Span\n")
            (span_repo / "skills" / "empty").mkdir(parents=True)
            with self._home(home):
                deployed = self._deploy(span_repo)
                self.assertEqual(len(deployed), 6)
                codex_skill = home / ".codex" / "skills" / "span" / "SKILL.md"
                codex_skill.write_text("untouched")
                prior = {"host_registration": {"skills": deployed}}
                self.assertEqual(
                    len(self._deploy(span_repo, prior=prior, codex=False)), 4
                )
                self.assertEqual(codex_skill.read_text(), "untouched")
                opencode_span = home / ".config" / "opencode" / "skills" / "span"
                self.assertEqual((opencode_span / "SKILL.md").read_text(), "# Span\n")
                origin = json.loads((opencode_span / ".span-origin.json").read_text())
                self.assertEqual(origin["skill"], "span")
                before = (opencode_span / ".span-origin.json").read_bytes()
                with mock.patch.object(shutil, "copytree") as copy:
                    result = self._deploy(span_repo, prior=prior, codex=False)
                copy.assert_not_called()
                self.assertEqual(
                    {entry["status"] for entry in result.values()}, {"converged"}
                )
                self.assertEqual(
                    (opencode_span / ".span-origin.json").read_bytes(), before
                )

    def test_skills_deploy_reconciles_only_owned_stale_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            span_repo = pathlib.Path(tmp) / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            source = span_repo / "skills" / "old"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text("# Old\n")
            with self._home(home):
                for host in (".config/opencode", ".codex", ".claude"):
                    (home / host).mkdir(parents=True)
                deployed = self._deploy(span_repo)
                prior = {"host_registration": {"skills": deployed}}
                source.rename(source.with_name("new"))
                for host in (".config/opencode", ".codex", ".claude"):
                    root = home / host / "skills"
                    foreign = root / "foreign"
                    foreign.mkdir()
                    shutil.copyfile(
                        root / "old" / ".span-origin.json",
                        foreign / ".span-origin.json",
                    )
                    (root / "malformed").mkdir()
                    (root / "malformed" / ".span-origin.json").write_text("[]")
                self._deploy(span_repo, prior=prior)
                for host in (".config/opencode", ".codex", ".claude"):
                    root = home / host / "skills"
                    self.assertFalse((root / "old").exists(), host)
                    self.assertTrue((root / "foreign").is_dir(), host)
                    self.assertTrue((root / "malformed").is_dir(), host)
                    self.assertEqual((root / "new" / "SKILL.md").read_text(), "# Old\n")

    def test_skill_uninstall_removes_only_current_owned_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            home = root / "home"
            span_repo = root / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            source = span_repo / "skills" / "owned"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text("# Owned\n")
            skills = importlib.import_module("span.shell.install.skills")
            with self._home(home):
                for host in (".config/opencode", ".codex", ".claude"):
                    (home / host).mkdir(parents=True)
                deployed = self._deploy(span_repo)
                prior = {"host_registration": {"skills": deployed}}
                for host in (".config/opencode", ".codex", ".claude"):
                    target = home / host / "skills"
                    shutil.copytree(target / "owned", target / "foreign")
                self.assertEqual(install.remove_deployed_skills()["status"], "absent")
                changed = home / ".codex" / "skills" / "owned" / "SKILL.md"
                changed.write_text("owner change")
                with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                    skills.prepare_skill_removal(root / "data", prior)
                self.assertEqual(changed.read_text(), "owner change")
                changed.write_text("# Owned\n")
                plan = skills.prepare_skill_removal(root / "data", prior)
                report = install.remove_deployed_skills(plan=plan)
                self.assertEqual(report["status"], "removed")
                self.assertEqual(len(report["removed"]), 3)
                for host in (".config/opencode", ".codex", ".claude"):
                    target = home / host / "skills"
                    self.assertFalse((target / "owned").exists(), host)
                    self.assertTrue((target / "foreign").is_dir(), host)
                self.assertFalse(skills.prepare_skill_removal(root / "data", prior))

    def test_skill_collision_preflights_all_hosts_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            home = root / "home"
            span_repo = root / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            source = span_repo / "skills" / "span"
            source.mkdir(parents=True)
            (source / "SKILL.md").write_text("canonical")
            with self._home(home):
                (home / ".config" / "opencode").mkdir(parents=True)
                foreign = home / ".codex" / "skills" / "span"
                foreign.mkdir(parents=True)
                (foreign / "SKILL.md").write_text("foreign")
                with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                    self._deploy(span_repo)
                self.assertEqual((foreign / "SKILL.md").read_text(), "foreign")
                self.assertFalse((home / ".config" / "opencode" / "skills").exists())

    def test_skills_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            span_repo = pathlib.Path(tmp) / "span"
            (span_repo / "src" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span").mkdir(parents=True)
            (span_repo / "skills" / "span" / "SKILL.md").write_text("x")
            with self._home(home):
                (home / ".config" / "opencode" / "skills").mkdir(parents=True)
                self._deploy(span_repo, dry_run=True)
                self.assertFalse(
                    (home / ".config" / "opencode" / "skills" / "span").exists()
                )

    def test_skills_deploy_from_generated_assets_in_distribution_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            assets = pathlib.Path(tmp) / "_assets"
            sync_assets(assets)
            not_a_checkout = pathlib.Path(tmp) / "cwd"
            not_a_checkout.mkdir()
            with self._home(home):
                (home / ".config" / "opencode" / "skills").mkdir(parents=True)
                install_paths = importlib.import_module("span.shell.install.paths")
                with mock.patch.object(
                    install_paths, "bundled_assets_root", return_value=assets
                ):
                    deployed = self._deploy(not_a_checkout)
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
        path.write_text(json.dumps({"mcp": {"servers": {"span": entry}}}))
        return path

    def test_required_effect_acceptance_observes_configuration(self):
        from span.shell.install.verify import verify_integration_effects

        data = self.bin_dir.parent / "data"
        excluded = {"required": False}
        registration = {
            "codex": excluded,
            "claude": excluded,
            "opencode": excluded,
            "hooks": {
                "codex": excluded,
                "claude": excluded,
                "opencode_plugin": excluded,
            },
            "agents": {},
            "skills": {},
        }

        def observe(repos=()):
            return verify_integration_effects(
                registration, data, self.bin_dir, repos, venv_python=self.venv_python
            )

        observed = observe()
        self.assertTrue(observed["acceptance_ok"])
        self.assertEqual(observed["native_connection"], "not_observed")
        from span.shell.install import skills

        root = pathlib.Path(__file__).resolve().parents[2]
        target = self.bin_dir.parent
        self.assertFalse(observe((target,))["acceptance_ok"])
        plan = skills.prepare_agents_rules(root, (target,), frozenset(), {})
        effect = skills.deploy_agents_rules(root, (target,), plan=plan)[str(target)]
        entry = {**effect, "required": True}
        registration["agents"] = {str(target): entry}
        self.assertTrue(observe((target,))["acceptance_ok"])
        entry["path"] = str(root / "AGENTS.md")
        self.assertFalse(observe((target,))["acceptance_ok"])
        entry["path"] = effect["path"]
        entry["required"] = False
        self.assertFalse(observe((target,))["acceptance_ok"])
        from span.shell.install.paths import expected_span_command

        config = self._config(
            self.bin_dir.parent,
            expected_span_command(self.span_mcp, data, (), host="opencode"),
        )
        registration["opencode"] = {
            "required": True,
            "status": "merged",
            "config": str(config),
        }
        self.assertTrue(observe()["acceptance_ok"])
        before = config.read_bytes()
        config.write_text("{}")
        self.assertFalse(observe()["acceptance_ok"])
        self.assertEqual(config.read_text(), "{}")
        config.write_bytes(before)
        registration["opencode"]["status"] = "failed"
        self.assertFalse(observe()["acceptance_ok"])
        registration["opencode"] = excluded
        registration["hooks"]["codex"] = {"required": True, "status": "skipped"}
        self.assertFalse(observe()["acceptance_ok"])

    def test_matching_command_is_matched(self):
        expected = ["/bin/span-mcp", "--data-dir", "/d", "--repo", "/r"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected)
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "matched")

    def test_claude_inspection_reports_matched_mismatched_missing_and_unreadable(self):
        expected = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp) / "home"
            home.mkdir()
            config_path = home / ".claude.json"
            with mock.patch.object(os.path, "expanduser", _expanduser(home)):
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

    def test_claude_registration_uses_user_scope_stdio_command(self):
        hosts = importlib.import_module("span.shell.install.hosts")
        command = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            path = home / ".claude.json"

            def native(args, dry_run=False):
                path.write_text(
                    json.dumps(
                        {
                            "mcpServers": {
                                "span": {
                                    "type": "stdio",
                                    "command": command[0],
                                    "args": command[1:],
                                    "env": {},
                                }
                            }
                        }
                    )
                )

            with (
                mock.patch.object(os.path, "expanduser", _expanduser(home)),
                mock.patch.object(hosts.shutil, "which", return_value="/bin/claude"),
                mock.patch.object(hosts, "_run", side_effect=native) as run,
            ):
                result = install.register_claude(command)
                before = path.read_bytes()
                self.assertEqual(result["status"], "registered")
                run.assert_called_once_with(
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
                        *command,
                    ]
                )
                prior = {"host_registration": {"claude": result}}
                again = install.register_claude(command, prior=prior)
                self.assertEqual(again["status"], "converged")
                self.assertEqual(again["owned_digest"], result["owned_digest"])
                self.assertEqual(path.read_bytes(), before)
                unowned = install.register_claude(command)
                self.assertNotIn("owned_digest", unowned)
                with self.assertRaisesRegex(SystemExit, "ownership conflict"):
                    install.register_claude(["/other/span-mcp", "--data-dir", "/other"])
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(run.call_count, 1)

    def test_wrong_data_dir_is_mismatched(self):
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
        expected = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected, codemode=True)
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "mismatched")
        self.assertIn("Code Mode", result["reason"])

    def test_wrong_or_missing_repo_is_mismatched(self):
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
        expected = ["/bin/span-mcp", "--data-dir", "/d"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected, enabled=False)
            result = install.inspect_opencode_registration(str(path), expected)
        self.assertEqual(result["status"], "mismatched")
        self.assertIn("disabled", result["reason"])

    def test_missing_span_entry_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "opencode.json"
            path.write_text(json.dumps({"mcp": {}}))
            result = install.inspect_opencode_registration(str(path), ["/bin/span-mcp"])
        self.assertEqual(result["status"], "missing")

    def test_flat_entry_is_unrelated_to_current_registration(self):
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
        expected = install.expected_span_command(
            str(self.span_mcp), "/d", [], host="opencode"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = self._config(tmp, expected)
            before = path.read_bytes()
            with patch(
                "span.shell.install.verify.verify_installation",
                return_value={"repos": []},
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
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data_dir = root / "data"
            data_dir.mkdir()
            targets = (root / "repo", root / "sibling")
            for repo in targets:
                repo.mkdir()
            expected = install.expected_span_command(
                str(self.span_mcp), str(data_dir), targets, host="opencode"
            )
            config = self._config(tmp, expected)
            receipt = {
                "install_version": install.INSTALL_VERSION,
                "repos": list(map(str, targets)),
                "host_registration": {"opencode": {"config": str(config)}},
            }
            (data_dir / "install.json").write_text(json.dumps(receipt))
            other_cwd = root / "other-cwd"
            other_cwd.mkdir()
            with (
                contextlib.chdir(other_cwd),
                patch(
                    "span.shell.install.verify.verify_installation",
                    return_value={"repos": []},
                ) as verify_installation,
                patch(
                    "span.shell.install.verify.inspect_claude_registration"
                ) as inspect_claude,
            ):
                for selected in ((), targets[:1]):
                    report = install.doctor(
                        str(self.venv_python),
                        str(data_dir),
                        selected,
                        None,
                        bin_dir=self.bin_dir,
                    )
                    self.assertEqual(
                        report["opencode_registration"]["status"], "matched"
                    )
                    self.assertEqual(
                        verify_installation.call_args.args[2], selected or targets
                    )
                    self.assertEqual(
                        inspect_claude.call_args.args[0],
                        install.expected_span_command(
                            str(self.span_mcp), str(data_dir), targets
                        ),
                    )

    def test_doctor_does_not_inspect_unrecorded_global_mcp_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            config_home = root / "config" / "opencode"
            config_home.mkdir(parents=True)
            marker = config_home / "skills" / "foreign" / ".span-origin.json"
            marker.parent.mkdir(parents=True)
            marker.write_text("[]")
            (config_home / "opencode.json").write_text(
                json.dumps({"mcp": {"servers": {"span": {"type": "local"}}}})
            )
            data_dir = root / "data"
            data_dir.mkdir()
            with contextlib.chdir(root):
                with (
                    patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "config")}),
                    patch(
                        "span.shell.install.verify.verify_installation",
                        return_value={"repos": []},
                    ),
                ):
                    report = install.doctor(
                        str(self.venv_python),
                        str(data_dir),
                        [],
                        None,
                        bin_dir=self.bin_dir,
                    )
            self.assertEqual(marker.read_text(), "[]")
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

    def test_codex_configuration_inspection_does_not_query_connected_registry(self):
        expected = install.expected_span_command(
            str(self.span_mcp), "/d", [], host="codex"
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "config.toml"
            with (
                patch(
                    "span.shell.install.verify.verify_installation",
                    return_value={"repos": []},
                ),
                patch(
                    "span.shell.install.host_inspect.detect_hosts",
                    return_value={"codex": True},
                ),
                patch.dict(os.environ, {"CODEX_HOME": tmp}),
                patch.object(
                    subprocess, "run", side_effect=AssertionError("registry query")
                ),
            ):
                self.assertEqual(
                    install.inspect_codex_registration(expected)["status"], "missing"
                )
                path.write_text(
                    "[mcp_servers.span]\ncommand = "
                    + json.dumps(expected[0])
                    + "\nargs = "
                    + json.dumps(expected[1:])
                    + "\n"
                )
                before = path.read_bytes()
                report = install.doctor(
                    str(self.venv_python), "/d", [], None, bin_dir=self.bin_dir
                )
                self.assertEqual(report["codex_registration"]["status"], "matched")
                self.assertEqual(path.read_bytes(), before)
                path.write_text("[mcp_servers.span]\ncommand = ")
                self.assertEqual(
                    install.inspect_codex_registration(expected)["status"],
                    "unreadable",
                )

    def test_codex_absent_reports_skipped(self):
        with (
            patch(
                "span.shell.install.verify.verify_installation",
                return_value={"repos": []},
            ),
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
        uninstall_module = importlib.import_module("span.shell.install.uninstall")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            data_dir = root / "data"
            data_dir.mkdir()
            mcp_config = root / "mcp-opencode.json"
            command = ["/old/span-mcp", "--data-dir", str(data_dir)]
            span_entry = {"type": "local", "command": command, "codemode": False}
            servers = {"span": span_entry, "foreign": {"type": "local"}}
            mcp_config.write_text(
                json.dumps({"theme": "dark", "mcp": {"servers": servers}})
            )
            plugin_config = root / "plugin-opencode.json"
            plugin_dir = root / "opencode-plugin"
            source = root / "source.js"
            source.write_text('export default { id: "span-hooks" }\n')
            plugin_config.write_text(json.dumps({"plugins": ["/foreign/plugin"]}))
            effect = install.deploy_opencode_plugin(
                source, plugin_dir, plugin_config, "/bin/span-hooks", data_dir
            )
            hosts = {
                "opencode": {"config": str(mcp_config), "owned_command": command},
                "hooks": {"opencode_plugin": {**effect, "scope": "global"}},
            }
            receipt_path = data_dir / "install.json"
            base = {
                "install_version": install.INSTALL_VERSION,
                "repos": [],
                "structural_indexer": {"retained": True},
            }
            receipt_path.write_text(json.dumps({**base, "host_registration": hosts}))
            guidance = root / "repo" / "AGENTS.md"
            guidance.mkdir(parents=True)
            before = {
                p: p.read_bytes() for p in (mcp_config, plugin_config, receipt_path)
            }
            with self.assertRaisesRegex(SystemExit, "guidance ownership conflict"):
                install.uninstall(str(data_dir), [guidance.parent], None)
            self.assertEqual({p: p.read_bytes() for p in before}, before)
            self.assertTrue(plugin_dir.is_dir())
            self.assertTrue(guidance.is_dir())
            guidance.rmdir()
            with contextlib.chdir(data_dir):
                with (
                    mock.patch.object(
                        uninstall_module, "remove_opencode_plugin", side_effect=OSError
                    ),
                    self.assertRaises(OSError),
                ):
                    install.uninstall(str(data_dir), [], None)
                self.assertEqual(receipt_path.read_bytes(), before[receipt_path])
                self.assertTrue(plugin_dir.is_dir())
                report = install.uninstall(str(data_dir), [], None)
                self.assertEqual(report["opencode"]["status"], "absent")
                self.assertEqual(report["opencode_plugin"]["status"], "removed")
                mcp = json.loads(mcp_config.read_text())
                self.assertNotIn("span", mcp["mcp"]["servers"])
                self.assertIn("foreign", mcp["mcp"]["servers"])
                self.assertEqual(
                    json.loads(plugin_config.read_text())["plugins"],
                    ["/foreign/plugin"],
                )
                self.assertFalse(plugin_dir.exists())
                plugin_selection = {"scope": "global", "config": str(plugin_config)}
                selection = {
                    "opencode": {"config": str(mcp_config)},
                    "hooks": {"opencode_plugin": plugin_selection},
                }
                self.assertEqual(
                    json.loads(receipt_path.read_text()),
                    {**base, "host_registration": selection},
                )
                # Exact bytes may be recreated independently after verified removal.
                mcp_config.write_bytes(before[mcp_config])
                install.deploy_opencode_plugin(
                    source, plugin_dir, plugin_config, "/bin/span-hooks", data_dir
                )
                retained = {p: p.read_bytes() for p in before}
                report = install.uninstall(str(data_dir), [], None)
                self.assertEqual(report["opencode"]["status"], "preserved")
                self.assertEqual(report["opencode_plugin"]["status"], "preserved")
                self.assertEqual({p: p.read_bytes() for p in retained}, retained)
                self.assertTrue(plugin_dir.is_dir())

    def test_uninstall_preserves_required_custody(self):
        from span.shell.install import governed
        from span.shell.install.receipt import PENDING_EFFECTS

        with tempfile.TemporaryDirectory() as tmp:
            data = pathlib.Path(tmp)
            receipt = data / "install.json"
            base = {
                "install_version": install.INSTALL_VERSION,
                "repos": [],
                "host_registration": {},
            }
            for key in (
                governed.PENDING,
                PENDING_EFFECTS,
                governed.ACCEPTED,
                "structural_indexer",
            ):
                with self.subTest(key=key):
                    receipt.write_text(json.dumps({**base, key: {"retained": True}}))
                    original = receipt.read_bytes()
                    if key in (governed.PENDING, PENDING_EFFECTS):
                        with self.assertRaisesRegex(SystemExit, "Incomplete"):
                            install.uninstall(str(data), [], None)
                    else:
                        for _ in range(2):
                            report = install.uninstall(str(data), [], None)
                            self.assertEqual(report["receipt"]["status"], "preserved")
                    self.assertEqual(receipt.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
