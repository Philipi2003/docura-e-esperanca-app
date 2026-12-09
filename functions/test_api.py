import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import pytest
from firebase_admin import auth as firebase_auth

from api import (
    ALLOWED_ORIGINS,
    ApiError,
    _create_items,
    _create_reservation,
    _delete_item,
    _list_item_types,
    _only_fields,
    _public_catalog,
    _remove_items,
    _reservation_quantities,
    _register_fcm_token,
    _resolve_private_route,
    _route_notification,
    _sync_firebase_storage_role,
    _timestamp,
    _unregister_fcm_token,
    _notification_tokens,
    _payment_details,
    _validate_item_type,
    _validate_pickup_spot,
    _validate_cash_change,
    handle_request,
)


class FakeRequest:
    def __init__(self, path, method="GET", headers=None, body=None, args=None):
        self.path = path
        self.method = method
        self.headers = headers or {}
        self.body = body
        self.args = args or {}

    def get_json(self, silent=False):
        if not silent:
            raise AssertionError("the handler should parse JSON silently")
        return self.body


def _payload(response):
    return json.loads(response.get_data(as_text=True))


def test_health_route_does_not_open_database():
    response = handle_request(
        FakeRequest("/api/v1/health"),
        connection_factory=lambda: pytest.fail("health must not connect to Postgres"),
    )

    assert response.status_code == 200
    assert _payload(response) == {"status": "ok"}


def test_private_route_requires_bearer_token_before_database_access():
    response = handle_request(
        FakeRequest("/api/v1/profile"),
        connection_factory=lambda: pytest.fail("unauthenticated request reached database"),
    )

    assert response.status_code == 401
    assert _payload(response)["error"]["code"] == "unauthenticated"


def test_invalid_firebase_token_is_rejected_before_database_access():
    def reject_token(token):
        assert token == "invalid"
        raise firebase_auth.InvalidIdTokenError("invalid token")

    response = handle_request(
        FakeRequest(
            "/api/v1/profile",
            headers={"Authorization": "Bearer invalid"},
        ),
        connection_factory=lambda: pytest.fail("invalid token reached database"),
        token_verifier=reject_token,
    )

    assert response.status_code == 401
    assert _payload(response)["error"]["code"] == "invalid_token"


def test_unknown_origin_is_rejected_before_route_processing():
    response = handle_request(
        FakeRequest(
            "/api/v1/health",
            headers={"Origin": "https://untrusted.example"},
        ),
        connection_factory=lambda: pytest.fail("health must not connect to Postgres"),
    )

    assert response.status_code == 403


def test_preflight_allows_configured_frontend_origin():
    origin = next(iter(ALLOWED_ORIGINS))
    response = handle_request(
        FakeRequest("/api/v1/catalog", method="OPTIONS", headers={"Origin": origin}),
        connection_factory=lambda: pytest.fail("preflight must not connect to Postgres"),
    )

    assert response.status_code == 204
    assert response.headers["Access-Control-Allow-Origin"] == origin


def test_preflight_allows_new_firebase_hosting_domain():
    origin = "https://docura-e-esperanca-app.web.app"
    response = handle_request(
        FakeRequest("/api/v1/catalog", method="OPTIONS", headers={"Origin": origin}),
        connection_factory=lambda: pytest.fail("preflight must not connect to Postgres"),
    )

    assert response.status_code == 204
    assert response.headers["Access-Control-Allow-Origin"] == origin


def test_fcm_token_routes_require_an_authenticated_http_method():
    assert (
        _resolve_private_route("/api/v1/notifications/token", "POST")
        == "fcm_token_register"
    )
    assert (
        _resolve_private_route("/api/v1/notifications/token", "DELETE")
        == "fcm_token_unregister"
    )
    assert (
        _resolve_private_route("/api/v1/notifications/token", "GET")
        == "method_not_allowed"
    )


def test_fcm_token_registration_binds_token_to_verified_firebase_uid():
    class RecordingConnection:
        def execute(self, query, params):
            self.query = query
            self.params = params

    connection = RecordingConnection()
    result = _register_fcm_token(
        connection,
        {"uid": "firebase-user-1"},
        {"token": "fcm-registration-token"},
    )

    assert result == {"registered": True}
    assert "ON CONFLICT (token) DO UPDATE" in connection.query
    assert connection.params == ("fcm-registration-token", "firebase-user-1")


