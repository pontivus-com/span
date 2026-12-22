"""MCP server runtime (stdio transport only).

Wires the thin lifecycle adapter to the selected MCP SDK. All semantic
ingress/egress lives in the adapter: canonical contracts in, canonical JSON
out. This module transports tool specs, arguments and results, and registers
repository identity at startup.

The low-level request handlers are used so client arguments reach the one
strict ingress parse unmodified: no second semantic model, no coercion layer,
no fallback parsing.
"""

from __future__ import annotations

import argparse as _argparse
import asyncio as _asyncio
import contextlib as _contextlib
import dataclasses as _dataclasses
import pathlib as _pathlib
import threading as _threading
from concurrent.futures import ThreadPoolExecutor as _ThreadPoolExecutor
from dataclasses import dataclass as _dataclass

from span.core import model as m
from span.service.cancellation import cancellation_scope, checkpoint
from span.shell.installation_runtime import (
    InstallationRuntime,
    open_installation_runtime,
)
from span.shell.mcp import (
    TOOL_DESCRIPTIONS,
    TOOL_NAMES,
    TOOL_OUTPUT_SCHEMAS,
    TOOL_SCHEMAS,
    McpAdapter,
    ServiceContext,
)
from span.service.bounds import DEFAULT_SERVICE_BOUNDS_POLICY as _DEFAULT_BOUNDS
from span.shell.mcp.models import ToolResult
from span.shell.repository_identity import repository_id_from_config

__all__ = [
    "ServerConfig",
    "open_repository_context",
    "handle_list_tools",
    "handle_call_tool",
    "build_server",
    "main",
]


@_dataclass(frozen=True)
class ServerConfig:
    """Server runtime configuration (transport-owned, never semantic)."""

    data_dir: _pathlib.Path
    response_budget_bytes: int | None = None


def _policy(config: ServerConfig) -> m.ServiceBoundsPolicy:
    """The installed per-host response budget, or the measured default."""
    if config.response_budget_bytes is None:
        return _DEFAULT_BOUNDS
    return _dataclasses.replace(
        _DEFAULT_BOUNDS,
        max_response_bytes=config.response_budget_bytes,
    )


def open_repository_context(
    config: ServerConfig,
    repository_locator: str,
    *,
    installation: InstallationRuntime,
) -> tuple[str, ServiceContext]:
    """Open one repository through the already-bound installation runtime."""
    repository_id = repository_id_from_config(repository_locator)
    return repository_id, installation.context_for_locator(repository_locator)


#: Repository-scoped tools: their descriptions carry registered canonical IDs
#: at list time so agents discover identity before the first scoped call.
_REPO_SCOPED_TOOLS = frozenset({"ask", "record", "reconsider"})


def handle_list_tools(adapter: McpAdapter) -> list[dict]:
    """Tool specs verbatim from the adapter (one source of truth)."""
    registered = list(adapter.registered_repository_ids())
    if registered:
        scope_note = " Registered repositories: " + ", ".join(registered) + "."
    else:
        scope_note = " No repositories registered yet; run the installer to bind one."
    specs = []
    for name in TOOL_NAMES:
        description = TOOL_DESCRIPTIONS[name]
        if name in _REPO_SCOPED_TOOLS:
            description += scope_note
        specs.append(
            {
                "name": name,
                "description": description,
                "inputSchema": TOOL_SCHEMAS[name],
                "outputSchema": TOOL_OUTPUT_SCHEMAS[name],
            }
        )
    return specs


def handle_call_tool(
    adapter: McpAdapter, name: str, arguments: dict
) -> tuple[str, bool]:
    """Invoke one tool; returns (content JSON, is_error)."""
    result = adapter.dispatch(name, arguments or {})
    return result.content, result.is_error


