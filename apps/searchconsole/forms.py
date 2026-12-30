from django import forms
from unfold.widgets import UnfoldAdminFileFieldWidget, UnfoldAdminSelectWidget

from apps.tracking.models import Project

from .models import LinkImport, SearchConsoleProperty

MAX_FILE_SIZE = 30 * 1024 * 1024


class LinkImportForm(forms.Form):
    """Plik CSV z raportu Linki jednej z usług projektu."""

    property = forms.ModelChoiceField(
        label="Usługa",
        queryset=SearchConsoleProperty.objects.none(),
        empty_label=None,
        widget=UnfoldAdminSelectWidget,
    )
    kind = forms.ChoiceField(label="Raport", choices=LinkImport.Kind.choices, widget=UnfoldAdminSelectWidget)
    file = forms.FileField(
        label="Plik CSV", widget=UnfoldAdminFileFieldWidget(attrs={"accept": ".csv,text/csv"}), allow_empty_file=False
    )

    def __init__(self, project: Project, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        queryset = SearchConsoleProperty.objects.filter(project=project)
        self.fields["property"].queryset = queryset  # pyright: ignore[reportAttributeAccessIssue]  # ModelChoiceField

    def clean_file(self):
        """Odrzuca pliki większe, niż może mieć eksport 100 tys. linków."""
        file = self.cleaned_data["file"]
        if file.size > MAX_FILE_SIZE:
            raise forms.ValidationError("Plik jest za duży (limit 30 MB).")
        return file