def test_fcm_token_unregistration_only_removes_callers_token():
    class RecordingConnection:
        def execute(self, query, params):
            self.query = query
            self.params = params

    connection = RecordingConnection()
    result = _unregister_fcm_token(
        connection,
        {"uid": "firebase-user-1"},
        {"token": "fcm-registration-token"},
    )

    assert result == {"registered": False}
    assert "token = %s AND auth_uid = %s" in connection.query
    assert connection.params == ("fcm-registration-token", "firebase-user-1")


def test_fcm_registration_rejects_whitespace_in_tokens():
    with pytest.raises(ApiError, match="token de notificação"):
        _register_fcm_token(
            connection=None,
            claims={"uid": "firebase-user-1"},
            payload={"token": "not a token"},
        )


def test_notifications_route_only_sends_requested_business_events():
    assert _route_notification("reservation_create", {})["audience"] == "DONO"
    assert _route_notification(
        "reservation_cancel:reservation-id",
        {"reservation": {"id": "reservation-id", "cancelled_by": "CLIENTE"}},
    ) is None
    assert _route_notification(
        "reservation_cancel:reservation-id",
        {"reservation": {"id": "reservation-id", "cancelled_by": "DONO"}},
    )["event"] == "reservation_cancelled"
    assert _route_notification(
        "admin_pickup_spot_delete:spot-id",
        {},
        {"reservation_ids": ["reservation-id"]},
    )["reservation_ids"] == ["reservation-id"]


def test_pickup_spot_removal_targets_only_affected_customers():
    class RecordingConnection:
        def execute(self, query, params):
            self.query = query
            self.params = params
            return self

        def fetchall(self):
            return [{"token": "customer-token"}]

    connection = RecordingConnection()
    tokens = _notification_tokens(
        connection,
        {
            "event": "reservation_cancelled",
            "reservation_ids": ["reservation-id"],
        },
    )

    assert tokens == ["customer-token"]
    assert "SELECT DISTINCT t.token" in connection.query
    assert connection.params == (["reservation-id"],)


def test_timestamp_requires_timezone():
    with pytest.raises(ApiError, match="fuso horário"):
        _timestamp("2026-11-17T17:00:00", "window_start")


def test_pickup_spot_creation_can_omit_active_flag():
    fields = _validate_pickup_spot(
        {
            "name": "Praça",
            "address": "Rua Central, 10",
            "window_start": "2026-11-18T14:00:00-03:00",
            "window_end": "2026-11-18T17:00:00-03:00",
        },
        partial=False,
    )

    assert fields["window_end"] > fields["window_start"]
    assert "is_active" not in fields


def test_item_type_prices_are_required_and_promotion_must_be_lower():
    fields = _validate_item_type(
        {"name": "Chocolate", "regular_price": 45, "promotional_price": 39.9},
        partial=False,
    )

    assert str(fields["regular_price"]) == "45.00"
    assert str(fields["promotional_price"]) == "39.90"
    assert fields["category"] == "Outros"
    with pytest.raises(ApiError, match="menor que o preço normal"):
        _validate_item_type(
            {
                "name": "Chocolate",
                "regular_price": 45,
                "promotional_price": 45,
            },
            partial=False,
        )


def test_item_type_creation_accepts_the_app_form_payload():
    fields = _validate_item_type(
        {
            "name": "Churros",
            "category": "Doces típicos",
            "description": "Massa de chocolate com recheio de churros",
            "image_url": "https://example.com/churros.jpg",
            "regular_price": 12,
            "promotional_price": None,
            "is_custom_order_only": False,
            "is_active": True,
        },
        partial=False,
    )

    assert fields["name"] == "Churros"
    assert fields["category"] == "Doces típicos"
    assert fields["regular_price"] == 12
    assert fields["image_url"] == "https://example.com/churros.jpg"


def test_item_type_category_must_be_nonempty_text():
    with pytest.raises(ApiError, match="category"):
        _validate_item_type(
            {"name": "Chocolate", "category": "  ", "regular_price": 45},
            partial=False,
        )


def test_public_catalog_includes_category():
    class Result:
        def fetchall(self):
            return [{"id": "type-1", "category": "Brownies", "stock": 2}]

    class Connection:
        def execute(self, query):
            assert "t.category" in query
            return Result()

    assert _public_catalog(Connection()) == [
        {"id": "type-1", "category": "Brownies", "stock": 2}
    ]


