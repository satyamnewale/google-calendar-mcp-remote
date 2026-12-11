from datetime import date, datetime, time, timedelta
from typing import Annotated, Literal

from contextlib import asynccontextmanager
from utils.timezone_context import with_calendar_timezone
import os

from auth.google_auth import get_calendar_service

from auth.oauth_provider import (
    google_auth_provider,
    postgres_store,
)

import logging

from fastmcp import FastMCP
from pydantic import Field

from errors.error_handler import handle_tool_errors
from errors.exceptions import ConfirmationRequiredError

from services.event_service import (
    create_event,
    update_event,
    delete_event,
    get_event_details,
    postpone_event,
)
from services.event_search import search_events, find_similar_events
from services.calendar_summary import get_calendar_summary

from services.availability_service import (
    check_availability,
    get_available_slots,
    find_occurrence_conflicts,
)

from services.calendar_service import list_calendars

from utils.datetime_utils import (
    parse_datetime,
    parse_date_or_datetime,
    resolve_date_expression,
    get_timezone,
    parse_search_range,
    validate_event_start_not_in_past,
)

from utils.recurrence_utils import (
    build_recurrence_rule,
    generate_occurrence_windows,
)

from schemas.event_schema import (
    CreateEventSchema,
    UpdateEventSchema,
    DeleteEventSchema,
    GetEventSchema,
    PostponeEventSchema,
    SearchEventsSchema,
    SimilarEventsSchema,
    CalendarOverviewSchema,
    AvailabilitySchema,
    AvailableSlotsSchema,
)


@asynccontextmanager
async def app_lifespan(server):
    """
    Manage PostgreSQL storage during the FastMCP server lifecycle.
    Opens the PostgreSQL connection pool on startup and closes
    it cleanly when the server shuts down.
    """
    async with postgres_store:
        yield {}


import logging


class RedactOAuthQueryParams(logging.Filter):
    """
    Redact query parameters only on sensitive OAuth endpoints.
    Preserve all other HTTP access log information.
    """

    SENSITIVE_PATHS = {
        "/authorize",
        "/consent",
        "/auth/callback",
    }

    def filter(self, record: logging.LogRecord) -> bool:

        if record.name != "uvicorn.access":
            return True

        if not isinstance(record.args, tuple):
            return True

        if len(record.args) < 3:
            return True

        args = list(record.args)
        request_path = args[2]

        if isinstance(request_path, str):

            path_without_query = request_path.split("?", 1)[0]

            if path_without_query in self.SENSITIVE_PATHS:
                args[2] = path_without_query

        record.args = tuple(args)

        # Never suppress the access log itself.
        return True


uvicorn_access_logger = logging.getLogger("uvicorn.access")

uvicorn_access_logger.addFilter(RedactOAuthQueryParams())

mcp = FastMCP(
    name="Google Calendar MCP",
    auth=google_auth_provider,
    lifespan=app_lifespan,
    mask_error_details=True,
)

