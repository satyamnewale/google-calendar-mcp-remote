
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock

import pytest

from errors.exceptions import (
    ConfirmationRequiredError,
    EventAlreadyCancelledError,
)
from services import event_service
from utils import datetime_utils

TZ = ZoneInfo("Asia/Kolkata")


def timed(day=10, hour=10):
    return datetime(
        2026,
        11,
        day,
        hour,
        0,
        tzinfo=TZ,
    )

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

@pytest.mark.services
@pytest.mark.asyncio
async def test_create_timed_event_builds_google_event_body(monkeypatch):
    captured = {}

    async def insert(body):
        captured["body"] = body
        return {"id": "event_001", **body}

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        insert,
    )

    result = await event_service.create_event(
        "Team Meeting",
        timed(),
        timed(hour=11),
    )

    assert result["id"] == "event_001"

    body = captured["body"]

    assert body["summary"] == "Team Meeting"
    assert body["start"]["dateTime"]
    assert body["end"]["dateTime"]
    assert body["start"]["timeZone"] == event_service.get_timezone().key


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_all_day_event(monkeypatch):
    captured = {}

    async def insert(body):
        captured["body"] = body
        return {"id": "event_002", **body}

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        insert,
    )

    result = await event_service.create_event(
        "Project Submission",
        date(2026, 11, 10),
        date(2026, 11, 11),
        all_day=True,
    )

    assert result["id"] == "event_002"

    assert captured["body"]["start"] == {
        "date": "2026-11-10",
    }

    assert captured["body"]["end"] == {
        "date": "2026-11-11",
    }


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_timed_event_uses_default_duration(monkeypatch):
    captured = {}

    async def insert(body):
        captured["body"] = body
        return body

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        insert,
    )

    await event_service.create_event(
        "Quick Meeting",
        timed(),
        end=None,
    )

    start = datetime.fromisoformat(
        captured["body"]["start"]["dateTime"]
    )

    end = datetime.fromisoformat(
        captured["body"]["end"]["dateTime"]
    )

    assert end - start == timedelta(
        minutes=event_service.DEFAULT_EVENT_DURATION_MINUTES
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_includes_optional_description_and_location(monkeypatch):
    captured = {}

    async def insert(body):
        captured["body"] = body
        return body

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        insert,
    )

    await event_service.create_event(
        "Client Meeting",
        timed(),
        timed(hour=11),
        description="Discuss project",
        location="Office",
    )

    assert captured["body"]["description"] == "Discuss project"
    assert captured["body"]["location"] == "Office"


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_sets_popup_reminder(monkeypatch):
    captured = {}

    async def insert(body):
        captured["body"] = body
        return body

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        insert,
    )

    await event_service.create_event(
        "Meeting",
        timed(),
        timed(hour=11),
        reminder_minutes=15,
    )

    assert captured["body"]["reminders"] == {
        "useDefault": False,
        "overrides": [
            {
                "method": "popup",
                "minutes": 15,
            }
        ],
    }


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_includes_valid_recurrence(monkeypatch):
    captured = {}

    async def insert(body):
        captured["body"] = body
        return body

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        insert,
    )

    rule = ["RRULE:FREQ=DAILY;INTERVAL=1"]

    await event_service.create_event(
        "Daily Standup",
        timed(),
        timed(hour=11),
        recurrence=rule,
    )

    assert captured["body"]["recurrence"] == rule


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_blank_title():
    with pytest.raises(ValueError):
        await event_service.create_event(
            "",
            timed(),
            timed(hour=11),
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_invalid_time_range():
    with pytest.raises(ValueError):
        await event_service.create_event(
            "Meeting",
            timed(hour=12),
            timed(hour=11),
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_invalid_reminder():
    with pytest.raises(ValueError):
        await event_service.create_event(
            "Meeting",
            timed(),
            timed(hour=11),
            reminder_minutes=-1,
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_non_datetime_for_timed_event():
    with pytest.raises(ValueError):
        await event_service.create_event(
            "Meeting",
            date(2026, 11, 10),
            date(2026, 11, 11),
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_event_delegates_to_calendar_service(monkeypatch):
    expected = {
        "id": "event_001",
        "summary": "Updated Meeting",
    }

    mock_update = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    result = await event_service.update_event(
        "event_001",
        {"summary": "Updated Meeting"},
    )

    assert result == expected

    mock_update.assert_awaited_once_with(
        event_id="event_001",
        updates={"summary": "Updated Meeting"},
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_event_recurrence_awaits_existing_event(monkeypatch):
    existing = {
        "id": "event_001",
        "start": {
            "date": "2026-11-10",
        },
        "end": {
            "date": "2026-11-11",
        },
    }

    mock_get = AsyncMock(return_value=existing)
    mock_update = AsyncMock(return_value={"id": "event_001"})

    monkeypatch.setattr(event_service, "get_event_by_id", mock_get)
    monkeypatch.setattr(event_service, "update_calendar_event", mock_update)

    rule = ["RRULE:FREQ=DAILY;COUNT=5"]

    result = await event_service.update_event(
        "event_001",
        {"recurrence": rule},
    )

    assert result["id"] == "event_001"
    mock_get.assert_awaited_once_with("event_001")

    mock_update.assert_awaited_once()


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_event_rejects_unsupported_field():
    with pytest.raises(ValueError):
        await event_service.update_event(
            "event_001",
            {"invalid_field": "value"},
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_event_requires_confirmation():
    with pytest.raises(ConfirmationRequiredError):
        await event_service.delete_event(
            "event_001",
            confirmed=False,
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_event_deletes_confirmed_active_event(monkeypatch):
    existing = {
        "id": "event_001",
        "status": "confirmed",
    }

    mock_get = AsyncMock(return_value=existing)

    mock_delete = AsyncMock(
        return_value={
            "success": True,
            "event_id": "event_001",
        }
    )

    monkeypatch.setattr(event_service, "get_event_by_id", mock_get)
    monkeypatch.setattr(event_service, "delete_calendar_event", mock_delete)

    result = await event_service.delete_event(
        "event_001",
        confirmed=True,
    )

    assert result["success"] is True

    mock_get.assert_awaited_once_with("event_001")

    mock_delete.assert_awaited_once_with(
        "event_001",
        existing_event=existing,
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_event_rejects_already_cancelled_event(monkeypatch):
    monkeypatch.setattr(
        event_service,
        "get_event_by_id",
        AsyncMock(
            return_value={
                "id": "event_001",
                "status": "cancelled",
            }
        ),
    )

    mock_delete = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "delete_calendar_event",
        mock_delete,
    )

    with pytest.raises(EventAlreadyCancelledError):
        await event_service.delete_event(
            "event_001",
            confirmed=True,
        )

    mock_delete.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_delete_recurring_event_requires_series_scope(monkeypatch):
    monkeypatch.setattr(
        event_service,
        "get_event_by_id",
        AsyncMock(
            return_value={
                "id": "event_001",
                "status": "confirmed",
                "recurrence": ["RRULE:FREQ=DAILY;COUNT=5"],
            }
        ),
    )

    with pytest.raises(ConfirmationRequiredError):
        await event_service.delete_event(
            "event_001",
            confirmed=True,
        )


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_event_details_returns_event(monkeypatch):
    expected = {
        "id": "event_001",
        "summary": "Team Meeting",
    }

    mock_get = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        event_service,
        "get_event_by_id",
        mock_get,
    )

    assert await event_service.get_event_details("event_001") == expected

    mock_get.assert_awaited_once_with("event_001")


@pytest.mark.services
@pytest.mark.asyncio
async def test_postpone_timed_event_reuses_existing_event(monkeypatch):
    existing = {
        "id": "event_001",
        "summary": "Team Meeting",
        "description": "Preserve this description",
        "start": {
            "dateTime": "2026-11-10T10:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-11-10T11:00:00+05:30",
        },
    }

    mock_update = AsyncMock(
        return_value={"id": "event_001"}
    )

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    result = await event_service.postpone_event(
        "event_001",
        timed(day=12),
        timed(day=12, hour=11),
        existing_event=existing,
    )

    assert result["id"] == "event_001"

    mock_update.assert_awaited_once()

    assert (
        mock_update.call_args.kwargs["existing_event"]
        is existing
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_postpone_all_day_event(monkeypatch):
    existing = {
        "id": "event_002",
        "summary": "Project Submission",
        "start": {
            "date": "2026-11-10",
        },
        "end": {
            "date": "2026-11-11",
        },
    }

    mock_update = AsyncMock(return_value={"id": "event_002"})

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    await event_service.postpone_event(
        "event_002",
        date(2026, 11, 12),
        date(2026, 11, 13),
        existing_event=existing,
    )

    updates = mock_update.call_args.kwargs["updates"]

    assert updates == {
        "start": {
            "date": "2026-11-12",
        },
        "end": {
            "date": "2026-11-13",
        },
    }


@pytest.mark.services
@pytest.mark.asyncio
async def test_postpone_rejects_cancelled_event():
    existing = {
        "id": "event_001",
        "status": "cancelled",
        "start": {
            "dateTime": "2026-11-10T10:00:00+05:30",
        },
    }

    with pytest.raises(ValueError, match="Cannot postpone a cancelled event"):
        await event_service.postpone_event(
            "event_001",
            timed(day=12),
            timed(day=12, hour=11),
            existing_event=existing,
        )

# --------------------------------------------------
# CREATE EVENT PAST DATE / TIME VALIDATION
# --------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_past_all_day_date(monkeypatch):
    mock_insert = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        mock_insert,
    )

    with pytest.raises(ValueError):
        await event_service.create_event(
            "Past All Day Event",
            date(2026, 10, 31),
            date(2026, 11, 1),
            all_day=True,
        )

    mock_insert.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_past_timed_datetime(monkeypatch):
    mock_insert = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        mock_insert,
    )

    with pytest.raises(ValueError):
        await event_service.create_event(
            "Past Timed Event",
            datetime(2026, 10, 31, 10, 0, tzinfo=TZ),
            datetime(2026, 10, 31, 11, 0, tzinfo=TZ),
        )

    mock_insert.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_rejects_earlier_time_today(monkeypatch):
    mock_insert = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        mock_insert,
    )

    with pytest.raises(ValueError):
        await event_service.create_event(
            "Earlier Today",
            datetime(2026, 11, 1, 7, 0, tzinfo=TZ),
            datetime(2026, 11, 1, 8, 0, tzinfo=TZ),
        )

    mock_insert.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_create_event_accepts_future_time_today(monkeypatch):
    mock_insert = AsyncMock(return_value={"id": "event_003"})

    monkeypatch.setattr(
        event_service,
        "insert_calendar_event",
        mock_insert,
    )

    result = await event_service.create_event(
        "Later Today",
        datetime(2026, 11, 1, 9, 0, tzinfo=TZ),
        datetime(2026, 11, 1, 10, 0, tzinfo=TZ),
    )

    assert result["id"] == "event_003"
    mock_insert.assert_awaited_once()


# --------------------------------------------------
# UPDATE EVENT START VALIDATION
# --------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_update_event_rejects_past_all_day_start(monkeypatch):
    mock_update = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    with pytest.raises(ValueError):
        await event_service.update_event(
            "event_001",
            {
                "start": {
                    "date": "2026-10-31",
                },
                "end": {
                    "date": "2026-11-01",
                },
            },
        )

    mock_update.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_event_rejects_past_timed_start(monkeypatch):
    mock_update = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    with pytest.raises(ValueError):
        await event_service.update_event(
            "event_001",
            {
                "start": {
                    "dateTime": "2026-10-31T10:00:00+05:30",
                },
                "end": {
                    "dateTime": "2026-10-31T11:00:00+05:30",
                },
            },
        )

    mock_update.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_update_event_allows_metadata_update_for_old_event(monkeypatch):
    expected = {"id": "event_001"}

    mock_update = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    result = await event_service.update_event(
        "event_001",
        {
            "summary": "Updated old event",
        },
    )

    assert result == expected
    mock_update.assert_awaited_once()


# --------------------------------------------------
# POSTPONE EVENT PAST DATE / TIME VALIDATION
# --------------------------------------------------

@pytest.mark.services
@pytest.mark.asyncio
async def test_postpone_event_rejects_past_all_day_date(monkeypatch):
    existing = {
        "id": "event_001",
        "status": "confirmed",
        "start": {
            "date": "2026-10-30",
        },
        "end": {
            "date": "2026-10-31",
        },
    }

    mock_update = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    with pytest.raises(ValueError):
        await event_service.postpone_event(
            "event_001",
            date(2026, 10, 31),
            date(2026, 11, 1),
            existing_event=existing,
        )

    mock_update.assert_not_awaited()


@pytest.mark.services
@pytest.mark.asyncio
async def test_postpone_event_rejects_past_timed_datetime(monkeypatch):
    existing = {
        "id": "event_001",
        "status": "confirmed",
        "start": {
            "dateTime": "2026-10-30T10:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-10-30T11:00:00+05:30",
        },
    }

    mock_update = AsyncMock()

    monkeypatch.setattr(
        event_service,
        "update_calendar_event",
        mock_update,
    )

    with pytest.raises(ValueError):
        await event_service.postpone_event(
            "event_001",
            datetime(2026, 10, 31, 10, 0, tzinfo=TZ),
            datetime(2026, 10, 31, 11, 0, tzinfo=TZ),
            existing_event=existing,
        )

    mock_update.assert_not_awaited()