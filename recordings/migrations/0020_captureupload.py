from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("recordings", "0019_recordingitem_replanned_for_recording"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="CaptureUpload",
            fields=[
                ("id", models.UUIDField(editable=False, primary_key=True, serialize=False)),
                ("filename", models.CharField(max_length=200)),
                ("member", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,
                                            to="recordings.recordingseriesitem")),
                ("user", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL,
                                          to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