# ==================================================
# 1. CREATE CALENDAR EVENT
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def create_calendar_event(
    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=200,
            description=(
                "Event title. Must contain at least one non-whitespace "
                "character and cannot exceed 200 characters."
            ),
        ),
    ],
    start: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "Event start date or datetime. Use YYYY-MM-DD for an "
                "all-day event or an ISO datetime for a timed event. "
                "Supported natural-language date expressions are also accepted."
            ),
        ),
    ],
    end: Annotated[
        str | None,
        Field(
            default=None,
            description=(
                "End date or datetime. For an all-day event, this is the "
                "inclusive final date. For a timed event, it is the exact "
                "end datetime. Must match the type of start."
            ),
        ),
    ] = None,
    description: Annotated[
        str | None,
        Field(
            default=None,
            max_length=8192,
            description="Optional event description, agenda, or notes.",
        ),
    ] = None,
    location: Annotated[
        str | None,
        Field(
            default=None,
            max_length=500,
            description="Optional physical or online event location.",
        ),
    ] = None,
    all_day: Annotated[
        bool,
        Field(
            default=False,
            description=(
                "True when the event occupies one or more complete " "calendar dates."
            ),
        ),
    ] = False,
    recurrence_frequency: Annotated[
        Literal["DAILY", "WEEKLY", "MONTHLY", "YEARLY"] | None,
        Field(
            default=None,
            description=("Recurrence frequency: DAILY, WEEKLY, MONTHLY, or YEARLY."),
        ),
    ] = None,
    recurrence_interval: Annotated[
        int,
        Field(
            default=1,
            ge=1,
            le=365,
            description="Number of frequency periods between occurrences.",
        ),
    ] = 1,
    recurrence_days: Annotated[
        list[Literal["MO", "TU", "WE", "TH", "FR", "SA", "SU"]] | None,
        Field(
            default=None,
            description=(
                "Weekdays for a weekly recurrence, using MO, TU, WE, " "TH, FR, SA, SU."
            ),
        ),
    ] = None,
    recurrence_count: Annotated[
        int | None,
        Field(
            default=None,
            gt=0,
            le=500,
            strict=True,
            description=("Total number of occurrences, including the first."),
        ),
    ] = None,
    recurrence_until: Annotated[
        str | None,
        Field(
            default=None,
            description=(
                "Inclusive final recurrence date or datetime. "
                "Mutually exclusive with recurrence_count and "
                "recurrence_indefinite."
            ),
        ),
    ] = None,
    recurrence_indefinite: Annotated[
        bool,
        Field(
            default=False,
            description=(
                "True for an indefinite recurrence. Mutually exclusive "
                "with recurrence_count and recurrence_until."
            ),
        ),
    ] = False,
    reminder_minutes: Annotated[
        int,
        Field(
            default=10,
            ge=0,
            le=40320,
            description="Popup reminder lead time in minutes.",
        ),
    ] = 10,
    allow_conflict: Annotated[
        bool,
        Field(
            default=False,
            description=("True to create despite conflicts. Defaults to False."),
        ),
    ] = False,
) -> dict:
    """
    <description>
    Create a new Google Calendar event or recurring event series.

    <when_to_use>
    - When the user asks to schedule a meeting, task, or event.
    - When the user wants a single event or a recurring event.
    </when_to_use>

    <input>
    - title: String, 1–200 characters.
    - start: ISO date (YYYY-MM-DD) or ISO datetime.
    - end: Optional date or datetime matching start type.
    - description: Optional string, maximum 8192 characters.
    - location: Optional string, maximum 500 characters.
    - all_day: Boolean, default false.
    - recurrence_frequency: DAILY, WEEKLY, MONTHLY, or YEARLY.
    - recurrence_interval: Integer, 1–365, default 1.
    - recurrence_days: List of MO, TU, WE, TH, FR, SA, SU.
    - recurrence_count: Integer, 1–500.
    - recurrence_until: Optional final date or datetime.
    - recurrence_indefinite: Boolean, default false.
    - reminder_minutes: Integer, 0–40320, default 10.
    - allow_conflict: Boolean, default false.
    </input>

    <working>
    - Validates inputs and date values.
    - Builds recurrence settings when provided.
    - Checks existing calendar commitments.
    - Creates the event when no blocking conflict exists.
    </working>

    <output>
    - Success status and event details.
    - Event ID and availability check.
    - Conflict details when a conflict is found.
    </output>

    <important_points>
    - End date for all-day events is inclusive.
    - Recurrence count and recurrence until cannot be combined.
    - Indefinite recurrence checks conflicts only within 90 days.
    - Conflict override requires explicit user confirmation.
    </important_points>
    </description>
    """

    payload = CreateEventSchema.model_validate(
        {
            "title": title,
            "start": start,
            "end": end,
            "description": description,
            "location": location,
            "all_day": all_day,
            "recurrence_frequency": recurrence_frequency,
            "recurrence_interval": recurrence_interval,
            "recurrence_days": recurrence_days,
            "recurrence_count": recurrence_count,
            "recurrence_until": recurrence_until,
            "recurrence_indefinite": recurrence_indefinite,
            "reminder_minutes": reminder_minutes,
            "allow_conflict": allow_conflict,
        }
    )

    start_value = parse_date_or_datetime(
        payload.start,
        all_day=payload.all_day,
    )

    requested_end_inclusive = None

    if payload.all_day:

        if payload.end:
            requested_end_inclusive = parse_date_or_datetime(
                payload.end,
                all_day=True,
            )

            if requested_end_inclusive < start_value:
                raise ValueError(
                    "The inclusive all-day end date cannot be before start."
                )

            end_value = requested_end_inclusive + timedelta(days=1)

        else:
            requested_end_inclusive = start_value
            end_value = start_value + timedelta(days=1)

    elif payload.end:
        end_value = parse_date_or_datetime(
            payload.end,
            all_day=False,
        )

    else:
        end_value = start_value + timedelta(hours=1)

    if payload.recurrence_frequency and payload.recurrence_days:

        weekday_codes = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]

        event_date = (
            start_value
            if isinstance(start_value, date) and not isinstance(start_value, datetime)
            else start_value.date()
        )

        actual_weekday = weekday_codes[event_date.weekday()]

        if actual_weekday not in payload.recurrence_days:
            raise ValueError(
                f"The starting date falls on {actual_weekday}, which "
                "is not included in recurrence_days."
            )

    if payload.recurrence_until:

        if payload.all_day:
            until_value = date.fromisoformat(payload.recurrence_until)

            if until_value < start_value:
                raise ValueError("Recurrence end date cannot be before event start.")

        else:
            try:
                until_date = date.fromisoformat(payload.recurrence_until)
                until_datetime = datetime.combine(
                    until_date,
                    time.max,
                    tzinfo=get_timezone(),
                )
            except ValueError:
                until_datetime = parse_datetime(payload.recurrence_until)

            if until_datetime < start_value:
                raise ValueError(
                    "Recurrence end datetime cannot be before event start."
                )

    recurrence = None

    if payload.recurrence_frequency:
        recurrence = build_recurrence_rule(
            frequency=payload.recurrence_frequency,
            interval=payload.recurrence_interval,
            byday=payload.recurrence_days,
            count=payload.recurrence_count,
            until=payload.recurrence_until,
            all_day=payload.all_day,
        )

    occurrences = generate_occurrence_windows(
        start=start_value,
        end=end_value,
        recurrence=recurrence,
        all_day=payload.all_day,
        indefinite=payload.recurrence_indefinite,
    )

    range_start = min(item[0] for item in occurrences)
    range_end = max(item[1] for item in occurrences)

    availability = await check_availability(
        range_start,
        range_end,
    )

    occurrence_conflicts = find_occurrence_conflicts(
        occurrences,
        availability["busy_periods"],
    )

    user_visible_range = None

    if payload.all_day:
        user_visible_range = {
            "start_date": start_value.isoformat(),
            "end_date_inclusive": requested_end_inclusive.isoformat(),
        }

    if occurrence_conflicts and not payload.allow_conflict:
        result = {
            "success": False,
            "conflict": True,
            "message": (
                "One or more event occurrences overlap existing "
                "calendar commitments. Confirm whether you want to proceed."
            ),
            "conflicting_occurrences": occurrence_conflicts,
            "busy_periods": availability.get("busy_periods", []),
        }

        if user_visible_range is not None:
            result["user_visible_range"] = user_visible_range

        return result

    event = await create_event(
        title=payload.title,
        start=start_value,
        end=end_value,
        description=payload.description,
        location=payload.location,
        all_day=payload.all_day,
        recurrence=recurrence,
        reminder_minutes=payload.reminder_minutes,
    )

    result = {
        "success": True,
        "event": event,
    }

    if user_visible_range is not None:
        result["user_visible_range"] = user_visible_range

    if payload.recurrence_indefinite:
        result["availability_check"] = {
            "complete": False,
            "horizon_days": 90,
            "message": (
                "Conflicts were checked only within the next 90 days "
                "because this recurrence is indefinite."
            ),
        }
    else:
        result["availability_check"] = {
            "complete": True,
            "occurrences_checked": len(occurrences),
        }

    return result


