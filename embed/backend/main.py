"""FastAPI service that mints Superset guest tokens for the React frontend.

Endpoints:
  GET  /api/dashboards                    list dashboards + embedded UUIDs
  POST /api/dashboards/{id}/embedded      enable embedding, return the UUID
  GET  /api/guest-token?dashboard_id=...  mint a guest token for an embedded UUID

Superset admin credentials never leave this backend. Note: these endpoints
have no auth of their own — fine for local development, but before deploying,
put your app's own authentication in front of them and restrict which
dashboards may be requested.
"""

import logging
import os

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

SUPERSET_URL = os.environ.get("SUPERSET_URL", "http://localhost:8088").rstrip("/")
SUPERSET_USERNAME = os.environ["SUPERSET_USERNAME"]
SUPERSET_PASSWORD = os.environ["SUPERSET_PASSWORD"]
DASHBOARD_EMBEDDED_ID = os.environ.get("DASHBOARD_EMBEDDED_ID", "")
FRONTEND_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("FRONTEND_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Superset embed backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def superset_auth(client: httpx.AsyncClient) -> dict[str, str]:
    """Log in as the service account and return headers for API calls
    (bearer token + CSRF token, which Superset requires on POSTs)."""
    login_resp = await client.post(
        "/api/v1/security/login",
        json={
            "username": SUPERSET_USERNAME,
            "password": SUPERSET_PASSWORD,
            "provider": "db",
            "refresh": True,
        },
    )
    if login_resp.status_code != 200:
        logger.error("Superset login failed: %s", login_resp.text)
        raise HTTPException(
            status_code=502,
            detail="Could not log in to Superset. Check SUPERSET_USERNAME / "
            "SUPERSET_PASSWORD in backend/.env.",
        )
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    csrf_resp = await client.get("/api/v1/security/csrf_token/", headers=headers)
    if csrf_resp.status_code != 200:
        logger.error("CSRF token fetch failed: %s", csrf_resp.text)
        raise HTTPException(status_code=502, detail="Could not fetch CSRF token from Superset.")
    headers["X-CSRFToken"] = csrf_resp.json()["result"]
    headers["Referer"] = SUPERSET_URL
    return headers


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.get("/api/dashboards")
async def list_dashboards() -> dict:
    """List dashboards with their embedded UUID (null if embedding is off)."""
    async with httpx.AsyncClient(base_url=SUPERSET_URL, timeout=30) as client:
        headers = await superset_auth(client)
        resp = await client.get(
            "/api/v1/dashboard/",
            params={"q": "(page_size:100,order_column:dashboard_title,order_direction:asc)"},
            headers=headers,
        )
        if resp.status_code != 200:
            logger.error("Dashboard list failed: %s", resp.text)
            raise HTTPException(status_code=502, detail="Could not list dashboards.")

        dashboards = []
        for row in resp.json()["result"]:
            emb = await client.get(f"/api/v1/dashboard/{row['id']}/embedded", headers=headers)
            embedded_id = emb.json()["result"]["uuid"] if emb.status_code == 200 else None
            dashboards.append(
                {
                    "id": row["id"],
                    "title": row["dashboard_title"],
                    "embedded_id": embedded_id,
                }
            )
    return {"dashboards": dashboards}


@app.post("/api/dashboards/{dashboard_id}/embedded")
async def enable_embedding(dashboard_id: int) -> dict:
    """Enable embedding for a dashboard (idempotent) and return its UUID."""
    async with httpx.AsyncClient(base_url=SUPERSET_URL, timeout=30) as client:
        headers = await superset_auth(client)
        resp = await client.post(
            f"/api/v1/dashboard/{dashboard_id}/embedded",
            json={"allowed_domains": []},
            headers=headers,
        )
        if resp.status_code != 200:
            logger.error("Enable embedding failed: %s", resp.text)
            raise HTTPException(
                status_code=502,
                detail=f"Could not enable embedding for dashboard {dashboard_id}.",
            )
    return {"embedded_id": resp.json()["result"]["uuid"]}


@app.get("/api/guest-token")
async def guest_token(dashboard_id: str | None = Query(default=None)) -> dict:
    """Return a guest token. dashboard_id is the *embedded* UUID, not the
    numeric id. Defaults to DASHBOARD_EMBEDDED_ID from .env."""
    embedded_id = dashboard_id or DASHBOARD_EMBEDDED_ID
    if not embedded_id:
        raise HTTPException(
            status_code=500,
            detail="No dashboard_id given and DASHBOARD_EMBEDDED_ID is not set.",
        )

    async with httpx.AsyncClient(base_url=SUPERSET_URL, timeout=30) as client:
        headers = await superset_auth(client)
        token_resp = await client.post(
            "/api/v1/security/guest_token/",
            json={
                "user": {
                    "username": "embed-guest",
                    "first_name": "Embedded",
                    "last_name": "Guest",
                },
                "resources": [{"type": "dashboard", "id": embedded_id}],
                "rls": [],
            },
            headers=headers,
        )
        if token_resp.status_code != 200:
            logger.error("Guest token request failed: %s", token_resp.text)
            raise HTTPException(
                status_code=502,
                detail="Superset refused to issue a guest token. Make sure the "
                "EMBEDDED_SUPERSET feature flag is enabled and embedding is "
                "enabled for this dashboard.",
            )

    return {"token": token_resp.json()["token"]}
