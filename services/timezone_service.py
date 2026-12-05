from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from auth.google_auth import get_calendar_service
from config.settings import CALENDAR_ID, TIMEZONE


def get_calendar_timezone(
    calendar_id: str = CALENDAR_ID,
) -> ZoneInfo:
    """
    Get the timezone configured for the authenticated user's calendar.

    Uses GOOGLE_CALENDAR_TIMEZONE as a fallback only when Google
    does not return a calendar timezone.
    """

    service = get_calendar_service()

    calendar = (
        service.calendarList()
        .get(calendarId=calendar_id)
        .execute()
    )

    timezone_name = calendar.get("timeZone") or TIMEZONE

    try:
        return ZoneInfo(timezone_name)

    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(
            f"Google Calendar returned an invalid timezone: {timezone_name}"
        ) from exc