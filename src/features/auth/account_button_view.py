import json

import flet as ft

from app_config import ACCENT, FCM_VAPID_KEY, SURFACE, firebase_web_config
from features.auth.auth_logic import AuthController
from fcm_bridge import FcmBridge


class AccountButtonView:
    def __init__(
        self,
        controller: AuthController,
        on_login,
        on_logout,
        on_enable_notifications=None,
        on_disable_notifications=None,
        notifications_available: bool = False,
    ):
        self.controller = controller
        self.on_login = on_login
        self.on_logout = on_logout
        self.on_enable_notifications = on_enable_notifications
        self.on_disable_notifications = on_disable_notifications
        self.notifications_available = notifications_available
        self.notifications_enabled = False
        self.notification_bridge = FcmBridge(
            firebase_config=json.dumps(firebase_web_config()),
            vapid_key=FCM_VAPID_KEY,
            on_token=self.on_enable_notifications,
            on_disable=self.on_disable_notifications,
        )
        self.button = ft.Container()
        self.refresh()

    def set_notifications_enabled(self, enabled: bool) -> None:
        self.notifications_enabled = enabled
        self.notification_bridge.enabled = enabled
        self.refresh()

    def refresh(self) -> None:
        if self.controller.is_authenticated:
            content = ft.Row(
                controls=[
                    ft.Icon(ft.Icons.PERSON_OUTLINE, size=18),
                    ft.Text(
                        self.controller.user_name or "",
                        weight=ft.FontWeight.W_600,
                    ),
                ],
                spacing=8,
                tight=True,
            )
            items = []
            if self.notifications_available:
                items.append(
                    ft.PopupMenuItem(
                        content=self.notification_bridge,
                        on_click=lambda _: None,
                    )
                )
            items.append(
                ft.PopupMenuItem(
                    content="Sair",
                    icon=ft.Icons.LOGOUT,
                    on_click=self.on_logout,
                )
            )
            button = ft.PopupMenuButton(
                content=content,
                items=items,
                style=ft.ButtonStyle(
                    color=ACCENT,
                    bgcolor=SURFACE,
                    padding=ft.Padding.symmetric(horizontal=16, vertical=11),
                    shape=ft.RoundedRectangleBorder(radius=24),
                ),
            )
        else:
            button = ft.TextButton(
                content=ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.LOGIN, size=17),
                        ft.Text("Entrar", weight=ft.FontWeight.W_600),
                    ],
                    spacing=8,
                    tight=True,
                ),
                style=ft.ButtonStyle(
                    color=ACCENT,
                    bgcolor=SURFACE,
                    padding=ft.Padding.symmetric(horizontal=16, vertical=11),
                    shape=ft.RoundedRectangleBorder(radius=24),
                ),
                on_click=lambda _: self.on_login(),
            )
        self.button.content = button
