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
    controller.api_client = SimpleNamespace(
        register_fcm_token=AsyncMock(),
        unregister_fcm_token=AsyncMock(),
    )

    await controller.enable("user-1", "firebase-id-token", "browser-token")

    controller.api_client.register_fcm_token.assert_awaited_once_with(
        "browser-token", "firebase-id-token"
    )
    assert preferences.set_calls == [
        ("docura.notifications.enabled.user-1", "true")
    ]
    assert controller.enabled is True


@pytest.mark.asyncio
async def test_enable_does_not_register_an_empty_token():
    preferences = Preferences()
    controller = NotificationController(preferences, on_message=Mock())
    controller.api_client = SimpleNamespace(register_fcm_token=AsyncMock())

    with pytest.raises(NotificationError, match="token válido"):
        await controller.enable("user-1", "firebase-id-token", "")

    controller.api_client.register_fcm_token.assert_not_awaited()
    assert preferences.set_calls == []


@pytest.mark.asyncio
async def test_restore_does_not_restore_without_saved_opt_in():
    preferences = Preferences(value="false")
    controller = NotificationController(preferences, on_message=Mock())
    controller.api_client = SimpleNamespace(register_fcm_token=AsyncMock())

    await controller.restore_for_user("user-1", "firebase-id-token")

    assert controller.api_client.register_fcm_token.await_count == 0
    assert controller.enabled is False


@pytest.mark.asyncio
async def test_restore_registers_existing_token_for_opted_in_user():
    preferences = Preferences(value="true")
    controller = NotificationController(preferences, on_message=Mock())
    controller.api_client = SimpleNamespace(register_fcm_token=AsyncMock())

    should_restore = await controller.restore_for_user(
        "user-1", "firebase-id-token"
    )
    restored = await controller.restore_for_user(
        "user-1", "firebase-id-token", "browser-token"
    )

    assert should_restore is True
    assert restored is True
    controller.api_client.register_fcm_token.assert_awaited_once_with(
        "browser-token", "firebase-id-token"
    )
    assert controller.enabled is True


@pytest.mark.asyncio
async def test_disable_unregisters_token_and_clears_preference():
    preferences = Preferences()
    controller = NotificationController(preferences, on_message=Mock())
    controller.api_client = SimpleNamespace(
        register_fcm_token=AsyncMock(),
        unregister_fcm_token=AsyncMock(),
    )
    await controller.enable("user-1", "firebase-id-token", "browser-token")

    await controller.disable("user-1", "firebase-id-token")

    controller.api_client.unregister_fcm_token.assert_awaited_once_with(
        "browser-token", "firebase-id-token"
    )
    assert preferences.set_calls[-1] == (
        "docura.notifications.enabled.user-1",
        "false",
    )
    assert controller.enabled is False
