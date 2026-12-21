import secrets

import django.db.models.deletion
from django.db import migrations, models

import apps.tracking.models


def fill_ingest_keys(apps_registry, schema_editor):
    """Nadaje osobny klucz każdemu istniejącemu projektowi."""
    Project = apps_registry.get_model("tracking", "Project")
    for project in Project.objects.filter(ingest_key=""):
        project.ingest_key = secrets.token_urlsafe(32)
        project.save(update_fields=["ingest_key"])


class Migration(migrations.Migration):
    dependencies = [
        ("tracking", "0002_project_privacy_mode"),
    ]

    operations = [
        # Najpierw pole bez unikalności, potem osobny klucz dla każdego projektu: domyślna wartość
        # wywoływalna w AddField byłaby policzona raz i wspólna dla wszystkich istniejących wierszy.
        migrations.AddField(
            model_name="project",
            name="ingest_key",
            field=models.CharField(default="", editable=False, max_length=64),
            preserve_default=False,
        ),
        migrations.RunPython(fill_ingest_keys, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="project",
            name="ingest_key",
            field=models.CharField(
                default=apps.tracking.models.generate_ingest_key,
                editable=False,
                help_text="Sekret wtyczki serwerowej (boty AI). Nie umieszczaj go w kodzie strony.",
                max_length=64,
                unique=True,
                verbose_name="klucz serwerowy",
            ),
        ),
        migrations.CreateModel(
            name="BotVisit",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("received_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("origin", models.CharField(max_length=255)),
                ("url", models.TextField()),
                ("session_id", models.CharField(db_index=True, max_length=128)),
                ("user_agent", models.TextField()),
                ("bot_name", models.CharField(db_index=True, max_length=64)),
                ("operator", models.CharField(max_length=64)),
                (
                    "purpose",
                    models.CharField(
                        choices=[
                            ("training", "Trening modeli"),
                            ("search", "Indeks wyszukiwarki AI"),
                            ("user", "Pobranie na prośbę użytkownika"),
                        ],
                        max_length=16,
                    ),
                ),
                ("status_code", models.PositiveSmallIntegerField()),
                (
                    "project",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to="tracking.project"),
                ),
            ],
            options={
                "ordering": ["-received_at", "-pk"],
                "abstract": False,
                "indexes": [models.Index(fields=["project", "received_at"], name="tracking_bo_project_c28f06_idx")],
            },
        ),
    ]
