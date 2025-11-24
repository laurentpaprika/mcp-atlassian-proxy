# MCP Atlassian Proxy

A small HTTP proxy for Atlassian’s Model Context Protocol (MCP) server that:

- Handles **Atlassian OAuth 2.0 (3LO)** per LibreChat user
- Stores **access/refresh tokens** in Redis
- Injects the user’s **Bearer token + Cloud ID** into requests sent to the upstream **`mcp-atlassian`** server
- Normalizes **streamable-http** (SSE-style) MCP responses so that a simple front-end (or LibreChat) can consume them

The goal is to keep LibreChat’s MCP integration simple while offloading all Atlassian-specific auth complexity into this proxy.

---

## 1. High-Level Architecture

### Components

- **LibreChat (UI + MCP client)**  
  - Talks to this proxy over HTTP (`/mcp/forward`)  
  - Optionally uses a small front-end to trigger Atlassian login

- **MCP Atlassian Proxy (this project)**  
  - Exposes:
    - `/oauth/atlassian/start` – start browser-based Atlassian 3LO
    - `/oauth/atlassian/callback` – OAuth redirect URI
    - `/auth/status` – check token presence for a given user
    - `/mcp/forward` – forward MCP JSON-RPC requests to `mcp-atlassian`
  - Uses **Redis** for token storage

- **Atlassian MCP Server (`mcp-atlassian`)**
  - Official `ghcr.io/sooperset/mcp-atlassian` image
  - Exposes `/mcp` with streamable-http (SSE over HTTP POST)
  - Accepts:
    - `Authorization: Bearer <access_token>`
    - `Atlassian-Cloud-Id: <cloud_id>`

- **Redis**
  - Shared token store keyed by LibreChat `user_id`

### Typical Flows

#### 1. User Authentication (3LO)

1. User clicks **“Connect Atlassian”** in a simple front-end
2. Front-end calls:  
   `GET /oauth/atlassian/start?user_id=<LIBRECHAT_USER_ID>`
3. Proxy redirects to Atlassian authorize URL:
   `https://auth.atlassian.com/authorize?...`
4. User authenticates + consents
5. Atlassian redirects back to:
   `GET /oauth/atlassian/callback?code=...&state=...`
6. Proxy:
   - Exchanges `code` for tokens (`access_token`, `refresh_token`, `expires_in`, `scope`)
   - Calls Atlassian discovery to find `cloud_id`
   - Persists everything in **Redis** under the given `user_id`
7. Proxy shows a simple confirmation page:  
   “Atlassian connected ✅ You can go back to LibreChat.”

#### 2. MCP Call from LibreChat

1. LibreChat sends MCP JSON-RPC over HTTP POST to:  
   `POST /mcp/forward`  
   with headers including something like:
   - `X-User-ID: <LIBRECHAT_USER_ID>`  

2. Proxy:
   - Looks up tokens in Redis for that `user_id`
   - If missing → returns HTTP **401** with a JSON body:
     ```json
     {
       "error": "ATLASSIAN_AUTH_REQUIRED",
       "message": "No tokens stored for user",
       "user_id": "<LIBRECHAT_USER_ID>"
     }
     ```
   - If present and expired → refreshes tokens using Atlassian 3LO token endpoint
   - Forwards the MCP body to `mcp-atlassian`:
     ```http
     POST http://mcp-atlassian:8000/mcp
     Authorization: Bearer <access_token>
     Atlassian-Cloud-Id: <cloud_id>
     MCP-Session-ID: <proxy-generated-or-forwarded>
     Content-Type: text/event-stream
     ```

3. `mcp-atlassian` responds as **SSE** (Server-Sent Events) with one or more `data:` lines.

4. Proxy parses the SSE stream, extracts the **last MCP JSON** payload, and returns it to the client as a single JSON response:
   ```json
    {
      "jsonrpc": "2.0",
      "id": 1,
      "method": "tools/list",
      "params": {}
    }
    ```
    ```json
    {
      "jsonrpc": "2.0",
      "id": 1,
      "method": "tools/call",
      "params": {
        "name": "confluence_search",
        "arguments": {
          "query": "title ~ \"Theophile\" AND type=page",
          "limit": 10,
          "spaces_filter": null
        }
      }
    }
    ```
## 2. Configuration

All behavior is controlled through environment variables.

### Atlassian OAuth (3LO)

#### Required Variables

- `ATLASSIAN_CLIENT_ID`
- `ATLASSIAN_CLIENT_SECRET`
- `ATLASSIAN_REDIRECT_URI`

Must match the redirect URI registered in the Atlassian Developer Console.  
Example: `https://your-domain.example.com/oauth/atlassian/callback`

#### Optional Variables

- `ATLASSIAN_AUTH_BASE_URL` (default: `https://auth.atlassian.com`)
- `ATLASSIAN_API_BASE_URL` (default: `https://api.atlassian.com`)
- `ATLASSIAN_SCOPE` (space-separated scopes), examples:

```
read:confluence-space.summary
read:confluence-props
read:confluence-content.all
read:confluence-content.summary
search:confluence
read:jira-work
offline_access
```

---

### Redis

Variable:
```
REDIS_URL
```

Example:
```
redis://redis:6379/0
```

Typical key format:
```
atlassian:tokens:<user_id>
```

Example stored JSON:
```json
{
  "access_token": "...",
  "refresh_token": "...",
  "expires_at": 1763895800,
  "scope": "read:confluence-content.all read:jira-work offline_access",
  "cloud_id": "e2adebfa-67ae-44fc-97c8-4dba48249464"
}
```

---

### Proxy / MCP

- `MCP_ATLASSIAN_URL` — URL of upstream MCP Atlassian server
- `FLASK_ENV` — `development` or `production`
- `APP_HOST` — default: `0.0.0.0`
- `APP_PORT` — default: `9100`
