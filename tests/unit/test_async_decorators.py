
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest

from errors.error_handler import handle_tool_errors
from fastmcp.exceptions import ToolError

import utils.timezone_context as timezone_context


@pytest.mark.unit
@pytest.mark.asyncio
async def test_handle_tool_errors_returns_async_result():
    @handle_tool_errors
    async def sample_tool():
        return {"success": True}

    result = await sample_tool()

    assert result == {"success": True}


@pytest.mark.unit
@pytest.mark.asyncio
async def test_handle_tool_errors_converts_async_exception():
    @handle_tool_errors
    async def sample_tool():
        raise ValueError("Invalid value")

    with pytest.raises(ToolError):
        await sample_tool()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_timezone_decorator_uses_user_timezone(monkeypatch):
    expected_timezone = ZoneInfo("Asia/Kolkata")

    monkeypatch.setattr(
        timezone_context,
        "get_access_token",
        AsyncMock(
            return_value=type(
                "AccessToken",
                (),
                {"token": "test-token"},
            )()
        ),
    )

    monkeypatch.setattr(
        timezone_context,
        "get_calendar_timezone",
        AsyncMock(return_value=expected_timezone),
    )

    @timezone_context.with_calendar_timezone
    async def sample_tool():
        return timezone_context.get_active_timezone()

    result = await sample_tool()

    assert result == expected_timezone

    # The context must be reset after tool execution.
    assert timezone_context.get_active_timezone() is None


@pytest.mark.unit
@pytest.mark.asyncio
async def test_timezone_decorator_uses_fallback_when_not_authenticated(monkeypatch):
    monkeypatch.setattr(
        timezone_context,
        "get_access_token",
        AsyncMock(return_value=None),
    )

    @timezone_context.with_calendar_timezone
    async def sample_tool():
        return "executed"

    assert await sample_tool() == "executed"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_timezone_decorator_resets_context_after_exception(monkeypatch):
    expected_timezone = ZoneInfo("Asia/Kolkata")

    monkeypatch.setattr(
        timezone_context,
        "get_access_token",
        AsyncMock(
            return_value=type(
                "AccessToken",
                (),
                {"token": "test-token"},
            )()
        ),
    )

    monkeypatch.setattr(
        timezone_context,
        "get_calendar_timezone",
        AsyncMock(return_value=expected_timezone),
    )

    @timezone_context.with_calendar_timezone
    async def sample_tool():
        raise ValueError("Tool failed")

    with pytest.raises(ValueError, match="Tool failed"):
        await sample_tool()

    assert timezone_context.get_active_timezone() is None
