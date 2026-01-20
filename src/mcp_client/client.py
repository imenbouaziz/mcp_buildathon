
# src/mcp_client/client.py
import os
import json
from typing import Callable, Optional, Dict, Any

import httpx

from mcp.client.streamable_http import streamablehttp_client
from strands.tools.mcp.mcp_client import MCPClient

# Local fallback client for development
from .local_client import LocalMCPClient


# Valeur d'exemple (peut être surchargée via MCP_CLIENT_ENDPOINT)
DEFAULT_MCP_ENDPOINT = os.environ.get("MCP_CLIENT_ENDPOINT", "https://mcp.exa.ai/mcp")


def _make_insecure_httpx_factory() -> Callable:
    """
    Fabrique un httpx.AsyncClient qui suit les redirections
    et désactive la vérification TLS (à utiliser uniquement en DEV).
    """
    def factory(
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[httpx.Timeout] = None,
        auth: Optional[httpx.Auth] = None,
    ):
        kwargs: Dict[str, Any] = {"follow_redirects": True, "verify": False}

        if timeout is None:
            # Timeout global 30s, lecture étendue (5 min)
            kwargs["timeout"] = httpx.Timeout(30.0, read=60.0 * 5)
        else:
            kwargs["timeout"] = timeout

        if headers is not None:
            kwargs["headers"] = headers

        if auth is not None:
            kwargs["auth"] = auth

        return httpx.AsyncClient(**kwargs)

    return factory


def _get_headers_from_env() -> Dict[str, str]:
    """
    Récupère des headers optionnels depuis l'environnement:
      - MCP_TOKEN           -> Authorization: Bearer <token>
      - MCP_CLIENT_HEADERS  -> JSON dict (e.g. {"X-Custom":"foo"})
    """
    headers: Dict[str, str] = {}

    token = os.environ.get("MCP_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    raw = os.environ.get("MCP_CLIENT_HEADERS")
    if raw:
        try:
            extra = json.loads(raw)
            if isinstance(extra, dict):
                headers.update({str(k): str(v) for k, v in extra.items()})
        except json.JSONDecodeError:
            # Ignore si invalide
            pass

    return headers


def get_streamable_http_mcp_client() -> MCPClient:
    """
    Retourne un MCPClient compatible Strands, connecté à un endpoint MCP HTTP streamable.

    Variables d'environnement supportées:
      - MCP_CLIENT_ENDPOINT  : URL du gateway MCP (ex: https://host/mcp)
      - MCP_CLIENT_INSECURE  : "1" pour désactiver la vérification TLS (DEV seulement)
      - MCP_TOKEN            : bearer token (Authorization)
      - MCP_CLIENT_HEADERS   : JSON dict additionnel de headers

    Exemple:
      export MCP_CLIENT_ENDPOINT="http://localhost:5173/mcp"
      export MCP_CLIENT_INSECURE=1
      export MCP_TOKEN="<your-token>"
      export MCP_CLIENT_HEADERS='{"X-Env":"dev"}'
    """
    endpoint = os.environ.get("MCP_CLIENT_ENDPOINT", DEFAULT_MCP_ENDPOINT)
    insecure = os.environ.get("MCP_CLIENT_INSECURE")

    # Dev: force local in-process client instead of network gateway
    if os.environ.get("MCP_USE_LOCAL"):
        # Return a lightweight LocalMCPClient wrapped to match usage of `with client as c`.
        # The calling code expects an object with `list_tools_sync()`.
        return LocalMCPClient()

    headers = _get_headers_from_env()

    if insecure:
        # En DEV derrière proxy / self-signed cert
        return MCPClient(lambda: streamablehttp_client(
            endpoint,
            httpx_client_factory=_make_insecure_httpx_factory(),
            headers=headers if headers else None,
        ))

    # Mode secure par défaut
    return MCPClient(lambda: streamablehttp_client(
        endpoint,
        headers=headers if headers else None,
    ))
