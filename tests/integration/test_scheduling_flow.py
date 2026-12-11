
from unittest.mock import AsyncMock, patch
import pytest
import server

from datetime import datetime, timezone

import pytest

from utils import datetime_utils

# fixture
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
async def test_available_slot_then_create_event():
    slot = {
        "start": "2026-11-10T10:00:00+05:30",
        "end": "2026-11-10T11:00:00+05:30",
    }

    with (
        patch(
            "server.get_available_slots",
            new_callable=AsyncMock,
            return_value=[slot],
        ),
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
            return_value={"id": "event_001"},
        ) as mock_create,
    ):
        slots = await server.suggest_available_slots(
            start="2026-11-10T09:00:00+05:30",
            end="2026-11-10T18:00:00+05:30",
        )

        result = await server.create_calendar_event(
            title="Project Meeting",
            start=slots[0]["start"],
            end=slots[0]["end"],
        )

    assert slots == [slot]
    assert result["success"] is True

    mock_create.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_busy_slot_prevents_event_creation():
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
        ) as mock_create,
    ):
        result = await server.create_calendar_event(
            title="Project Meeting",
            start="2026-11-10T10:00:00+05:30",
            end="2026-11-10T11:00:00+05:30",
        )

    assert result["conflict"] is True
    mock_create.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_check_calendar_availability():
    with patch(
        "server.check_availability",
        new_callable=AsyncMock,
        return_value={
            "available": True,
            "busy_periods": [],
        },
    ) as mock_availability:
        result = await server.check_calendar_availability(
            start="2026-11-10T10:00:00+05:30",
            end="2026-11-10T11:00:00+05:30",
        )

    assert result["available"] is True
    mock_availability.assert_awaited_once()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_check_calendar_availability_with_conflict():
    busy_periods = [
        {
            "start": "2026-11-10T10:00:00+05:30",
            "end": "2026-11-10T11:00:00+05:30",
        }
    ]

    with patch(
        "server.check_availability",
        new_callable=AsyncMock,
        return_value={
            "available": False,
            "busy_periods": busy_periods,
        },
    ):
        result = await server.check_calendar_availability(
            start="2026-11-10T10:00:00+05:30",
            end="2026-11-10T11:00:00+05:30",
        )

    assert result["available"] is False
    assert result["busy_periods"] == busy_periods


@pytest.mark.integration
@pytest.mark.asyncio
async def test_suggest_available_slots():
    expected_slots = [
        {
            "start": "2026-11-10T09:00:00+05:30",
            "end": "2026-11-10T10:00:00+05:30",
        },
        {
            "start": "2026-11-10T11:00:00+05:30",
            "end": "2026-11-10T12:00:00+05:30",
        },
    ]

    with patch(
        "server.get_available_slots",
        new_callable=AsyncMock,
        return_value=expected_slots,
    ) as mock_slots:
        result = await server.suggest_available_slots(
            start="2026-11-10T09:00:00+05:30",
            end="2026-11-10T18:00:00+05:30",
            duration_minutes=60,
        )

    assert result == expected_slots
    assert mock_slots.await_args.args[2] == 60


@pytest.mark.integration
@pytest.mark.asyncio
async def test_suggest_available_slots_with_custom_duration():
    with patch(
        "server.get_available_slots",
        new_callable=AsyncMock,
        return_value=[],
    ) as mock_slots:
        result = await server.suggest_available_slots(
            start="2026-11-10T09:00:00+05:30",
            end="2026-11-10T18:00:00+05:30",
            duration_minutes=90,
        )

    assert result == []
    assert mock_slots.await_args.args[2] == 90
