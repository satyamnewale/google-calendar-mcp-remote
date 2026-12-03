import pytest
from unittest.mock import MagicMock
import os

TEST_ENV = {
    "GOOGLE_CLIENT_ID": "test-client-id",
    "GOOGLE_CLIENT_SECRET": "test-client-secret",
    "MCP_BASE_URL": "http://localhost:8000",
    "SUPABASE_DB_URL": (
        "postgresql://test:test@localhost:5432/test_db"
    ),
    "OAUTH_ENCRYPTION_KEY": (
        "MDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDA="
    ),
    "FASTMCP_JWT_SIGNING_KEY": (
        "test-jwt-signing-key-for-automated-tests-only"
    ),
}

for key, value in TEST_ENV.items():
    os.environ.setdefault(key, value)

@pytest.fixture
def mock_calendar_service():
    """
    Mock Google Calendar API service.

    Supports:
    - events().get()
    - events().list()
    - events().insert()
    - events().update()
    - events().delete()
    - freebusy().query()
    """

    service = MagicMock()

    # Mock Events API
    events = service.events.return_value

    events.get.return_value.execute.return_value = {
        "id": "test_event_001",
        "etag": '"test-etag-001"',
        "summary": "Team Meeting",
        "description": "Weekly team discussion",
        "location": "Office",
        "start": {
            "dateTime": "2026-11-10T10:00:00+05:30",
            "timeZone": "Asia/Kolkata",
        },
        "end": {
            "dateTime": "2026-11-10T11:00:00+05:30",
            "timeZone": "Asia/Kolkata",
        },
        "status": "confirmed",
    }

    events.list.return_value.execute.return_value = {
        "items": [],
        "nextPageToken": None,
    }

    events.insert.return_value.execute.return_value = {
        "id": "new_event_001",
        "summary": "New Meeting",
        "status": "confirmed",
    }

    events.update.return_value.execute.return_value = {
        "id": "test_event_001",
        "summary": "Updated Meeting",
        "status": "confirmed",
    }

    events.delete.return_value.execute.return_value = {}

    # Mock FreeBusy API
    service.freebusy.return_value.query.return_value.execute.return_value = {
        "calendars": {
            "primary": {
                "busy": [],
            }
        }
    }

    return service


@pytest.fixture
def sample_timed_event():
    """A sample timed Google Calendar event."""

    return {
        "id": "test_event_001",
        "etag": '"test-etag-001"',
        "summary": "Team Meeting",
        "description": "Weekly team discussion",
        "location": "Office",
        "start": {
            "dateTime": "2026-11-10T10:00:00+05:30",
            "timeZone": "Asia/Kolkata",
        },
        "end": {
            "dateTime": "2026-11-10T11:00:00+05:30",
            "timeZone": "Asia/Kolkata",
        },
        "status": "confirmed",
    }


@pytest.fixture
def sample_all_day_event():
    """A sample all-day Google Calendar event."""

    return {
        "id": "test_event_002",
        "summary": "Project Submission",
        "description": "Submit the project",
        "start": {
            "date": "2026-11-10",
        },
        "end": {
            "date": "2026-11-11",
        },
        "status": "confirmed",
    }


@pytest.fixture
def sample_busy_periods():
    """Sample busy periods returned by Google FreeBusy API."""

    return [
        {
            "start": "2026-11-10T10:00:00+05:30",
            "end": "2026-11-10T11:00:00+05:30",
        },
        {
            "start": "2026-11-10T14:00:00+05:30",
            "end": "2026-11-10T15:00:00+05:30",
        },
    ]


@pytest.fixture
def sample_event_updates():
    """Valid event fields for update tests."""

    return {
        "summary": "Updated Team Meeting",
        "description": "Updated meeting agenda",
        "location": "Conference Room",
    }