# ==================================================
# 2. EDIT CALENDAR EVENT
# ==================================================


@mcp.tool()
@handle_tool_errors
async def edit_calendar_event(
    event_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Unique Google Calendar event identifier. Obtain it from an event search or event details result.",
        ),
    ],
    updates: Annotated[
        dict,
        Field(
            min_length=1,
            description=(
                "Non-empty dictionary of fields to update. Supported keys: "
                "summary, description, location, start, end, reminders, "
                "recurrence, visibility, transparency."
            ),
        ),
    ],
) -> dict:
    """
    <description>
    Create a new Google Calendar event or recurring event.

    <when_to_use>
    - Use when the user wants to schedule a meeting, task, or event.
    - Supports single and recurring events.
    </when_to_use>

    <input>
    - title: String, 1–200 characters.
    - start: YYYY-MM-DD or ISO 8601 datetime.
    - end: Optional matching date or datetime.
    - description: Optional string.
    - location: Optional string.
    - all_day: Boolean, default false.
    - recurrence_frequency: DAILY, WEEKLY, MONTHLY, YEARLY, or null.
    - recurrence_interval: Integer, 1–365, default 1.
    - recurrence_days: List of MO, TU, WE, TH, FR, SA, SU.
    - recurrence_count: Optional integer, 1–500.
    - recurrence_until: Optional final date or datetime.
    - recurrence_indefinite: Boolean, default false.
    - reminder_minutes: Integer, 0–40320, default 10.
    - allow_conflict: Boolean, default false.
    </input>

    <working>
    - Validates inputs and date values.
    - Checks existing calendar commitments.
    - Builds recurrence settings and creates the event.
    </working>

    <output>
    - Event details, ID, and success status.
    - Conflict details when applicable.
    </output>

    <important_points>
    - All-day end dates are inclusive.
    - Count and until cannot be combined.
    - Indefinite recurrence checks conflicts for 90 days.
    - Conflict override requires user confirmation.
    </important_points>
    </description>
    """

    payload = UpdateEventSchema.model_validate(
        {
            "event_id": event_id,
            "updates": updates,
        }
    )

    return await update_event(
        payload.event_id,
        payload.updates,
    )


