from django.contrib import admin
from django.utils.html import format_html
from unfold.contrib.filters.admin import BooleanRadioFilter, ChoicesDropdownFilter, RelatedDropdownFilter
from unfold.decorators import display

from apps.seo.admin import ReadOnlyAdmin

from .models import LinkRow, UrlInspection


def external_link(url: str) -> str:
    """Zwraca link otwierany w nowej karcie."""
    return format_html('<a href="{}" target="_blank" rel="noopener noreferrer nofollow">{}</a>', url, url)


@admin.register(UrlInspection)
class UrlInspectionAdmin(ReadOnlyAdmin):
    """Lista stron z map witryn ze stanem w indeksie Google."""

    list_display = (
        "page_link",
        "indexed_text",
        "coverage_state",
        "last_crawl_time",
        "google_canonical",
        "inspected_at",
    )
    list_filter = (
        ("page__project", RelatedDropdownFilter),
        ("is_indexed", BooleanRadioFilter),
        ("coverage_state", admin.AllValuesFieldListFilter),
    )
    list_select_related = ("page",)
    search_fields = ("page__url", "coverage_state")
    ordering = ("page__url",)

    def get_queryset(self, request):
        """Pomija strony usunięte z mapy witryny, tak jak raport."""
        return super().get_queryset(request).filter(page__is_removed=False)

    @display(description="Strona", ordering="page__url")
    def page_link(self, obj: UrlInspection) -> str:
        """Zwraca link do strony."""
        return external_link(obj.page.url)

    @display(description="Zindeksowana", ordering="is_indexed")
    def indexed_text(self, obj: UrlInspection) -> str:
        """Zwraca „Tak”, „Nie” albo kreskę, gdy Google nie podał wyniku."""
        if obj.is_indexed is None:
            return "–"
        return "Tak" if obj.is_indexed else "Nie"


@admin.register(LinkRow)
class LinkRowAdmin(ReadOnlyAdmin):
    """Pełna lista zaimportowanych linków."""

    list_display = ("value_link", "kind", "links", "related", "crawled_on")
    list_filter = (
        ("link_import__property__project", RelatedDropdownFilter),
        ("link_import__property", RelatedDropdownFilter),
        ("link_import__kind", ChoicesDropdownFilter),
    )
    list_select_related = ("link_import",)
    search_fields = ("value",)
    ordering = ("pk",)

    @display(description="Adres", ordering="value")
    def value_link(self, obj: LinkRow) -> str:
        """Zwraca link do strony albo samą domenę."""
        return external_link(obj.value) if "://" in obj.value else obj.value

    @display(description="Raport")
    def kind(self, obj: LinkRow) -> str:
        """Zwraca rodzaj raportu."""
        return obj.link_import.get_kind_display()
