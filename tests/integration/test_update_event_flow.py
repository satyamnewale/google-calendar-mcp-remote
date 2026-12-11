
from unittest.mock import AsyncMock, patch
import pytest
from fastmcp.exceptions import ToolError
from datetime import datetime
from zoneinfo import ZoneInfo
from utils import datetime_utils
import server

# fixture
@pytest.fixture(autouse=True)
def freeze_calendar_time(monkeypatch):
    monkeypatch.setattr(
        datetime_utils,
        "get_now",
        lambda: datetime(
            2026,
            11,
            1,
            8,
            0,
            tzinfo=ZoneInfo("UTC"),
        ),
    )
    
@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_title():
    with patch(
        "server.update_event",
        new_callable=AsyncMock,
        return_value={
            "id": "event_001",
            "summary": "Updated Meeting",
        },
    ) as mock_update:
        result = await server.edit_calendar_event(
            event_id="event_001",
            updates={"summary": "Updated Meeting"},
        )

    assert result["id"] == "event_001"

    mock_update.assert_awaited_once_with(
        "event_001",
        {"summary": "Updated Meeting"},
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_description_and_location():
    updates = {
        "description": "Updated agenda",
        "location": "Conference Room",
    }

    with patch(
        "server.update_event",
        new_callable=AsyncMock,
        return_value={"id": "event_001"},
    ) as mock_update:
        result = await server.edit_calendar_event(
            event_id="event_001",
            updates=updates,
        )

    assert result["id"] == "event_001"
    mock_update.assert_awaited_once_with("event_001", updates)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_schedule():
    updates = {
        "start": {
            "dateTime": "2026-11-10T12:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-11-10T13:00:00+05:30",
        },
    }

    with patch(
        "server.update_event",
        new_callable=AsyncMock,
        return_value={"id": "event_001"},
    ) as mock_update:
        result = await server.edit_calendar_event(
            event_id="event_001",
            updates=updates,
        )

    assert result["id"] == "event_001"
    mock_update.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_invalid_id():
    with (
        patch(
            "server.update_event",
            new_callable=AsyncMock,
        ) as mock_update,
        pytest.raises(ToolError),
    ):
        await server.edit_calendar_event(
            event_id="",
            updates={"summary": "Updated Meeting"},
        )

    mock_update.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_empty_updates():
    with (
        patch(
            "server.update_event",
            new_callable=AsyncMock,
        ) as mock_update,
        pytest.raises(ToolError),
    ):
        await server.edit_calendar_event(
            event_id="event_001",
            updates={},
        )

    mock_update.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_unsupported_field():
    with (
        patch(
            "server.update_event",
            new_callable=AsyncMock,
        ) as mock_update,
        pytest.raises(ToolError),
    ):
        await server.edit_calendar_event(
            event_id="event_001",
            updates={"invalid_field": "value"},
        )

    mock_update.assert_not_awaited()

@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_rejects_past_timed_start():
    with (
        patch(
            "server.update_event",
            new_callable=AsyncMock,
        ) as mock_update,
        pytest.raises(ToolError),
    ):
        await server.edit_calendar_event(
            event_id="event_001",
            updates={
                "start": {
                    "dateTime": "2026-10-31T10:00:00+05:30",
                },
                "end": {
                    "dateTime": "2026-10-31T11:00:00+05:30",
                },
            },
        )

    mock_update.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_update_event_rejects_past_all_day_start():
    with (
        patch(
            "server.update_event",
            new_callable=AsyncMock,
        ) as mock_update,
        pytest.raises(ToolError),
    ):
        await server.edit_calendar_event(
            event_id="event_001",
            updates={
                "start": {
                    "date": "2026-10-31",
                },
                "end": {
                    "date": "2026-11-01",
                },
            },
        )

    mock_update.assert_not_awaited()