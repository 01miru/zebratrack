from django.contrib import admin, messages
from django.db.models import Count, Q, QuerySet
from django.http import HttpRequest
from django.utils.html import format_html
from unfold.admin import ModelAdmin
from unfold.contrib.filters.admin import BooleanRadioFilter, ChoicesDropdownFilter, RelatedDropdownFilter
from unfold.decorators import action, display

from .helpers import describe_details
from .models import SeoCrawl, SeoIssue, SeoPage
from .services import IgnoreIssuesService

SEVERITY_LABELS: dict[str, str] = {
    SeoIssue.Severity.HIGH: "danger",
    SeoIssue.Severity.MEDIUM: "warning",
    SeoIssue.Severity.LOW: "info",
}


class ReadOnlyAdmin(ModelAdmin):
    """Panel danych przesyłanych przez wtyczkę: bez dodawania i edycji."""

    list_per_page = 100
    list_filter_submit = True
    list_fullwidth = True

    def has_add_permission(self, request):
        """Blokuje ręczne dodawanie rekordów."""
        return False

    def has_change_permission(self, request, obj=None):
        """Blokuje edycję rekordów."""
        return False


class IssueStatusFilter(admin.SimpleListFilter):
    """Status problemu; domyślnie pokazuje tylko otwarte problemy stron obecnych w witrynie."""

    title = "status"
    parameter_name = "status"
    OPEN, RESOLVED, ALL = "open", "resolved", "all"

    def lookups(self, request, model_admin):
        """Zwraca dostępne statusy."""
        return [(self.OPEN, "Otwarte"), (self.RESOLVED, "Rozwiązane"), (self.ALL, "Wszystkie")]

    def value(self):
        """Zwraca wybrany status (domyślnie otwarte)."""
        return super().value() or self.OPEN

    def choices(self, changelist):
        """Zwraca opcje bez domyślnej pozycji „Wszystkie” Django (jej rolę pełni ALL)."""
        parameter = str(self.parameter_name)
        for lookup, title in self.lookup_choices:
            yield {
                "selected": self.value() == lookup,
                "query_string": changelist.get_query_string({parameter: lookup}),
                "display": title,
            }

    def queryset(self, request, queryset):
        """Zawęża problemy do wybranego statusu."""
        if self.value() == self.RESOLVED:
            return queryset.filter(resolved_at__isnull=False)
        if self.value() == self.ALL:
            return queryset
        return queryset.filter(resolved_at__isnull=True, page__is_removed=False)


