from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import flet as ft
import pytest

from application import DocuraEsperancaApplication
from contact_links import whatsapp_link
from features.reservations.reservation_logic import Reservation, ReservationController
from features.reservations.reservation_view import ReservationView


def test_reservation_card_uses_fluid_width_and_wraps_header_on_mobile():
    page = SimpleNamespace(update=Mock())
    view = ReservationView(
        page,
        on_back=Mock(),
        on_cancel=AsyncMock(),
        on_complete=AsyncMock(),
        on_delete=AsyncMock(),
        on_filter=AsyncMock(),
        on_refresh=AsyncMock(),
        on_message=Mock(),
    )
    reservation = Reservation(
        id="a401bda7-f8b1-4f5c-8a35-da1a0aa30aca",
        user_id="user-1",
        user_name="Cliente com nome extenso",
        pickup_spot_id="centro",
        pickup_spot_name="Loja do Centro",
        pickup_spot_address="Rua A, 123, bairro e cidade",
        pickup_arrival_at=None,
        pickup_departure_at=None,
        item_ids=("item-1",),
        item_type_names=("Sabor de bolo",),
        item_categories=("Brownies",),
        unit_prices=(Decimal("10.00"),),
        total_amount=Decimal("10.00"),
        sale_type="NORMAL",
        status="ATIVA",
        created_at=None,
        payment_method="DINHEIRO",
        cash_change_for=Decimal("50.00"),
    )

    view.set_reservations(
        [reservation],
        is_owner=True,
        pickup_spots=[],
        selected_pickup_spot_id=None,
    )

    card = view.list_column.controls[0]
    header = card.content.controls[0]
    assert card.width is None
    assert isinstance(header, ft.ResponsiveRow)
    assert [control.col["xs"] for control in header.controls] == [12, 12]
    assert view.list_column.horizontal_alignment == ft.CrossAxisAlignment.STRETCH
    assert (
        view.root.content.content.horizontal_alignment
        == ft.CrossAxisAlignment.STRETCH
    )
    actions = card.content.controls[-1]
    contact_button = actions.controls[0]
    assert contact_button.content.controls[0].semantics_label == "WhatsApp"
    assert contact_button.content.controls[1].value == "Entrar em contato"
    assert header.controls[0].content.value == "Reserva #a401bda7"
    assert any(
        control.value == "Pagamento: Dinheiro"
        for control in card.content.controls
        if isinstance(control, ft.Text)
    )
    assert any(
        control.value == "Troco para: R$ 50,00"
        for control in card.content.controls
        if isinstance(control, ft.Text)
    )
    assert any(
        control.value == "Brownies - Sabor de bolo · R$ 10,00"
        for control in card.content.controls
        if isinstance(control, ft.Text)
    )
    assert contact_button.url == whatsapp_link(
        "Olá! Sou o cliente da reserva a401bda7 "
        "e gostaria de obter algumas informações."
    )


def test_reservation_contact_falls_back_when_identifier_is_missing():
    page = SimpleNamespace(update=Mock())
    view = ReservationView(
        page,
        on_back=Mock(),
        on_cancel=AsyncMock(),
        on_complete=AsyncMock(),
        on_delete=AsyncMock(),
        on_filter=AsyncMock(),
        on_refresh=AsyncMock(),
        on_message=Mock(),
    )
    reservation = Reservation(
        id=" ",
        user_id="user-1",
        user_name="Cliente",
        pickup_spot_id="centro",
        pickup_spot_name="Loja do Centro",
        pickup_spot_address="Rua A",
        pickup_arrival_at=None,
        pickup_departure_at=None,
        item_ids=(),
        item_type_names=(),
        unit_prices=(),
        total_amount=Decimal("0.00"),
        sale_type="NORMAL",
        status="ATIVA",
        created_at=None,
    )

    card = view._reservation_card(reservation)
    contact_button = card.content.controls[-1].controls[0]
    assert not any(
        isinstance(control, ft.Text)
        and control.value.startswith("Pagamento:")
        for control in card.content.controls
    )
    assert contact_button.url == whatsapp_link(
        "Olá! Gostaria de obter algumas informações sobre minha reserva."
    )


