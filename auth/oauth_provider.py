
import os

from fastmcp.server.auth.providers.google import GoogleProvider

from storage.oauth_storage import create_oauth_storage

def get_required_env(name: str) -> str:
    """Get a required environment variable."""
    value = os.getenv(name)

    if not value or not value.strip():
        raise RuntimeError(
            f"Required environment variable is missing: {name}"
        )

    return value.strip()


# Google Calendar OAuth scopes
GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.events.freebusy",
    "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
]


# Create persistent encrypted OAuth storage.
postgres_store, encrypted_oauth_storage = create_oauth_storage()


# Public URL of this FastMCP server.
# Local development: http://localhost:8000
# Production: https://your-domain.com
MCP_BASE_URL = get_required_env("MCP_BASE_URL").rstrip("/")


# Configure Google's OAuth proxy.
google_auth_provider = GoogleProvider(
    client_id=get_required_env("GOOGLE_CLIENT_ID"),
    client_secret=get_required_env("GOOGLE_CLIENT_SECRET"),
    token_expiry_threshold_seconds=3600,
    base_url=MCP_BASE_URL,
    redirect_path="/auth/callback",

    required_scopes=GOOGLE_SCOPES,
    valid_scopes=GOOGLE_SCOPES,

    client_storage=encrypted_oauth_storage,

    jwt_signing_key=get_required_env("FASTMCP_JWT_SIGNING_KEY"),

    require_authorization_consent=True,
)
