
import os
from unittest.mock import AsyncMock

import pytest
import httpx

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


@pytest.fixture
def mock_httpx_response():
    """Create an HTTPX JSON response for API tests."""

    def create(data=None, status_code=200, headers=None):
        return httpx.Response(
            status_code=status_code,
            json=data if data is not None else {},
            headers=headers,
        )

    return create


@pytest.fixture
def mock_http_client(monkeypatch):
    """
    Replace the authenticated HTTPX client with an asynchronous
    mock client.

    Supports GET, POST, PUT and DELETE requests.
    """

    class MockAsyncClient:
        def __init__(self):
            self.get = AsyncMock()
            self.post = AsyncMock()
            self.put = AsyncMock()
            self.delete = AsyncMock()
            self.closed = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            self.closed = True

        async def aclose(self):
            self.closed = True

    client = MockAsyncClient()

    monkeypatch.setattr(
        "auth.google_auth.get_calendar_service",
        AsyncMock(return_value=client),
    )

    return client
