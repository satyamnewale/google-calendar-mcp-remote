
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock

import httpx
import pytest

from errors.exceptions import (
    CalendarConcurrencyError,
    CalendarResultLimitExceededError,
)
from services import calendar_service


TZ = ZoneInfo("Asia/Kolkata")


def dt(day, hour=0):
    return datetime(
        2026,
        11,
        day,
        hour,
        0,
        tzinfo=TZ,
    )


def make_response(data=None, status_code=200):
    return httpx.Response(
        status_code=status_code,
        json=data if data is not None else {},
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_event_by_id(monkeypatch, mock_http_client):
    expected = {
        "id": "event_001",
        "summary": "Team Meeting",
    }

    mock_http_client.get.return_value = make_response(expected)

    result = await calendar_service.get_event_by_id("event_001")

    assert result == expected

    mock_http_client.get.assert_awaited_once_with(
        "/calendars/primary/events/event_001"
    )

    assert mock_http_client.closed is True


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_in_range(monkeypatch, mock_http_client):
    expected = [
        {"id": "event_001"},
        {"id": "event_002"},
    ]

    mock_http_client.get.return_value = make_response(
        {"items": expected}
    )

    result = await calendar_service.list_events_in_range(
        dt(10),
        dt(11),
    )

    assert result == expected

    args, kwargs = mock_http_client.get.call_args

    assert args == ("/calendars/primary/events",)

    assert kwargs["params"]["timeMin"] == dt(10).isoformat()
    assert kwargs["params"]["timeMax"] == dt(11).isoformat()
    assert kwargs["params"]["singleEvents"] is True
    assert kwargs["params"]["orderBy"] == "startTime"


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_rejects_invalid_range():
    with pytest.raises(
        ValueError,
        match="End date must be after start date",
    ):
        await calendar_service.list_events_in_range(
            dt(11),
            dt(10),
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_requires_timezone_aware_datetimes():
    with pytest.raises(ValueError, match="timezone-aware"):
        await calendar_service.list_events_in_range(
            datetime(2026, 11, 10),
            datetime(2026, 11, 11),
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_rejects_invalid_max_results():
    with pytest.raises(ValueError, match="max_results"):
        await calendar_service.list_events_in_range(
            dt(10),
            dt(11),
            max_results=0,
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_handles_pagination(mock_http_client):
    mock_http_client.get.side_effect = [
        make_response({
            "items": [{"id": "event_001"}],
            "nextPageToken": "page_2",
        }),
        make_response({
            "items": [{"id": "event_002"}],
        }),
    ]

    result = await calendar_service.list_events_in_range(
        dt(10),
        dt(11),
        max_results=10,
    )

    assert [event["id"] for event in result] == [
        "event_001",
        "event_002",
    ]

    assert mock_http_client.get.await_count == 2

    second_params = mock_http_client.get.await_args_list[1].kwargs["params"]

    assert second_params["pageToken"] == "page_2"


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_events_stops_at_max_results(mock_http_client):
    mock_http_client.get.return_value = make_response({
        "items": [
            {"id": "event_001"},
            {"id": "event_002"},
        ],
        "nextPageToken": "another_page",
    })

    with pytest.raises(CalendarResultLimitExceededError):
        await calendar_service.list_events_in_range(
            dt(10),
            dt(11),
            max_results=2,
        )

    assert mock_http_client.get.await_count == 1


@pytest.mark.services
@pytest.mark.asyncio
async def test_insert_calendar_event(mock_http_client):
    expected = {
        "id": "new_event",
        "summary": "New Meeting",
    }

    body = {
        "summary": "New Meeting",
    }

    mock_http_client.post.return_value = make_response(expected)

    result = await calendar_service.insert_calendar_event(body)

    assert result == expected

    mock_http_client.post.assert_awaited_once_with(
        "/calendars/primary/events",
        json=body,
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_calendar_event_gets_then_updates_full_resource(
    mock_http_client,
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

    mock_http_client.get.return_value = make_response(existing)
    mock_http_client.put.return_value = make_response(updated)

    result = await calendar_service.update_calendar_event(
        "event_001",
        {"summary": "New title"},
    )

    assert result == updated

    mock_http_client.get.assert_awaited_once_with(
        "/calendars/primary/events/event_001"
    )

    mock_http_client.put.assert_awaited_once()

    kwargs = mock_http_client.put.call_args.kwargs

    assert kwargs["json"]["summary"] == "New title"
    assert kwargs["json"]["description"] == "Keep this description"
    assert kwargs["headers"]["If-Match"] == '"etag-001"'


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_calendar_event_uses_supplied_existing_event(
    mock_http_client,
):
    existing = {
        "id": "event_001",
        "etag": '"etag-001"',
        "summary": "Old",
    }

    mock_http_client.put.return_value = make_response({
        "id": "event_001",
        "summary": "New",
    })

    result = await calendar_service.update_calendar_event(
        "event_001",
        {"summary": "New"},
        existing_event=existing,
    )

    assert result["summary"] == "New"

    mock_http_client.get.assert_not_awaited()
    mock_http_client.put.assert_awaited_once()


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_rejects_missing_etag(mock_http_client):
    with pytest.raises(CalendarConcurrencyError):
        await calendar_service.update_calendar_event(
            "event_001",
            {"summary": "New title"},
            existing_event={
                "id": "event_001",
                "summary": "Old title",
            },
        )

    mock_http_client.put.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_calendar_event(mock_http_client):
    mock_http_client.get.return_value = make_response({
        "id": "event_001",
        "etag": '"etag-001"',
    })

    mock_http_client.delete.return_value = httpx.Response(
        status_code=204,
    )

    result = await calendar_service.delete_calendar_event("event_001")

    assert result == {
        "success": True,
        "event_id": "event_001",
        "message": "Event deleted successfully.",
    }

    kwargs = mock_http_client.delete.call_args.kwargs

    assert kwargs["headers"]["If-Match"] == '"etag-001"'


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_rejects_missing_etag(mock_http_client):
    mock_http_client.get.return_value = make_response({
        "id": "event_001",
    })

    with pytest.raises(CalendarConcurrencyError):
        await calendar_service.delete_calendar_event("event_001")

    mock_http_client.delete.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars(mock_http_client):
    expected = [
        {
            "id": "primary",
            "summary": "My Calendar",
        }
    ]

    mock_http_client.get.return_value = make_response({
        "items": expected,
    })

    result = await calendar_service.list_calendars()

    assert result == expected

    mock_http_client.get.assert_awaited_once()


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars_handles_pagination(mock_http_client):
    mock_http_client.get.side_effect = [
        make_response({
            "items": [{"id": "primary"}],
            "nextPageToken": "page_2",
        }),
        make_response({
            "items": [{"id": "work"}],
        }),
    ]

    result = await calendar_service.list_calendars()

    assert [item["id"] for item in result] == [
        "primary",
        "work",
    ]

    assert mock_http_client.get.await_count == 2

    assert (
        mock_http_client.get.await_args_list[1].kwargs["params"]["pageToken"]
        == "page_2"
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_list_calendars_stops_repeated_page_token(mock_http_client):
    mock_http_client.get.side_effect = [
        make_response({
            "items": [{"id": "primary"}],
            "nextPageToken": "same",
        }),
        make_response({
            "items": [{"id": "work"}],
            "nextPageToken": "same",
        }),
    ]

    with pytest.raises(RuntimeError, match="repeated calendar-list"):
        await calendar_service.list_calendars()

    assert mock_http_client.get.await_count == 2


@pytest.mark.services
@pytest.mark.asyncio
async def test_api_error_is_propagated(mock_http_client):
    mock_http_client.get.return_value = make_response(
        {"error": {"message": "Not found"}},
        status_code=404,
    )

    with pytest.raises(httpx.HTTPStatusError):
        await calendar_service.get_event_by_id("missing")

