import secrets

from django.db import migrations, models

import apps.tracking.models


def fill_public_keys(apps_registry, schema_editor):
    """Nadaje osobny klucz publiczny każdemu istniejącemu projektowi."""
    Project = apps_registry.get_model("tracking", "Project")
    for project in Project.objects.filter(public_key=""):
        project.public_key = secrets.token_urlsafe(16)
        project.save(update_fields=["public_key"])


class Migration(migrations.Migration):
    dependencies = [
        ("tracking", "0003_bot_visit"),
    ]

    operations = [
        # Jak przy ingest_key: domyślna wartość wywoływalna w AddField byłaby wspólna dla istniejących wierszy.
        migrations.AddField(
            model_name="project",
            name="public_key",
            field=models.CharField(default="", editable=False, max_length=32),
            preserve_default=False,
        ),
        migrations.RunPython(fill_public_keys, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="project",
            name="public_key",
            field=models.CharField(
                default=apps.tracking.models.generate_public_key,
                editable=False,
                help_text="Identyfikuje projekt w adresie zebratrack.js. Nie jest sekretem (widać go w kodzie strony).",
                max_length=32,
                unique=True,
                verbose_name="klucz publiczny skryptu",
            ),
        ),
    ]
