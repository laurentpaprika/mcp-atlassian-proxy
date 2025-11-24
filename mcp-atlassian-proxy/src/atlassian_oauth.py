import requests, time
from config import Config
from redis_client import client

def generate_state():
    import secrets
    return secrets.token_urlsafe(32)

def store_state(state, user_id):
    client.setex(f"oauth_state:{state}", 300, user_id)

def get_state(state):
    return client.get(f"oauth_state:{state}")

def exchange_code_for_tokens(code):
    payload = {
    "grant_type": "authorization_code",
    "client_id": Config.ATLASSIAN_CLIENT_ID,
    "client_secret": Config.ATLASSIAN_CLIENT_SECRET,
    "code": code,
    "redirect_uri": Config.ATLASSIAN_REDIRECT_URI,
    }
    r = requests.post(Config.TOKEN_URL, json=payload)
    r.raise_for_status()
    data = r.json()
    return data

import json

def store_tokens(user_id, tokens, cloud_id="unknown", profile=None):
    tokens["expires_at"] = int(time.time()) + tokens.get("expires_in", 3600)
    tokens["cloud_id"] = cloud_id
    if profile:
        tokens["profile"] = profile
    # On stocke en JSON pour garder une structure propre
    client.set(f"atlassian_session:{user_id}", json.dumps(tokens))

def get_tokens(user_id):
    raw = client.get(f"atlassian_session:{user_id}")
    if not raw:
        return None
    return json.loads(raw)

def fetch_atlassian_profile(access_token, cloud_id):
    """
    Récupère le profil Atlassian de l'utilisateur (Jira Cloud).
    On peut adapter pour Confluence si besoin.
    """
    url = f"https://api.atlassian.com/ex/jira/{cloud_id}/rest/api/3/myself"
    r = requests.get(url, headers={"Authorization": f"Bearer {access_token}"})
    r.raise_for_status()
    data = r.json()
    # On retourne juste ce qui est utile/safe
    return {
        "account_id": data.get("accountId"),
        "display_name": data.get("displayName"),
        "email": data.get("emailAddress"),  # parfois masqué selon les settings
    }