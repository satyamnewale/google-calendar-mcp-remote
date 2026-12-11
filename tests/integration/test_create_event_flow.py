
from datetime import timedelta
from unittest.mock import AsyncMock, patch
import pytest
from fastmcp.exceptions import ToolError
import server
from datetime import datetime, timezone
import pytest
from utils import datetime_utils


@pytest.fixture(autouse=True)
def freeze_calendar_time(monkeypatch):
    fixed_now = datetime(
        2026, 11, 1, 0, 0,
        tzinfo=timezone.utc,
    )

    monkeypatch.setattr(
        datetime_utils,
        "get_now",
        lambda: fixed_now,
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_timed_event():
    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": True,
                "busy_periods": [],
            },
        ),
        patch(
            "server.create_event",
            new_callable=AsyncMock,
            return_value={
                "id": "event_001",
                "summary": "Team Meeting",
            },
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Team Meeting",
            start="2026-11-10T10:00:00+05:30",
            end="2026-11-10T11:00:00+05:30",
        )

    assert result["success"] is True
    assert result["event"]["id"] == "event_001"

    mock_create.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_all_day_event():
    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": True,
                "busy_periods": [],
            },
        ),
        patch(
            "server.create_event",
            new_callable=AsyncMock,
            return_value={"id": "event_002"},
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Project Submission",
            start="2026-11-10",
            end="2026-11-11",
            all_day=True,
        )

    assert result["success"] is True
    assert result["user_visible_range"]["start_date"] == "2026-11-10"

    mock_create.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_event_without_end_uses_one_hour():
    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": True,
                "busy_periods": [],
            },
        ) as mock_availability,
        patch(
            "server.create_event",
            new_callable=AsyncMock,
            return_value={"id": "event_003"},
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Quick Meeting",
            start="2026-11-10T10:00:00+05:30",
        )

    assert result["success"] is True

    start, end = mock_availability.await_args.args

    assert end - start == timedelta(hours=1)
    assert mock_create.await_args.kwargs["end"] == end


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_recurring_event():
    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": True,
                "busy_periods": [],
            },
        ),
        patch(
            "server.create_event",
            new_callable=AsyncMock,
            return_value={"id": "event_004"},
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Daily Standup",
            start="2026-11-10T10:00:00+05:30",
            recurrence_frequency="DAILY",
            recurrence_interval=1,
            recurrence_count=7,
        )

    assert result["success"] is True

    assert mock_create.await_args.kwargs["recurrence"] == [
        "RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7"
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_event_conflict_without_approval():
    busy_periods = [
        {
            "start": "2026-11-10T10:00:00+05:30",
            "end": "2026-11-10T11:00:00+05:30",
        }
    ]

    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": False,
                "busy_periods": busy_periods,
            },
        ),
        patch(
            "server.create_event",
            new_callable=AsyncMock,
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Conflicting Meeting",
            start="2026-11-10T10:00:00+05:30",
            end="2026-11-10T11:00:00+05:30",
        )

    assert result["success"] is False
    assert result["conflict"] is True

    mock_create.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_event_conflict_with_approval():
    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": False,
                "busy_periods": [
                    {
                        "start": "2026-11-10T10:00:00+05:30",
                        "end": "2026-11-10T11:00:00+05:30",
                    }
                ],
            },
        ),
        patch(
            "server.create_event",
            new_callable=AsyncMock,
            return_value={"id": "event_005"},
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Approved Conflicting Meeting",
            start="2026-11-10T10:00:00+05:30",
            end="2026-11-10T11:00:00+05:30",
            allow_conflict=True,
        )

    assert result["success"] is True
    assert result["event"]["id"] == "event_005"

    mock_create.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_create_event_invalid_title():
    with (
        patch(
            "server.create_event",
            new_callable=AsyncMock,
        ) as mock_create,
        pytest.raises(ToolError),
    ):
        await server.create_calendar_event(
            title="",
            start="2026-11-10T10:00:00+05:30",
        )

    mock_create.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_weekly_recurrence_rejects_mismatched_start_day():
    with pytest.raises(ToolError):
        await server.create_calendar_event(
            title="Weekly Meeting",
            start="2026-11-10T10:00:00+05:30",
            recurrence_frequency="WEEKLY",
            recurrence_days=["MO", "WE"],
            recurrence_count=10,
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_recurring_event_rejects_later_occurrence_conflict():
    busy_periods = [
        {
            "start": "2026-11-11T15:45:00+05:30",
            "end": "2026-11-11T16:00:00+05:30",
        }
    ]

    with (
        patch(
            "server.check_availability",
            new_callable=AsyncMock,
            return_value={
                "available": False,
                "busy_periods": busy_periods,
            },
        ),
        patch(
            "server.create_event",
            new_callable=AsyncMock,
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Workout Prep",
            start="2026-11-09T15:30:00+05:30",
            recurrence_frequency="DAILY",
            recurrence_interval=1,
            recurrence_count=7,
        )

    assert result["success"] is False
    assert result["conflict"] is True
    assert result["conflicting_occurrences"]

    mock_create.assert_not_awaited()
