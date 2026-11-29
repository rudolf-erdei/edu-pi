"""Merge configs the old Quick Presets button duplicated.

Every press of a Quick Preset created a new TimerConfig, so identical rows
("Minute of Silence", "Break Time", …) piled up in the list. The button is
gone; this removes the rows it already made, repointing their sessions to the
oldest copy. Only rows identical in every setting are merged.
"""

from django.db import migrations


def merge_duplicates(apps, schema_editor):
    # The rule lives in maintenance.py so it can be tested; migrations here
    # are deployed once, and the function is deliberately narrow.
    from plugins.edupi.activity_timer.maintenance import merge_duplicate_configs

    merge_duplicate_configs()


class Migration(migrations.Migration):
    dependencies = [
        ("edupi_activity_timer", "0003_timersession_enable_buzzer_and_more"),
    ]

    operations = [
        migrations.RunPython(merge_duplicates, migrations.RunPython.noop),
    ]
