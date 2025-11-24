import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    PROXY_BASE_URL = os.getenv("PROXY_BASE_URL", "http://mcp-atlassian-proxy:5000")  # interne
    PROXY_PUBLIC_BASE_URL = os.getenv("PROXY_PUBLIC_BASE_URL", "http://localhost:5001")  # vue par le navigateur
    FRONT_PORT = int(os.getenv("FRONT_PORT", "5000"))
    DEFAULT_USER_ID = os.getenv("DEFAULT_USER_ID", "user123")