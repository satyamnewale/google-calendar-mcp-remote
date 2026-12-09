from fastmcp.server.dependencies import get_access_token
from httpx import AsyncClient, Timeout


GOOGLE_CALENDAR_BASE_URL = "https://www.googleapis.com/calendar/v3"


async def get_calendar_credentials() -> str:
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

    return access_token.token


async def get_calendar_service() -> AsyncClient:
    """
    Create an asynchronous Google Calendar API client for the
    authenticated user.

    A new client is created for every call to prevent credentials
    from being shared between users.
    """
    access_token = await get_calendar_credentials()

    return AsyncClient(
        base_url=GOOGLE_CALENDAR_BASE_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        timeout=Timeout(30.0),
    )