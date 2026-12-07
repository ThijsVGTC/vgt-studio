from django import forms
from django.core.validators import FileExtensionValidator


class EtymologyRecordingUploadForm(forms.Form):
    source_type = forms.ChoiceField(
        choices=[
            ("upload", "Video uploaden"),
            ("webcam", "Cameraopname"),
        ],
    )

    video = forms.FileField(
        allow_empty_file=False,
        validators=[
            FileExtensionValidator(
                allowed_extensions=[
                    "mp4", "m4v", "mov", "webm", "mkv",
                    "avi", "mpeg", "mpg", "ogg", "ogv",
                ],
            ),
        ],
    )

    expected_revision = forms.RegexField(
        regex=r"^[0-9a-f]{64}$",
    )

    expected_updated_at = forms.DateTimeField()

    def clean_video(self):
        video = self.cleaned_data["video"]

        if video.size > 250 * 1024 * 1024:
            raise forms.ValidationError(
                "De video mag maximaal 250 MB groot zijn."
            )

        return video