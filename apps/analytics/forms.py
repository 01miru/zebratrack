from django import forms
from unfold.widgets import UnfoldAdminSelectWidget

from apps.tracking.models import Project

PERIOD_CHOICES = [(7, "Ostatnie 7 dni"), (28, "Ostatnie 28 dni"), (90, "Ostatnie 90 dni")]
DEFAULT_PERIOD = 28


class ReportFilterForm(forms.Form):
    """Wybór projektu i okresu raportu."""

    project = forms.ModelChoiceField(
        label="Projekt",
        queryset=Project.objects.order_by("-is_active", "name"),
        empty_label=None,
        widget=UnfoldAdminSelectWidget,
    )
    period = forms.TypedChoiceField(
        label="Okres",
        choices=PERIOD_CHOICES,
        coerce=int,
        widget=UnfoldAdminSelectWidget,
    )

    def resolve(self) -> tuple[Project | None, int]:
        """Zwraca wybrany projekt i okres; niepoprawne lub brakujące wartości zastępuje domyślnymi."""
        self.is_valid()
        data = getattr(self, "cleaned_data", {})
        project = data.get("project") or self.fields["project"].queryset.first()
        return project, data.get("period") or DEFAULT_PERIOD
