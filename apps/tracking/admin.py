from django.contrib import admin

from .models import AdVisit, BooksyTrace, Conversion, ConversionItem, PageView, Project, ProjectOrigin


class OriginInline(admin.TabularInline):
    """Inline dozwolonych adresów Origin projektu."""

    model = ProjectOrigin
    extra = 1


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    """Panel administracyjny projektów."""

    list_display = ("id", "name", "is_active", "created_at")
    list_filter = ("is_active",)
    search_fields = ("name",)
    inlines = [OriginInline]


class EventAdmin(admin.ModelAdmin):
    """Bazowy panel zdarzeń tylko do odczytu."""

    date_hierarchy = "received_at"
    list_per_page = 100
    list_select_related = ("project",)
    ordering = ("-received_at",)

    def has_add_permission(self, request):
        """Blokuje ręczne dodawanie zdarzeń."""
        return False

    def has_change_permission(self, request, obj=None):
        """Blokuje edycję zdarzeń."""
        return False


@admin.register(PageView)
class PageViewAdmin(EventAdmin):
    """Panel administracyjny odsłon."""

    list_display = ("received_at", "project", "event", "source_kind", "source_host", "title", "session_id")
    list_filter = ("project", "event", "source_kind", "received_at")
    search_fields = ("url", "referrer", "title", "session_id", "visitor_id", "ad_session_id")


@admin.register(AdVisit)
class AdVisitAdmin(EventAdmin):
    """Panel administracyjny wizyt z reklam."""

    list_display = ("received_at", "project", "utm_source", "utm_medium", "utm_campaign", "session_id")
    list_filter = ("project", "received_at", "utm_source")
    search_fields = ("utm_campaign", "utm_content", "utm_term", "session_id", "gclid", "fbclid", "url")


class ItemInline(admin.TabularInline):
    """Inline pozycji konwersji tylko do odczytu."""

    model = ConversionItem
    extra = 0
    fields = ("position", "product_id", "variant_id", "name", "variant", "price", "quantity", "url")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        """Blokuje dodawanie pozycji."""
        return False


@admin.register(Conversion)
class ConversionAdmin(EventAdmin):
    """Panel administracyjny konwersji."""

    list_display = ("received_at", "project", "event_type", "amount", "currency", "event_label", "order_reference")
    list_filter = ("project", "event_type", "received_at", "currency")
    search_fields = ("event_value", "event_label", "order_reference", "session_id", "visitor_id", "ad_session_id")
    inlines = [ItemInline]


@admin.register(BooksyTrace)
class BooksyTraceAdmin(EventAdmin):
    """Panel administracyjny śladów Booksy."""

    list_display = ("received_at", "project", "session_id", "width", "completed", "steps")
    list_filter = ("project", "completed", "received_at")
    search_fields = ("session_id", "url")


@admin.register(ConversionItem)
class ConversionItemAdmin(admin.ModelAdmin):
    """Panel administracyjny pozycji konwersji tylko do odczytu."""

    list_display = ("name", "product_id", "variant_id", "price", "quantity", "conversion")
    list_filter = ("conversion__project",)
    search_fields = ("name", "product_id", "variant_id")
    list_select_related = ("conversion",)

    def has_add_permission(self, request):
        """Blokuje ręczne dodawanie pozycji."""
        return False

    def has_change_permission(self, request, obj=None):
        """Blokuje edycję pozycji."""
        return False
