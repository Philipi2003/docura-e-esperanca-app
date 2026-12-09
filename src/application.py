import json
from decimal import Decimal, InvalidOperation

import flet as ft

from app_config import (
    ACCENT,
    FCM_VAPID_KEY,
    INK,
    MUTED,
    configure_page,
    firebase_web_config,
)
from features.auth.auth_logic import AuthController, FirebaseAuthError
from features.auth.auth_view import AuthView
from features.notifications.notifications_logic import (
    NotificationController,
    NotificationError,
)
from features.catalog.catalog_logic import CatalogController
from features.catalog.catalog_view import CatalogView
from features.inventory.production_view import ProductionFormView
from features.pickup_spots.pickup_spots_logic import (
    PickupSpot,
    PickupSpotController,
)
from features.pickup_spots.pickup_spots_view import PickupSpotFormView
from features.reservations.reservation_logic import (
    ReservationController,
    ReservationError,
)
from features.reservations.reservation_view import ReservationView
from firebase_rest import FirebaseRestError
from fcm_bridge import FcmBridge


def _supports_browser_notifications(page: ft.Page) -> bool:
    return bool(page.web)


class DocuraEsperancaApplication:
    def __init__(self, page: ft.Page):
        self.page = page
        configure_page(page)
        self.auth_session_storage = ft.SharedPreferences()
        self.auth_controller = AuthController(
            session_storage=self.auth_session_storage
        )
        self.notification_controller = NotificationController(
            session_storage=self.auth_session_storage,
            on_message=self._on_foreground_notification,
        )
        self.notification_bridge: FcmBridge | None = None
        if _supports_browser_notifications(page):
            self.notification_bridge = FcmBridge(
                firebase_config=json.dumps(firebase_web_config()),
                vapid_key=FCM_VAPID_KEY,
                mode="listener",
                on_restore_token=self.restore_notifications,
                on_message=self._handle_fcm_message,
                on_error=self._handle_fcm_error,
            )
        self._notification_restore_sequence = 0
        self._notification_remove_sequence = 0
        self.catalog_controller = CatalogController()
        self.reservation_controller = ReservationController()
        self.reservation_filter_spot_id: str | None = None
        self.is_creating_reservation = False
        self.pickup_spot_controller = PickupSpotController()
        self.auth_view = AuthView(
            page=page,
            controller=self.auth_controller,
            on_message=self.show_message,
            on_notice=self.show_notice,
            on_auth_changed=self.refresh_owner_access,
            on_mobile_open=self.hide_catalog,
            on_mobile_close=self.show_catalog,
            on_enable_notifications=self.enable_notifications,
            on_disable_notifications=self.disable_notifications,
            notifications_available=_supports_browser_notifications(page),
        )
        self.pickup_spot_form_view = PickupSpotFormView(
            page=page,
            on_create=self.create_pickup_spot,
            on_update=self.update_pickup_spot,
            on_notice=self.show_notice,
            on_message=self.show_message,
        )
        self.production_form_view = ProductionFormView(
            page=page,
            on_submit=self.add_stock,
            on_notice=self.show_notice,
            on_message=self.show_message,
        )
        self.reservation_view = ReservationView(
            page=page,
            on_back=self.show_catalog,
            on_cancel=self.cancel_reservation,
            on_complete=self.complete_reservation,
            on_delete=self.delete_reservation,
            on_filter=self.filter_reservations,
            on_refresh=self.load_reservations,
            on_message=self.show_message,
        )
        self.catalog_view = CatalogView(
            page=page,
            controller=self.catalog_controller,
            pickup_spot_controller=self.pickup_spot_controller,
            account_button=self.auth_view.account_button,
            on_reserve=self.start_reservation,
            on_add_stock=self.open_production_form,
            on_create_pickup_spot=self.open_pickup_spot_form,
            on_edit_pickup_spot=self.edit_pickup_spot,
            on_delete_pickup_spot=self.delete_pickup_spot,
            on_create_item_type=self.create_item_type,
            on_update_item_type=self.update_item_type,
            on_delete_item_type=self.delete_item_type,
            on_check_item_type_inventory=self.check_item_type_inventory,
            on_notice=self.show_notice,
            on_message=self.show_message,
            on_reservations=self.open_reservations,
            on_remove_stock=self.remove_available_stock,
        )
        root_controls = [
            self.catalog_view.root,
            self.auth_view.root,
            self.reservation_view.root,
        ]
        if self.notification_bridge is not None:
            root_controls.append(self.notification_bridge)
        self.root = ft.Stack(controls=root_controls, expand=True)
        page.add(self.root)
        page.run_task(self.initialize)
        if page.pyodide:
            page.run_task(self.prepare_google_auth)

    async def initialize(self) -> None:
        restored_session = False
        try:
            restored_session = await self.auth_controller.restore_session()
        except FirebaseAuthError as exc:
            self.show_notice(str(exc))

        is_owner = self.auth_controller.is_owner
        self.catalog_view.set_account_state(
            is_authenticated=self.auth_controller.is_authenticated,
            is_owner=is_owner,
        )
        if restored_session:
            self.auth_view.refresh_account_button()
            await self.restore_notifications()

        await self.load_database_item_types()
        await self.load_database_pickup_spots()

    def show_message(self, message: str) -> None:
        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Doçura de Esperança", color=INK),
                content=ft.Text(message, color=MUTED),
                actions=[
                    ft.TextButton(
                        "Entendi",
                        on_click=lambda _: self.page.pop_dialog(),
                    )
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def show_notice(self, message: str) -> None:
        self.page.show_dialog(
            ft.SnackBar(
                content=message,
                behavior=ft.SnackBarBehavior.FLOATING,
                duration=3000,
            )
        )

    def refresh_owner_access(self) -> None:
        if hasattr(self, "catalog_view"):
            is_owner = self.auth_controller.is_owner
            if not is_owner:
                self.catalog_controller.hide_inactive_item_types()
            self.catalog_view.set_account_state(
                is_authenticated=self.auth_controller.is_authenticated,
                is_owner=is_owner,
            )
            self.page.run_task(self.load_database_item_types)
            self.page.run_task(self.load_database_pickup_spots)
            if (
                _supports_browser_notifications(self.page)
                and self.auth_controller.is_authenticated
            ):
                self.page.run_task(self.restore_notifications)

    async def restore_notifications(self, event=None) -> None:
        user_id = self.auth_controller.user_id
        id_token = self.auth_controller.id_token
        if (
            not _supports_browser_notifications(self.page)
            or self.notification_bridge is None
            or not user_id
            or not id_token
        ):
            self.auth_view.set_notifications_enabled(False)
            return
        try:
            if event is None:
                should_restore = await self.notification_controller.restore_for_user(
                    user_id, id_token
                )
                if should_restore:
                    self._notification_restore_sequence += 1
                    self.notification_bridge.restore_request = str(
                        self._notification_restore_sequence
                    )
                    self.notification_bridge.update()
            else:
                payload = self._notification_event_payload(event)
                token = payload.get("token")
                if payload.get("state") == "granted" and isinstance(token, str):
                    await self.notification_controller.restore_for_user(
                        user_id, id_token, token
                    )
        except (FirebaseRestError, NotificationError, ValueError) as exc:
            self.show_notice(f"Não foi possível restaurar as notificações: {exc}")
        self.auth_view.set_notifications_enabled(
            self.notification_controller.enabled
        )

    async def enable_notifications(self, event=None) -> None:
        user_id = self.auth_controller.user_id
        id_token = self.auth_controller.id_token
        if not user_id or not id_token:
            self.show_message("Entre na sua conta para ativar notificações.")
            return
        try:
            payload = self._notification_event_payload(event)
            state = payload.get("state")
            token = payload.get("token")
            if state == "denied":
                raise NotificationError(
                    "O navegador bloqueou as notificações. Permita-as nas "
                    "configurações do site e tente novamente."
                )
            if state == "unsupported":
                raise NotificationError(
                    "Este navegador não oferece suporte a notificações push."
                )
            if state != "granted" or not isinstance(token, str) or not token:
                raise NotificationError(
                    "Não foi possível obter a permissão de notificações."
                )
            await self.notification_controller.enable(user_id, id_token, token)
        except (FirebaseRestError, NotificationError, ValueError) as exc:
            self.show_message(str(exc))
            return
        self.auth_view.set_notifications_enabled(True)
        self.show_notice("Notificações ativadas neste navegador.")

    async def disable_notifications(
        self, _=None, *, preserve_preference: bool = False
    ) -> None:
        user_id = self.auth_controller.user_id
        id_token = self.auth_controller.id_token
        if user_id and id_token:
            try:
                await self.notification_controller.disable(
                    user_id,
                    id_token,
                    preserve_preference=preserve_preference,
                )
            except FirebaseRestError as exc:
                raise NotificationError(
                    f"Não foi possível desativar as notificações: {exc}"
                ) from exc
        self._notification_remove_sequence += 1
        if self.notification_bridge is not None:
            self.notification_bridge.remove_request = str(
                self._notification_remove_sequence
            )
            self.notification_bridge.update()
        self.auth_view.set_notifications_enabled(False)
        if not preserve_preference:
            self.show_notice("Notificações desativadas neste navegador.")

    @staticmethod
    def _notification_event_payload(event) -> dict:
        if event is None or not isinstance(event.data, str):
            raise NotificationError(
                "O navegador retornou uma resposta inválida para notificações."
            )
        try:
            payload = json.loads(event.data)
        except json.JSONDecodeError as exc:
            raise NotificationError(
                "O navegador retornou uma resposta inválida para notificações."
            ) from exc
        if not isinstance(payload, dict):
            raise NotificationError(
                "O navegador retornou uma resposta inválida para notificações."
            )
        return payload

    def _handle_fcm_message(self, event) -> None:
        if isinstance(event.data, str):
            self.notification_controller.handle_foreground_message(event.data)

    def _handle_fcm_error(self, event) -> None:
        try:
            payload = self._notification_event_payload(event)
        except NotificationError:
            self.show_message(
                "Não foi possível inicializar as notificações neste navegador."
            )
            return
        message = payload.get("message")
        self.show_message(
            message if isinstance(message, str) else
            "Não foi possível inicializar as notificações neste navegador."
        )

    def _on_foreground_notification(self, title: str, body: str) -> None:
        message = f"{title}: {body}" if body else title
        self.page.run_task(self._show_foreground_notification, message)

    async def _show_foreground_notification(self, message: str) -> None:
        self.show_notice(message)

    async def load_database_item_types(self) -> None:
        try:
            is_owner = self.auth_controller.is_owner
            await self.catalog_controller.load_item_types(
                id_token=self.auth_controller.id_token if is_owner else None,
                include_inactive=is_owner,
            )
            self.catalog_view.refresh()
            self.page.update()
        except FirebaseRestError as exc:
            self.show_message(f"Não foi possível carregar os sabores da API: {exc}")

    async def load_database_pickup_spots(self) -> None:
        try:
            await self.pickup_spot_controller.load_active_pickup_spots(
                self.auth_controller.id_token
                if self.auth_controller.is_owner
                else None
            )
            self.catalog_view.refresh_pickup_spot_options()
            self.page.update()
        except FirebaseRestError as exc:
            self.show_message(
                f"Não foi possível carregar os locais de retirada: {exc}"
            )

    async def prepare_google_auth(self) -> None:
        try:
            await self.auth_controller.google_auth_client.prepare()
        except Exception as exc:
            self.show_message(f"Não foi possível preparar o login com Google: {exc}")

    async def create_item_type(
        self,
        *,
        name: str,
        description: str,
        category: str,
        regular_price: str,
        promotional_price: str,
        is_custom_order_only: bool,
        is_active: bool,
        image_data: bytes | None,
        image_filename: str | None,
        image_content_type: str | None,
    ):
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
            or not self.auth_controller.user_id
        ):
            raise ValueError("Apenas uma conta de dono autenticada pode adicionar sabores.")

        return await self.catalog_controller.create_item_type(
            name=name,
            description=description,
            category=category,
            regular_price=regular_price,
            promotional_price=promotional_price,
            is_custom_order_only=is_custom_order_only,
            is_active=is_active,
            id_token=self.auth_controller.id_token,
            user_id=self.auth_controller.user_id,
            image_data=image_data,
            image_filename=image_filename,
            image_content_type=image_content_type,
        )

    async def update_item_type(
        self,
        *,
        item_type_id: str,
        name: str,
        description: str,
        category: str,
        regular_price: str,
        promotional_price: str,
        is_custom_order_only: bool,
        is_active: bool,
        image_data: bytes | None,
        image_filename: str | None,
        image_content_type: str | None,
    ):
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
            or not self.auth_controller.user_id
        ):
            raise ValueError("Apenas uma conta de dono autenticada pode editar sabores.")

        return await self.catalog_controller.update_item_type(
            item_type_id=item_type_id,
            name=name,
            description=description,
            category=category,
            regular_price=regular_price,
            promotional_price=promotional_price,
            is_custom_order_only=is_custom_order_only,
            is_active=is_active,
            id_token=self.auth_controller.id_token,
            user_id=self.auth_controller.user_id,
            image_data=image_data,
            image_filename=image_filename,
            image_content_type=image_content_type,
        )

    async def check_item_type_inventory(self, item_type_id: str) -> bool:
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
        ):
            raise ValueError("Apenas o dono pode consultar o estoque do sabor.")
        return await self.catalog_controller.can_delete_item_type(
            item_type_id, self.auth_controller.id_token
        )

    async def delete_item_type(self, item_type_id: str) -> None:
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
        ):
            raise ValueError("Apenas uma conta de dono autenticada pode excluir sabores.")
        await self.catalog_controller.delete_item_type(
            item_type_id, self.auth_controller.id_token
        )

    async def open_pickup_spot_form(self) -> None:
        if not self.auth_controller.is_owner:
            self.show_message("Apenas uma conta de dono pode criar locais de retirada.")
            return
        self.pickup_spot_form_view.open_form()

    async def edit_pickup_spot(self, pickup_spot: PickupSpot) -> None:
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
        ):
            self.show_message("Apenas o dono pode editar locais de retirada.")
            return
        self.pickup_spot_form_view.open_form(pickup_spot)

    async def create_pickup_spot(
        self,
        *,
        name: str,
        address: str,
        arrival_at: str,
        departure_at: str,
    ):
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
        ):
            raise ValueError(
                "Apenas uma conta de dono autenticada pode criar locais de retirada."
            )
        pickup_spot = await self.pickup_spot_controller.create_pickup_spot(
            name=name,
            address=address,
            arrival_at=arrival_at,
            departure_at=departure_at,
            id_token=self.auth_controller.id_token,
        )
        self.catalog_view.refresh_pickup_spot_options()
        self.page.update()
        return pickup_spot

    async def update_pickup_spot(
        self,
        *,
        pickup_spot_id: str,
        name: str,
        address: str,
        arrival_at: str,
        departure_at: str,
    ):
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
        ):
            raise ValueError(
                "Apenas uma conta de dono autenticada pode editar locais de retirada."
            )
        pickup_spot = await self.pickup_spot_controller.update_pickup_spot(
            pickup_spot_id=pickup_spot_id,
            name=name,
            address=address,
            arrival_at=arrival_at,
            departure_at=departure_at,
            id_token=self.auth_controller.id_token,
        )
        self.catalog_view.refresh_pickup_spot_options()
        self.page.update()
        return pickup_spot

    async def delete_pickup_spot(self, pickup_spot_id: str) -> None:
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
            or not self.auth_controller.user_id
        ):
            raise ValueError(
                "Apenas uma conta de dono autenticada pode excluir locais de retirada."
            )
        await self.pickup_spot_controller.deactivate_pickup_spot(
            pickup_spot_id, self.auth_controller.id_token
        )
        self.catalog_view.refresh_pickup_spot_options()
        self.page.update()
        await self.reservation_controller.cancel_active_for_pickup(
            pickup_spot_id,
            id_token=self.auth_controller.id_token,
        )
        await self.pickup_spot_controller.delete_pickup_spot(
            pickup_spot_id, self.auth_controller.id_token
        )
        self.catalog_view.refresh_pickup_spot_options()
        self.page.update()
        await self.load_database_item_types()

    async def open_reservations(self) -> None:
        if (
            not self.auth_controller.is_authenticated
            or not self.auth_controller.id_token
            or not self.auth_controller.user_id
        ):
            self.show_message("Entre na sua conta para ver as reservas.")
            self.open_auth()
            return
        self.catalog_view.root.visible = False
        self.page.floating_action_button = None
        self.reservation_view.open()
        self.reservation_filter_spot_id = None
        await self.load_reservations()

    async def load_reservations(self) -> None:
        try:
            is_owner = self.auth_controller.is_owner
            reservations = await self.reservation_controller.load_reservations(
                user_id=self.auth_controller.user_id or "",
                id_token=self.auth_controller.id_token or "",
                is_owner=is_owner,
                pickup_spot_id=(
                    self.reservation_filter_spot_id if is_owner else None
                ),
            )
            self.reservation_view.set_reservations(
                reservations,
                is_owner=is_owner,
                pickup_spots=(
                    self.pickup_spot_controller.pickup_spots
                    if is_owner
                    else []
                ),
                selected_pickup_spot_id=self.reservation_filter_spot_id,
            )
        except (FirebaseRestError, ReservationError) as exc:
            self.show_message(f"Não foi possível carregar as reservas: {exc}")

    async def filter_reservations(
        self, pickup_spot_id: str | None
    ) -> None:
        if not self.auth_controller.is_owner:
            raise ValueError("Apenas o dono pode filtrar as reservas por local.")
        self.reservation_filter_spot_id = pickup_spot_id
        await self.load_reservations()

    async def cancel_reservation(self, reservation_id: str) -> None:
        if not self.auth_controller.user_id or not self.auth_controller.id_token:
            raise ValueError("Entre na sua conta para cancelar uma reserva.")
        await self.reservation_controller.cancel_reservation(
            reservation_id,
            id_token=self.auth_controller.id_token,
        )
        await self.load_database_item_types()
        await self.load_reservations()
        self.show_notice(
            "Reserva cancelada pelo dono."
            if self.auth_controller.is_owner
            else "Sua reserva foi cancelada."
        )

    async def complete_reservation(self, reservation_id: str) -> None:
        if not self.auth_controller.id_token:
            raise ValueError("Entre na conta de dono para finalizar a venda.")
        await self.reservation_controller.complete_reservation(
            reservation_id,
            id_token=self.auth_controller.id_token,
            is_owner=self.auth_controller.is_owner,
        )
        await self.load_database_item_types()
        await self.load_reservations()
        self.show_notice("Venda finalizada.")

    async def delete_reservation(self, reservation_id: str) -> None:
        if not self.auth_controller.id_token:
            raise ValueError("Entre na conta de dono para apagar a reserva.")
        await self.reservation_controller.delete_reservation(
            reservation_id,
            id_token=self.auth_controller.id_token,
            is_owner=self.auth_controller.is_owner,
        )
        await self.load_reservations()
        self.show_notice("Reserva apagada do sistema.")

    def hide_catalog(self) -> None:
        self.catalog_view.root.visible = False

    def show_catalog(self) -> None:
        self.auth_view.root.visible = False
        self.reservation_view.root.visible = False
        self.catalog_view.root.visible = True
        self.page.floating_action_button = (
            self.catalog_view.production_button
            if self.auth_controller.is_owner
            else self.catalog_view.reserve_button
        )
        self.catalog_view.refresh()
        self.page.update()

    def open_auth(self) -> None:
        self.auth_controller.show_login()
        self.auth_view.open()

    def set_authenticated_user(self, name: str | None) -> None:
        self.auth_controller.set_user(name)
        self.auth_view.refresh_account_button()

    async def start_reservation(self) -> None:
        if (
            not self.auth_controller.is_authenticated
            or not self.auth_controller.id_token
            or not self.auth_controller.user_id
        ):
            self.show_message("Entre na sua conta para continuar com a reserva.")
            self.open_auth()
            return
        pickup_spot = self.pickup_spot_controller.selected_pickup_spot
        if pickup_spot is None:
            self.show_message("Selecione um local de retirada para reservar.")
            return
        quantities = {
            item_type_id: quantity
            for item_type_id, quantity in self.catalog_controller.quantities.items()
            if quantity > 0
        }
        if not quantities:
            self.show_message("Selecione ao menos um bolo para reservar.")
            return
        if self.is_creating_reservation:
            return

        if self.auth_controller.is_owner:
            await self._submit_reservation(
                pickup_spot.id,
                quantities,
                "NAO_INFORMADO",
                None,
            )
            return

        self._show_reservation_payment_dialog(pickup_spot.id, quantities)

    def _show_reservation_payment_dialog(
        self, pickup_spot_id: str, quantities: dict[str, int]
    ) -> None:
        payment_method = ft.Dropdown(
            label="Forma de pagamento",
            hint_text="Selecione como pretende pagar",
            options=[
                ft.DropdownOption(key="PIX", text="Pix"),
                ft.DropdownOption(key="DINHEIRO", text="Dinheiro"),
                ft.DropdownOption(
                    key="CARTAO", text="Cartão (crédito ou débito)"
                ),
            ],
        )
        cash_change_for = ft.TextField(
            label="Troco para quanto? (opcional)",
            hint_text="Ex.: 50,00",
            keyboard_type=ft.KeyboardType.NUMBER,
            visible=False,
        )
        cash_change_hint = ft.Text(
            "Informe o valor da nota para prepararmos o troco.",
            color=MUTED,
            size=12,
            visible=False,
        )
        error_message = ft.Text(color=ACCENT, visible=False)

        def update_payment_fields(event: ft.Event[ft.Dropdown]) -> None:
            is_cash = event.control.value == "DINHEIRO"
            cash_change_for.visible = is_cash
            cash_change_hint.visible = is_cash
            error_message.visible = False
            self.page.update()

        payment_method.on_select = update_payment_fields

        async def confirm_reservation(_=None) -> None:
            selected_method = payment_method.value
            if selected_method not in {"PIX", "DINHEIRO", "CARTAO"}:
                error_message.value = "Selecione uma forma de pagamento."
                error_message.visible = True
                self.page.update()
                return

            change_amount = None
            if selected_method == "DINHEIRO" and cash_change_for.value:
                try:
                    raw_change_amount = Decimal(
                        cash_change_for.value.strip().replace(",", ".")
                    )
                    change_amount = raw_change_amount.quantize(Decimal("0.01"))
                except (InvalidOperation, ValueError):
                    error_message.value = "Informe um valor válido para o troco."
                    error_message.visible = True
                    self.page.update()
                    return

                estimated_total = self._estimated_reservation_total(quantities)
                if (
                    not change_amount.is_finite()
                    or raw_change_amount != change_amount
                    or change_amount <= 0
                    or (
                        estimated_total is not None
                        and change_amount <= estimated_total
                    )
                ):
                    error_message.value = (
                        "O valor para troco precisa ser maior que o total da reserva."
                    )
                    error_message.visible = True
                    self.page.update()
                    return

            self.page.pop_dialog()
            await self._submit_reservation(
                pickup_spot_id,
                quantities,
                selected_method,
                change_amount,
            )

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Forma de pagamento"),
                content=ft.Column(
                    controls=[
                        payment_method,
                        cash_change_for,
                        cash_change_hint,
                        error_message,
                    ],
                    tight=True,
                    spacing=12,
                ),
                actions=[
                    ft.TextButton(
                        "Voltar",
                        on_click=lambda _: self.page.pop_dialog(),
                    ),
                    ft.FilledButton(
                        "Confirmar reserva",
                        on_click=confirm_reservation,
                    ),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
        )

    def _estimated_reservation_total(
        self, quantities: dict[str, int]
    ) -> Decimal | None:
        cakes = {cake.id: cake for cake in self.catalog_controller.cakes}
        total = Decimal("0.00")
        for item_type_id, quantity in quantities.items():
            cake = cakes.get(item_type_id)
            if cake is None:
                return None
            unit_price = (
                cake.regular_price
                if self.auth_controller.is_owner
                else cake.promotional_price or cake.regular_price
            )
            if unit_price is None:
                return None
            total += Decimal(str(unit_price)) * quantity
        return total.quantize(Decimal("0.01"))

    async def _submit_reservation(
        self,
        pickup_spot_id: str,
        quantities: dict[str, int],
        payment_method: str,
        cash_change_for: Decimal | None,
    ) -> None:
        self.is_creating_reservation = True
        self.catalog_view.reserve_button.disabled = True
        self.catalog_view.owner_reserve_button.disabled = True
        self.page.update()
        try:
            await self._create_selected_reservations(
                pickup_spot_id,
                quantities,
                payment_method,
                cash_change_for,
            )
        finally:
            self.is_creating_reservation = False
            self.catalog_view.refresh()
            self.page.update()

    async def _create_selected_reservations(
        self,
        pickup_spot_id: str,
        quantities: dict[str, int],
        payment_method: str,
        cash_change_for: Decimal | None,
    ) -> None:
        id_token = self.auth_controller.id_token
        if not id_token:
            raise ReservationError("Entre na sua conta para reservar bolos.")
        try:
            reservation = await self.reservation_controller.create_reservation(
                quantities=quantities,
                pickup_spot_id=pickup_spot_id,
                id_token=id_token,
                payment_method=payment_method,
                cash_change_for=cash_change_for,
            )
        except (FirebaseRestError, ReservationError, ValueError) as exc:
            self.catalog_controller.quantities = quantities.copy()
            await self.load_database_item_types()
            self.show_message(f"Não foi possível criar a reserva: {exc}")
            return

        self.catalog_controller.quantities = {
            item_type_id: 0 for item_type_id in quantities
        }
        await self.load_database_item_types()
        formatted_total = f"{reservation.total_amount:.2f}".replace(".", ",")
        self.show_notice(
            f"1 reserva criada. Valor a pagar: R$ {formatted_total}"
        )
        await self.open_reservations()

    async def open_production_form(self, _=None) -> None:
        if not self.auth_controller.is_owner:
            self.show_message("Apenas o dono pode registrar a produção.")
            return
        self.production_form_view.open_form(self.catalog_controller.cakes)

    async def add_stock(self, quantities: dict[str, int]) -> int:
        if (
            not self.auth_controller.is_owner
            or not self.auth_controller.id_token
        ):
            raise ValueError(
                "Apenas uma conta de dono autenticada pode registrar a produção."
            )
        total_units = await self.catalog_controller.add_stock(
            quantities, self.auth_controller.id_token
        )
        self.catalog_view.refresh()
        self.page.update()
        return total_units

    async def remove_available_stock(
        self, item_type_id: str, quantity: int
    ) -> int:
        if not self.auth_controller.is_owner or not self.auth_controller.id_token:
            raise ValueError("Apenas o dono pode remover unidades do estoque.")
        try:
            removed = await self.catalog_controller.remove_available_units(
                item_type_id, quantity, self.auth_controller.id_token
            )
        except (FirebaseRestError, ValueError):
            await self.load_database_item_types()
            raise
        self.catalog_view.refresh()
        self.page.update()
        return removed


def create_application(page: ft.Page) -> DocuraEsperancaApplication:
    return DocuraEsperancaApplication(page)