# ==================================================
# 3. DELETE CALENDAR EVENT
# ==================================================


@mcp.tool()
@handle_tool_errors
async def remove_calendar_event(
    event_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Unique Google Calendar event identifier of the event to delete.",
        ),
    ],
    confirmed: Annotated[
        bool,
        Field(
            default=False,
            description="Explicit confirmation that deletion is authorized. Must be True for deletion to proceed.",
        ),
    ] = False,
    recurrence_scope: Annotated[
        Literal["event", "series"] | None,
        Field(
            default=None,
            description=(
                "Deletion scope for recurring events. Use 'event' to delete "
                "one recurring occurrence or 'series' to delete the entire "
                "recurring series. Leave unset for a normal one-time event."
            ),
        ),
    ] = None,
) -> dict:
    """
    <description>
    Update selected properties of an existing Google Calendar event.

    <when_to_use>
    - Use when the user wants to rename or modify an event.
    - Use when changing its description, location, or schedule.
    </when_to_use>

    <input>
    - event_id: Required string containing the existing event ID.
    - updates: Required non-empty dictionary.
    - Supported keys: summary, description, location, start, end, reminders, recurrence, visibility, transparency.
    - Schedule changes require both start and end.
    </input>

    <working>
    - Retrieves the existing event.
    - Validates the requested changes.
    - Updates only the supplied fields.
    - Uses event version information to handle concurrent changes.
    </working>

    <output>
    - Updated event information.
    - Event ID and operation result.
    </output>

    <important_points>
    - updates cannot be empty.
    - Include only fields that need changes.
    - Provide both start and end for schedule changes.
    - Use get_calendar_event when event details are unknown.
    </important_points>
    </description>
    """

    payload = DeleteEventSchema.model_validate(
        {
            "event_id": event_id,
            "confirmed": confirmed,
            "recurrence_scope": recurrence_scope,
        }
    )

    if not payload.confirmed:
        raise ConfirmationRequiredError(
            "Event deletion requires explicit user confirmation."
        )

    if payload.recurrence_scope is None:
        return await delete_event(
            payload.event_id,
            payload.confirmed,
        )

    return await delete_event(
        payload.event_id,
        payload.confirmed,
        payload.recurrence_scope,
    )


# ==================================================
# 4. GET CALENDAR EVENT
# ==================================================


