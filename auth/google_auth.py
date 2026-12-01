
from fastmcp.server.dependencies import get_access_token
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


def get_calendar_credentials() -> Credentials:
    """
    Get the authenticated user's upstream Google access token
    from the current FastMCP request.
    """

    access_token = get_access_token()

    if access_token is None or not access_token.token:
        raise PermissionError(
            "Google authentication is required. "
            "Please authorize your Google account first."
        )

    return Credentials(
        token=access_token.token,
    )


def get_calendar_service():
    """
    Build a Google Calendar API client for the current user.

    A new client is created per request to prevent credentials
    from being shared between different users.
    """

    credentials = get_calendar_credentials()

    return build(
        "calendar",
        "v3",
        credentials=credentials,
        cache_discovery=False,
    )
