from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import pytest

from conftest import make_response
from errors.exceptions import (
    CalendarConcurrencyError,
    CalendarResultLimitExceededError,
)
from services import calendar_service


TZ = ZoneInfo("Asia/Kolkata")


# ---------------------------------------------------------
# Helpers and fixtures
# ---------------------------------------------------------

def dt(day, hour=0):
    return datetime(
        2026,
        11,
        day,
        hour,
        0,
        tzinfo=TZ,
    )


@pytest.fixture
def mock_calendar_http_client(
    monkeypatch,
    mock_http_client,
):
    """
    Replace the async HTTPX client factory used by
    calendar_service.
    """

    async def fake_get_calendar_service():
        return mock_http_client

    monkeypatch.setattr(
        calendar_service,
        "get_calendar_service",
        fake_get_calendar_service,
    )

    return mock_http_client


# ---------------------------------------------------------
# get_event_by_id
# ---------------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_get_event_by_id(
    mock_calendar_http_client,
):

    expected = {
        "id": "event_001",
        "summary": "Team Meeting",
    }

    mock_calendar_http_client.get.return_value = make_response(
        expected,
        method="GET",
    )

    result = await calendar_service.get_event_by_id(
        "event_001"
    )

    assert result == expected

    mock_calendar_http_client.get.assert_called_once_with(
        "/calendars/primary/events/event_001"
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_event_by_id_encodes_event_id(
    mock_calendar_http_client,
):

    expected = {
        "id": "event/001",
        "summary": "Team Meeting",
    }

    mock_calendar_http_client.get.return_value = make_response(
        expected,
        method="GET",
    )

    result = await calendar_service.get_event_by_id(
        "event/001"
    )

    assert result == expected

    called_url = (
        mock_calendar_http_client.get.call_args.args[0]
    )

    assert called_url.endswith("event%2F001")


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_event_by_id_propagates_api_error(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.return_value = make_response(
        {
            "error": {
                "message": "Not found",
            }
        },
        status_code=404,
        method="GET",
    )

    with pytest.raises(httpx.HTTPStatusError):
        await calendar_service.get_event_by_id(
            "missing"
        )


# ---------------------------------------------------------
# list_events_in_range
# ---------------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_in_range(
    mock_calendar_http_client,
):

    expected = [
        {"id": "event_001"},
        {"id": "event_002"},
    ]

    mock_calendar_http_client.get.return_value = make_response(
        {
            "items": expected,
        },
        method="GET",
    )

    result = await calendar_service.list_events_in_range(
        dt(10),
        dt(11),
    )

    assert result == expected

    mock_calendar_http_client.get.assert_called_once()

    call_args = (
        mock_calendar_http_client.get.call_args
    )

    assert call_args.args[0] == (
        "/calendars/primary/events"
    )

    params = call_args.kwargs["params"]

    assert params["timeMin"] == dt(10).isoformat()
    assert params["timeMax"] == dt(11).isoformat()
    assert params["singleEvents"] is True
    assert params["orderBy"] == "startTime"
    assert params["showDeleted"] is False


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_rejects_invalid_range(
    mock_calendar_http_client,
):

    with pytest.raises(
        ValueError,
        match="End date must be after start date",
    ):

        await calendar_service.list_events_in_range(
            dt(11),
            dt(10),
        )

    mock_calendar_http_client.get.assert_not_called()


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_requires_datetime_values(
    mock_calendar_http_client,
):

    with pytest.raises(
        ValueError,
        match="start_date must be a datetime",
    ):

        await calendar_service.list_events_in_range(
            "2026-11-10",
            dt(11),
        )

    mock_calendar_http_client.get.assert_not_called()


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_requires_timezone_aware_datetimes(
    mock_calendar_http_client,
):

    with pytest.raises(
        ValueError,
        match="timezone-aware",
    ):

        await calendar_service.list_events_in_range(
            datetime(2026, 11, 10),
            datetime(2026, 11, 11),
        )

    mock_calendar_http_client.get.assert_not_called()


@pytest.mark.parametrize(
    "max_results",
    [0, -1, True, 100000],
)
@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_rejects_invalid_max_results(
    mock_calendar_http_client,
    max_results,
):

    with pytest.raises(
        ValueError,
        match="max_results",
    ):

        await calendar_service.list_events_in_range(
            dt(10),
            dt(11),
            max_results=max_results,
        )

    mock_calendar_http_client.get.assert_not_called()


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_handles_pagination(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.side_effect = [
        make_response(
            {
                "items": [
                    {"id": "event_001"},
                ],
                "nextPageToken": "page_2",
            },
            method="GET",
        ),
        make_response(
            {
                "items": [
                    {"id": "event_002"},
                ],
            },
            method="GET",
        ),
    ]

    result = await calendar_service.list_events_in_range(
        dt(10),
        dt(11),
        max_results=10,
    )

    assert [
        event["id"]
        for event in result
    ] == [
        "event_001",
        "event_002",
    ]

    assert mock_calendar_http_client.get.call_count == 2

    calls = mock_calendar_http_client.get.call_args_list

    assert calls[0].kwargs["params"]["pageToken"] is None
    assert calls[1].kwargs["params"]["pageToken"] == "page_2"


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_stops_at_max_results(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.return_value = make_response(
        {
            "items": [
                {"id": "event_001"},
                {"id": "event_002"},
            ],
            "nextPageToken": "another_page",
        },
        method="GET",
    )

    with pytest.raises(CalendarResultLimitExceededError):

        await calendar_service.list_events_in_range(
            dt(10),
            dt(11),
            max_results=2,
        )

    assert mock_calendar_http_client.get.call_count == 1


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_includes_cancelled_when_requested(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.return_value = make_response(
        {
            "items": [],
        },
        method="GET",
    )

    await calendar_service.list_events_in_range(
        dt(10),
        dt(11),
        include_cancelled=True,
    )

    params = (
        mock_calendar_http_client.get.call_args.kwargs["params"]
    )

    assert params["showDeleted"] is True


# ---------------------------------------------------------
# insert_calendar_event
# ---------------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_insert_calendar_event(
    mock_calendar_http_client,
):

    expected = {
        "id": "new_event",
        "summary": "New Meeting",
    }

    body = {
        "summary": "New Meeting",
    }

    mock_calendar_http_client.post.return_value = make_response(
        expected,
        method="POST",
    )

    result = await calendar_service.insert_calendar_event(
        body
    )

    assert result == expected

    mock_calendar_http_client.post.assert_called_once_with(
        "/calendars/primary/events",
        json=body,
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_insert_calendar_event_propagates_api_error(
    mock_calendar_http_client,
):

    mock_calendar_http_client.post.return_value = make_response(
        {
            "error": {
                "message": "Invalid event",
            }
        },
        status_code=400,
        method="POST",
    )

    with pytest.raises(httpx.HTTPStatusError):

        await calendar_service.insert_calendar_event(
            {
                "summary": "Invalid event",
            }
        )


# ---------------------------------------------------------
# update_calendar_event
# ---------------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_update_calendar_event_gets_then_updates_full_resource(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
        "summary": "Old title",
        "description": "Keep this description",
        "start": {
            "dateTime": "2026-11-10T10:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-11-10T11:00:00+05:30",
        },
    }

    updated = {
        **existing,
        "summary": "New title",
    }

    mock_calendar_http_client.get.return_value = make_response(
        existing,
        method="GET",
    )

    mock_calendar_http_client.put.return_value = make_response(
        updated,
        method="PUT",
    )

    result = await calendar_service.update_calendar_event(
        "event_001",
        {
            "summary": "New title",
        },
    )

    assert result == updated

    mock_calendar_http_client.get.assert_called_once()

    mock_calendar_http_client.put.assert_called_once()

    put_call = mock_calendar_http_client.put.call_args

    assert put_call.args[0] == (
        "/calendars/primary/events/event_001"
    )

    assert put_call.kwargs["json"]["summary"] == "New title"

    assert (
        put_call.kwargs["json"]["description"]
        == "Keep this description"
    )

    assert put_call.kwargs["headers"]["If-Match"] == (
        '"etag-001"'
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_calendar_event_uses_supplied_existing_event(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
        "summary": "Old",
    }

    updated = {
        "id": "event_001",
        "summary": "New",
    }

    mock_calendar_http_client.put.return_value = make_response(
        updated,
        method="PUT",
    )

    result = await calendar_service.update_calendar_event(
        "event_001",
        {
            "summary": "New",
        },
        existing_event=existing,
    )

    assert result == updated

    mock_calendar_http_client.get.assert_not_called()

    mock_calendar_http_client.put.assert_called_once()

    assert (
        mock_calendar_http_client.put.call_args.kwargs[
            "headers"
        ]["If-Match"]
        == '"etag-001"'
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_rejects_missing_etag(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "summary": "Old",
    }

    with pytest.raises(CalendarConcurrencyError):

        await calendar_service.update_calendar_event(
            "event_001",
            {
                "summary": "New title",
            },
            existing_event=existing,
        )

    mock_calendar_http_client.put.assert_not_called()


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_propagates_http_error(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
        "summary": "Old",
    }

    mock_calendar_http_client.put.return_value = make_response(
        {
            "error": {
                "message": "Precondition failed",
            }
        },
        status_code=412,
        method="PUT",
    )

    with pytest.raises(httpx.HTTPStatusError):

        await calendar_service.update_calendar_event(
            "event_001",
            {
                "summary": "New",
            },
            existing_event=existing,
        )


# ---------------------------------------------------------
# delete_calendar_event
# ---------------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_calendar_event(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
    }

    mock_calendar_http_client.get.return_value = make_response(
        existing,
        method="GET",
    )

    mock_calendar_http_client.delete.return_value = make_response(
        status_code=204,
        method="DELETE",
    )

    result = await calendar_service.delete_calendar_event(
        "event_001"
    )

    assert result == {
        "success": True,
        "event_id": "event_001",
        "message": "Event deleted successfully.",
    }

    mock_calendar_http_client.get.assert_called_once()

    mock_calendar_http_client.delete.assert_called_once()

    delete_call = mock_calendar_http_client.delete.call_args

    assert delete_call.args[0] == (
        "/calendars/primary/events/event_001"
    )

    assert delete_call.kwargs["headers"]["If-Match"] == (
        '"etag-001"'
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_uses_supplied_existing_event(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
    }

    mock_calendar_http_client.delete.return_value = make_response(
        status_code=204,
        method="DELETE",
    )

    result = await calendar_service.delete_calendar_event(
        "event_001",
        existing_event=existing,
    )

    assert result["success"] is True

    mock_calendar_http_client.get.assert_not_called()

    mock_calendar_http_client.delete.assert_called_once()

    assert (
        mock_calendar_http_client.delete.call_args.kwargs[
            "headers"
        ]["If-Match"]
        == '"etag-001"'
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_rejects_missing_etag(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "summary": "Old",
    }

    with pytest.raises(CalendarConcurrencyError):

        await calendar_service.delete_calendar_event(
            "event_001",
            existing_event=existing,
        )

    mock_calendar_http_client.delete.assert_not_called()


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_propagates_http_error(
    mock_calendar_http_client,
):

    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
    }

    mock_calendar_http_client.delete.return_value = make_response(
        {
            "error": {
                "message": "Precondition failed",
            }
        },
        status_code=412,
        method="DELETE",
    )

    with pytest.raises(httpx.HTTPStatusError):

        await calendar_service.delete_calendar_event(
            "event_001",
            existing_event=existing,
        )


# ---------------------------------------------------------
# list_calendars
# ---------------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars(
    mock_calendar_http_client,
):

    expected = [
        {
            "id": "primary",
            "summary": "My Calendar",
        }
    ]

    mock_calendar_http_client.get.return_value = make_response(
        {
            "items": expected,
        },
        method="GET",
    )

    result = await calendar_service.list_calendars()

    assert result == expected

    mock_calendar_http_client.get.assert_called_once_with(
        "/users/me/calendarList",
        params={
            "maxResults": 250,
            "pageToken": None,
        },
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars_returns_empty_list_when_no_items(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.return_value = make_response(
        {},
        method="GET",
    )

    result = await calendar_service.list_calendars()

    assert result == []


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars_handles_pagination(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.side_effect = [
        make_response(
            {
                "items": [
                    {
                        "id": "primary",
                        "summary": "Personal",
                    }
                ],
                "nextPageToken": "page_2",
            },
            method="GET",
        ),
        make_response(
            {
                "items": [
                    {
                        "id": "work",
                        "summary": "Work",
                    }
                ],
            },
            method="GET",
        ),
    ]

    result = await calendar_service.list_calendars()

    assert [
        item["id"]
        for item in result
    ] == [
        "primary",
        "work",
    ]

    assert mock_calendar_http_client.get.call_count == 2

    calls = mock_calendar_http_client.get.call_args_list

    assert calls[0].kwargs["params"]["pageToken"] is None

    assert calls[1].kwargs["params"]["pageToken"] == "page_2"


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars_stops_repeated_page_token(
    mock_calendar_http_client,
):

    mock_calendar_http_client.get.side_effect = [
        make_response(
            {
                "items": [
                    {
                        "id": "primary",
                    }
                ],
                "nextPageToken": "repeated_token",
            },
            method="GET",
        ),
        make_response(
            {
                "items": [
                    {
                        "id": "work",
                    }
                ],
                "nextPageToken": "repeated_token",
            },
            method="GET",
        ),
    ]

    with pytest.raises(
        RuntimeError,
        match="repeated calendar-list",
    ):

        await calendar_service.list_calendars()

    assert mock_calendar_http_client.get.call_count == 2