def build_server(adapter: McpAdapter, worker: _ThreadPoolExecutor):
    """Construct the SDK server with Span's two handlers."""
    from anyio import CancelScope
    from mcp.server import Server
    from mcp.server.context import ServerRequestContext
    import mcp.types as _types

    try:
        from span import __version__ as _pkg_version
    except Exception:
        _pkg_version = "unknown"
    try:
        server: Server = Server("span", version=str(_pkg_version))
    except TypeError:  # older SDK without version kwarg
        server = Server("span")

    specs = handle_list_tools(adapter)
    admission = _asyncio.Lock()

    async def _list_tools(
        _request: ServerRequestContext[object, object],
        _params: _types.PaginatedRequestParams,
    ) -> _types.ListToolsResult:
        return _types.ListToolsResult(
            tools=[
                _types.Tool(
                    name=spec["name"],
                    description=spec["description"],
                    input_schema=spec["inputSchema"],
                    output_schema=spec["outputSchema"],
                )
                for spec in specs
            ]
        )

    async def _call_tool(
        _request: ServerRequestContext[object, object],
        params: _types.CallToolRequestParams,
    ) -> _types.CallToolResult:
        # Keep waiters cancellable on the loop, outside the executor queue.
        async with admission:
            cancelled = _threading.Event()

            def dispatch() -> ToolResult:
                with cancellation_scope(cancelled.is_set):
                    checkpoint()
                    return adapter.dispatch(params.name, params.arguments or {})

            result = _asyncio.get_running_loop().run_in_executor(worker, dispatch)
            try:
                tool_result = await _asyncio.shield(result)
            except _asyncio.CancelledError:
                cancelled.set()
                # MCP uses level cancellation. Drain before admitting a successor.
                with CancelScope(shield=True):
                    await result
                raise
        return _types.CallToolResult(
            content=[_types.TextContent(type="text", text=tool_result.content)],
            structured_content=tool_result.structured_content,
            is_error=tool_result.is_error,
        )

    server.add_request_handler("tools/list", _types.PaginatedRequestParams, _list_tools)
    server.add_request_handler("tools/call", _types.CallToolRequestParams, _call_tool)
    return server


def _parse_args(argv: list[str] | None = None) -> _argparse.Namespace:
    parser = _argparse.ArgumentParser(
        prog="span-mcp",
        description=(
            "Span maintained-understanding MCP server (stdio transport). "
            "Repositories are registered explicitly at startup; per-request "
            "work never initializes, migrates, or rebuilds a store."
        ),
    )
    parser.add_argument(
        "--data-dir",
        required=True,
        help="Directory for provisioned repository lifecycle stores and installation state.",
    )
    parser.add_argument(
        "--response-budget-bytes",
        type=int,
        default=None,
        help=(
            "Per-host response budget in delivered wire bytes (the installer "
            "sets the measured value for the host being registered)."
        ),
    )
    parser.add_argument(
        "--repo",
        action="append",
        default=[],
        metavar="REPO_PATH",
        help=(
            "Register a repository at startup (repeatable; e.g. "
            "--repo /path/to/repo). Plain repository root."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Server entry point (`span-mcp` console script, stdio)."""
    args = _parse_args(argv)
    config = ServerConfig(
        data_dir=_pathlib.Path(args.data_dir),
        response_budget_bytes=args.response_budget_bytes,
    )
    policy = _policy(config)
    adapter = McpAdapter(policy=policy)
    # Startup registration is transport-only: it advertises canonical
    # identity before serving MCP and performs no provider build, store open,
    # or target work. Provisioning remains explicit.
    for repository_locator in args.repo:
        repository_id = repository_id_from_config(repository_locator)
        adapter.register_repository_locator(repository_id, repository_locator)

    def registered_locator(repository_id: str) -> str:
        try:
            return adapter.repository_locators[repository_id]
        except KeyError as exc:
            raise ValueError(
                f"unknown registered repository: {repository_id!r}"
            ) from exc

    def bind(stack: _contextlib.ExitStack) -> None:
        installation = stack.enter_context(
            open_installation_runtime(
                config.data_dir,
                repository_locator=registered_locator,
                registered_repository_ids=adapter.registered_repository_ids,
                policy=policy,
            )
        )
        adapter.context_loader = installation.context_for_locator
        adapter.functional_pyramid = installation.functional_pyramid
        adapter.addressing = installation.addressing
        adapter.addressed_operation = installation.addressed_operation
        adapter.resume_accepted = installation.resume_accepted

    # SQLite connections, including lazy repository stores, have one owner.
    with _ThreadPoolExecutor(max_workers=1) as worker:
        stack = _contextlib.ExitStack()
        try:
            worker.submit(bind, stack).result()
            _asyncio.run(_serve(adapter, worker))
        finally:
            worker.submit(stack.close).result()


async def _serve(adapter: McpAdapter, worker: _ThreadPoolExecutor) -> None:
    from mcp.server.stdio import stdio_server

    server = build_server(adapter, worker)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


if __name__ == "__main__":
    main()
