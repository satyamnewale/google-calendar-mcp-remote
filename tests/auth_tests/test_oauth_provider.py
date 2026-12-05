import importlib
from unittest.mock import MagicMock

import pytest

import auth.oauth_provider as oauth_provider
import storage.oauth_storage as oauth_storage


@pytest.mark.auth
def test_google_oauth_provider_configuration(monkeypatch):
    expected_store = MagicMock()
    expected_encrypted_storage = MagicMock()

    mock_storage_factory = MagicMock(
        return_value=(
            expected_store,
            expected_encrypted_storage,
        )
    )

    # Patch the original source module from which
    # oauth_provider imports create_oauth_storage.
    with monkeypatch.context() as m:
        m.setenv("GOOGLE_CLIENT_ID", "test-client-id")
        m.setenv("GOOGLE_CLIENT_SECRET", "test-client-secret")
        m.setenv("MCP_BASE_URL", "http://localhost:8000/")
        m.setenv(
            "FASTMCP_JWT_SIGNING_KEY",
            "test-jwt-signing-key",
        )

        m.setattr(
            oauth_storage,
            "create_oauth_storage",
            mock_storage_factory,
        )

        # Reload now imports the mocked storage factory.
        provider = importlib.reload(oauth_provider)

        mock_storage_factory.assert_called_once_with()

        assert provider.postgres_store is expected_store
        assert provider.encrypted_oauth_storage is expected_encrypted_storage

        assert provider.MCP_BASE_URL == "http://localhost:8000"

        assert provider.GOOGLE_SCOPES == [
            "openid",
            "https://www.googleapis.com/auth/calendar.events",
            "https://www.googleapis.com/auth/calendar.events.freebusy",
            "https://www.googleapis.com/auth/calendar.calendarlist.readonly",
            "https://www.googleapis.com/auth/calendar.settings.readonly",
        ]

        assert provider.google_auth_provider is not None

    # Restore the module's normal initialization after the test.
    # This prevents mocked module-level objects from leaking
    # into other tests.
    importlib.reload(oauth_provider)