def test_reservation_items_store_category_snapshot():
    item_type_id = UUID("00000000-0000-0000-0000-000000000001")
    item_id = UUID("00000000-0000-0000-0000-000000000002")
    pickup_spot_id = UUID("00000000-0000-0000-0000-000000000003")
    reservation_id = UUID("00000000-0000-0000-0000-000000000004")
    now = datetime.now(timezone.utc)

    class Result:
        def __init__(self, row=None, rows=None):
            self.row = row
            self.rows = rows or []

        def fetchone(self):
            return self.row

        def fetchall(self):
            return self.rows

    class Connection:
        def __init__(self):
            self.inserted_items = []

        def execute(self, query, params=None):
            if "INSERT INTO public.users" in query:
                return Result(
                    {
                        "id": UUID("00000000-0000-0000-0000-000000000005"),
                        "name": "Cliente",
                        "role": "CLIENTE",
                    }
                )
            if "FROM public.pickup_spots" in query:
                return Result(
                    {
                        "id": pickup_spot_id,
                        "name": "Loja",
                        "address": "Rua A",
                        "window_start": now + timedelta(days=1),
                        "window_end": now + timedelta(days=1, hours=4),
                        "is_active": True,
                        "deleted_at": None,
                    }
                )
            if "FROM public.item_types" in query:
                return Result(
                    {
                        "id": item_type_id,
                        "name": "Brownie",
                        "category": "Brownies",
                        "is_active": True,
                        "is_custom_order_only": False,
                        "regular_price": Decimal("12.00"),
                        "promotional_price": None,
                    }
                )
            if "FROM public.items" in query and query.lstrip().startswith("SELECT"):
                return Result(rows=[{"id": item_id}])
            if "UPDATE public.items" in query:
                return Result(rows=[{"id": item_id}])
            if "INSERT INTO public.reservations" in query:
                return Result(
                    {
                        "id": reservation_id,
                        "user_id": UUID(
                            "00000000-0000-0000-0000-000000000005"
                        ),
                        "pickup_spot_id": pickup_spot_id,
                        "sale_type": "PROMOCAO",
                        "status": "ATIVA",
                        "payment_method": "NAO_INFORMADO",
                        "cash_change_for": None,
                        "created_at": now,
                    }
                )
            if "FROM public.reservations AS r" in query:
                return Result(rows=[{"id": reservation_id, "items": []}])
            raise AssertionError(f"Unexpected query: {query}")

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def executemany(self, query, rows):
            assert "category_snapshot" in query
            self.inserted_items = list(rows)

    connection = Connection()
    _create_reservation(
        connection,
        {"uid": "client-uid", "email": "cliente@example.com"},
        {
            "pickup_spot_id": str(pickup_spot_id),
            "items": [{"item_type_id": str(item_type_id), "quantity": 1}],
        },
    )

    assert connection.inserted_items[0][4] == "Brownies"


def test_unknown_fields_are_named_in_the_validation_error():
    with pytest.raises(ApiError, match="image_data") as exc_info:
        _only_fields(
            {"name": "Churros", "image_data": "not-an-api-field"},
            {"name"},
        )

    assert exc_info.value.code == "unknown_fields"


def test_reservation_accepts_multiple_flavors_and_units_as_one_request():
    quantities = _reservation_quantities(
        [
            {
                "item_type_id": "00000000-0000-0000-0000-000000000002",
                "quantity": 2,
            },
            {
                "item_type_id": "00000000-0000-0000-0000-000000000003",
                "quantity": 2,
            },
        ]
    )

    assert len(quantities) == 2
    assert sum(quantities.values()) == 4


@pytest.mark.parametrize(
    ("payload", "expected"),
    [
        ({}, ("NAO_INFORMADO", None)),
        ({"payment_method": "PIX"}, ("PIX", None)),
        ({"payment_method": "DINHEIRO"}, ("DINHEIRO", None)),
        (
            {"payment_method": "DINHEIRO", "cash_change_for": 50},
            ("DINHEIRO", Decimal("50.00")),
        ),
        (
            {"payment_method": "CARTAO", "cash_change_for": None},
            ("CARTAO", None),
        ),
    ],
)
def test_payment_details_accept_supported_methods_and_optional_cash_change(
    payload, expected
):
    assert _payment_details(payload) == expected


@pytest.mark.parametrize(
    "payload",
    [
        {"payment_method": "TRANSFERENCIA"},
        {"payment_method": ["PIX"]},
        {"payment_method": "PIX", "cash_change_for": 50},
        {"payment_method": "DINHEIRO", "cash_change_for": 0},
        {"payment_method": "DINHEIRO", "cash_change_for": True},
        {"payment_method": "DINHEIRO", "cash_change_for": 50.001},
    ],
)
def test_payment_details_reject_invalid_method_or_cash_change(payload):
    with pytest.raises(ApiError):
        _payment_details(payload)


