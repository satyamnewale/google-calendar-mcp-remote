from contextvars import ContextVar
from functools import wraps
from zoneinfo import ZoneInfo
from services.timezone_service import get_calendar_timezone

_ACTIVE_TIMEZONE: ContextVar[ZoneInfo | None] = ContextVar(
    "active_calendar_timezone",
    default=None,
)


def get_active_timezone() -> ZoneInfo | None:
    """Return the timezone active for the current tool request."""
    return _ACTIVE_TIMEZONE.get()


def with_calendar_timezone(func):
    """
    Resolve the authenticated user's calendar timezone before
    executing a time-sensitive MCP tool.

    Direct local function calls without an authenticated FastMCP
    request continue using the configured fallback timezone.
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            from fastmcp.server.dependencies import get_access_token

            access_token = get_access_token()

        except Exception:
            # Allows local unit tests and direct function calls
            # to use the configured fallback timezone.
            return func(*args, **kwargs)

        if access_token is None or not getattr(access_token, "token", None):
            return func(*args, **kwargs)

        timezone = get_calendar_timezone()

        context_token = _ACTIVE_TIMEZONE.set(timezone)

        try:
            return func(*args, **kwargs)

        finally:
            _ACTIVE_TIMEZONE.reset(context_token)

    return wrapper