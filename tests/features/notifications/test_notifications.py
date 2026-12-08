from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from features.notifications.notifications_logic import (
    NotificationController,
    NotificationError,
)


class Preferences:
    def __init__(self, value=None):
        self.value = value
        self.set_calls = []

    async def get(self, key):
        return self.value

    async def set(self, key, value):
        self.set_calls.append((key, value))
        return True


@pytest.mark.asyncio
async def test_enable_registers_token_and_saves_user_preference():
    preferences = Preferences()
    controller = NotificationController(preferences, on_message=Mock())
    controller._get_token = AsyncMock(return_value=("granted", "browser-token"))
    controller.api_client = SimpleNamespace(
        register_fcm_token=AsyncMock(),
        unregister_fcm_token=AsyncMock(),
    )
    controller._listen_for_messages = Mock()

    await controller.enable("user-1", "firebase-id-token")

    controller._get_token.assert_awaited_once_with(request_permission=True)
    controller.api_client.register_fcm_token.assert_awaited_once_with(
        "browser-token", "firebase-id-token"
    )
    assert preferences.set_calls == [
        ("docura.notifications.enabled.user-1", "true")
    ]
    assert controller.enabled is True
    controller._listen_for_messages.assert_called_once()


@pytest.mark.asyncio
async def test_enable_does_not_register_token_when_permission_is_denied():
    preferences = Preferences()
    controller = NotificationController(preferences, on_message=Mock())
    controller._get_token = AsyncMock(return_value=("denied", ""))
    controller.api_client = SimpleNamespace(register_fcm_token=AsyncMock())

    with pytest.raises(NotificationError, match="bloqueou"):
        await controller.enable("user-1", "firebase-id-token")

    controller.api_client.register_fcm_token.assert_not_awaited()
    assert preferences.set_calls == []


@pytest.mark.asyncio
async def test_restore_does_not_request_a_token_without_saved_opt_in():
    preferences = Preferences(value="false")
    controller = NotificationController(preferences, on_message=Mock())
    controller._get_token = AsyncMock()

    await controller.restore_for_user("user-1", "firebase-id-token")

    controller._get_token.assert_not_awaited()
    assert controller.enabled is False