@pytest.mark.parametrize("cash_change_for", [Decimal("50.00"), Decimal("49.99")])
def test_cash_change_must_exceed_reservation_total(cash_change_for):
    with pytest.raises(ApiError, match="maior que o total"):
        _validate_cash_change(
            "DINHEIRO",
            cash_change_for,
            Decimal("50.00"),
        )


def test_cash_change_above_reservation_total_is_valid():
    _validate_cash_change(
        "DINHEIRO",
        Decimal("50.01"),
        Decimal("50.00"),
    )


def test_stock_batches_cannot_exceed_500_units_before_database_access():
    with pytest.raises(ApiError, match="no máximo 500"):
        _create_items(
            connection=None,
            payload={
                "items": [
                    {
                        "item_type_id": "00000000-0000-0000-0000-000000000001",
                        "quantity": 501,
                    }
                ]
            },
        )


def test_admin_routes_include_stock_listing_and_reservation_deletion():
    assert _resolve_private_route("/api/v1/admin/items", "GET") == "admin_items_list"
    assert (
        _resolve_private_route("/api/v1/admin/reservations/res-1", "DELETE")
        == "admin_reservation_delete:res-1"
    )


def test_storage_role_mirror_uses_the_supabase_profile_role(monkeypatch):
    class Snapshot:
        exists = False

    class Document:
        def __init__(self):
            self.value = None

        def get(self):
            return Snapshot()

        def set(self, value, merge):
            self.value = (value, merge)

    document = Document()
    collection = type(
        "Collection",
        (),
        {"document": lambda self, user_id: document},
    )()
    client = type(
        "Client",
        (),
        {"collection": lambda self, name: collection},
    )()
    monkeypatch.setattr("api._firebase_app", lambda: object())
    monkeypatch.setattr("api.firebase_firestore.client", lambda app: client)

    _sync_firebase_storage_role({"auth_uid": "owner-uid", "role": "DONO"})

    assert document.value == ({"role": "DONO"}, True)


def test_admin_item_types_include_available_and_reserved_stock_counts():
    class Result:
        def fetchall(self):
            return [
                {
                    "id": "type-1",
                    "name": "Brigadeiro",
                    "stock": 3,
                    "reserved_stock": 2,
                }
            ]

    class Connection:
        def execute(self, query):
            assert "i.status = 'DISPONIVEL'" in query
            assert "i.status = 'RESERVADO'" in query
            return Result()

    rows = _list_item_types(Connection())

    assert rows[0]["stock"] == 3
    assert rows[0]["reserved_stock"] == 2


def test_reserved_item_cannot_be_removed_from_stock():
    class Result:
        def __init__(self, row):
            self.row = row

        def fetchone(self):
            return self.row

    class Connection:
        def __init__(self):
            self.calls = 0

        def execute(self, query, params):
            self.calls += 1
            if self.calls == 1:
                assert "status = 'DISPONIVEL'" in query
                return Result(None)
            return Result({"status": "RESERVADO"})

    with pytest.raises(ApiError, match="Somente unidades disponíveis"):
        _delete_item(
            Connection(),
            UUID("00000000-0000-0000-0000-000000000001"),
        )


def test_bulk_removal_changes_only_the_requested_available_units():
    class Result:
        def __init__(self, rows):
            self.rows = rows

        def fetchall(self):
            return self.rows

    class Connection:
        def __init__(self):
            self.calls = 0

        def execute(self, query, params):
            self.calls += 1
            if self.calls == 1:
                assert "status = 'DISPONIVEL'" in query
                assert params[1] == 2
                return Result([{"id": "unit-1"}, {"id": "unit-2"}])
            assert "status = 'DISPONIVEL'" in query
            assert "SET status = 'REMOVIDO'" in query
            return Result([{"id": "unit-1"}, {"id": "unit-2"}])

    result = _remove_items(
        Connection(),
        {
            "item_type_id": "00000000-0000-0000-0000-000000000001",
            "quantity": 2,
        },
    )

    assert result["removed"] == 2


def test_bulk_removal_fails_without_removing_a_partial_quantity():
    class Result:
        def fetchall(self):
            return [{"id": "unit-1"}]

    class Connection:
        calls = 0

        def execute(self, query, params):
            self.calls += 1
            return Result()

    connection = Connection()
    with pytest.raises(ApiError, match="estoque não reservado mudou"):
        _remove_items(
            connection,
            {
                "item_type_id": "00000000-0000-0000-0000-000000000001",
                "quantity": 2,
            },
        )
    assert connection.calls == 1


def test_bulk_removal_route_is_available_to_admin_items_endpoint():
    assert (
        _resolve_private_route("/api/v1/admin/items/remove", "POST")
        == "admin_items_remove"
    )
