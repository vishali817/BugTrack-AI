"""
Migration: Add issue_counter field to Project model.

This counter is incremented atomically via SELECT FOR UPDATE inside a database
transaction each time a new issue is created for a project. It provides the
sequential numeric component for project-scoped issue keys (e.g. CORE-1, CORE-2).
"""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('projects', '0002_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='project',
            name='issue_counter',
            field=models.PositiveIntegerField(
                default=0,
                help_text=(
                    "Monotonically increasing counter used to generate sequential issue keys "
                    "(e.g. CORE-1, CORE-2). Incremented atomically via SELECT FOR UPDATE inside "
                    "a transaction."
                ),
            ),
        ),
    ]
