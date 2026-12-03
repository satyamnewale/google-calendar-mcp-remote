from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

import auth.google_auth as google_auth


@pytest.mark.auth
def test_get_calendar_credentials_uses_current_user_token(monkeypatch):
    expected_token = "account-a-access-token"

    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        lambda: SimpleNamespace(token=expected_token),
    )

    credentials = google_auth.get_calendar_credentials()

    assert credentials.token == expected_token
    assert credentials.token_uri == (
        "https://oauth2.googleapis.com/token"
    )


@pytest.mark.auth
@pytest.mark.parametrize(
    "access_token",
    [
        None,
        SimpleNamespace(token=None),
        SimpleNamespace(token=""),
    ],
)
def test_get_calendar_credentials_rejects_missing_token(
    monkeypatch,
    access_token,
):
    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        lambda: access_token,
    )

    with pytest.raises(PermissionError):
        google_auth.get_calendar_credentials()


@pytest.mark.auth
def test_get_calendar_service_uses_google_calendar_api(monkeypatch):
    token = "test-access-token"
    expected_service = MagicMock()

    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        lambda: SimpleNamespace(token=token),
    )

    mock_build = MagicMock(return_value=expected_service)

    monkeypatch.setattr(
        google_auth,
        "build",
        mock_build,
    )

    result = google_auth.get_calendar_service()

    assert result is expected_service

    mock_build.assert_called_once()

    args, kwargs = mock_build.call_args

    assert args == ("calendar", "v3")
    assert kwargs["credentials"].token == token
    assert kwargs["cache_discovery"] is False


@pytest.mark.auth
def test_two_users_receive_separate_credentials(monkeypatch):
    """
    Ensure separate request tokens produce separate credentials
    and separate Calendar API service instances.
    """

    user_tokens = iter(
        [
            SimpleNamespace(token="account-a-token"),
            SimpleNamespace(token="account-b-token"),
        ]
    )

    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        lambda: next(user_tokens),
    )

    services = [
        MagicMock(name="account_a_service"),
        MagicMock(name="account_b_service"),
    ]

    mock_build = MagicMock(side_effect=services)

    monkeypatch.setattr(
        google_auth,
        "build",
        mock_build,
    )

    service_a = google_auth.get_calendar_service()
    service_b = google_auth.get_calendar_service()

    credentials_a = mock_build.call_args_list[0].kwargs[
        "credentials"
    ]

    credentials_b = mock_build.call_args_list[1].kwargs[
        "credentials"
    ]

    assert credentials_a.token == "account-a-token"
    assert credentials_b.token == "account-b-token"

    assert credentials_a is not credentials_b
    assert service_a is not service_b


@pytest.mark.auth
def test_calendar_service_is_created_for_each_call(monkeypatch):
    """
    Ensure the service is not retained in a global cache.
    """

    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        lambda: SimpleNamespace(token="test-token"),
    )

    services = [MagicMock(), MagicMock()]

    mock_build = MagicMock(side_effect=services)

    monkeypatch.setattr(
        google_auth,
        "build",
        mock_build,
    )

    first_service = google_auth.get_calendar_service()
    second_service = google_auth.get_calendar_service()

    assert first_service is not second_service
    assert mock_build.call_count == 2