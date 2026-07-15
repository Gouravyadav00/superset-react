# Superset configuration for embedded dashboards.
#
# HOW TO USE:
#   1. Copy this file to superset_config.py (next to this file), OR — if you
#      already have a superset_config.py — merge everything BELOW the
#      SECRET_KEY line into it. Do NOT replace your existing SECRET_KEY:
#      Superset encrypts stored database passwords with it, so changing it
#      breaks your existing database connections.
#   2. Generate the two secrets marked CHANGE-ME:
#        python -c "import secrets; print(secrets.token_urlsafe(48))"
#   3. Make sure Superset loads this file, then RESTART Superset:
#        PowerShell:   $env:SUPERSET_CONFIG_PATH="C:\path\to\superset_config.py"
#        bash/zsh:     export SUPERSET_CONFIG_PATH=/path/to/superset_config.py
#        Docker:       mount the file and set SUPERSET_CONFIG_PATH in the container
#
# Written for apache-superset 6.1.0 (TALISMAN_CONFIG below is a copy of the
# 6.1.0 defaults with only the frame-embedding parts changed).

SECRET_KEY = "CHANGE-ME--keep-your-existing-key-if-you-have-one"

# ---------------------------------------------------------------------------
# Embedded dashboards (used by @superset-ui/embedded-sdk)
# ---------------------------------------------------------------------------

# Master switch. Adds the "Embed dashboard" item to a dashboard's "..." menu,
# exposes the /embedded/<uuid> route, and enables guest-token auth.
FEATURE_FLAGS = {
    "EMBEDDED_SUPERSET": True,
}

# Role given to the temporary guest user created from a guest token.
# Create it by running embed/backend/setup_guest_role.py (see README).
GUEST_ROLE_NAME = "EmbeddedGuest"

# Secret Superset uses to sign guest tokens (HS256). Generate your own;
# it must be different from SECRET_KEY.
GUEST_TOKEN_JWT_SECRET = "CHANGE-ME--generate-a-random-secret"

# Guest tokens are short-lived on purpose; the embedded SDK calls your
# fetchGuestToken callback again automatically before each expiry.
GUEST_TOKEN_JWT_EXP_SECONDS = 300  # 5 minutes

# ---------------------------------------------------------------------------
# CORS
# Not strictly required when guest tokens are minted by the FastAPI backend
# (server-to-server), but it lets the React origin talk to Superset directly
# and makes debugging easier.
# ---------------------------------------------------------------------------
ENABLE_CORS = True
CORS_OPTIONS = {
    "supports_credentials": True,
    "allow_headers": ["*"],
    "resources": ["*"],
    "origins": [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
}

# ---------------------------------------------------------------------------
# Security headers (flask-talisman)
# The default config sends X-Frame-Options: SAMEORIGIN, which blocks the
# dashboard iframe on any other origin. This is a copy of the 6.1.0 default
# TALISMAN_CONFIG with two changes:
#   * "frame_options": None       -> stop sending X-Frame-Options
#   * "frame-ancestors" CSP added -> only these origins may iframe Superset
# When you deploy, add your real app origin to frame-ancestors.
# ---------------------------------------------------------------------------
_FONT_DOMAINS = [
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "use.typekit.net",
    "use.typekit.com",
]

TALISMAN_CONFIG = {
    "content_security_policy": {
        "base-uri": ["'self'"],
        "default-src": ["'self'"],
        "img-src": [
            "'self'",
            "blob:",
            "data:",
            "https://apachesuperset.gateway.scarf.sh",
            "https://static.scarf.sh/",
            "ows.terrestris.de",
            "https://cdn.document360.io",
        ],
        "worker-src": ["'self'", "blob:"],
        "connect-src": [
            "'self'",
            "https://api.mapbox.com",
            "https://events.mapbox.com",
            "https://tile.openstreetmap.org",
            "https://tile.osm.ch",
            "https://a.basemaps.cartocdn.com",
        ],
        "object-src": "'none'",
        "style-src": [
            "'self'",
            "'unsafe-inline'",
            *[f"https://{d}" for d in _FONT_DOMAINS],
        ],
        "font-src": [
            "'self'",
            *[f"https://{d}" for d in _FONT_DOMAINS],
        ],
        "script-src": ["'self'", "'strict-dynamic'"],
        "frame-ancestors": [
            "'self'",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
    },
    "content_security_policy_nonce_in": ["script-src"],
    "force_https": False,
    "session_cookie_secure": False,
    "frame_options": None,
}
