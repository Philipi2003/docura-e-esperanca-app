from __future__ import annotations

import json
import logging
from collections.abc import Callable

from docura_api import DocuraApiClient
from features.auth.auth_logic import AuthSessionStorage


class NotificationError(ValueError):
    pass


class NotificationController:
    PREFERENCE_PREFIX = "docura.notifications.enabled."

    def __init__(
        self,
        session_storage: AuthSessionStorage,
        on_message: Callable[[str, str], None],
    ):
        self.session_storage = session_storage
        self.on_message = on_message
        self.api_client = DocuraApiClient()
        self.enabled = False
        self._user_id: str | None = None
        self._token: str | None = None

    @classmethod
    def _preference_key(cls, user_id: str) -> str:
        return f"{cls.PREFERENCE_PREFIX}{user_id}"

    async def enable(self, user_id: str, id_token: str, token: str) -> None:
        if not user_id or not id_token:
            raise NotificationError("Entre na sua conta para ativar notificações.")
        if not token:
            raise NotificationError(
                "O navegador não retornou um token válido para notificações."
            )

        await self.api_client.register_fcm_token(token, id_token)
        if not await self.session_storage.set(
            self._preference_key(user_id), "true"
        ):
            await self.api_client.unregister_fcm_token(token, id_token)
            raise NotificationError(
                "Não foi possível salvar a preferência de notificações."
            )

        self._user_id = user_id
        self._token = token
        self.enabled = True

    async def restore_for_user(
        self, user_id: str, id_token: str, token: str | None = None
    ) -> bool:
        if not user_id or not id_token:
            return False
        preference = await self.session_storage.get(
            self._preference_key(user_id)
        )
        if preference != "true":
            return False
        if token is None:
            return True
        if not token:
            raise NotificationError(
                "O navegador não retornou um token válido para notificações."
            )

        await self.api_client.register_fcm_token(token, id_token)
        self._user_id = user_id
        self._token = token
        self.enabled = True
        return True

    async def disable(
        self,
        user_id: str,
        id_token: str,
        *,
        preserve_preference: bool = False,
    ) -> None:
        if not user_id or not id_token:
            raise NotificationError(
                "Entre na sua conta para alterar as notificações."
            )

        if not preserve_preference and not await self.session_storage.set(
            self._preference_key(user_id), "false"
        ):
            raise NotificationError(
                "Não foi possível salvar a preferência de notificações."
            )

        if self._token:
            await self.api_client.unregister_fcm_token(self._token, id_token)

        self._user_id = None
        self._token = None
        self.enabled = False

    def handle_foreground_message(self, raw_data: str) -> None:
        try:
            data = json.loads(raw_data)
        except json.JSONDecodeError:
            logging.error("Received malformed Firebase notification data.")
            return
        if not isinstance(data, dict):
            logging.error("Received invalid Firebase notification data.")
            return

        title = data.get("title")
        body = data.get("body")
        self.on_message(
            title if isinstance(title, str) else "Doçura de Esperança",
            body if isinstance(body, str) else "",
        )
