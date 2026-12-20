from decimal import Decimal
import io
import json
from urllib.parse import urlencode

from django.core.management import call_command
from django.test import TestCase, Client
from django.urls import reverse
from .models import Project, ProjectOrigin, PageView, AdVisit, Conversion, ConversionItem, BooksyTrace


class CollectorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.project = Project.objects.create(name="Test shop")
        cls.origin = "https://shop.example.test"
        ProjectOrigin.objects.create(project=cls.project, origin=cls.origin)
        cls.other = Project.objects.create(name="Other shop")
        ProjectOrigin.objects.create(project=cls.other, origin="https://other.example.test")

    def setUp(self):
        # Also verifies the collector exemptions with CSRF checks enabled.
        self.client = Client(enforce_csrf_checks=True)
        self.common = {
            "project_id": str(self.project.pk),
            "session_id": "s_abc123",
            "url": self.origin + "/produkt?utm_source=google&key=secret#hidden",
        }
        self.identifying = {"visitor_id": "v_abc123", "ad_session_id": "ad_abc123"}

    def send(self, endpoint, payload=None, *, origin="default", method="post"):
        headers = {} if origin is None else {"HTTP_ORIGIN": self.origin if origin == "default" else origin}
        data = dict(self.common, **(payload or {}))
        return getattr(self.client, method)(
            reverse(f"tracking:{endpoint}"),
            urlencode(data),
            content_type="application/x-www-form-urlencoded",
            **headers,
        )

    def assert_saved(self, result):
        self.assertEqual(result.status_code, 201, result.content)
        self.assertTrue(result.json()["ok"])
        self.assertEqual(result["Access-Control-Allow-Origin"], self.origin)
        self.assertEqual(result["Cache-Control"], "no-store")
        self.assertNotIn("Access-Control-Allow-Credentials", result)

    def test_pageview_and_leave(self):
        data = dict(self.identifying, event="pageview", referrer="https://chatgpt.com/?token=secret", title="Produkt")
        self.assert_saved(self.send("pageview", data))
        self.assert_saved(self.send("pageview", dict(data, event="leave")))
        page = PageView.objects.get(event="pageview")
        self.assertEqual(page.url, self.origin + "/produkt?utm_source=google")
        self.assertEqual(page.referrer, "https://chatgpt.com/")
        self.assertEqual(page.source_host, "chatgpt.com")
        self.assertEqual(page.source_kind, "campaign")
        self.assertEqual(page.visitor_id, "v_abc123")
        self.assertEqual(page.ad_session_id, "ad_abc123")
        self.assertEqual(PageView.objects.count(), 2)

    def test_ai_referrer(self):
        payload = dict(self.identifying, event="pageview", referrer="https://chatgpt.com/", url=self.origin + "/")
        self.assert_saved(self.send("pageview", payload))
        self.assertEqual(PageView.objects.get().source_kind, "ai")

    def test_all_campaign_fields(self):
        data = {
            "session_id": self.identifying["ad_session_id"],
            "referrer": "https://google.com/",
            **{
                k: k + "_value"
                for k in (
                    "utm_source",
                    "utm_medium",
                    "utm_campaign",
                    "utm_content",
                    "utm_term",
                    "utm_id",
                    "gclid",
                    "fbclid",
                    "msclkid",
                    "ttclid",
                    "dclid",
                    "twclid",
                )
            },
        }
        self.assert_saved(self.send("ads", data))
        ad = AdVisit.objects.get()
        for key, value in data.items():
            if key != "referrer":
                self.assertEqual(getattr(ad, key), value)

    def test_purchase_with_items_and_attribution(self):
        items = [
            {
                "id": "p1",
                "vid": "stock1",
                "name": "Koszulka",
                "variant": "M",
                "price": 99.95,
                "qty": 2,
                "url": self.origin + "/p1?token=secret",
            }
        ]
        data = dict(
            self.identifying,
            event_type="purchase",
            event_value="199.90",
            event_label="PLN 199.90 #12345",
            items=json.dumps(items),
        )
        self.assert_saved(self.send("conversion", data))
        record = Conversion.objects.get()
        self.assertEqual(record.amount, Decimal("199.9000"))
        self.assertEqual(record.event_value, "199.90")
        self.assertEqual(record.currency, "PLN")
        self.assertEqual(record.order_reference, "12345")
        self.assertEqual(record.ad_session_id, "ad_abc123")
        item = record.items.get()
        self.assertEqual(item.product_id, "p1")
        self.assertEqual(item.variant_id, "stock1")
        self.assertEqual(item.url, self.origin + "/p1")
        self.assertEqual(item.price, Decimal("99.9500"))
        self.assertEqual(item.quantity, Decimal("2.0000"))

    def test_all_other_conversion_types(self):
        values = {
            "add_to_cart": "10.5",
            "phone_click": "+48123456789",
            "email_click": "info@example.test",
            "ai_button": "ChatGPT",
            "external_link": "https://example.test/",
            "social_exit": "https://facebook.com/example",
            "booking_click": "https://booksy.com/widget",
            "booking_complete": "https://booksy.com/widget",
            "booking_step": "time",
            "form_submit": "cf7:1",
            "checkout_step": "checkout:address",
            "account_form": "account:profile",
        }
        for kind, value in values.items():
            with self.subTest(kind=kind):
                self.assert_saved(
                    self.send(
                        "conversion", dict(self.identifying, event_type=kind, event_value=value, event_label="Test")
                    )
                )
        self.assertEqual(Conversion.objects.count(), len(values))
        self.assertEqual(Conversion.objects.get(event_type="phone_click").event_value, "+48123456789")
        self.assertIsNone(Conversion.objects.get(event_type="phone_click").amount)

    def test_purchase_without_price(self):
        self.assert_saved(
            self.send(
                "conversion", dict(self.identifying, event_type="purchase", event_label="PLN #42", event_value="")
            )
        )
        self.assertIsNone(Conversion.objects.get().amount)

    def test_booksy_trace_and_completion(self):
        self.assert_saved(self.send("booksy", dict(w="850", trace="1700,810,650", steps="time,login", done="1")))
        record = BooksyTrace.objects.get()
        self.assertEqual(record.width, 850)
        self.assertEqual(record.trace, [1700, 810, 650])
        self.assertEqual(record.steps, ["time", "login"])
        self.assertTrue(record.completed)
        self.assert_saved(self.send("booksy", dict(w="850", trace="1700", steps="", done="")))
        self.assertIsNone(BooksyTrace.objects.filter(trace=[1700]).get().completed)

    def test_cross_origin_rejection_and_disabled_project(self):
        payload = dict(self.identifying, event="pageview")
        for origin in ("https://attacker.example", None, "null"):
            self.assertEqual(self.send("pageview", payload, origin=origin).status_code, 403)
        self.assertEqual(self.send("pageview", dict(payload, project_id=str(self.other.pk))).status_code, 403)
        self.assertEqual(self.send("pageview", dict(payload, url="https://other.example.test/")).status_code, 403)
        self.project.is_active = False
        self.project.save()
        self.assertEqual(self.send("pageview", payload).status_code, 403)
        self.assertFalse(PageView.objects.exists())

    def test_preflight(self):
        result = self.client.options(
            reverse("tracking:pageview"), HTTP_ORIGIN=self.origin, HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST"
        )
        self.assertEqual(result.status_code, 204)
        self.assertEqual(result["Access-Control-Allow-Origin"], self.origin)
        self.assertEqual(
            self.client.options(reverse("tracking:pageview"), HTTP_ORIGIN="https://attacker.example").status_code, 403
        )

    def test_preflight_max_age(self):
        result = self.client.options(reverse("tracking:pageview"), HTTP_ORIGIN=self.origin)
        self.assertEqual(result["Access-Control-Max-Age"], "86400")

    def test_origin_check_queries_each_request(self):
        payload = dict(self.identifying, event="pageview")
        for _ in range(2):
            with self.assertNumQueries(2):
                self.assert_saved(self.send("pageview", payload))

    def test_new_project_origin_accepted_immediately(self):
        self.origin = "https://new.example.test"
        call_command("create_tracking_project", "New shop", origin=[self.origin], stdout=io.StringIO())
        project = Project.objects.get(name="New shop")
        self.common["project_id"] = str(project.pk)
        self.common["url"] = self.origin + "/"
        self.assert_saved(self.send("pageview", dict(self.identifying, event="pageview")))

    def test_project_change_takes_effect_immediately(self):
        payload = dict(self.identifying, event="pageview")
        self.assert_saved(self.send("pageview", payload))
        self.project.is_active = False
        self.project.save()
        self.assertEqual(self.send("pageview", payload).status_code, 403)
        ProjectOrigin.objects.filter(project=self.project).delete()
        self.project.is_active = True
        self.project.save()
        self.assertEqual(self.send("pageview", payload).status_code, 403)

    def test_malformed_items_and_atomicity(self):
        for items in (
            "{",
            "{}",
            "[1]",
            '[{"id": "p1","price":-1}]',
            '[{"qty":0}]',
            '[{"price":"NaN"}]',
            '[{"name":null}]',
            json.dumps([{}] * 51),
        ):
            with self.subTest(items=items[:25]):
                self.assertEqual(
                    self.send("conversion", dict(event_type="purchase", event_value="5", items=items)).status_code, 400
                )
        self.assertEqual(Conversion.objects.count(), 0)
        self.assertEqual(ConversionItem.objects.count(), 0)

    def test_invalid_requests(self):
        for payload in (
            {"event": "invalid"},
            {"event": "leave", "session_id": ""},
            {"event": "pageview", "url": "javascript:alert(1)"},
        ):
            self.assertEqual(self.send("pageview", payload).status_code, 400)
        self.assertEqual(
            self.send("conversion", {"event_type": "purchase", "event_value": "Infinity"}).status_code, 400
        )
        self.assertEqual(self.send("booksy", {"w": "5", "trace": "x", "done": "0"}).status_code, 400)
        self.assertEqual(self.send("ads", {}).status_code, 400)
        self.assertEqual(
            self.client.post(
                reverse("tracking:pageview"), "{}", content_type="application/json", HTTP_ORIGIN=self.origin
            ).status_code,
            415,
        )
        self.assertEqual(self.client.get(reverse("tracking:pageview"), HTTP_ORIGIN=self.origin).status_code, 405)

    def test_duplicate_fields_and_oversized_body(self):
        url = reverse("tracking:pageview")
        response = self.client.post(
            url,
            urlencode(self.common) + "&project_id=2&event=pageview",
            content_type="application/x-www-form-urlencoded",
            HTTP_ORIGIN=self.origin,
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            url, "a=" + "x" * 140000, content_type="application/x-www-form-urlencoded", HTTP_ORIGIN=self.origin
        )
        self.assertEqual(response.status_code, 413)

    def test_public_endpoint_paths(self):
        # Te ścieżki są wpisane w CONFIG.endpoints wdrożonych skryptów: zmiana wymaga migracji snippetów.
        expected = {
            "pageview": "/collect/pageview",
            "ads": "/collect/ads",
            "conversion": "/collect/conversion",
            "booksy": "/collect/booksy",
        }
        for name, path in expected.items():
            with self.subTest(name=name):
                self.assertEqual(reverse(f"tracking:{name}"), path)

    def test_admin_requires_login_and_health(self):
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        self.assertEqual(self.client.get("/health/").json()["status"], "ok")

    def test_origin_normalization(self):
        origin = ProjectOrigin.objects.create(project=self.project, origin="https://EXAMPLE.test:443/")
        self.assertEqual(origin.origin, "https://example.test")
