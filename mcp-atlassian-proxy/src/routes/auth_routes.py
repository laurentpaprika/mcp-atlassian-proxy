from flask import Blueprint, request, redirect, jsonify
from atlassian_oauth import generate_state, store_state, get_state, exchange_code_for_tokens, store_tokens, fetch_atlassian_profile
from config import Config
import requests

auth_bp = Blueprint("auth", __name__)

@auth_bp.get("/oauth/atlassian/start")
def start():
    user_id = request.headers.get("X-User-Id", "user123")
    state = generate_state()
    store_state(state, user_id)

    url = (
        f"{Config.AUTHORIZE_URL}?audience=api.atlassian.com&client_id={Config.ATLASSIAN_CLIENT_ID}"
        f"&scope={Config.SCOPES.replace(' ', '%20')}"
        f"&redirect_uri={Config.ATLASSIAN_REDIRECT_URI}"
        f"&state={state}&response_type=code"
    )
    return redirect(url)


@auth_bp.get("/oauth/atlassian/callback")
def callback():
    code = request.args.get("code")
    state = request.args.get("state")
    user_id = get_state(state)
    if not user_id:
        return "Invalid state", 400

    tokens = exchange_code_for_tokens(code)

    # Fetch cloud_id
    r = requests.get(
        "https://api.atlassian.com/oauth/token/accessible-resources",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    r.raise_for_status()
    resources = r.json()
    if not resources:
        return "No accessible Atlassian resources", 400

    cloud_id = resources[0]["id"]

    # Récupérer le profil Atlassian
    profile = fetch_atlassian_profile(tokens["access_token"], cloud_id)

    # Stocker tokens + cloud_id + profil
    store_tokens(user_id, tokens, cloud_id, profile)

    # Rediriger vers le front
    return redirect(f"{Config.FRONT_BASE_URL}/connected")

from atlassian_oauth import get_tokens

@auth_bp.get("/auth/status")
def status():
    user_id = request.headers.get("X-User-Id", "user123")
    t = get_tokens(user_id)
    if not t:
        return jsonify({"authenticated": False})

    profile = t.get("profile") or {}
    return jsonify({
        "authenticated": True,
        "cloud_id": t.get("cloud_id"),
        "profile": {
            "account_id": profile.get("account_id"),
            "display_name": profile.get("display_name"),
            "email": profile.get("email"),
        },
    })