@mcp.tool()
@handle_tool_errors
async def get_calendar_event(
    event_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Unique Google Calendar event identifier.",
        ),
    ],
) -> dict:
    """
    <description>
    Retrieve the available details of a specific Google Calendar event.

    <when_to_use>
    - Use when the user asks about an existing event.
    - Use before editing, postponing, or deleting an event.
    </when_to_use>

    <input>
    - event_id: Required string containing the unique Google Calendar event ID.
    </input>

    <working>
    - Validates the supplied event ID.
    - Retrieves the event from Google Calendar.
    - Extracts and returns its available information.
    </working>

    <output>
    - Event ID and title.
    - Description and location.
    - Start and end dates or times.
    - Timezone and recurrence details.
    - Other available event information.
    </output>

    <important_points>
    - Requires a valid event ID.
    - Does not modify the event.
    - Use find_calendar_events when the event ID is unknown.
    </important_points>
    </description>
    """

    payload = GetEventSchema.model_validate(
        {
            "event_id": event_id,
        }
    )

    return await get_event_details(payload.event_id)


# ==================================================
# 5. POSTPONE CALENDAR EVENT
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def postpone_calendar_event(
    event_id: Annotated[
        str,
        Field(
            min_length=1,
            description="Unique Google Calendar event ID to reschedule.",
        ),
    ],
    new_start: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "New start date or datetime. Use a date for an all-day "
                "event or an ISO datetime for a timed event."
            ),
        ),
    ],
    new_end: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "For an all-day event, the inclusive final date. For a "
                "timed event, the exact end datetime."
            ),
        ),
    ],
) -> dict:
    """
    <description>
    Change the date or time of an existing Google Calendar event.

    <when_to_use>
    - Use when the user wants to postpone an existing meeting.
    - Use when moving an event to another date or time.
    </when_to_use>

    <input>
    - event_id: Required string containing the existing event ID.
    - new_start: Required YYYY-MM-DD date or ISO datetime.
    - new_end: Required inclusive final date for all-day events or exact datetime for timed events.
    </input>

    <working>
    - Retrieves the existing event.
    - Identifies whether it is all-day or timed.
    - Validates the new schedule.
    - Checks that the new start is not in the past.
    - Updates the event while preserving other properties.
    </working>

    <output>
    - Updated event details.
    - Event ID and new schedule.
    - Operation status.
    </output>

    <important_points>
    - New start must precede new end.
    - All-day end dates are inclusive.
    - Preserve the intended timezone.
    - Use edit_calendar_event for general property changes.
    </important_points>
    </description>
    """

    payload = PostponeEventSchema.model_validate(
        {
            "event_id": event_id,
            "new_start": new_start,
            "new_end": new_end,
        }
    )

    existing = await get_event_details(payload.event_id)
    is_all_day = "date" in existing.get("start", {})

    if is_all_day:
        parsed_start = resolve_date_expression(payload.new_start)
        parsed_end_inclusive = resolve_date_expression(payload.new_end)

        validate_event_start_not_in_past(
            parsed_start,
            all_day=True,
            field_name="New event start",
        )

        if parsed_end_inclusive < parsed_start:
            raise ValueError("The inclusive all-day end date cannot be before start.")

        parsed_end = parsed_end_inclusive + timedelta(days=1)

    else:
        parsed_start = parse_datetime(payload.new_start)
        parsed_end = parse_datetime(payload.new_end)

        validate_event_start_not_in_past(
            parsed_start,
            all_day=False,
            field_name="New event start",
        )

    updated_event = await postpone_event(
        payload.event_id,
        parsed_start,
        parsed_end,
        existing_event=existing,
    )

    if is_all_day:
        return {
            "success": True,
            "event": updated_event,
            "user_visible_range": {
                "start_date": parsed_start.isoformat(),
                "end_date_inclusive": parsed_end_inclusive.isoformat(),
            },
        }

    return {
        "success": True,
        "event": updated_event,
    }


