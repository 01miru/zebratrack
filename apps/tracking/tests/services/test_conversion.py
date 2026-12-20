import json
from decimal import Decimal

import pytest

from apps.tracking.models import Conversion, ConversionItem
from apps.tracking.services import ConversionService
from apps.tracking.validation import InputError

from ..conftest import ORIGIN

pytestmark = pytest.mark.django_db


def test_purchase_with_items_and_attribution(form):
    items = [
        {
            "id": "p1",
            "vid": "stock1",
            "name": "Koszulka",
            "variant": "M",
            "price": 99.95,
            "qty": 2,
            "url": ORIGIN + "/p1?token=secret",
        }
    ]
    record = ConversionService.call(
        form(event_type="purchase", event_value="199.90", event_label="PLN 199.90 #12345", items=json.dumps(items)),
        ORIGIN,
    )
    assert record.amount == Decimal("199.9000")
    assert record.event_value == "199.90"
    assert (record.currency, record.order_reference) == ("PLN", "12345")
    assert record.ad_session_id == "ad_abc123"
    item = record.items.get()
    assert (item.product_id, item.variant_id, item.url) == ("p1", "stock1", ORIGIN + "/p1")
    assert (item.price, item.quantity) == (Decimal("99.9500"), Decimal("2.0000"))


@pytest.mark.parametrize(
    ("kind", "value", "amount"),
    [
        ("add_to_cart", "10.5", Decimal("10.5000")),
        ("phone_click", "+48123456789", None),
        ("email_click", "info@example.test", None),
        ("ai_button", "ChatGPT", None),
        ("external_link", "https://example.test/", None),
        ("social_exit", "https://facebook.com/example", None),
        ("booking_click", "https://booksy.com/widget", None),
        ("booking_complete", "https://booksy.com/widget", None),
        ("booking_step", "time", None),
        ("form_submit", "cf7:1", None),
        ("checkout_step", "checkout:address", None),
        ("account_form", "account:profile", None),
    ],
)
def test_other_conversion_types(form, kind, value, amount):
    record = ConversionService.call(form(event_type=kind, event_value=value, event_label="Test"), ORIGIN)
    assert (record.event_type, record.event_value, record.amount) == (kind, value, amount)
    assert (record.currency, record.order_reference) == ("", "")


def test_url_value_is_sanitized(form):
    record = ConversionService.call(form(event_type="external_link", event_value="https://ex.test/a?token=x"), ORIGIN)
    assert record.event_value == "https://ex.test/a"


def test_purchase_without_price(form):
    record = ConversionService.call(form(event_type="purchase", event_label="PLN #42", event_value=""), ORIGIN)
    assert record.amount is None
    assert record.order_reference == "42"


@pytest.mark.parametrize(
    "fields",
    [
        {"event_type": "unknown"},
        {"event_type": "purchase", "event_value": "Infinity"},
        {"event_type": "purchase", "event_value": "-5"},
    ],
)
def test_invalid_conversion(form, fields):
    with pytest.raises(InputError):
        ConversionService.call(form(**fields), ORIGIN)


@pytest.mark.parametrize(
    "items",
    [
        "{",
        "{}",
        "[1]",
        '[{"id": "p1","price":-1}]',
        '[{"qty":0}]',
        '[{"price":"NaN"}]',
        '[{"name":null}]',
        json.dumps([{}] * 51),
    ],
)
def test_malformed_items_save_nothing(form, items):
    with pytest.raises(InputError):
        ConversionService.call(form(event_type="purchase", event_value="5", items=items), ORIGIN)
    assert not Conversion.objects.exists()
    assert not ConversionItem.objects.exists()
