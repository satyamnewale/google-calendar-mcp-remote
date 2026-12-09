from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from urllib.parse import quote

from auth.google_auth import get_calendar_service
from config.settings import CALENDAR_ID, TIMEZONE


async def get_calendar_timezone(
    calendar_id: str = CALENDAR_ID,
) -> ZoneInfo:
    """
    Get the authenticated user's Google Calendar timezone preference.

    Priority:
    1. User's Google Calendar timezone setting.
    2. Selected calendar timezone.
    3. Configured fallback timezone.
    """

    async with await get_calendar_service() as service:

        # 1. Read the authenticated user's timezone preference.
        response = await service.get(
            "/users/me/settings/timezone"
        )

        response.raise_for_status()
        settings = response.json()

        timezone_name = settings.get("value")

        # 2. Fall back to the selected calendar's timezone.
        if not timezone_name:
            response = await service.get(
                f"/users/me/calendarList/{quote(str(calendar_id), safe='')}"
            )

            response.raise_for_status()
            calendar = response.json()

            timezone_name = calendar.get("timeZone")

    # 3. Fall back to application configuration.
    timezone_name = timezone_name or TIMEZONE

    try:
        return ZoneInfo(timezone_name)

    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(
            f"Invalid Google Calendar timezone: {timezone_name}"
        ) from exc