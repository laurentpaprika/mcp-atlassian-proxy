from flask import Blueprint, render_template, redirect, url_for, current_app, request
import requests

from config import Config

ui_bp = Blueprint("ui", __name__)


def get_user_id():
    """
    Pour l'instant on se contente d'un user-id statique.
    Plus tard: dériver de la session ou d'un token.
    """
    user_id = request.cookies.get("user_id") or Config.DEFAULT_USER_ID
    return user_id


@ui_bp.route("/")
def index():
    user_id = get_user_id()

    # On interroge le proxy pour savoir si l'utilisateur est authentifié Atlassian
    try:
        resp = requests.get(
            f"{Config.PROXY_BASE_URL}/auth/status",
            headers={"X-User-Id": user_id},
            timeout=3,
        )
        if resp.status_code == 200:
            data = resp.json()
        else:
            data = {"authenticated": False}
    except Exception:
        data = {"authenticated": False, "error": "proxy_unreachable"}

    return render_template("index.html", auth=data, user_id=user_id)


@ui_bp.route("/connect")
def connect():
    return redirect(f"{Config.PROXY_PUBLIC_BASE_URL}/oauth/atlassian/start")


@ui_bp.route("/connected")
def connected():
    """
    Page de confirmation après le flux OAuth.
    (À condition que le proxy te redirige vers FRONT_URL/connected.)
    """
    return render_template("connected.html")


@ui_bp.route("/mcp")
def mcp_console():
    """
    Petite page de test pour envoyer des requêtes MCP via le proxy.
    """
    user_id = get_user_id()
    return render_template("mcp_console.html", user_id=user_id)