@pytest.mark.asyncio
async def test_reserving_multiple_flavors_creates_one_reservation():
    app = object.__new__(DocuraEsperancaApplication)
    app.auth_controller = SimpleNamespace(
        is_authenticated=True,
        is_owner=False,
        id_token="customer-token",
        user_id="customer-1",
        user_name="Maria",
    )
    app.pickup_spot_controller = SimpleNamespace(
        selected_pickup_spot=SimpleNamespace(id="centro")
    )
    app.catalog_controller = SimpleNamespace(
        quantities={"chocolate": 2, "morango": 1},
        cakes=[SimpleNamespace(id="chocolate"), SimpleNamespace(id="morango")],
    )
    app.catalog_view = SimpleNamespace(
        reserve_button=SimpleNamespace(disabled=False),
        owner_reserve_button=SimpleNamespace(disabled=False),
        refresh=Mock(),
    )
    app.page = SimpleNamespace(
        update=Mock(),
        show_dialog=Mock(),
        pop_dialog=Mock(),
    )
    app.is_creating_reservation = False
    app.reservation_controller = SimpleNamespace(
        create_reservation=AsyncMock(
            return_value=SimpleNamespace(total_amount=Decimal("45.00"))
        )
    )
    app.load_database_item_types = AsyncMock()
    app.show_notice = Mock()
    app.show_message = Mock()
    app.open_reservations = AsyncMock()

    await app.start_reservation()
    dialog = app.page.show_dialog.call_args.args[0]
    dialog.content.controls[0].value = "PIX"
    await dialog.actions[1].on_click(None)

    calls = app.reservation_controller.create_reservation.await_args_list
    assert [call.kwargs["quantities"] for call in calls] == [
        {"chocolate": 2, "morango": 1},
    ]
    assert calls[0].kwargs["payment_method"] == "PIX"
    assert calls[0].kwargs["cash_change_for"] is None
    assert app.catalog_controller.quantities == {
        "chocolate": 0,
        "morango": 0,
    }
    app.show_notice.assert_called_once_with(
        "1 reserva criada. Valor a pagar: R$ 45,00"
    )
    app.open_reservations.assert_awaited_once()


@pytest.mark.asyncio
async def test_owner_reservation_skips_payment_question():
    app = object.__new__(DocuraEsperancaApplication)
    app.auth_controller = SimpleNamespace(
        is_authenticated=True,
        is_owner=True,
        id_token="owner-token",
        user_id="owner-1",
    )
    app.pickup_spot_controller = SimpleNamespace(
        selected_pickup_spot=SimpleNamespace(id="centro")
    )
    app.catalog_controller = SimpleNamespace(
        quantities={"chocolate": 1},
        cakes=[SimpleNamespace(id="chocolate")],
    )
    app.catalog_view = SimpleNamespace(
        reserve_button=SimpleNamespace(disabled=False),
        owner_reserve_button=SimpleNamespace(disabled=False),
        refresh=Mock(),
    )
    app.page = SimpleNamespace(
        update=Mock(),
        show_dialog=Mock(),
    )
    app.is_creating_reservation = False
    app.reservation_controller = SimpleNamespace(
        create_reservation=AsyncMock(
            return_value=SimpleNamespace(total_amount=Decimal("45.00"))
        )
    )
    app.load_database_item_types = AsyncMock()
    app.show_notice = Mock()
    app.show_message = Mock()
    app.open_reservations = AsyncMock()

    await app.start_reservation()

    app.page.show_dialog.assert_not_called()
    app.reservation_controller.create_reservation.assert_awaited_once()
    call = app.reservation_controller.create_reservation.await_args
    assert call.kwargs["payment_method"] == "NAO_INFORMADO"
    assert call.kwargs["cash_change_for"] is None


