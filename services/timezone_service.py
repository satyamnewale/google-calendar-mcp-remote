from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from auth.google_auth import get_calendar_service
from config.settings import CALENDAR_ID, TIMEZONE


def get_calendar_timezone(
    calendar_id: str = CALENDAR_ID,
) -> ZoneInfo:
    """
    Get the authenticated user's Google Calendar timezone preference.

    Priority:
    1. User's Google Calendar timezone setting.
    2. Selected calendar timezone.
    3. Configured fallback timezone.
    """

    service = get_calendar_service()

    # 1. Read the authenticated user's timezone preference.
    settings = (
        service.settings()
        .get(setting="timezone")
        .execute()
    )

    timezone_name = settings.get("value")

    # 2. Fall back to the selected calendar's timezone.
    if not timezone_name:
        calendar = (
            service.calendarList()
            .get(calendarId=calendar_id)
            .execute()
        )

        timezone_name = calendar.get("timeZone")

    # 3. Fall back to application configuration.
    timezone_name = timezone_name or TIMEZONE

    try:
        return ZoneInfo(timezone_name)

    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(
            f"Invalid Google Calendar timezone: {timezone_name}"
        ) from exc