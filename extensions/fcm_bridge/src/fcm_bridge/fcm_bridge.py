from typing import Optional

import flet as ft


@ft.control("FcmBridge")
class FcmBridge(ft.LayoutControl):
    firebase_config: str = ""
    vapid_key: str = ""
    mode: str = "button"
    enabled: bool = False
    restore_request: str = ""
    remove_request: str = ""
    on_token: Optional[ft.ControlEventHandler["FcmBridge"]] = None
    on_restore_token: Optional[ft.ControlEventHandler["FcmBridge"]] = None
    on_disable: Optional[ft.ControlEventHandler["FcmBridge"]] = None
    on_message: Optional[ft.ControlEventHandler["FcmBridge"]] = None
    on_error: Optional[ft.ControlEventHandler["FcmBridge"]] = None