# ==================================================
# 6. SEARCH CALENDAR EVENTS
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def find_calendar_events(
    start: Annotated[
        str,
        Field(
            min_length=1,
            description="Inclusive beginning of the event search range. Accepts an ISO date, ISO datetime, or supported natural date expression.",
        ),
    ],
    end: Annotated[
        str,
        Field(
            min_length=1,
            description="End of the event search range. Accepts an ISO date, ISO datetime, or supported natural date expression. Must resolve to a value after start.",
        ),
    ],
    title: Annotated[
        str | None,
        Field(
            default=None,
            max_length=200,
            description="Optional full or partial event title filter. Matching is case-insensitive and uses substring matching. Leave unset to retrieve all events in the range.",
        ),
    ] = None,
) -> list:
    """
    <description>
    Find Google Calendar events within a specified date or datetime range.

    <when_to_use>
    - Use when the user wants upcoming or previous meetings.
    - Use when searching events for a particular day, week, or month.
    - Use when the user provides an event title.
    </when_to_use>

    <input>
    - start: Required ISO date, ISO datetime, or supported natural date expression.
    - end: Required ISO date, ISO datetime, or supported natural date expression.
    - title: Optional string, maximum 200 characters.
    </input>

    <working>
    - Validates the requested date range.
    - Retrieves events within that range.
    - Applies case-insensitive partial title matching when provided.
    - Returns matching events chronologically.
    </working>

    <output>
    - Matching event IDs and titles.
    - Event descriptions and locations.
    - Start and end information.
    - Other available event details.
    </output>

    <important_points>
    - start and end are required.
    - Date-only end includes the entire final date.
    - Retrieval limits apply.
    - Use get_calendar_event for complete details.
    </important_points>
    </description>
    """

    payload = SearchEventsSchema.model_validate(
        {
            "start": start,
            "end": end,
            "title": title,
        }
    )

    start_datetime, end_datetime = parse_search_range(
        payload.start,
        payload.end,
    )

    return await search_events(
        start_datetime,
        end_datetime,
        payload.title,
    )


# ==================================================
# 7. FIND SIMILAR CALENDAR EVENTS
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def find_similar_calendar_events(
    title: Annotated[
        str,
        Field(
            min_length=1,
            max_length=200,
            description="Event title or search phrase used to identify events with similar names. Maximum 200 characters.",
        ),
    ],
    start: Annotated[
        str,
        Field(
            min_length=1,
            description="Beginning of the search range. Accepts an ISO date, ISO datetime, or supported natural date expression.",
        ),
    ],
    end: Annotated[
        str,
        Field(
            min_length=1,
            description="End of the search range. Accepts an ISO date, ISO datetime, or supported natural date expression.",
        ),
    ],
) -> list:
    """
    <description>
    Find calendar events with titles similar to a given search phrase.

    <when_to_use>
    - Use when the exact event title is unknown.
    - Use when the user remembers only part of an event title.
    - Use when searching for events with similar names.
    </when_to_use>

    <input>
    - title: Required string, 1–200 characters.
    - start: Required ISO date, ISO datetime, or supported natural date expression.
    - end: Required ISO date, ISO datetime, or supported natural date expression.
    </input>

    <working>
    - Validates the search phrase and date range.
    - Retrieves events within the requested period.
    - Compares event titles using character-sequence similarity.
    - Ranks matching events by similarity.
    </working>

    <output>
    - Matching event details.
    - Event IDs and titles.
    - Similarity scores.
    </output>

    <important_points>
    - All three inputs are required.
    - Results depend on the selected date range.
    - Matching uses title similarity, not meaning.
    - Retrieval limits apply.
    - Use get_calendar_event to inspect a result.
    </important_points>
    </description>
    """

    payload = SimilarEventsSchema.model_validate(
        {
            "title": title,
            "start": start,
            "end": end,
        }
    )

    start_datetime, end_datetime = parse_search_range(
        payload.start,
        payload.end,
    )

    return await find_similar_events(
        payload.title,
        start_datetime,
        end_datetime,
    )


# ==================================================
# 8. GET CALENDAR OVERVIEW
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def get_calendar_overview(
    period: Annotated[
        Literal["day", "week", "month"],
        Field(
            description="Calendar aggregation period. Supported values: day, week, month.",
        ),
    ],
    value: Annotated[
        str | None,
        Field(
            default=None,
            description="Optional date or period expression identifying the requested period. Examples include today, tomorrow, next week, and November 2026. Defaults to the current period.",
        ),
    ] = None,
) -> dict:
    """
    <description>
    Generate a calendar overview for a selected day, week, or month.

    <when_to_use>
    - Use when the user requests a daily, weekly, or monthly schedule.
    - Use when reviewing upcoming calendar commitments.
    - Use when checking the number of meetings in a period.
    </when_to_use>

    <input>
    - period: Required literal value: day, week, or month.
    - value: Optional string containing a date or period expression.
    - Examples: today, tomorrow, next week, November 2026.
    </input>

    <working>
    - Validates the requested period.
    - Determines the corresponding date range.
    - Retrieves calendar events.
    - Organizes events into the requested overview.
    </working>

    <output>
    - Requested period boundaries.
    - Calendar event details.
    - Daily event groups.
    - Event counts.
    </output>

    <important_points>
    - period accepts only day, week, or month.
    - value defaults to the current period.
    - Multi-day events may appear across multiple dates.
    - Use find_calendar_events for custom date ranges.
    </important_points>
    </description>
    """

    payload = CalendarOverviewSchema.model_validate(
        {
            "period": period,
            "value": value,
        }
    )

    return await get_calendar_summary(
        payload.period,
        payload.value,
    )