@pytest.mark.asyncio
async def test_reservation_payment_dialog_requires_change_above_total():
    app = object.__new__(DocuraEsperancaApplication)
    app.auth_controller = SimpleNamespace(is_owner=False)
    app.catalog_controller = SimpleNamespace(
        cakes=[
            SimpleNamespace(
                id="chocolate",
                regular_price=50,
                promotional_price=45,
            )
        ]
    )
    app.page = SimpleNamespace(
        update=Mock(),
        show_dialog=Mock(),
        pop_dialog=Mock(),
    )
    app._submit_reservation = AsyncMock()

    app._show_reservation_payment_dialog(
        "spot-1",
        {"chocolate": 1},
    )
    dialog = app.page.show_dialog.call_args.args[0]
    payment_method, cash_change_for = dialog.content.controls[:2]
    payment_method.value = "DINHEIRO"
    payment_method.on_select(SimpleNamespace(control=payment_method))
    assert cash_change_for.visible
    cash_change_for.value = "45,00"

    await dialog.actions[1].on_click(None)

    app.page.pop_dialog.assert_not_called()
    app._submit_reservation.assert_not_awaited()
    assert dialog.content.controls[-1].value == (
        "O valor para troco precisa ser maior que o total da reserva."
    )


@pytest.mark.asyncio
async def test_reservation_sends_multiple_flavors_in_one_request():
    controller = ReservationController()
    controller.api_client.create_reservation = AsyncMock(
        return_value={
            "id": "reservation-1",
            "user_id": "user-1",
            "user_name": "Cliente",
            "pickup_spot_id": "spot-1",
            "pickup_spot_name": "Loja",
            "pickup_spot_address": "Rua A",
            "window_start": "2099-12-01T13:00:00+00:00",
            "window_end": "2099-12-01T21:00:00+00:00",
            "items": [
                {
                    "item_id": "unit-1",
                    "item_type_id": "type-1",
                    "item_type_name": "Brigadeiro",
                    "category": "Brownies",
                    "unit_price": 39.9,
                },
                {
                    "item_id": "unit-2",
                    "item_type_id": "type-2",
                    "item_type_name": "Morango",
                    "category": "Doces finos",
                    "unit_price": 45,
                },
            ],
            "total_amount": 84.9,
            "sale_type": "PROMOCAO",
            "status": "ATIVA",
            "payment_method": "DINHEIRO",
            "cash_change_for": 100,
            "created_at": "2099-11-30T12:00:00+00:00",
        }
    )

    reservation = await controller.create_reservation(
        quantities={"type-1": 2, "type-2": 1},
        pickup_spot_id="spot-1",
        id_token="firebase-token",
        payment_method="DINHEIRO",
        cash_change_for=Decimal("100.00"),
    )

    assert reservation.total_amount == Decimal("84.90")
    assert reservation.item_ids == ("unit-1", "unit-2")
    assert reservation.item_categories == ("Brownies", "Doces finos")
    controller.api_client.create_reservation.assert_awaited_once_with(
        {
            "pickup_spot_id": "spot-1",
            "payment_method": "DINHEIRO",
            "cash_change_for": 100.0,
            "items": [
                {"item_type_id": "type-1", "quantity": 2},
                {"item_type_id": "type-2", "quantity": 1},
            ],
        },
        "firebase-token",
    )
    assert reservation.payment_method == "DINHEIRO"
    assert reservation.cash_change_for == Decimal("100.00")


