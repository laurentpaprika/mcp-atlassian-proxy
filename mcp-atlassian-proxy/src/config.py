import os
from dotenv import load_dotenv


load_dotenv()


class Config:
    REDIS_HOST = os.getenv("REDIS_HOST", "redis")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

    ATLASSIAN_CLIENT_ID = os.getenv("ATLASSIAN_CLIENT_ID")
    ATLASSIAN_CLIENT_SECRET = os.getenv("ATLASSIAN_CLIENT_SECRET")
    ATLASSIAN_REDIRECT_URI = os.getenv("ATLASSIAN_REDIRECT_URI")

    AUTH_BASE_URL = "https://auth.atlassian.com"
    TOKEN_URL = f"{AUTH_BASE_URL}/oauth/token"
    AUTHORIZE_URL = f"{AUTH_BASE_URL}/authorize"

    SCOPES = os.getenv("ATLASSIAN_SCOPES", "read:jira-work read:confluence-space.summary")

    FRONT_BASE_URL = os.getenv("FRONT_BASE_URL", "http://localhost:8080")