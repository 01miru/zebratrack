from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.urls import reverse

from apps.tracking.models import Project, ProjectOrigin
from apps.tracking.validation import normalize_origin


class Command(BaseCommand):
    """Komenda tworząca projekt wraz z dozwolonymi adresami Origin."""

    help = "Tworzy projekt ZebraTrack i dozwolone adresy Origin."

    def add_arguments(self, parser):
        """Rejestruje argumenty komendy."""
        parser.add_argument("name")
        parser.add_argument(
            "--origin",
            action="append",
            required=True,
            help="Origin strony, np. https://sklep.example.pl (można powtarzać)",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        """Tworzy projekt i jego adresy Origin."""
        name = options["name"].strip()
        if not name or len(name) > 150:
            raise CommandError("Nazwa projektu musi mieć 1–150 znaków.")
        try:
            origins = list(dict.fromkeys(normalize_origin(x) for x in options["origin"]))
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        project = Project.objects.create(name=name)
        ProjectOrigin.objects.bulk_create([ProjectOrigin(project=project, origin=o) for o in origins])
        path = reverse("tracking:script", args=[project.public_key])
        self.stdout.write(
            self.style.SUCCESS(
                f"Projekt #{project.pk} utworzony. Skrypt: <adres backendu>{path} (gotowy tag w panelu admina)."
            )
        )
