"""One-time helper: create the 'EmbeddedGuest' role in Superset with the
minimal permissions an embedded dashboard needs.

Run AFTER Superset is running with the embedding config applied, and after
filling in backend/.env:

    python setup_guest_role.py

Safe to re-run: if the role exists, its permission list is refreshed.
GUEST_ROLE_NAME in superset_config.py must be set to "EmbeddedGuest".
"""

import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

SUPERSET_URL = os.environ.get("SUPERSET_URL", "http://localhost:8088").rstrip("/")
ROLE_NAME = "EmbeddedGuest"

# (permission, view/resource) pairs. Read-only except dashboard filter state,
# which the dashboard page writes while you interact with filters.
# NOTE: can_read on CurrentUserRestApi is the one most guides miss — the
# embedded page's first call is GET /api/v1/me/roles/ and it 403s without it.
WANTED = [
    ("can_read", "Dashboard"),
    ("can_read", "Chart"),
    ("can_read", "Dataset"),
    ("can_read", "Annotation"),
    ("can_read", "CssTemplate"),
    ("can_read", "EmbeddedDashboard"),
    ("can_read", "DashboardFilterStateRestApi"),
    ("can_write", "DashboardFilterStateRestApi"),
    ("can_read", "DashboardPermalinkRestApi"),
    ("can_read", "Tag"),
    ("can_read", "AvailableDomains"),
    ("can_read", "Theme"),
    ("can_get_embedded", "Dashboard"),
    ("can_read", "CurrentUserRestApi"),
]

# Connection: close + retries make this resilient against the single-threaded
# Flask dev server dropping keep-alive connections between requests.
client = httpx.Client(
    base_url=SUPERSET_URL,
    timeout=30,
    headers={"Connection": "close"},
    transport=httpx.HTTPTransport(retries=3),
)

login = client.post(
    "/api/v1/security/login",
    json={
        "username": os.environ["SUPERSET_USERNAME"],
        "password": os.environ["SUPERSET_PASSWORD"],
        "provider": "db",
        "refresh": True,
    },
)
login.raise_for_status()
client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"
csrf = client.get("/api/v1/security/csrf_token/")
csrf.raise_for_status()
client.headers["X-CSRFToken"] = csrf.json()["result"]
client.headers["Referer"] = SUPERSET_URL

# Collect every (permission, view) pair -> id
pvms: dict[tuple[str, str], int] = {}
page = 0
while True:
    resp = client.get(
        "/api/v1/security/permissions-resources/",
        params={"q": f"(page:{page},page_size:100)"},
    )
    resp.raise_for_status()
    rows = resp.json()["result"]
    if not rows:
        break
    for row in rows:
        pvms[(row["permission"]["name"], row["view_menu"]["name"])] = row["id"]
    page += 1

ids, missing = [], []
for pair in WANTED:
    if pair in pvms:
        ids.append(pvms[pair])
    else:
        missing.append(pair)

# Create the role, or find it if it already exists
resp = client.post("/api/v1/security/roles/", json={"name": ROLE_NAME})
if resp.status_code in (200, 201):
    role_id = resp.json()["id"]
    print(f"created role {ROLE_NAME} (id={role_id})")
else:
    resp = client.get(
        "/api/v1/security/roles/",
        params={"q": f"(filters:!((col:name,opr:eq,value:{ROLE_NAME})))"},
    )
    resp.raise_for_status()
    role_id = resp.json()["result"][0]["id"]
    print(f"role {ROLE_NAME} already exists (id={role_id})")

resp = client.post(
    f"/api/v1/security/roles/{role_id}/permissions",
    json={"permission_view_menu_ids": ids},
)
resp.raise_for_status()
print(f"attached {len(ids)} permissions")
for pair in missing:
    print(f"  not found in this Superset version (skipped): {pair}")
