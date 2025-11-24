# mcp-atlassian-proxy/src/mcp_client.py
import os
import json
import requests
from redis_client import client
from atlassian_oauth import get_tokens
from flask import current_app

MCP_ATLASSIAN_HOST = os.getenv("MCP_ATLASSIAN_HOST", "mcp-atlassian")
MCP_ATLASSIAN_PORT = os.getenv("MCP_ATLASSIAN_PORT", "8000")
MCP_BASE_URL = f"http://{MCP_ATLASSIAN_HOST}:{MCP_ATLASSIAN_PORT}"


def _mcp_session_key(user_id: str) -> str:
    return f"mcp_session:{user_id}"


def get_mcp_session_id(user_id: str) -> str | None:
    return client.get(_mcp_session_key(user_id))


def set_mcp_session_id(user_id: str, session_id: str, ttl: int = 3600) -> None:
    client.setex(_mcp_session_key(user_id), ttl, session_id)


def _parse_mcp_response(resp: requests.Response):
    """
    Gère les deux cas :
    - Content-Type: application/json
    - Content-Type: text/event-stream (SSE MCP)
    Retourne un dict Python (message MCP).
    """
    ctype = resp.headers.get("Content-Type", "")
    
    if "application/json" in ctype:
        return resp.json()

    else:
        # S'assurer qu'on a du texte décodé correctement
        resp.encoding = resp.encoding or "utf-8"
        raw = resp.text

        last_data_line = None
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                # On enlève le préfixe 'data:' + éventuel espace
                content = line[len("data:"):].lstrip()
                last_data_line = content

        if not last_data_line:
            current_app.logger.error("Aucune ligne 'data:' trouvée dans la réponse MCP: %r", raw)
            raise ValueError("No 'data:' line found in MCP response")

        current_app.logger.debug("Dernière ligne data MCP (brute) : %r", last_data_line)

        try:
            parsed = json.loads(last_data_line)
        except json.JSONDecodeError as e:
            current_app.logger.error(
                "Impossible de parser la dernière ligne data MCP comme JSON: %r, erreur: %s",
                last_data_line,
                e,
            )
            raise

        return parsed
        


def initialize_mcp_session(user_id: str):
    """
    Fait un 'initialize' MCP pour l'utilisateur et stocke le sessionId.
    Retourne (session_id, init_result_json).
    """
    session = get_tokens(user_id)
    if not session:
        raise RuntimeError("No Atlassian tokens for user")

    access_token = session.get("access_token")
    cloud_id = session.get("cloud_id")
    if not access_token or not cloud_id:
        raise RuntimeError("Missing access_token or cloud_id for user")

    headers = {
        "Content-Type": "application/json",
        # Obligatoire pour streamable-http : accepter JSON + SSE
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {access_token}",
        "X-Atlassian-Cloud-Id": cloud_id,
    }

    payload = {
        "jsonrpc": "2.0",
        "id": 0,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",  # OK d'être >= à celui renvoyé
            "capabilities": {},
            "clientInfo": {
                "name": "mcp-atlassian-proxy",
                "version": "0.1.0",
            },
        },
    }

    resp = requests.post(
        f"{MCP_BASE_URL}/mcp/",
        json=payload,
        headers=headers,
        timeout=30,
        stream=True,  # important pour iter_lines()
    )
    resp.raise_for_status()

    body = _parse_mcp_response(resp)

    # Le sessionId est renvoyé dans un header et parfois aussi dans le body
    session_id = (
        resp.headers.get("Mcp-Session-Id")
        or resp.headers.get("mcp-session-id")
        or body.get("result", {}).get("sessionId")
        or body.get("sessionId")
    )

    if not session_id:
        raise RuntimeError("No MCP session ID returned by server")
    
    notif_payload = {
        "jsonrpc": "2.0",
        "method": "notifications/initialized",
    }

    notif_headers = headers
    notif_headers["Mcp-Session-Id"] = session_id

    notif_resp = requests.post(
        f"{MCP_BASE_URL}/mcp/",
        json=notif_payload,
        headers=notif_headers,
        timeout=30,
        stream=True,
    )
    notif_resp.raise_for_status()
    #_ = _parse_mcp_response(notif_resp)


    set_mcp_session_id(user_id, session_id)

    return session_id, body