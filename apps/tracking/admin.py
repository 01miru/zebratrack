from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.filters.admin import (
    BooleanRadioFilter,
    ChoicesDropdownFilter,
    FieldTextFilter,
    RangeDateTimeFilter,
    RelatedDropdownFilter,
)
from unfold.decorators import display

from .models import AdVisit, BooksyTrace, Conversion, ConversionItem, PageView, Project, ProjectOrigin


class OriginInline(TabularInline):
    """Inline dozwolonych adresów Origin projektu."""

    model = ProjectOrigin
    extra = 1


@admin.register(Project)
class ProjectAdmin(ModelAdmin):
    """Panel administracyjny projektów."""

    list_display = ("id", "name", "is_active", "created_at", "seo_link")
    list_display_links = ("id", "name")
    list_filter = (("is_active", BooleanRadioFilter),)
    search_fields = ("name",)
    inlines = [OriginInline]
    warn_unsaved_form = True

    @display(description="Analiza")
    def seo_link(self, obj):
        """Zwraca link do dashboardu SEO projektu."""
        url = f"{reverse('analytics:seo_dashboard')}?project={obj.pk}"
        return format_html('<a href="{}" class="text-primary-600 dark:text-primary-500">Analiza SEO</a>', url)


class ReadOnlyAdmin(ModelAdmin):
    """Bazowy panel tylko do odczytu dla danych zbieranych automatycznie."""

    list_per_page = 100

    def has_add_permission(self, request):
        """Blokuje ręczne dodawanie rekordów."""
        return False

    def has_change_permission(self, request, obj=None):
        """Blokuje edycję rekordów."""
        return False


class EventAdmin(ReadOnlyAdmin):
    """Bazowy panel zdarzeń z filtrem projektu i zakresu dat."""

    date_hierarchy = "received_at"
    list_select_related = ("project",)
    list_filter_submit = True
    list_fullwidth = True
    ordering = ("-received_at",)
    base_filters = (
        ("project", RelatedDropdownFilter),
        ("received_at", RangeDateTimeFilter),
    )


@admin.register(PageView)
class PageViewAdmin(EventAdmin):
    """Panel administracyjny odsłon."""

    list_display = ("received_at", "project", "event_badge", "source_kind", "source_host", "title", "session_id")
    list_filter = (
        *EventAdmin.base_filters,
        ("event", ChoicesDropdownFilter),
        ("source_kind", FieldTextFilter),
    )
    search_fields = ("url", "referrer", "title", "session_id", "visitor_id", "ad_session_id")

    @display(
        description="Zdarzenie",
        ordering="event",
        label={PageView.Event.PAGEVIEW: "success", PageView.Event.LEAVE: "info"},
    )
    def event_badge(self, obj):
        """Zwraca typ zdarzenia jako etykietę."""
        return obj.event, obj.get_event_display()


@admin.register(AdVisit)
class AdVisitAdmin(EventAdmin):
    """Panel administracyjny wizyt z reklam."""

    list_display = ("received_at", "project", "utm_source", "utm_medium", "utm_campaign", "session_id")
    list_filter = (*EventAdmin.base_filters, ("utm_source", FieldTextFilter))
    search_fields = ("utm_campaign", "utm_content", "utm_term", "session_id", "gclid", "fbclid", "url")


class ItemInline(TabularInline):
    """Inline pozycji konwersji tylko do odczytu."""

    model = ConversionItem
    extra = 0
    fields = ("position", "product_id", "variant_id", "name", "variant", "price", "quantity", "url")
    readonly_fields = fields
    can_delete = False
    tab = True

    def has_add_permission(self, request, obj=None):
        """Blokuje dodawanie pozycji."""
        return False


@admin.register(Conversion)
class ConversionAdmin(EventAdmin):
    """Panel administracyjny konwersji."""

    list_display = (
        "received_at",
        "project",
        "event_type_badge",
        "amount",
        "currency",
        "event_label",
        "order_reference",
    )
    list_filter = (
        *EventAdmin.base_filters,
        ("event_type", ChoicesDropdownFilter),
        ("currency", FieldTextFilter),
    )
    search_fields = ("event_value", "event_label", "order_reference", "session_id", "visitor_id", "ad_session_id")
    inlines = [ItemInline]

    @display(
        description="Typ",
        ordering="event_type",
        label={
            Conversion.Kind.PURCHASE: "success",
            Conversion.Kind.BOOKING_COMPLETE: "success",
            Conversion.Kind.ADD_TO_CART: "warning",
            Conversion.Kind.CHECKOUT: "warning",
        },
    )
    def event_type_badge(self, obj):
        """Zwraca typ konwersji jako etykietę."""
        return obj.event_type, obj.get_event_type_display()


@admin.register(BooksyTrace)
class BooksyTraceAdmin(EventAdmin):
    """Panel administracyjny śladów Booksy."""

    list_display = ("received_at", "project", "session_id", "width", "completed_badge", "steps")
    list_filter = (*EventAdmin.base_filters, ("completed", BooleanRadioFilter))
    search_fields = ("session_id", "url")

    @display(description="Ukończona", ordering="completed", boolean=True)
    def completed_badge(self, obj):
        """Zwraca informację, czy rezerwacja została ukończona."""
        return obj.completed


@admin.register(ConversionItem)
class ConversionItemAdmin(ReadOnlyAdmin):
    """Panel administracyjny pozycji konwersji tylko do odczytu."""

    list_display = ("name", "product_id", "variant_id", "price", "quantity", "conversion")
    list_filter = (("conversion__project", RelatedDropdownFilter),)
    list_filter_submit = True
    search_fields = ("name", "product_id", "variant_id")
    list_select_related = ("conversion",)
