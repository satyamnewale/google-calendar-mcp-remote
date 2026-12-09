
from datetime import datetime, date
from zoneinfo import ZoneInfo
from unittest.mock import AsyncMock

import pytest

from services import calendar_summary


TZ = ZoneInfo("Asia/Kolkata")


@pytest.mark.services
def test_multiday_all_day_event_appears_on_each_day(monkeypatch):
    event = {
        "id": "event_001",
        "summary": "Project Workshop",
        "start": {"date": "2026-11-09"},
        "end": {"date": "2026-11-12"},
    }

    monkeypatch.setattr(
        calendar_summary,
        "get_week_range",
        lambda _: (
            datetime(2026, 11, 9, tzinfo=TZ),
            datetime(2026, 11, 16, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_week",
        AsyncMock(return_value=[event]),
    )


@pytest.mark.services
@pytest.mark.asyncio
async def test_multiday_all_day_event_schedule(monkeypatch):
    event = {
        "id": "event_001",
        "summary": "Project Workshop",
        "start": {"date": "2026-11-09"},
        "end": {"date": "2026-11-12"},
    }

    monkeypatch.setattr(
        calendar_summary,
        "get_week_range",
        lambda _: (
            datetime(2026, 11, 9, tzinfo=TZ),
            datetime(2026, 11, 16, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_week",
        AsyncMock(return_value=[event]),
    )

    result = await calendar_summary.get_weekly_schedule(
        "2026-11-09"
    )

    assert result["total_events"] == 1
    assert list(result["days"]) == [
        "2026-11-09",
        "2026-11-10",
        "2026-11-11",
    ]


@pytest.mark.services
@pytest.mark.asyncio
async def test_multiday_timed_event_appears_on_each_day(monkeypatch):
    event = {
        "id": "event_002",
        "summary": "Conference",
        "start": {
            "dateTime": "2026-11-09T09:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-11-11T17:00:00+05:30",
        },
    }

    monkeypatch.setattr(
        calendar_summary,
        "get_week_range",
        lambda _: (
            datetime(2026, 11, 9, tzinfo=TZ),
            datetime(2026, 11, 16, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_week",
        AsyncMock(return_value=[event]),
    )

    result = await calendar_summary.get_weekly_schedule(
        "2026-11-09"
    )

    assert result["total_events"] == 1

    assert len(result["days"]["2026-11-09"]) == 1
    assert len(result["days"]["2026-11-10"]) == 1
    assert len(result["days"]["2026-11-11"]) == 1


@pytest.mark.services
def test_event_ending_at_midnight_does_not_occupy_next_day():
    event = {
        "start": {
            "dateTime": "2026-11-09T22:00:00+05:30",
        },
        "end": {
            "dateTime": "2026-11-10T00:00:00+05:30",
        },
    }

    dates = calendar_summary._get_event_dates(
        event,
        date(2026, 11, 9),
        date(2026, 11, 12),
    )

    assert dates == [date(2026, 11, 9)]


@pytest.mark.services
@pytest.mark.asyncio
async def test_count_events_in_range_excludes_cancelled(monkeypatch):
    events = [
        {"id": "1", "status": "confirmed"},
        {"id": "2", "status": "cancelled"},
        {"id": "3", "status": "confirmed"},
    ]

    mock_list = AsyncMock(return_value=events)

    monkeypatch.setattr(
        calendar_summary,
        "list_events_in_range",
        mock_list,
    )

    count = await calendar_summary.count_events_in_range(
        datetime(2026, 11, 1, tzinfo=TZ),
        datetime(2026, 12, 1, tzinfo=TZ),
    )

    assert count == 2
    mock_list.assert_awaited_once()


@pytest.mark.services
@pytest.mark.asyncio
async def test_daily_schedule_returns_date_count_and_events(monkeypatch):
    events = [
        {"id": "event_001"},
        {"id": "event_002"},
    ]

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_day",
        AsyncMock(return_value=events),
    )

    result = await calendar_summary.get_daily_schedule(
        "2026-11-10"
    )

    assert result == {
        "date": "2026-11-10",
        "total_events": 2,
        "events": events,
    }


@pytest.mark.services
@pytest.mark.asyncio
async def test_daily_schedule_returns_empty_schedule(monkeypatch):
    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_day",
        AsyncMock(return_value=[]),
    )

    result = await calendar_summary.get_daily_schedule(
        "2026-11-10"
    )

    assert result["total_events"] == 0
    assert result["events"] == []


@pytest.mark.services
@pytest.mark.asyncio
async def test_weekly_schedule_groups_events_by_date(monkeypatch):
    event = {
        "id": "event_001",
        "start": {"date": "2026-11-09"},
        "end": {"date": "2026-11-11"},
    }

    monkeypatch.setattr(
        calendar_summary,
        "get_week_range",
        lambda _: (
            datetime(2026, 11, 9, tzinfo=TZ),
            datetime(2026, 11, 16, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_week",
        AsyncMock(return_value=[event]),
    )

    result = await calendar_summary.get_weekly_schedule(
        "2026-11-09"
    )

    assert result["total_events"] == 1
    assert "2026-11-09" in result["days"]
    assert "2026-11-10" in result["days"]


@pytest.mark.services
@pytest.mark.asyncio
async def test_weekly_schedule_empty(monkeypatch):
    monkeypatch.setattr(
        calendar_summary,
        "get_week_range",
        lambda _: (
            datetime(2026, 11, 9, tzinfo=TZ),
            datetime(2026, 11, 16, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_week",
        AsyncMock(return_value=[]),
    )

    result = await calendar_summary.get_weekly_schedule(
        "2026-11-09"
    )

    assert result == {
        "total_events": 0,
        "days": {},
    }


@pytest.mark.services
@pytest.mark.asyncio
async def test_monthly_overview_counts_events_per_day(monkeypatch):
    event = {
        "id": "event_001",
        "start": {"date": "2026-11-10"},
        "end": {"date": "2026-11-12"},
    }

    monkeypatch.setattr(
        calendar_summary,
        "get_month_range",
        lambda _: (
            datetime(2026, 11, 1, tzinfo=TZ),
            datetime(2026, 12, 1, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_month",
        AsyncMock(return_value=[event]),
    )

    result = await calendar_summary.get_monthly_overview(
        "2026-11"
    )

    assert result["total_events"] == 1

    assert result["daily_counts"] == {
        "2026-11-10": 1,
        "2026-11-11": 1,
    }


@pytest.mark.services
@pytest.mark.asyncio
async def test_monthly_overview_empty(monkeypatch):
    monkeypatch.setattr(
        calendar_summary,
        "get_month_range",
        lambda _: (
            datetime(2026, 11, 1, tzinfo=TZ),
            datetime(2026, 12, 1, tzinfo=TZ),
        ),
    )

    monkeypatch.setattr(
        calendar_summary,
        "get_event_for_month",
        AsyncMock(return_value=[]),
    )

    result = await calendar_summary.get_monthly_overview(
        "2026-11"
    )

    assert result["total_events"] == 0
    assert result["daily_counts"] == {}


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_calendar_summary_daily(monkeypatch):
    expected = {
        "date": "2026-11-10",
        "total_events": 1,
        "events": [],
    }

    mock_daily = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        calendar_summary,
        "get_daily_schedule",
        mock_daily,
    )

    result = await calendar_summary.get_calendar_summary(
        "day",
        "2026-11-10",
    )

    assert result == expected
    mock_daily.assert_awaited_once_with("2026-11-10")


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_calendar_summary_weekly(monkeypatch):
    expected = {
        "total_events": 1,
        "days": {},
    }

    mock_weekly = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        calendar_summary,
        "get_weekly_schedule",
        mock_weekly,
    )

    result = await calendar_summary.get_calendar_summary(
        "week",
        "2026-11-09",
    )

    assert result == expected
    mock_weekly.assert_awaited_once_with("2026-11-09")


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_calendar_summary_monthly(monkeypatch):
    expected = {
        "total_events": 1,
        "daily_counts": {},
    }

    mock_monthly = AsyncMock(return_value=expected)

    monkeypatch.setattr(
        calendar_summary,
        "get_monthly_overview",
        mock_monthly,
    )

    result = await calendar_summary.get_calendar_summary(
        "month",
        "2026-11",
    )

    assert result == expected
    mock_monthly.assert_awaited_once_with("2026-11")


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_calendar_summary_normalizes_period_case(monkeypatch):
    expected = {
        "date": "2026-11-10",
        "total_events": 0,
        "events": [],
    }

    monkeypatch.setattr(
        calendar_summary,
        "get_daily_schedule",
        AsyncMock(return_value=expected),
    )

    result = await calendar_summary.get_calendar_summary(
        "DAY",
        "2026-11-10",
    )

    assert result == expected


@pytest.mark.services
@pytest.mark.asyncio
async def test_get_calendar_summary_rejects_unsupported_period():
    with pytest.raises(ValueError, match="Period must be"):
        await calendar_summary.get_calendar_summary(
            "year",
            "2026",
        )
