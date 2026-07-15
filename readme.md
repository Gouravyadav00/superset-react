# Superset Embedded Dashboards — React + FastAPI

Embed live Apache Superset dashboards inside a React app using the official
[`@superset-ui/embedded-sdk`](https://www.npmjs.com/package/@superset-ui/embedded-sdk),
with guest-token authentication so viewers never need a Superset account.

```
React (5173)  ──guest token──▶  FastAPI (8000)  ──admin API──▶  Superset (8088)
     ▲                                                              │
     └────────────── dashboard renders in an iframe ◀──────────────┘
```

- **`embed/frontend`** — Vite + React. Dropdown of dashboards; renders the
  selected one via the embedded SDK.
- **`embed/backend`** — FastAPI. Holds the Superset admin credentials, lists
  dashboards, enables embedding, and mints short-lived guest tokens.
  Credentials never reach the browser.

## Prerequisites

- Apache Superset **6.x** installed and working (this repo was built against
  6.1.0; `requirements.txt` in the repo root installs it if you need it)
- Python 3.10+ and Node 18+
- A Superset account with admin rights

## One-time setup (required — a fresh clone will NOT run without these)

### 1. Configure Superset for embedding

Superset blocks iframe embedding and disables guest tokens by default, so its
config must be extended:

1. Open [`superset_config.example.py`](superset_config.example.py) and follow
   the instructions at the top: copy it to `superset_config.py` (or merge the
   embedding section into your existing config — **keep your existing
   `SECRET_KEY`**), and generate the `CHANGE-ME` secrets with:

   ```
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

2. Make sure Superset loads the file, then **restart Superset** — config is
   only read at startup:

   ```powershell
   # PowerShell
   $env:SUPERSET_CONFIG_PATH="C:\path\to\superset_config.py"
   superset run -p 8088 --with-threads
   ```

   ```bash
   # bash / zsh
   export SUPERSET_CONFIG_PATH=/path/to/superset_config.py
   superset run -p 8088 --with-threads
   ```

   Startup must print: `Loaded your LOCAL configuration at [...superset_config.py]`.
   If that line is missing, the env var isn't set in that terminal.

### 2. Set up the backend

```powershell
cd embed/backend
python -m venv venv
.\venv\Scripts\activate          # bash: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env           # bash: cp .env.example .env
```

Edit `embed/backend/.env` and set `SUPERSET_USERNAME` / `SUPERSET_PASSWORD`
to your Superset admin login. `DASHBOARD_EMBEDDED_ID` may stay empty — the
app discovers dashboards through the API.

### 3. Create the guest role (Superset must be running)

```
python setup_guest_role.py
```

This creates an `EmbeddedGuest` role with the minimal read-only permissions
an embedded dashboard needs. Without it, every embed fails with
*"Something went wrong with embedded authentication"* (HTTP 403). Safe to
re-run; it refreshes the permission list.

### 4. Set up the frontend

```powershell
cd ../frontend
npm install
copy .env.example .env           # bash: cp .env.example .env
```

The defaults in `.env` are correct if Superset runs on `localhost:8088` and
the backend on `localhost:8000`.

## Running (three terminals)

| Terminal | Directory       | Command |
|----------|-----------------|---------|
| 1        | (your Superset) | `superset run -p 8088 --with-threads` (with `SUPERSET_CONFIG_PATH` set) |
| 2        | `embed/backend` | `.\venv\Scripts\python.exe -m uvicorn main:app --port 8000 --reload` |
| 3        | `embed/frontend`| `npm run dev` |

Open **http://localhost:5173**. Pick a dashboard from the dropdown — if
embedding was never enabled for it, the app enables it automatically via the
backend.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| *"Something went wrong with embedded authentication"* + 403 on `/api/v1/me/roles/` | `EmbeddedGuest` role missing or `GUEST_ROLE_NAME` not applied — run step 3, confirm step 1, restart Superset. |
| Blank area where the dashboard should be; console shows a frame-ancestors / X-Frame-Options error | Superset is running without the config file (step 1). Check for the `Loaded your LOCAL configuration` line at startup. |
| `WinError 10013` / "address already in use" when starting the backend | Port 8000 is taken. Find it with `Get-NetTCPConnection -State Listen -LocalPort 8000`, stop that process, or run uvicorn with a different `--port` (then update `VITE_BACKEND_URL` in `embed/frontend/.env`). |
| Backend returns 502 "Could not log in to Superset" | Wrong credentials in `embed/backend/.env`, or Superset isn't running on `SUPERSET_URL`. |
| Dashboard loads but charts show errors | The dashboard's database/dataset has issues in Superset itself — open it directly in Superset and fix it there first. |
| Changed `superset_config.py` but nothing happened | Superset reads config only at startup — restart it. (Role/permission changes do NOT need a restart.) |

## Ports and URLs in one place

| Service | Default | Where to change |
|---|---|---|
| Superset | `http://localhost:8088` | `embed/backend/.env` (`SUPERSET_URL`) and `embed/frontend/.env` (`VITE_SUPERSET_DOMAIN`) |
| Backend  | `http://localhost:8000` | uvicorn `--port` and `embed/frontend/.env` (`VITE_BACKEND_URL`) |
| Frontend | `http://localhost:5173` | If changed: update `CORS_OPTIONS.origins` and `frame-ancestors` in `superset_config.py` (restart Superset) and `FRONTEND_ORIGINS` in `embed/backend/.env` |

## Before using this beyond local development

- Put your app's own authentication in front of the FastAPI endpoints and
  whitelist which dashboards each user may request.
- Replace the admin account in `.env` with a dedicated service account whose
  role has only `can grant guest token`.
- Use the guest token's `rls` field (in `main.py`) to inject per-user
  row-level security filters.
- Add your real app origin to `frame-ancestors` and `CORS_OPTIONS` in
  `superset_config.py`, and serve everything over HTTPS.
