from datetime import datetime
from urllib.parse import quote

from auth.google_auth import get_calendar_service

from config.settings import (
    CALENDAR_ID,
    DEFAULT_MAX_RESULTS,
    MAX_RESULTS_LIMIT,
)

from errors.exceptions import (
    CalendarConcurrencyError,
    CalendarResultLimitExceededError,
)


async def list_calendars():
    """
    Retrieve all calendars accessible to the authenticated user.

    Google Calendar returns calendar lists in pages. Follow the
    nextPageToken until all accessible calendars have been retrieved.
    """
    async with await get_calendar_service() as service:

        calendars = []
        page_token = None
        seen_page_tokens = set()

        while True:
            response = await service.get(
                "/users/me/calendarList",
                params={
                    "maxResults": 250,
                    "pageToken": page_token,
                },
            )

            response.raise_for_status()
            result = response.json()

            calendars.extend(result.get("items", []))

            next_page_token = result.get("nextPageToken")

            if not next_page_token:
                break

            if next_page_token in seen_page_tokens:
                raise RuntimeError(
                    "Google Calendar returned a repeated calendar-list "
                    "page token. Pagination was stopped to prevent a loop."
                )

            seen_page_tokens.add(next_page_token)
            page_token = next_page_token

        return calendars


async def get_event_by_id(event_id: str, calendar_id=CALENDAR_ID):
    async with await get_calendar_service() as service:

        response = await service.get(
            f"/calendars/{quote(str(calendar_id), safe='')}/events/"
            f"{quote(str(event_id), safe='')}"
        )

        response.raise_for_status()

        return response.json()


async def list_events_in_range(
    start_date: datetime,
    end_date: datetime,
    calendar_id=CALENDAR_ID,
    max_results=DEFAULT_MAX_RESULTS,
    include_cancelled=False,
):
    """
    Retrieve events with pagination.

    If the result set exceeds max_results, raise an explicit
    error instead of silently returning incomplete results.
    """
    if not isinstance(start_date, datetime):
        raise ValueError("start_date must be a datetime.")

    if not isinstance(end_date, datetime):
        raise ValueError("end_date must be a datetime.")

    if start_date.tzinfo is None or end_date.tzinfo is None:
        raise ValueError(
            "Start and end must be timezone-aware."
        )

    if start_date >= end_date:
        raise ValueError(
            "End date must be after start date."
        )

    if (
        not isinstance(max_results, int)
        or isinstance(max_results, bool)
        or not 1 <= max_results <= MAX_RESULTS_LIMIT
    ):
        raise ValueError(
            f"max_results must be between 1 and {MAX_RESULTS_LIMIT}."
        )

    async with await get_calendar_service() as service:

        events = []
        page_token = None

        while True:
            remaining = max_results - len(events)

            page_size = min(remaining, 2500)

            response = await service.get(
                f"/calendars/{quote(str(calendar_id), safe='')}/events",
                params={
                    "timeMin": start_date.isoformat(),
                    "timeMax": end_date.isoformat(),
                    "singleEvents": True,
                    "orderBy": "startTime",
                    "showDeleted": include_cancelled,
                    "maxResults": page_size,
                    "pageToken": page_token,
                },
            )

            response.raise_for_status()
            result = response.json()

            events.extend(result.get("items", []))

            next_page_token = result.get("nextPageToken")

            if next_page_token and len(events) >= max_results:
                raise CalendarResultLimitExceededError(
                    f"More than {max_results} events match the requested "
                    "range. Narrow the date range or increase the configured limit."
                )

            if not next_page_token:
                break

            page_token = next_page_token

        return events


async def insert_calendar_event(
    event_body: dict,
    calendar_id=CALENDAR_ID,
):
    async with await get_calendar_service() as service:

        response = await service.post(
            f"/calendars/{quote(str(calendar_id), safe='')}/events",
            json=event_body,
        )

        response.raise_for_status()

        return response.json()


async def update_calendar_event(
    event_id: str,
    updates: dict,
    calendar_id=CALENDAR_ID,
    existing_event: dict | None = None,
):
    """
    Update an event using GET followed by conditional UPDATE.

    Uses the event ETag to prevent overwriting changes made
    by another client after the GET operation.
    """
    async with await get_calendar_service() as service:

        event_url = (
            f"/calendars/{quote(str(calendar_id), safe='')}/events/"
            f"{quote(str(event_id), safe='')}"
        )

        if existing_event is None:
            response = await service.get(event_url)
            response.raise_for_status()
            existing_event = response.json()

        etag = existing_event.get("etag")

        if not etag:
            raise CalendarConcurrencyError(
                "Cannot safely update this event because its ETag is missing. "
                "Retrieve the event again before updating."
            )

        updated_event = existing_event.copy()
        updated_event.update(updates)

        response = await service.put(
            event_url,
            json=updated_event,
            headers={
                "If-Match": etag,
            },
        )

        response.raise_for_status()

        return response.json()


async def delete_calendar_event(
    event_id: str,
    calendar_id=CALENDAR_ID,
    existing_event: dict | None = None,
):
    """
    Delete an event only if it has not changed since retrieval.
    """
    async with await get_calendar_service() as service:

        event_url = (
            f"/calendars/{quote(str(calendar_id), safe='')}/events/"
            f"{quote(str(event_id), safe='')}"
        )

        if existing_event is None:
            response = await service.get(event_url)
            response.raise_for_status()
            existing_event = response.json()

        etag = existing_event.get("etag")

        if not etag:
            raise CalendarConcurrencyError(
                "Cannot safely delete this event because its ETag is missing. "
                "Retrieve the event again before deletion."
            )

        response = await service.delete(
            event_url,
            headers={
                "If-Match": etag,
            },
        )

        response.raise_for_status()

        return {
            "success": True,
            "event_id": event_id,
            "message": "Event deleted successfully.",
        }