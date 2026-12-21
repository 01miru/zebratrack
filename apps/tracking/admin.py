from django.conf import settings
from django.contrib import admin, messages
from django.http import HttpResponseRedirect
from django.urls import path, reverse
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

from . import views
from .helpers import bot_endpoint, public_base_url, script_tag, script_url
from .models import AdVisit, BooksyTrace, BotVisit, Conversion, ConversionItem, PageView, Project, ProjectOrigin
from .services import load_base_script


class OriginInline(TabularInline):
    """Inline dozwolonych adresów Origin projektu."""

    model = ProjectOrigin
    extra = 1


@admin.register(Project)
class ProjectAdmin(ModelAdmin):
    """Panel administracyjny projektów."""

    list_display = ("id", "name", "is_active", "privacy_mode", "created_at", "seo_link")
    list_display_links = ("id", "name")
    list_filter = (("is_active", BooleanRadioFilter),)
    search_fields = ("name",)
    fields = ("name", "is_active", "privacy_mode", "public_key", "ingest_key")
    readonly_fields = ("public_key", "ingest_key")
    inlines = [OriginInline]
    warn_unsaved_form = True
    change_form_after_template = "tracking/admin/install_snippet.html"

    def get_urls(self):
        """Dokłada adresy pobierania wtyczki WordPress i modułu PrestaShop skonfigurowanych dla projektu."""
        plugin_view = views.WordPressPluginView.as_view(model_admin=self)
        module_view = views.PrestaShopModuleView.as_view(model_admin=self)
        return [
            path(
                "<path:object_id>/wordpress-plugin/",
                self.admin_site.admin_view(plugin_view),
                name="tracking_project_wordpress_plugin",
            ),
            path(
                "<path:object_id>/prestashop-module/",
                self.admin_site.admin_view(module_view),
                name="tracking_project_prestashop_module",
            ),
            *super().get_urls(),
        ]

    def get_list_display(self, request):
        """Dokłada kolumnę z adresem skryptu (adres bazowy zależy od żądania)."""
        base_url = public_base_url(request)

        @display(description="Skrypt")
        def script(obj):
            return format_html("<code>{}</code>", script_url(base_url, obj.public_key))

        return (*self.list_display, script)

    def change_view(self, request, object_id, form_url="", extra_context=None):
        """Przekazuje do szablonu tag skryptu projektu do skopiowania."""
        public_key = (
            Project.objects.filter(pk=object_id).values_list("public_key", flat=True).first()
            if str(object_id).isdigit()
            else None
        )
        if public_key:
            base_url = public_base_url(request)
            extra_context = {
                **(extra_context or {}),
                "install_snippet": script_tag(script_url(base_url, public_key)),
                "bot_endpoint": bot_endpoint(base_url),
                "wordpress_plugin_url": reverse("admin:tracking_project_wordpress_plugin", args=[object_id]),
                "prestashop_module_url": reverse("admin:tracking_project_prestashop_module", args=[object_id]),
                "script_version": load_base_script().version,
                "script_max_age_minutes": settings.ZEBRATRACK_SCRIPT_MAX_AGE // 60,
            }
        return super().change_view(request, object_id, form_url, extra_context)

    def response_add(self, request, obj, post_url_continue=None):
        """Po dodaniu projektu przechodzi na jego stronę, gdzie widać tag skryptu, o ile ma do niej dostęp."""
        if (
            "_addanother" in request.POST
            or "_popup" in request.POST
            or not self.has_view_or_change_permission(request, obj)
        ):
            return super().response_add(request, obj, post_url_continue)
        messages.success(
            request,
            f"Projekt „{obj.name}” został dodany. Skopiuj tag skryptu albo pobierz wtyczkę WordPress "
            "lub moduł PrestaShop poniżej.",
        )
        return HttpResponseRedirect(reverse("admin:tracking_project_change", args=[obj.pk]))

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
    search_fields = ("utm_campaign", "utm_content", "utm_term", "session_id", "gclid", "fbclid", "srsltid", "url")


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


@admin.register(BotVisit)
class BotVisitAdmin(EventAdmin):
    """Panel administracyjny wizyt botów AI."""

    list_display = ("received_at", "project", "bot_name", "operator", "purpose", "status_code", "url")
    list_filter = (
        *EventAdmin.base_filters,
        ("purpose", ChoicesDropdownFilter),
        ("bot_name", FieldTextFilter),
    )
    search_fields = ("url", "user_agent", "bot_name", "operator")


@admin.register(ConversionItem)
class ConversionItemAdmin(ReadOnlyAdmin):
    """Panel administracyjny pozycji konwersji tylko do odczytu."""

    list_display = ("name", "product_id", "variant_id", "price", "quantity", "conversion")
    list_filter = (("conversion__project", RelatedDropdownFilter),)
    list_filter_submit = True
    search_fields = ("name", "product_id", "variant_id")
    list_select_related = ("conversion",)
