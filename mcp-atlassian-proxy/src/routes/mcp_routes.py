from flask import Blueprint, request, jsonify, current_app, Response, stream_with_context
import requests
import os
from atlassian_oauth import get_tokens


from mcp_client import (
    initialize_mcp_session,
    get_mcp_session_id,
    MCP_BASE_URL,
    _parse_mcp_response,
)

mcp_bp = Blueprint("mcp", __name__)


def _get_user_id(req: request) -> str:
    return req.headers.get("X-User-Id", "user123")

@mcp_bp.route("/mcp/session", methods=["GET"])
def mcp_session():
    user_id = _get_user_id(request)

    tokens = get_tokens(user_id)
    if not tokens:
        return jsonify({"authenticated": False, "reason": "no_atlassian_tokens"}), 401

    try:
        session_id, init_body = initialize_mcp_session(user_id)
        return jsonify(
            {
                "authenticated": True,
                "sessionId": session_id,
                "init": init_body,
            }
        )
    except Exception as e:
        current_app.logger.exception("Failed to initialize MCP session")
        return (
            jsonify(
                {
                    "authenticated": False,
                    "error": "mcp_initialize_failed",
                    "details": str(e),
                }
            ),
            500,
        )


@mcp_bp.get("/healthz")
def health():
    return "OK", 200


MCP_BASE_URL = f"http://{os.getenv('MCP_ATLASSIAN_HOST','mcp-atlassian')}:{os.getenv('MCP_ATLASSIAN_PORT','8000')}"


@mcp_bp.route("/mcp/forward", methods=["POST"])
def forward_mcp():
    user_id = _get_user_id(request)
    payload = request.get_json(force=True)

    # 1) tokens Atlassian user
    session = get_tokens(user_id)
    if not session:
        return (
            jsonify(
                {
                    "error": "no_atlassian_session",
                    "message": "User has no Atlassian tokens stored, run OAuth flow first.",
                }
            ),
            401,
        )

    access_token = session.get("access_token")
    cloud_id = session.get("cloud_id")
    if not access_token or not cloud_id:
        return (
            jsonify(
                {
                    "error": "invalid_atlassian_session",
                    "message": "Missing access_token or cloud_id for user.",
                }
            ),
            401,
        )

    # 2) session MCP pour cet user
    session_id = get_mcp_session_id(user_id)
    if not session_id:
        try:
            session_id, _ = initialize_mcp_session(user_id)
        except Exception as e:
            current_app.logger.exception("Failed to initialize MCP session in forward")
            return (
                jsonify(
                    {
                        "error": "mcp_initialize_failed",
                        "message": "Could not initialize MCP session",
                        "details": str(e),
                    }
                ),
                500,
            )

    # 3) headers MCP streamable-http + BYOT user
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "Authorization": f"Bearer {access_token}",
        "X-Atlassian-Cloud-Id": cloud_id,
        "Mcp-Session-Id": session_id,
    }

    try:
        upstream = requests.post(
            f"{MCP_BASE_URL}/mcp/",
            json=payload,
            headers=headers,
            timeout=30,
            stream=True,
        )

        ctype = upstream.headers.get("Content-Type", "")

        # Si le MCP répond en SSE, on proxy tel quel
        if "text/event-stream" in ctype:
            def generate():
                # on streame brut, sans interpréter le contenu
                for chunk in upstream.iter_content(chunk_size=8192):
                    if chunk:
                        yield chunk

            # Ne pas recopier les hop-by-hop headers
            excluded = {"content-encoding", "content-length", "transfer-encoding", "connection"}
            headers = [
                (name, value)
                for name, value in upstream.headers.items()
                if name.lower() not in excluded
            ]

            return Response(
                stream_with_context(generate()),
                status=upstream.status_code,
                headers=headers,
                mimetype=ctype,              # 'text/event-stream'
                direct_passthrough=True,
            )

        # Sinon (application/json classique) on garde ton comportement actuel
        body = _parse_mcp_response(upstream)
        return jsonify(body), upstream.status_code

    except Exception as e:
        current_app.logger.exception("Error talking to mcp-atlassian")
        return jsonify({"error": "mcp_call_failed", "details": str(e)}), 502