@admin.register(SeoIssue)
class SeoIssueAdmin(ModelAdmin):
    """Lista problemów SEO z filtrami; jedyna zmiana to ignorowanie problemów (akcje)."""

    list_display = ("page_link", "rule", "severity_badge", "details_text", "ignored_text", "first_seen_at")
    list_filter = (
        IssueStatusFilter,
        ("page__project", RelatedDropdownFilter),
        ("rule", ChoicesDropdownFilter),
        ("severity", ChoicesDropdownFilter),
        ("ignored", BooleanRadioFilter),
    )
    list_select_related = ("page",)
    list_per_page = 100
    list_filter_submit = True
    list_fullwidth = True
    search_fields = ("page__url", "page__title", "page__meta_description")
    ordering = ("page__url", "rule")
    actions = ("ignore", "restore")

    def has_add_permission(self, request):
        """Problemy tworzy wyłącznie audyt."""
        return False

    def get_readonly_fields(self, request, obj=None):
        """Wszystkie pola tylko do odczytu (flagę ignorowania zmieniają akcje)."""
        return [field.name for field in self.model._meta.fields]

    @display(description="Strona", ordering="page__url")
    def page_link(self, obj: SeoIssue):
        """Zwraca adres strony z tytułem jako podpowiedzią."""
        return format_html(
            '<a href="{}" target="_blank" rel="noopener noreferrer" title="{}">{}</a>',
            obj.page.url,
            obj.page.title,
            obj.page.url,
        )

    @display(description="Priorytet", ordering="severity", label=SEVERITY_LABELS)
    def severity_badge(self, obj: SeoIssue):
        """Zwraca priorytet jako etykietę."""
        return obj.severity, obj.get_severity_display()

    @display(description="Szczegóły")
    def details_text(self, obj: SeoIssue) -> str:
        """Zwraca opis szczegółów problemu."""
        return describe_details(obj.details)

    @display(description="Zignorowany", ordering="ignored")
    def ignored_text(self, obj: SeoIssue) -> str:
        """Zwraca „Tak” albo kreskę (domyślny czerwony „x” Unfolda przy „nie” wygląda jak błąd)."""
        return "Tak" if obj.ignored else "–"

    @action(description="Ignoruj zaznaczone problemy", permissions=["change"])
    def ignore(self, request: HttpRequest, queryset: QuerySet[SeoIssue]) -> None:
        """Oznacza problemy jako zignorowane."""
        changed = IgnoreIssuesService.call(queryset, ignored=True)
        self.message_user(request, f"Zignorowano problemy: {changed}.", messages.SUCCESS)

    @action(description="Przywróć zaznaczone problemy", permissions=["change"])
    def restore(self, request: HttpRequest, queryset: QuerySet[SeoIssue]) -> None:
        """Przywraca zignorowane problemy."""
        changed = IgnoreIssuesService.call(queryset, ignored=False)
        self.message_user(request, f"Przywrócono problemy: {changed}.", messages.SUCCESS)


@admin.register(SeoPage)
class SeoPageAdmin(ReadOnlyAdmin):
    """Strony z map witryn wraz z danymi z HTML i liczbą otwartych problemów."""

    list_display = (
        "url",
        "status_code",
        "title",
        "title_length",
        "meta_length",
        "h1_count",
        "word_count",
        "structured_types",
        "open_issues",
        "is_removed",
    )
    list_filter = (
        ("project", RelatedDropdownFilter),
        ("is_removed", BooleanRadioFilter),
        ("noindex", BooleanRadioFilter),
    )
    search_fields = ("url", "title", "meta_description", "h1")

    def get_queryset(self, request):
        """Dołącza liczbę otwartych, niezignorowanych problemów."""
        return (
            super()
            .get_queryset(request)
            .annotate(
                open_issue_count=Count("issues", filter=Q(issues__resolved_at__isnull=True, issues__ignored=False))
            )
        )

    @display(description="Dł. tytułu")
    def title_length(self, obj: SeoPage) -> int:
        """Zwraca długość tytułu strony."""
        return len(obj.title)

    @display(description="Dł. opisu")
    def meta_length(self, obj: SeoPage) -> int:
        """Zwraca długość meta description."""
        return len(obj.meta_description)

    @display(description="Dane strukturalne")
    def structured_types(self, obj: SeoPage) -> str:
        """Zwraca unikalne typy z JSON-LD i mikrodanych."""
        return ", ".join(dict.fromkeys([*obj.jsonld_types, *obj.microdata_types]))

    @display(description="Problemy", ordering="open_issue_count")
    def open_issues(self, obj: SeoPage) -> int:
        """Zwraca liczbę otwartych problemów strony."""
        return obj.open_issue_count  # pyright: ignore[reportAttributeAccessIssue]  # adnotacja zapytania


@admin.register(SeoCrawl)
class SeoCrawlAdmin(ReadOnlyAdmin):
    """Kolejka i historia crawli audytu SEO (diagnostyka)."""

    list_display = (
        "created_at",
        "project",
        "origin",
        "trigger",
        "status",
        "pages_found",
        "pages_crawled",
        "error",
        "finished_at",
    )
    list_filter = (
        ("project", RelatedDropdownFilter),
        ("status", ChoicesDropdownFilter),
        ("trigger", ChoicesDropdownFilter),
    )
    list_select_related = ("project",)
