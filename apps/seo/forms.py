from django import forms
from unfold.widgets import UnfoldAdminSelectWidget

from apps.tracking.models import Project


class ProjectFilterForm(forms.Form):
    """Wybór projektu audytu SEO."""

    project = forms.ModelChoiceField(
        label="Projekt",
        queryset=Project.objects.order_by("-is_active", "name"),
        empty_label=None,
        widget=UnfoldAdminSelectWidget,
    )

    def resolve(self) -> Project | None:
        """Zwraca wybrany projekt; niepoprawny albo brakujący wybór zastępuje pierwszym projektem."""
        self.is_valid()
        project = getattr(self, "cleaned_data", {}).get("project")
        return project or self.fields["project"].queryset.first()  # pyright: ignore[reportAttributeAccessIssue]  # ModelChoiceField
