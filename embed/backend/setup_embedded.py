"""One-time helper: enable embedding for a dashboard and record its UUID.

Run AFTER restarting Superset with EMBEDDED_SUPERSET enabled.

  python setup_embedded.py            -> list dashboards with their ids
  python setup_embedded.py <id>       -> enable embedding for that dashboard,
                                         print the embedded UUID, and write it
                                         into backend/.env and frontend/.env

Equivalent manual UI steps: open the dashboard -> "..." menu ->
"Embed dashboard" -> Enable embedding -> copy the UUID.
"""

import os
import re
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

SUPERSET_URL = os.environ.get("SUPERSET_URL", "http://localhost:8088").rstrip("/")
USERNAME = os.environ["SUPERSET_USERNAME"]
PASSWORD = os.environ["SUPERSET_PASSWORD"]
ALLOWED_DOMAINS: list[str] = []  # empty = any domain may embed; CSP still restricts

BACKEND_ENV = Path(__file__).parent / ".env"
FRONTEND_ENV = Path(__file__).parent.parent / "frontend" / ".env"


def set_env_value(path: Path, key: str, value: str) -> None:
    if not path.exists():
        print(f"  (skipped {path} - file not found)")
        return
    text = path.read_text(encoding="utf-8")
    if re.search(rf"^{key}=", text, flags=re.M):
        text = re.sub(rf"^{key}=.*$", f"{key}={value}", text, flags=re.M)
    else:
        text += f"\n{key}={value}\n"
    path.write_text(text, encoding="utf-8")
    print(f"  wrote {key} into {path}")


def main() -> None:
    client = httpx.Client(base_url=SUPERSET_URL, timeout=30)

    login = client.post(
        "/api/v1/security/login",
        json={"username": USERNAME, "password": PASSWORD, "provider": "db", "refresh": True},
    )
    login.raise_for_status()
    client.headers["Authorization"] = f"Bearer {login.json()['access_token']}"

    csrf = client.get("/api/v1/security/csrf_token/")
    csrf.raise_for_status()
    client.headers["X-CSRFToken"] = csrf.json()["result"]
    client.headers["Referer"] = SUPERSET_URL

    if len(sys.argv) < 2:
        resp = client.get("/api/v1/dashboard/", params={"q": '(page_size:100)'})
        resp.raise_for_status()
        print("Dashboards (pass an id to enable embedding):")
        for d in resp.json()["result"]:
            print(f"  id={d['id']:<4} {d['dashboard_title']}")
        return

    dashboard_id = sys.argv[1]
    resp = client.post(
        f"/api/v1/dashboard/{dashboard_id}/embedded",
        json={"allowed_domains": ALLOWED_DOMAINS},
    )
    if resp.status_code == 404:
        sys.exit(
            "Got 404. Either the dashboard id is wrong, or Superset is running "
            "without EMBEDDED_SUPERSET (restart it after the config change)."
        )
    resp.raise_for_status()
    uuid = resp.json()["result"]["uuid"]

    print(f"Embedding enabled. Embedded UUID: {uuid}")
    set_env_value(BACKEND_ENV, "DASHBOARD_EMBEDDED_ID", uuid)
    set_env_value(FRONTEND_ENV, "VITE_DASHBOARD_EMBEDDED_ID", uuid)


if __name__ == "__main__":
    main()