# ==================================================
# 9. CHECK CALENDAR AVAILABILITY
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def check_calendar_availability(
    start: Annotated[
        str,
        Field(
            min_length=1,
            description="Start of the availability interval. Provide an ISO datetime with a date and time.",
        ),
    ],
    end: Annotated[
        str,
        Field(
            min_length=1,
            description="End of the availability interval. Provide an ISO datetime with a date and time. Must occur after start.",
        ),
    ],
) -> dict:
    """
    <description>
    Check whether a specified date and time range contains calendar commitments.

    <when_to_use>
    - Use when the user asks whether they are free at a particular time.
    - Use before scheduling a meeting.
    - Use when checking overlapping calendar events.
    </when_to_use>

    <input>
    - start: Required ISO 8601 datetime with date, time, and timezone.
    - end: Required ISO 8601 datetime with date, time, and timezone.
    - end must be later than start.
    </input>

    <working>
    - Validates the requested time range.
    - Queries Google Calendar FreeBusy.
    - Retrieves existing busy periods.
    - Checks for overlapping commitments.
    </working>

    <output>
    - Availability status.
    - Existing busy periods.
    - Requested start and end.
    - Relevant calendar information.
    </output>

    <important_points>
    - Both inputs are required.
    - Use unambiguous timezone-aware datetimes.
    - This tool only checks availability.
    - It does not create or reserve events.
    </important_points>
    </description>
    """

    payload = AvailabilitySchema.model_validate(
        {
            "start": start,
            "end": end,
        }
    )

    return await check_availability(
        parse_datetime(payload.start),
        parse_datetime(payload.end),
    )


# ==================================================
# 10. SUGGEST AVAILABLE SLOTS
# ==================================================


@mcp.tool()
@handle_tool_errors
@with_calendar_timezone
async def suggest_available_slots(
    start: Annotated[
        str,
        Field(
            min_length=1,
            description=("Start boundary as an ISO 8601 datetime with timezone."),
        ),
    ],
    end: Annotated[
        str,
        Field(
            min_length=1,
            description=(
                "End of the search range. A date-only end includes that whole day; "
                "an ISO datetime is an exact boundary."
            ),
        ),
    ],
    duration_minutes: Annotated[
        int,
        Field(
            default=60,
            gt=0,
            le=1440,
            description="Exact duration of each suggested slot in minutes.",
        ),
    ] = 60,
    slot_interval_minutes: Annotated[
        int,
        Field(
            default=15,
            gt=0,
            le=1440,
            description="Minutes between consecutive candidate start times.",
        ),
    ] = 15,
    max_suggestions: Annotated[
        int,
        Field(
            default=10,
            ge=1,
            le=50,
            description="Maximum number of candidate slots to return.",
        ),
    ] = 10,
    workday_start_time: Annotated[
        str | None,
        Field(
            default=None,
            description="Optional daily working-hours start in HH:MM format.",
        ),
    ] = None,
    workday_end_time: Annotated[
        str | None,
        Field(
            default=None,
            description="Optional daily working-hours end in HH:MM format.",
        ),
    ] = None,
    exclude_weekends: Annotated[
        bool,
        Field(
            default=False,
            description=(
                "Skip Saturdays and Sundays. Without workday times, "
                "search the full weekday portions of the requested range."
            ),
        ),
    ] = False,
) -> list:
    """
    <description>
    Find suitable free time slots within a specified calendar date or datetime range.

    <when_to_use>
    - Use when the user wants alternative meeting times.
    - Use when finding available slots during working hours.
    - Use when a meeting requires a specific duration.
    </when_to_use>

    <input>
    - start: Required ISO 8601 datetime with timezone.
    - end: Required ISO date or ISO datetime.
    - duration_minutes: Integer, 1–1440, default 60.
    - slot_interval_minutes: Integer, 1–1440, default 15.
    - max_suggestions: Integer, 1–50, default 10.
    - workday_start_time: Optional HH:MM string.
    - workday_end_time: Optional HH:MM string.
    - exclude_weekends: Boolean, default false.
    </input>

    <working>
    - Retrieves existing busy periods.
    - Generates possible meeting start times.
    - Checks candidates against existing commitments.
    - Applies working-hour and weekend restrictions when provided.
    </working>

    <output>
    - Suggested available start and end times.
    - List of candidate meeting slots.
    </output>

    <important_points>
    - End boundary is exclusive.
    - Working-hour values must use HH:MM.
    - Suggestions do not reserve or create events.
    - Check availability again before creating an event.
    </important_points>
    </description>
    """

    payload = AvailableSlotsSchema.model_validate(
        {
            "start": start,
            "end": end,
            "duration_minutes": duration_minutes,
            "slot_interval_minutes": slot_interval_minutes,
            "max_suggestions": max_suggestions,
            "workday_start_time": workday_start_time,
            "workday_end_time": workday_end_time,
            "exclude_weekends": exclude_weekends,
        }
    )

    start_value, end_value = parse_search_range(
        payload.start,
        payload.end,
    )

    return await get_available_slots(
        start_value,
        end_value,
        payload.duration_minutes,
        payload.slot_interval_minutes,
        payload.max_suggestions,
        payload.workday_start_time,
        payload.workday_end_time,
        payload.exclude_weekends,
    )


