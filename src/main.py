
# src/main.py
import os
import sys
from pathlib import Path

# Assure que le dossier local `src` est dans sys.path pour importer les packages locaux
sys.path.insert(0, str(Path(__file__).resolve().parent))

from strands import Agent, tool
from strands_tools.code_interpreter import AgentCoreCodeInterpreter
from bedrock_agentcore.runtime import BedrockAgentCoreApp

# Notre fabrique de client MCP (local)
from mcp_client.client import get_streamable_http_mcp_client

# Charge ton modèle (implémentation locale)
from model.load import load_model


# --- Environnement AWS/Bedrock ---
os.environ.setdefault("AWS_PROFILE", "Imene")
os.environ.setdefault("AWS_REGION", "eu-west-3")

app = BedrockAgentCoreApp()
log = app.logger

REGION = os.getenv("AWS_REGION", "eu-west-3")

# Import AgentCore Gateway as Streamable HTTP MCP Client
mcp_client = get_streamable_http_mcp_client()


# --- Exemple de tool simple ---
@tool
def add_numbers(a: int, b: int) -> int:
    """Retourne la somme de deux nombres"""
    return a + b


@app.entrypoint
async def invoke(payload, context):
    """
    Entrypoint asynchrone déclenché par l'environnement AgentCore.
    Attend un `payload` avec au moins: {"prompt": "..."}.
    """
    session_id = getattr(context, "session_id", "default")

    # Crée l'interpréteur de code Bedrock AgentCore
    code_interpreter = AgentCoreCodeInterpreter(
        region=REGION,
        session_name=session_id,
        auto_create=True,       # auto-crée la session si elle n'existe pas
        persist_sessions=True   # persiste les sessions
    )

    # Connecte le client MCP et récupère les tools exposés par le serveur MCP
    with mcp_client as client:
        try:
            tools = client.list_tools_sync()
            log.info(f"[MCP] Tools découverts: {tools}")
        except Exception as e:
            log.warning(f"[MCP] Échec list_tools_sync(): {type(e).__name__} - {e}")
            tools = []

        # Crée l'agent Strands en agrégeant:
        # - ton modèle
        # - un system prompt
        # - des tools locaux (code interpreter + add_numbers)
        # - des tools du serveur MCP
        agent = Agent(
            model=load_model(),
            system_prompt=(
                "You are a helpful assistant with code execution capabilities. "
                "Use tools when appropriate."
            ),
            tools=[code_interpreter.code_interpreter, add_numbers] + tools
        )

        # Récupère le prompt
        prompt = (payload or {}).get("prompt") or "Hello, what can you do?"

        # Lance le stream asynchrone
        stream = agent.stream_async(prompt)

        # Stream des events vers l'appelant
        async for event in stream:
            # Cas 1: une partie texte directement
            if isinstance(event, dict) and "data" in event and isinstance(event["data"], str):
                yield event["data"]
                continue

            # Cas 2: toolUse / autres événements (exemple, logs)
            if isinstance(event, dict) and "toolUse" in event:
                # Tu peux enrichir ici si tu veux remonter des infos outils
                log.debug(f"[Agent] toolUse: {event['toolUse']}")

            # Cas 3: fin, résultat structuré
            if isinstance(event, dict) and "result" in event:
                try:
                    formatted = format_response(event["result"])
                    yield formatted
                except Exception as e:
                    log.warning(f"[Agent] format_response error: {type(e).__name__}: {e}")
                    yield f"## Result\n{str(event['result'])}"


def format_response(result) -> str:
    """
    Extrait le code exécuté (si présent dans les métriques) et formate
    la réponse finale. La structure exacte dépend du framework Strands/AgentCore.
    """
    parts: list[str] = []

    # Essaye d'extraire du code exécuté via l'interpréteur
    try:
        metrics = getattr(result, "metrics", None)
        if metrics and hasattr(metrics, "tool_metrics"):
            tool_metrics = metrics.tool_metrics.get("code_interpreter")
            if tool_metrics and hasattr(tool_metrics, "tool"):
                tool_input = tool_metrics.tool.get("input", {})
                ci_in = tool_input.get("code_interpreter_input", {})
                action = ci_in.get("action", {})
                code = action.get("code")
                language = action.get("language", "python")
                if code:
                    parts.append(f"## Executed Code:\n```{language}\n{code}\n```\n---\n")
    except Exception:
        # Pas de code exécuté disponible dans la structure
        pass

    # Ajoute la réponse brute du LLM / agent
    parts.append(f"## 📊 Result:\n{str(result)}")
    return "\n".join(parts)


if __name__ == "__main__":
    # Démarre le runtime BedrockAgentCoreApp (local dev)
    log.info(f"Starting BedrockAgentCoreApp in region {REGION}")
    app.run()
