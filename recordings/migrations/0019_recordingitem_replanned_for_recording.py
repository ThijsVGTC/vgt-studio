from django.db import migrations, models


def mark_existing_retakes(apps, schema_editor):
    RecordingItem = apps.get_model("recordings", "RecordingItem")
    RecordingItem.objects.using(schema_editor.connection.alias).filter(
        new_video_status="GOEDGEKEURD",
        signbank_exported=True,
        recording_workflow_status="TODO",
        review_status__in=["", "OPGENOMEN"],
    ).update(replanned_for_recording=True)


class Migration(migrations.Migration):
    dependencies = [("recordings", "0018_recording_list_removal")]

    operations = [
        migrations.AddField(
            model_name="recordingitem",
            name="replanned_for_recording",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(mark_existing_retakes, migrations.RunPython.noop),
    ]