# ==================================================
# 11. LIST CALENDARS
# ==================================================


@mcp.tool()
@handle_tool_errors
async def get_calendar_list() -> list:
    """
    <description>
    Retrieve the calendars accessible through the authenticated Google account.

    <when_to_use>
    - Use when the user wants to see available calendars.
    - Use when identifying calendars before scheduling an event.
    </when_to_use>

    <input>
    - No input parameters are required.
    </input>

    <working>
    - Connects to the authenticated Google Calendar account.
    - Retrieves accessible calendars.
    - Extracts calendar IDs, display names, primary status, and timezones.
    - Returns the calendar information as a list.
    </working>

    <output>
    - Calendar IDs.
    - Calendar display names.
    - Primary-calendar status.
    - Calendar timezone when available.
    </output>

    <important_points>
    - Requires valid Google Calendar authentication.
    - Returns calendars accessible to the account.
    - Does not create, update, or delete calendars.
    - Use the returned calendar ID when another tool supports calendar selection.
    </important_points>
    </description>
    """

    calendars = await list_calendars()

    return [
        {
            "id": calendar.get("id"),
            "summary": calendar.get("summary"),
            "primary": calendar.get("primary", False),
            "timeZone": calendar.get("timeZone"),
        }
        for calendar in calendars
    ]


@mcp.tool()
@handle_tool_errors
async def google_calendar_timezone(
    calendar_id: str = "primary",
) -> dict:
    """
    <description>
    Retrieve the configured timezone of a Google Calendar.

    <when_to_use>
    - Use when the user asks about a calendar's timezone.
    - Use when checking timezone settings before working with events.
    - Use when identifying the timezone of a selected calendar.
    </when_to_use>

    <input>
    - calendar_id: String containing the Google Calendar ID.
    - Default value: primary.
    - Use primary for the authenticated user's primary calendar.
    </input>

    <working>
    - Connects to the authenticated Google Calendar service.
    - Requests calendar information using calendar_id.
    - Retrieves the calendar's display name and timezone.
    </working>

    <output>
    - calendar_id: Google Calendar ID.
    - calendar_name: Calendar display name.
    - calendar_timezone: Configured timezone.
    </output>

    <important_points>
    - calendar_id defaults to primary.
    - Requires valid Google Calendar authentication.
    - Returns information for the selected calendar.
    - Does not change timezone settings.
    </important_points>
    </description>
    """

    async with await get_calendar_service() as service:

        response = await service.get(f"/users/me/calendarList/{calendar_id}")

        response.raise_for_status()
        calendar = response.json()

    return {
        "calendar_id": calendar.get("id"),
        "calendar_name": calendar.get("summary"),
        "calendar_timezone": calendar.get("timeZone"),
    }


# ==================================================
# SERVER ENTRY POINT
# ==================================================
if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", "8000")),
    )
