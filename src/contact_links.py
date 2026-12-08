import base64
from urllib.parse import quote

import flet as ft


WHATSAPP_NUMBER = "5521995163201"
WHATSAPP_URL = f"https://wa.me/{WHATSAPP_NUMBER}"
INSTAGRAM_URL = "https://www.instagram.com/docuradeesperanca/"

_WHATSAPP_ICON = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
  <path fill="#25D366" d="M24 3a20 20 0 0 0-17.2 30.2L4 44l11.2-2.7A20 20 0 1 0 24 3Z"/>
  <path fill="#fff" d="M24 7a16 16 0 0 0-13.6 24.4l.6 1-1.6 6 6.2-1.5 1 .6A16 16 0 1 0 24 7Zm8.8 23.1c-.4 1.2-2.2 2.2-3.1 2.3-.8.1-1.8.2-2.9-.2-.7-.2-1.6-.5-2.7-1-4.8-2.1-7.9-7-8.1-7.3-.2-.3-2-2.7-2-5.1s1.3-3.6 1.8-4.1c.5-.5 1-.6 1.4-.6h1c.3 0 .7-.1 1 .8.4.9 1.3 3.2 1.4 3.4.1.2.2.5 0 .8-.1.3-.2.5-.5.8l-.8.9c-.3.3-.5.6-.2 1.1.3.5 1.2 2 2.5 3.2 1.7 1.5 3.1 2 3.6 2.2.5.2.8.2 1.1-.1.3-.3 1.2-1.4 1.5-1.9.3-.5.6-.4 1-.2.4.2 2.7 1.3 3.2 1.5.5.2.8.4.9.6.1.2.1 1.3-.3 2.5Z"/>
</svg>
"""

_INSTAGRAM_ICON = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
  <defs>
    <linearGradient id="instagram" x1="0" y1="48" x2="48" y2="0" gradientUnits="userSpaceOnUse">
      <stop stop-color="#FFB13D"/>
      <stop offset=".5" stop-color="#E1306C"/>
      <stop offset="1" stop-color="#833AB4"/>
    </linearGradient>
  </defs>
  <rect x="3" y="3" width="42" height="42" rx="13" fill="url(#instagram)"/>
  <rect x="11" y="11" width="26" height="26" rx="8" fill="none" stroke="#fff" stroke-width="3"/>
  <circle cx="24" cy="24" r="6" fill="none" stroke="#fff" stroke-width="3"/>
  <circle cx="33" cy="15" r="2" fill="#fff"/>
</svg>
"""


def whatsapp_link(message: str | None = None) -> str:
    if not message:
        return WHATSAPP_URL
    encoded_message = quote(message, safe="-_.!~*'()")
    return f"{WHATSAPP_URL}?text={encoded_message}"


def whatsapp_icon(size: int = 24) -> ft.Image:
    return ft.Image(
        src=_svg_data_uri(_WHATSAPP_ICON),
        width=size,
        height=size,
        fit=ft.BoxFit.CONTAIN,
        semantics_label="WhatsApp",
    )


def instagram_icon(size: int = 24) -> ft.Image:
    return ft.Image(
        src=_svg_data_uri(_INSTAGRAM_ICON),
        width=size,
        height=size,
        fit=ft.BoxFit.CONTAIN,
        semantics_label="Instagram",
    )


def _svg_data_uri(svg: str) -> str:
    encoded = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
