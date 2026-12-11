
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

import pytest
from fastmcp.exceptions import ToolError

import server
from datetime import datetime
from utils import datetime_utils

TZ = ZoneInfo("Asia/Kolkata")

# fixture
@pytest.fixture(autouse=True)
def freeze_calendar_time(monkeypatch):
    monkeypatch.setattr(
        datetime_utils,
        "get_now",
        lambda: datetime(
            2026, 11, 1, 8, 0,
            tzinfo=TZ,
        ),
    )

@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_timed_event():
    existing = {
        "id": "event_001",
        "start": {
            "dateTime": "2026-11-10T10:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-11-10T11:00:00+05:30",
        },
    }

    expected = {
        "id": "event_001",
        "summary": "Team Meeting",
    }

    with (
        patch(
            "server.get_event_details",
            new_callable=AsyncMock,
            return_value=existing,
        ),
        patch(
            "server.postpone_event",
            new_callable=AsyncMock,
            return_value=expected,
        ) as mock_postpone,
    ):
        result = await server.postpone_calendar_event(
            event_id="event_001",
            new_start="2026-11-12T10:00:00+05:30",
            new_end="2026-11-12T11:00:00+05:30",
        )

    assert result["success"] is True
    assert result["event"] == expected
    mock_postpone.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_all_day_event():
    existing = {
        "id": "event_002",
        "start": {
            "date": "2026-11-10",
        },
        "end": {
            "date": "2026-11-11",
        },
    }

    expected = {
        "id": "event_002",
        "summary": "Project Submission",
    }

    with (
        patch(
            "server.get_event_details",
            new_callable=AsyncMock,
            return_value=existing,
        ),
        patch(
            "server.postpone_event",
            new_callable=AsyncMock,
            return_value=expected,
        ) as mock_postpone,
    ):
        result = await server.postpone_calendar_event(
            event_id="event_002",
            new_start="2026-11-12",
            new_end="2026-11-13",
        )

    assert result["success"] is True

    assert result["user_visible_range"] == {
        "start_date": "2026-11-12",
        "end_date_inclusive": "2026-11-13",
    }

    mock_postpone.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_event_invalid_id():
    with pytest.raises(ToolError):
        await server.postpone_calendar_event(
            event_id="",
            new_start="2026-11-12T10:00:00+05:30",
            new_end="2026-11-12T11:00:00+05:30",
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_event_missing_end():
    with pytest.raises(ToolError):
        await server.postpone_calendar_event(
            event_id="event_001",
            new_start="2026-11-12T10:00:00+05:30",
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_event_invalid_datetime():
    with (
        patch(
            "server.get_event_details",
            new_callable=AsyncMock,
            return_value={
                "id": "event_001",
                "start": {
                    "dateTime": "2026-11-10T10:00:00+05:30",
                },
                "end": {
                    "dateTime": "2026-11-10T11:00:00+05:30",
                },
            },
        ),
        pytest.raises(ToolError),
    ):
        await server.postpone_calendar_event(
            event_id="event_001",
            new_start="invalid-date",
            new_end="invalid-date",
        )

@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_timed_event_rejects_past_start():
    existing = {
        "id": "event_001",
        "start": {
            "dateTime": "2026-10-30T10:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-10-30T11:00:00+05:30",
        },
    }

    with (
        patch(
            "server.get_event_details",
            new_callable=AsyncMock,
            return_value=existing,
        ),
        patch(
            "server.postpone_event",
            new_callable=AsyncMock,
        ) as mock_postpone,
        pytest.raises(ToolError),
    ):
        await server.postpone_calendar_event(
            event_id="event_001",
            new_start="2026-10-31T10:00:00+05:30",
            new_end="2026-10-31T11:00:00+05:30",
        )

    mock_postpone.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_postpone_all_day_event_rejects_past_start():
    existing = {
        "id": "event_002",
        "start": {
            "date": "2026-10-30",
        },
        "end": {
            "date": "2026-10-31",
        },
    }

    with (
        patch(
            "server.get_event_details",
            new_callable=AsyncMock,
            return_value=existing,
        ),
        patch(
            "server.postpone_event",
            new_callable=AsyncMock,
        ) as mock_postpone,
        pytest.raises(ToolError),
    ):
        await server.postpone_calendar_event(
            event_id="event_002",
            new_start="2026-10-31",
            new_end="2026-11-01",
        )

    mock_postpone.assert_not_awaited()