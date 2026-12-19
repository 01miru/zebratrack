"""Public write-only collectors, matching the ZebraTrack JS POST protocol."""

import re
from functools import wraps

from django.conf import settings
from django.core.exceptions import SuspiciousOperation
from django.db import transaction
from django.http import HttpResponse, JsonResponse
from django.utils.cache import patch_vary_headers
from django.views.decorators.csrf import csrf_exempt

from .models import AdVisit, BooksyTrace, Conversion, ConversionItem, PageView, ProjectOrigin
from .validation import (
    CAMPAIGN_KEYS,
    InputError,
    classify_source,
    clean_url,
    identifier,
    integer,
    normalize_origin,
    number,
    parse_items,
    string,
)


def response(data=None, *, status=200, origin=""):
    """Buduje odpowiedź z nagłówkami cache i CORS."""
    result = HttpResponse(status=204) if status == 204 else JsonResponse(data, status=status)
    result["Cache-Control"] = "no-store"
    patch_vary_headers(result, ["Origin"])
    if origin:
        result["Access-Control-Allow-Origin"] = origin
        result["Access-Control-Allow-Methods"] = "POST, OPTIONS"
        result["Access-Control-Allow-Headers"] = "Content-Type"
    return result


def error(message, status, origin=""):
    """Buduje odpowiedź błędu w formacie JSON."""
    return response({"ok": False, "error": message}, status=status, origin=origin)


def collector(handler):
    """Only these public, cookie-independent endpoints are exempt from CSRF."""

    @csrf_exempt
    @wraps(handler)
    def view(request):
        raw_origin = request.headers.get("Origin", "")
        try:
            origin = normalize_origin(raw_origin)
            # Browser Origin is already canonical, use it verbatim in ACAO.
            if origin != raw_origin:
                raise InputError("Nieprawidłowy Origin.")
        except InputError:
            return error("Wymagany poprawny nagłówek Origin.", 403)

        if request.method == "OPTIONS":
            if not ProjectOrigin.objects.filter(origin=origin, project__is_active=True).exists():
                return error("Origin niedozwolony.", 403)
            return response(status=204, origin=origin)
        if request.method != "POST":
            result = error("Dozwolone metody: POST, OPTIONS.", 405)
            result["Allow"] = "POST, OPTIONS"
            return result
        if request.content_type != "application/x-www-form-urlencoded":
            return error("Wymagany application/x-www-form-urlencoded.", 415)

        try:
            content_length = request.META.get("CONTENT_LENGTH")
            if content_length and int(content_length) > settings.ZEBRATRACK_MAX_BODY:
                return error("Zbyt duże żądanie.", 413)
            if len(request.body) > settings.ZEBRATRACK_MAX_BODY:
                return error("Zbyt duże żądanie.", 413)
            data = request.POST
            if any(len(values) != 1 for _, values in data.lists()):
                raise InputError("Powtórzone pola formularza.")
            pid = integer(string(data, "project_id", 19, True), "project_id", 1, 2**63 - 1)
        except SuspiciousOperation:
            return error("Żądanie przekracza limity.", 413)
        except InputError, ValueError:
            return error("Nieprawidłowe dane żądania.", 400)

        allowed = (
            ProjectOrigin.objects.select_related("project")
            .filter(project_id=pid, project__is_active=True, origin=origin)
            .first()
        )
        if allowed is None:
            return error("Nieznany lub nieaktywny projekt / niedozwolony Origin.", 403)

        try:
            url, page_origin = clean_url(string(data, "url", 4096, True), required=True)
            if page_origin != origin:
                return error("Origin nie odpowiada URL strony.", 403, origin)
            common = {
                "project": allowed.project,
                "origin": origin,
                "url": url,
                "session_id": identifier(data, "session_id", required=True),
            }
            obj = handler(data, common)
        except InputError as exc:
            return error(str(exc), 400, origin)
        return response({"ok": True, "id": obj.pk}, status=201, origin=origin)

    return view


def identifying(data):
    """Zwraca identyfikatory odwiedzającego i sesji reklamowej."""
    return {
        "ad_session_id": identifier(data, "ad_session_id"),
        "visitor_id": identifier(data, "visitor_id"),
    }


@collector
def pageview(data, common):
    """Zapisuje odsłonę lub opuszczenie strony."""
    event = string(data, "event", 16, True)
    if event not in PageView.Event.values:
        raise InputError("Nieznane zdarzenie odsłony.")
    referrer, _ = clean_url(string(data, "referrer", 4096))
    host, source_kind = classify_source(referrer, common["url"])
    return PageView.objects.create(
        **common,
        **identifying(data),
        event=event,
        referrer=referrer,
        title=string(data, "title", 300),
        source_host=host,
        source_kind=source_kind,
    )


@collector
def ads(data, common):
    """Zapisuje wizytę z kampanii reklamowej."""
    campaign = {key: string(data, key, 500) for key in CAMPAIGN_KEYS}
    if not any(campaign.values()):
        raise InputError("Brak parametrów kampanii.")
    referrer, _ = clean_url(string(data, "referrer", 4096))
    return AdVisit.objects.create(**common, **campaign, referrer=referrer)


@collector
@transaction.atomic
def conversion(data, common):
    """Zapisuje konwersję wraz z pozycjami produktów."""
    event = string(data, "event_type", 32, True)
    if event not in Conversion.Kind.values:
        raise InputError("Nieznany typ konwersji.")
    value = string(data, "event_value", 4096)
    label = string(data, "event_label", 1000)
    amount, currency, order_reference = None, "", ""
    if event in (Conversion.Kind.PURCHASE, Conversion.Kind.ADD_TO_CART) and value:
        amount = number(value, "event_value")
    if event == Conversion.Kind.PURCHASE:
        cur = re.match(r"^([A-Z]{3})(?:\s|$)", label)
        order = re.search(r"#([A-Za-z0-9_-]{1,200})(?:\s|$)", label)
        currency = cur.group(1) if cur else ""
        order_reference = order.group(1) if order else ""
    if (
        event
        in (
            Conversion.Kind.BOOKING_CLICK,
            Conversion.Kind.BOOKING_COMPLETE,
            Conversion.Kind.SOCIAL,
            Conversion.Kind.EXTERNAL,
        )
        and value
    ):
        value, _ = clean_url(value)
    items = parse_items(string(data, "items", settings.ZEBRATRACK_MAX_BODY))
    record = Conversion.objects.create(
        **common,
        **identifying(data),
        event_type=event,
        event_value=value,
        event_label=label,
        amount=amount,
        currency=currency,
        order_reference=order_reference,
    )
    if items:
        ConversionItem.objects.bulk_create([ConversionItem(conversion=record, **item) for item in items])
    return record


@collector
def booksy(data, common):
    """Zapisuje ślad rezerwacji Booksy."""
    width = integer(string(data, "w", 10, True), "w", 0, 100000)
    heights = string(data, "trace", 600, True).split(",")
    if len(heights) > 80:
        raise InputError("Przekroczono limit 80 pomiarów Booksy.")
    heights = [integer(h, "trace", 1, 100000) for h in heights]
    done = string(data, "done", 1)
    if done not in ("", "0", "1"):
        raise InputError("done musi być puste, 0 lub 1.")
    raw_steps = string(data, "steps", 100)
    steps = raw_steps.split(",") if raw_steps else []
    if len(steps) != len(set(steps)) or any(s not in ("time", "login") for s in steps):
        raise InputError("Nieznany lub powtórzony etap Booksy.")
    return BooksyTrace.objects.create(
        **common,
        width=width,
        trace=heights,
        completed=None if done == "" else done == "1",
        steps=steps,
    )
