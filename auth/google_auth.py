
from fastmcp.server.dependencies import get_access_token
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


async def get_calendar_credentials() -> Credentials:
    """
    Retrieve the authenticated user's Google access token
    from the current FastMCP request.
    """
    access_token = await get_access_token()

    if access_token is None or not access_token.token:
        raise PermissionError(
            "Google authentication is required. "
            "Please authorize your Google account first."
        )

    return await Credentials(
        token=access_token.token,
        token_uri="https://oauth2.googleapis.com/token",
    )


async def get_calendar_service():
    """
    Create a Google Calendar API client for the authenticated user.
    A new client is created for every call to prevent credentials
    from being shared between users.
    """
    credentials = await get_calendar_credentials()

    return await build(
        "calendar",
        "v3",
        credentials=credentials,
        cache_discovery=False,
    )
