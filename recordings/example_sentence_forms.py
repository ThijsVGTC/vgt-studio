from django import forms

from .etymology_forms import EtymologyPairForm


class ExampleSentencePairForm(EtymologyPairForm):
    source_type = forms.ChoiceField(
        choices=[
            ("keep", "Huidige video behouden"),
            ("upload", "Video uploaden"),
            ("webcam", "Cameraopname"),
        ],
    )

    video_url = None

    text = forms.CharField(
        label="Nederlandse vertaling",
        strip=True,
        required=True,
        error_messages={
            "required": "Vul de Nederlandse vertaling van de voorbeeldzin in.",
        },
    )

    def clean(self):
        data = forms.Form.clean(self)
        source_type = data.get("source_type")
        pair_number = data.get("pair_number")
        video = data.get("video")

        if self.data.get("video_url"):
            self.add_error(
                None,
                "Gebruik een video-upload of cameraopname, geen externe link.",
            )

        if pair_number is not None and not data.get("expected_revision"):
            self.add_error(
                "expected_revision",
                "Laad het voorbeeldzinpaar opnieuw voordat je opslaat.",
            )

        if source_type == "keep":
            if pair_number is None:
                self.add_error(
                    "source_type",
                    "Voeg eerst een video of cameraopname toe.",
                )

            if video:
                self.add_error(
                    "video",
                    "Kies video-upload of cameraopname voor een nieuwe video.",
                )

        elif source_type in {"upload", "webcam"}:
            if not video and "video" not in self.errors:
                self.add_error(
                    "video",
                    "Upload een video of maak eerst een cameraopname.",
                )

        return data