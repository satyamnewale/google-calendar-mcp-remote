
from unittest.mock import AsyncMock, patch

import pytest
from fastmcp.exceptions import ToolError

import server


@pytest.mark.integration
@pytest.mark.asyncio
async def test_delete_event_with_confirmation():
    expected = {
        "success": True,
        "event_id": "event_001",
    }

    with patch(
        "server.delete_event",
        new_callable=AsyncMock,
        return_value=expected,
    ) as mock_delete:
        result = await server.remove_calendar_event(
            "event_001",
            confirmed=True,
        )

    assert result == expected

    mock_delete.assert_awaited_once_with(
        "event_001",
        True,
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_delete_event_without_confirmation():
    with (
        patch(
            "server.delete_event",
            new_callable=AsyncMock,
        ) as mock_delete,
        pytest.raises(ToolError),
    ):
        await server.remove_calendar_event(
            "event_001",
            confirmed=False,
        )

    mock_delete.assert_not_awaited()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_delete_event_invalid_id():
    with pytest.raises(ToolError):
        await server.remove_calendar_event(
            "",
            confirmed=True,
        )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_delete_already_cancelled_event():
    with (
        patch(
            "server.delete_event",
            new_callable=AsyncMock,
            side_effect=ValueError("Event is already cancelled"),
        ),
        pytest.raises(ToolError),
    ):
        await server.remove_calendar_event(
            "event_001",
            confirmed=True,
        )
