from __future__ import annotations
from contextlib import AbstractContextManager
from typing import Any, Iterable


class LocalMCPClient(AbstractContextManager):
    """A tiny local MCP-like client for development.

    Usage:
        with LocalMCPClient() as client:
            tools = client.list_tools_sync()

    This client provides a minimal `list_tools_sync()` method that returns
    an empty list by default. You can attach `client.tools` before entering
    to inject test tools (callable objects) into your agent.
    """

    def __init__(self, tools: Iterable[Any] | None = None) -> None:
        self.tools = list(tools or [])

    def __enter__(self) -> "LocalMCPClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    # API expected by the codebase
    def list_tools_sync(self) -> list[Any]:
        """Return a list of tools compatible with the Agent.

        By default this returns the `tools` passed to the constructor.
        Use `client.tools.append(my_tool)` to add runtime tools.
        """
        return list(self.tools)
