from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any

from app_config import FCM_VAPID_KEY, firebase_web_config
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
        self._module: Any = None
        self._to_js: Any = None
        self._object_from_entries: Any = None
        self._create_proxy: Any = None
        self._js_exception: Any = None
        self._message_proxy: Any = None

    @classmethod
    def _preference_key(cls, user_id: str) -> str:
        return f"{cls.PREFERENCE_PREFIX}{user_id}"

    async def _load_module(self):
        if self._module is not None:
            return self._module

        try:
            from js import Object, window
            from pyodide.code import run_js
            from pyodide.ffi import JsException, create_proxy, to_js
        except ImportError as exc:
            raise NotificationError(
                "Notificações push estão disponíveis no build Web/PWA."
            ) from exc

        module_url = f"{window.location.origin}/firebase_messaging_bridge.js"
        try:
            self._module = await run_js(f"import({json.dumps(module_url)})")
        except JsException as exc:
            raise NotificationError(
                f"Não foi possível carregar o Firebase Messaging: {exc}"
            ) from exc
        self._to_js = to_js
        self._object_from_entries = Object.fromEntries
        self._create_proxy = create_proxy
        self._js_exception = JsException
        return self._module

    def _js_config(self):
        return self._to_js(
            firebase_web_config(),
            dict_converter=self._object_from_entries,
        )

    @staticmethod
    def _python_value(value):
        return value.to_py() if hasattr(value, "to_py") else value

    async def _get_token(self, *, request_permission: bool) -> tuple[str, str]:
        if not FCM_VAPID_KEY:
            raise NotificationError(
                "As notificações ainda não foram configuradas neste ambiente."
            )
        module = await self._load_module()
        method = (
            module.requestNotificationToken
            if request_permission
            else module.getExistingNotificationToken
        )
        try:
            result = await method(self._js_config(), FCM_VAPID_KEY)
        except self._js_exception as exc:
            raise NotificationError(
                f"Não foi possível inicializar as notificações: {exc}"
            ) from exc
        details = self._python_value(result)
        if not isinstance(details, dict):
            raise NotificationError(
                "O navegador retornou uma resposta inválida para notificações."
            )
        state = details.get("state")
        token = details.get("token")
        return (
            state if isinstance(state, str) else "unavailable",
            token if isinstance(token, str) else "",
        )

    async def enable(self, user_id: str, id_token: str) -> None:
        if not user_id or not id_token:
            raise NotificationError("Entre na sua conta para ativar notificações.")

        state, token = await self._get_token(request_permission=True)
        if state == "denied":
            raise NotificationError(
                "O navegador bloqueou as notificações. Permita-as nas "
                "configurações do site e tente novamente."
            )
        if state == "unsupported":
            raise NotificationError(
                "Este navegador não oferece suporte a notificações push."
            )
        if state != "granted" or not token:
            raise NotificationError(
                "Não foi possível obter a permissão de notificações."
            )

        await self.api_client.register_fcm_token(token, id_token)
        if not await self.session_storage.set(
            self._preference_key(user_id), "true"
        ):
            await self.api_client.unregister_fcm_token(token, id_token)
            module = await self._load_module()
            await module.removeNotificationToken()
            raise NotificationError(
                "Não foi possível salvar a preferência de notificações."
            )

        self._user_id = user_id
        self._token = token
        self.enabled = True
        self._listen_for_messages()

    async def restore_for_user(self, user_id: str, id_token: str) -> None:
        if not user_id or not id_token:
            return
        preference = await self.session_storage.get(
            self._preference_key(user_id)
        )
        if preference != "true":
            return

        state, token = await self._get_token(request_permission=False)
        if state == "unsupported":
            logging.info("This browser does not support Firebase Messaging.")
            return
        if state != "granted" or not token:
            return

        await self.api_client.register_fcm_token(token, id_token)
        self._user_id = user_id
        self._token = token
        self.enabled = True
        self._listen_for_messages()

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
            module = await self._load_module()
            try:
                await module.removeNotificationToken()
            except self._js_exception as exc:
                raise NotificationError(
                    f"Não foi possível remover o token deste navegador: {exc}"
                ) from exc

        self._user_id = None
        self._token = None
        self.enabled = False

    def _listen_for_messages(self) -> None:
        if self._message_proxy is None:
            self._message_proxy = self._create_proxy(
                self._handle_foreground_message
            )
        try:
            self._module.listenForMessages(self._message_proxy)
        except self._js_exception as exc:
            raise NotificationError(
                f"Não foi possível receber avisos no app aberto: {exc}"
            ) from exc

    def _handle_foreground_message(self, raw_data) -> None:
        try:
            data = json.loads(str(raw_data))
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
