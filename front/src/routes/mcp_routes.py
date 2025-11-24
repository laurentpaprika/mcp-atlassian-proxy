from flask import Blueprint, jsonify, request, current_app
import requests
import json

from config import Config

mcp_bp = Blueprint("mcp", __name__)


def get_user_id():
    # Même logique que dans ui_routes
    from config import Config as C
    return request.cookies.get("user_id") or C.DEFAULT_USER_ID


@mcp_bp.route("/api/mcp/session", methods=["GET"])
def api_mcp_session():
    """
    API utilisée par le front pour initialiser une session MCP.
    """
    user_id = get_user_id()

    try:
        resp = requests.get(
            f"{Config.PROXY_BASE_URL}/mcp/session",
            headers={"X-User-Id": user_id},
            timeout=5,
        )
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        current_app.logger.exception("Error talking to MCP proxy")
        return jsonify({"error": "proxy_unreachable", "details": str(e)}), 502


@mcp_bp.route("/api/mcp/forward", methods=["POST"])
def api_mcp_forward():
    """
    API pour forwarder un message MCP (ou pseudo-message) au proxy.
    """
    user_id = get_user_id()
    payload = request.json or {}

    try:
        resp = requests.post(
            f"{Config.PROXY_BASE_URL}/mcp/forward",
            headers={"X-User-Id": user_id},
            json=payload,
            timeout=10,
            stream=True,
        )
        ctype = resp.headers.get("Content-Type", "")

        if "application/json" in ctype:
            return jsonify(resp.json()), resp.status_code

        
        if "text/event-stream" in ctype:
            texts: list[str] = []

            # On lit le flux SSE ligne par ligne
            for line in resp.iter_lines(decode_unicode=True):
                if not line:  # lignes vides entre les events
                    continue

                # On ne s'intéresse qu'aux lignes data:
                if not line.startswith("data:"):
                    continue

                data_str = line[len("data:"):].strip()

                # Tentative de parse JSON
                try:
                    msg = json.loads(data_str)
                except json.JSONDecodeError:
                    # Si ce n'est pas du JSON (ou si MCP envoie un truc bizarre),
                    # on ajoute brut pour ne rien perdre.
                    texts.append(data_str)
                    continue

                # --- Cas 1 : réponse "classique" MCP (result.content) ---
                result = msg.get("result")
                if result:
                    content = result.get("content")
                    if isinstance(content, list):
                        for item in content:
                            if isinstance(item, dict) and item.get("type") == "text":
                                t = item.get("text")
                                if isinstance(t, str):
                                    texts.append(t)

                # --- Cas 2 : flux incrémental (delta), suivant le spec MCP ---
                params = msg.get("params") or {}
                delta = params.get("delta")
                if isinstance(delta, dict):
                    d_content = delta.get("content")
                    if isinstance(d_content, list):
                        for item in d_content:
                            if isinstance(item, dict) and item.get("type") == "text":
                                t = item.get("text")
                                if isinstance(t, str):
                                    texts.append(t)

            full_text = "".join(texts)
            return jsonify({"text": full_text}), resp.status_code

        
    except Exception as e:
        current_app.logger.exception("Error forwarding MCP message")
        return jsonify({"error": "proxy_unreachable", "details": str(e)}), 502
