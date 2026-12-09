
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

import auth.google_auth as google_auth


@pytest.mark.auth
@pytest.mark.asyncio
async def test_get_calendar_credentials_uses_current_user_token(monkeypatch):
    expected_token = "account-a-access-token"

    mock_get_access_token = MagicMock(
        return_value=SimpleNamespace(token=expected_token)
    )

    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        mock_get_access_token,
    )

    credentials = await google_auth.get_calendar_credentials()

    assert credentials == expected_token

    mock_get_access_token.assert_called_once_with()


@pytest.mark.auth
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "access_token",
    [
        None,
        SimpleNamespace(token=None),
        SimpleNamespace(token=""),
    ],
)
async def test_get_calendar_credentials_rejects_missing_token(
    monkeypatch,
    access_token,
):
    mock_get_access_token = MagicMock(
        return_value=access_token
    )

    monkeypatch.setattr(
        google_auth,
        "get_access_token",
        mock_get_access_token,
    )

    with pytest.raises(PermissionError):
        await google_auth.get_calendar_credentials()

    mock_get_access_token.assert_called_once_with()


@pytest.mark.auth
@pytest.mark.asyncio
async def test_get_calendar_service_uses_async_httpx_client(monkeypatch):
    token = "test-access-token"

    monkeypatch.setattr(
        google_auth,
        "get_calendar_credentials",
        AsyncMock(return_value=token),
    )

    service = await google_auth.get_calendar_service()

    assert str(service.base_url).rstrip("/") == (
        google_auth.GOOGLE_CALENDAR_BASE_URL.rstrip("/")
    )

    assert service.headers["Authorization"] == f"Bearer {token}"
    assert service.headers["Accept"] == "application/json"

    assert service.timeout.read == 30.0

    await service.aclose()


@pytest.mark.auth
@pytest.mark.asyncio
async def test_two_users_receive_separate_clients(monkeypatch):
    """
    Ensure separate request tokens produce separate HTTP clients.
    """

    user_tokens = [
        "account-a-token",
        "account-b-token",
    ]

    get_credentials = AsyncMock(side_effect=user_tokens)

    monkeypatch.setattr(
        google_auth,
        "get_calendar_credentials",
        get_credentials,
    )

    service_a = await google_auth.get_calendar_service()
    service_b = await google_auth.get_calendar_service()

    assert service_a is not service_b

    assert (
        service_a.headers["Authorization"]
        == "Bearer account-a-token"
    )

    assert (
        service_b.headers["Authorization"]
        == "Bearer account-b-token"
    )

    await service_a.aclose()
    await service_b.aclose()


@pytest.mark.auth
@pytest.mark.asyncio
async def test_calendar_service_is_created_for_each_call(monkeypatch):
    monkeypatch.setattr(
        google_auth,
        "get_calendar_credentials",
        AsyncMock(return_value="test-token"),
    )

    first_service = await google_auth.get_calendar_service()
    second_service = await google_auth.get_calendar_service()

    assert first_service is not second_service

    await first_service.aclose()
    await second_service.aclose()