def test_reservation_category_filter_keeps_reservations_with_matching_items():
    page = SimpleNamespace(update=Mock())
    view = ReservationView(
        page,
        on_back=Mock(),
        on_cancel=AsyncMock(),
        on_complete=AsyncMock(),
        on_delete=AsyncMock(),
        on_filter=AsyncMock(),
        on_refresh=AsyncMock(),
        on_message=Mock(),
    )
    view._reservation_card = lambda reservation: reservation.id
    reservations = [
        Reservation(
            id="brownie-reservation",
            user_id="user-1",
            user_name="Cliente",
            pickup_spot_id="spot-1",
            pickup_spot_name="Loja",
            pickup_spot_address="Rua A",
            pickup_arrival_at=None,
            pickup_departure_at=None,
            item_ids=("item-1",),
            item_type_names=("Brownie",),
            unit_prices=(Decimal("10.00"),),
            total_amount=Decimal("10.00"),
            sale_type="NORMAL",
            status="ATIVA",
            created_at=None,
            item_categories=("Brownies",),
        ),
        Reservation(
            id="cookie-reservation",
            user_id="user-1",
            user_name="Cliente",
            pickup_spot_id="spot-1",
            pickup_spot_name="Loja",
            pickup_spot_address="Rua A",
            pickup_arrival_at=None,
            pickup_departure_at=None,
            item_ids=("item-2",),
            item_type_names=("Cookie",),
            unit_prices=(Decimal("10.00"),),
            total_amount=Decimal("10.00"),
            sale_type="NORMAL",
            status="ATIVA",
            created_at=None,
            item_categories=("Cookies",),
        ),
    ]

    view.set_reservations(
        reservations,
        is_owner=False,
        pickup_spots=[],
        selected_pickup_spot_id=None,
    )
    view._category_filter_changed(
        SimpleNamespace(control=SimpleNamespace(value="Brownies"))
    )

    assert view.list_column.controls == ["brownie-reservation"]


@pytest.mark.asyncio
async def test_owner_reservation_can_store_payment_as_not_provided():
    controller = ReservationController()
    controller.api_client.create_reservation = AsyncMock(
        return_value={
            "id": "reservation-1",
            "items": [],
            "total_amount": 0,
            "payment_method": "NAO_INFORMADO",
            "cash_change_for": None,
        }
    )

    await controller.create_reservation(
        quantities={"type-1": 1},
        pickup_spot_id="spot-1",
        id_token="owner-token",
        payment_method="NAO_INFORMADO",
    )

    payload = controller.api_client.create_reservation.await_args.args[0]
    assert payload["payment_method"] == "NAO_INFORMADO"
    assert payload["cash_change_for"] is None


@pytest.mark.asyncio
async def test_reservation_listing_uses_server_side_pickup_filter():
    controller = ReservationController()
    controller.api_client.list_reservations = AsyncMock(return_value=[])

    await controller.load_reservations(
        user_id="owner-uid",
        id_token="firebase-token",
        is_owner=True,
        pickup_spot_id="spot-1",
    )

    controller.api_client.list_reservations.assert_awaited_once_with(
        id_token="firebase-token",
        is_owner=True,
        pickup_spot_id="spot-1",
    )


@pytest.mark.asyncio
async def test_cancelling_reservation_uses_api_response_for_local_state():
    controller = ReservationController()
    controller.api_client.cancel_reservation = AsyncMock(
        return_value={
            "id": "reservation-1",
            "user_id": "user-1",
            "user_name": "Cliente",
            "pickup_spot_id": "spot-1",
            "pickup_spot_name": "Loja",
            "pickup_spot_address": "Rua A",
            "window_start": None,
            "window_end": None,
            "items": [],
            "total_amount": 0,
            "sale_type": "PROMOCAO",
            "status": "CANCELADA",
            "created_at": None,
            "cancelled_by": "CLIENTE",
            "cancelled_at": "2099-12-01T12:00:00+00:00",
        }
    )

    await controller.cancel_reservation(
        "reservation-1", id_token="firebase-token"
    )

    controller.api_client.cancel_reservation.assert_awaited_once_with(
        "reservation-1", "firebase-token"
    )
