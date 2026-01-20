
# test_mcp_client.py
import os
import traceback

# Assure un bundle certs correct (utile en environnement d'entreprise)
try:
    import certifi
    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except Exception:
    pass

from src.mcp_client.client import get_streamable_http_mcp_client


def main():
    # Affiche l'endpoint MCP utilisé
    endpoint = os.environ.get("MCP_CLIENT_ENDPOINT", "<unset>")
    print(f"[TEST] MCP_CLIENT_ENDPOINT={endpoint}")
    print(f"[TEST] MCP_CLIENT_INSECURE={os.environ.get('MCP_CLIENT_INSECURE', '0')}")
    print(f"[TEST] MCP_TOKEN is {'set' if os.environ.get('MCP_TOKEN') else 'unset'}")

    try:
        with get_streamable_http_mcp_client() as client:
            tools = client.list_tools_sync()
            print("TOOLS:", tools)
    except Exception as e:
        print("EXCEPTION:", type(e).__name__)
        traceback.print_exc()


if __name__ == "__main__":
    main()
