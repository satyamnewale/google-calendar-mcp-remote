import os
from unittest.mock import AsyncMock, MagicMock
from cryptography.fernet import Fernet
import httpx
import pytest


# ---------------------------------------------------------
# Test environment
# ---------------------------------------------------------

TEST_ENV = {
    "GOOGLE_CLIENT_ID": "test-client-id",
    "GOOGLE_CLIENT_SECRET": "test-client-secret",
    "MCP_BASE_URL": "http://localhost:8000",
    "SUPABASE_DB_URL": (
        "postgresql://test:test@localhost:5432/test_db"
    ),
    "OAUTH_ENCRYPTION_KEY": Fernet.generate_key().decode("utf-8"),
    "FASTMCP_JWT_SIGNING_KEY": (
        "test-jwt-signing-key-for-automated-tests-only"
    ),
}

for key, value in TEST_ENV.items():
    os.environ.setdefault(key, value)

# Always use a valid temporary Fernet key during tests.
os.environ["OAUTH_ENCRYPTION_KEY"] = Fernet.generate_key().decode("utf-8")


# ---------------------------------------------------------
# HTTPX response factory
# ---------------------------------------------------------

def make_response(
    data=None,
    status_code=200,
    method="GET",
    url="https://www.googleapis.com/calendar/v3/test",
):
    """
    Build an HTTPX response with an attached request.

    HTTPX requires the request to be attached before
    raise_for_status() can be called.
    """

    request = httpx.Request(
        method=method,
        url=url,
    )

    if status_code == 204:
        return httpx.Response(
            status_code=status_code,
            request=request,
        )

    return httpx.Response(
        status_code=status_code,
        json=data if data is not None else {},
        request=request,
    )


# ---------------------------------------------------------
# Async HTTPX client mock
# ---------------------------------------------------------

class MockAsyncClient:
    """
    Mock asynchronous HTTPX client.

    Supports:
    - async with
    - get()
    - post()
    - put()
    - delete()
    """

    def __init__(self):
        self.get = AsyncMock()
        self.post = AsyncMock()
        self.put = AsyncMock()
        self.delete = AsyncMock()

    async def __aenter__(self):
        return self

    async def __aexit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        return None


@pytest.fixture
def mock_http_client():
    """
    Reusable async HTTPX client mock.
    """

    return MockAsyncClient()


# ---------------------------------------------------------
# Legacy Google API mock
#
# Kept for integration tests or older tests that still
# explicitly depend on mock_calendar_service.
# New async HTTPX service tests should use mock_http_client.
# ---------------------------------------------------------

@pytest.fixture
def mock_calendar_service():
    service = MagicMock()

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

    service.freebusy.return_value.query.return_value.execute.return_value = {
        "calendars": {
            "primary": {
                "busy": [],
            }
        }
    }

    return service


# ---------------------------------------------------------
# Sample event fixtures
# ---------------------------------------------------------

@pytest.fixture
def sample_timed_event():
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
    return {
        "summary": "Updated Team Meeting",
        "description": "Updated meeting agenda",
        "location": "Conference Room",
    }