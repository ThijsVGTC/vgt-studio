from django.db import models
from urllib.parse import urlparse
from django.conf import settings
import os
RECORDING_LIST_LABEL = "in opnamelijst"

class SignbankEntry(models.Model):
    signbank_id = models.IntegerField(
        unique=True,
        db_index=True,
    )

    gloss = models.CharField(
        max_length=255,
        blank=True,
    )

    handvorm_begin_code = models.CharField(
        max_length=50,
        blank=True,
    )

    handvorm_einde_code = models.CharField(
        max_length=50,
        blank=True,
    )

    locatie_begin_code = models.CharField(
        max_length=50,
        blank=True,
    )

    locatie_einde_code = models.CharField(
        max_length=50,
        blank=True,
    )

    handvorm_begin = models.CharField(
        max_length=50,
        blank=True,
    )

    handvorm_einde = models.CharField(
        max_length=50,
        blank=True,
    )

    locatie_begin = models.CharField(
        max_length=100,
        blank=True,
    )

    locatie_einde = models.CharField(
        max_length=100,
        blank=True,
    )

    mogelijke_vertaling = models.TextField(
        blank=True,
    )

    categorie_1 = models.CharField(
        max_length=50,
        blank=True,
    )

    categorie_2 = models.CharField(
        max_length=50,
        blank=True,
    )

    categorie_3 = models.CharField(
        max_length=50,
        blank=True,
    )

    categorie_4 = models.CharField(
        max_length=50,
        blank=True,
    )

    categorie_5 = models.CharField(
        max_length=50,
        blank=True,
    )

    variants = models.JSONField(
        default=list,
        blank=True,
    )

    labels = models.TextField(
        blank=True,
    )

    thumbnail_path = models.CharField(
        max_length=500,
        blank=True,
    )

    video_hash = models.CharField(
        max_length=64,
        blank=True,
    )

    opmerkingen = models.JSONField(
        default=list,
        blank=True,
    )

    etymologie = models.JSONField(
        default=list,
        blank=True,
    )

    bronnen = models.JSONField(
        default=list,
        blank=True,
    )

    in_woordenboek = models.BooleanField(
        default=False,
    )

    signbank_last_updated = models.DateTimeField(
        null=True,
        blank=True,
    )

    synced_at = models.DateTimeField(
        auto_now=True,
    )

    @property
    def handvorm_begin_image(self):
        if not self.handvorm_begin_code or self.handvorm_begin_code == "0":
            return ""
        
        return (
            "recordings/images/handshapes/"
            f"handshape_{self.handvorm_begin_code}.png"
        )


    @property
    def handvorm_einde_image(self):
        if not self.handvorm_einde_code or self.handvorm_einde_code == "0":
            return ""

        return (
            "recordings/images/handshapes/"
            f"handshape_{self.handvorm_einde_code}.png"
        )
    
    @property
    def video_url(self):
        if not self.gloss or not self.signbank_id:
            return ""

        prefix = self.gloss[:2]

        return (
            "https://vlaamsegebarentaal.be/signbank/"
            "dictionary/protected_media/glossvideo/"
            f"{prefix}/{self.gloss}-{self.signbank_id}.mp4"
        )

    @property
    def variant_badges(self):
        abbreviations = {
            "West-Vlaanderen": "WVL",
            "Oost-Vlaanderen": "OVL",
            "Antwerpen": "ANT",
            "Limburg": "LIM",
            "Vlaams-Brabant": "VBR",
            "Vlaanderen": "VL",
            "nog niet gekend": "?",
        }

        return [
            {
                "name": variant,
                "short": abbreviations.get(variant, variant),
            }
            for variant in self.variants
        ]
    
    @property
    def thumbnail_url(self):
        if not self.thumbnail_path:
            return ""

        return f"/media/{self.thumbnail_path}"
    
    @property
    def label_list(self):
        if not self.labels:
            return []

        return [
            label.strip()
            for label in self.labels.split(";")
            if label.strip()
        ]

    @property
    def functional_labels(self):
        mapping = {
            "expliciet": ("Ex", "Expliciet"),
            "verouderd": ("Vo", "Verouderd"),
            "beledigend": ("Be", "Beledigend"),
            "neologisme": ("Nl", "Neologisme"),
            "negatief": ("Ne", "Negatief"),
        }

        result = []

        for label in self.label_list:
            key = label.strip().lower()

            if key in mapping:
                short, name = mapping[key]
                result.append({
                    "short": short,
                    "name": name,
                })

        return result


    @property
    def internal_labels(self):
        functional = {
            "expliciet",
            "verouderd",
            "beledigend",
            "neologisme",
            "negatief",
        }

        return [
            label
            for label in self.label_list
            if label.strip().lower() not in functional
        ]

    @property
    def signbank_list_internal_labels(self):
        labels = self.internal_labels
        if getattr(self, "in_recording_list", False) and RECORDING_LIST_LABEL not in labels:
            labels.append(RECORDING_LIST_LABEL)
        return labels

    def __str__(self):
        return f"{self.gloss} ({self.signbank_id})"
    
class RecordingItem(models.Model):
    REVIEW_CHOICES = [
        ("OPGENOMEN", "OPGENOMEN"),
        ("OVER-OPM", "OVER-OPM"),
        ("OVER-AL_VIDEO", "OVER-AL_VIDEO"),
        ("OPNAME_AFGEKEURD", "OPNAME AFGEKEURD"),
    ]
    removed_from_list = models.BooleanField(default=False)
    signbank_id = models.IntegerField(unique=True)
    signbank_entry = models.ForeignKey(SignbankEntry,on_delete=models.SET_NULL,null=True,blank=True,related_name="recording_items",)
    gloss_id = models.CharField(max_length=255)
    old_video_url = models.URLField(
        max_length=1000,
        blank=True
    )
    thumbnail_path = models.CharField(max_length=500, blank=True,)
    video_hash = models.CharField(max_length=64,blank=True,)
    # Videocontrole toont de indiener en invoerdatum los van de opnamedag.
    video_uploaded_by = models.CharField(max_length=254, blank=True)
    video_uploaded_at = models.DateTimeField(null=True, blank=True)
    new_video = models.FileField(upload_to="recordings/new/",blank=True,null=True,)
    rejected_video = models.FileField(upload_to="recordings/rejected/",blank=True,null=True,)
    VIDEO_REVIEW_CHOICES = [("WACHT_OP_CONTROLE", "Wacht op controle"),("GOEDGEKEURD", "Goedgekeurd"),("AFGEKEURD", "Afgekeurd"),]
    # Een heropname kan gepland zijn terwijl de vorige video nog exporteerbaar is.
    replanned_for_recording = models.BooleanField(default=False)
    new_video_status = models.CharField(max_length=30,choices=VIDEO_REVIEW_CHOICES,blank=True,default="",)  
    video_review_remarks = models.TextField(blank=True,default="",)
    signbank_exported = models.BooleanField(default=False,)   
    signbank_exported_at = models.DateTimeField(blank=True,null=True,) 
    status = models.CharField(max_length=255,blank=True)
    recording_by = models.CharField(max_length=255,blank=True)
    recording_date = models.CharField(max_length=100,blank=True)
    remarks = models.TextField(blank=True)
    review_status = models.CharField(max_length=20,choices=REVIEW_CHOICES,blank=True,default="",)
    RECORDING_WORKFLOW_STATUS_CHOICES = [
        ("TODO", "Nog te doen"),
        ("REJECTED", "Afgekeurd"),
        ("COMPLETED", "Voltooid"),
    ]

    recording_workflow_status = models.CharField(
        max_length=20,
        choices=RECORDING_WORKFLOW_STATUS_CHOICES,
        default="TODO",
        db_index=True,
    )

    @property
    def filename(self):

        if not self.old_video_url:
            return ""

        return os.path.basename(
            urlparse(self.old_video_url).path
        )

    @property
    def thumbnail_url(self):
        if not self.thumbnail_path:
            return ""
        return f"/media/{self.thumbnail_path}"

    @property
    def signbank_video_url(self):
        if self.signbank_entry:
            return self.signbank_entry.video_url

        return self.old_video_url

    @property
    def signbank_thumbnail_path(self):
        if self.signbank_entry and self.signbank_entry.thumbnail_path:
            return self.signbank_entry.thumbnail_path

        return self.thumbnail_path    

    def __str__(self):
        return f"{self.gloss_id} ({self.signbank_id})"

class RecordingSeries(models.Model):
    STATUS_CHOICES = [
        ("ACTIEF", "Actief"),
        ("ONDERBROKEN", "Onderbroken"),
        ("VOLTOOID", "Voltooid"),
    ]

    kind = models.CharField(
        max_length=20,
        choices=[
            ("GLOSS", "Gebaren"),
            ("EXAMPLE", "Voorbeeldzin"),
            ("ETYMOLOGY", "Etymologie"),
        ],
        default="GLOSS",
        db_index=True,
    )

    name = models.CharField(
        max_length=255,
        blank=True,
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="ACTIEF",
    )

    current_index = models.PositiveIntegerField(
        default=0,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    def __str__(self):
        if self.name:
            return self.name
        return f"Opnamereeks {self.pk}"

class RecordingSeriesItem(models.Model):
    series = models.ForeignKey(
        RecordingSeries,
        on_delete=models.CASCADE,
        related_name="items",
    )

    recording_item = models.ForeignKey(
        RecordingItem,
        on_delete=models.CASCADE,
        related_name="series_items",
        null=True,
        blank=True,
    )

    paired_recording = models.ForeignKey(
        "PairedRecording", on_delete=models.PROTECT, related_name="series_items",
        null=True, blank=True,
    )

    etymology_recording = models.ForeignKey(
        "EtymologyRecording",
        on_delete=models.PROTECT,
        related_name="series_items",
        null=True,
        blank=True,
    )

    position = models.PositiveIntegerField()

    processed = models.BooleanField(
        default=False,
    )

    skipped = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["series", "position"],
                name="unique_recording_series_position",
            ),
            models.UniqueConstraint(
                fields=["series", "recording_item"],
                name="unique_recording_item_per_series",
            ),
            models.UniqueConstraint(
                fields=["series", "etymology_recording"],
                name="unique_etymology_item_per_series",
            ),
            # verwijderd stukje + waarom: ook een voorbeeldzin mag het enige doel van een reeksregel zijn.
            #             models.CheckConstraint(
            #                 condition=(
            #                     models.Q(
            #                         recording_item__isnull=False,
            #                         etymology_recording__isnull=True,
            #                     )
            #                     | models.Q(
            #                         recording_item__isnull=True,
            #                         etymology_recording__isnull=False,
            #                     )
            #                 ),
            models.UniqueConstraint(fields=["series", "paired_recording"], name="unique_paired_in_series"),
            models.CheckConstraint(
                condition=(
                    models.Q(recording_item__isnull=False, etymology_recording__isnull=True, paired_recording__isnull=True)
                    | models.Q(recording_item__isnull=True, etymology_recording__isnull=False, paired_recording__isnull=True)
                    | models.Q(recording_item__isnull=True, etymology_recording__isnull=True, paired_recording__isnull=False)
                ),
                name="recording_series_item_exactly_one_target",
            ),
        ]

    def __str__(self):
        target = (
            self.recording_item
            if self.recording_item_id is not None
            # verwijderd stukje + waarom: de derde soort opname tonen.
            #             else self.etymology_recording
            else self.etymology_recording or self.paired_recording
        )

        return (
            f"Reeks {self.series_id} — "
            f"{self.position} — {target}"
        )
    
class AppSettings(models.Model):

    google_sheet_url = models.URLField(

        max_length=1000,

        blank=True

    )

    def __str__(self):

        return "VGT Studio instellingen"

class AllowedGoogleEmail(models.Model):
    email = models.EmailField(unique=True)
    active = models.BooleanField(default=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["email"]
        verbose_name = "Toegelaten Google-account"
        verbose_name_plural = "Toegelaten Google-accounts"

    def __str__(self):
        return self.email

class SignbankSyncLog(models.Model):
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField(auto_now_add=True)

    total_entries = models.PositiveIntegerField(default=0)
    created_entries = models.PositiveIntegerField(default=0)
    updated_entries = models.PositiveIntegerField(default=0)
    unchanged_entries = models.PositiveIntegerField(default=0)
    error_count = models.PositiveIntegerField(default=0)

    successful = models.BooleanField(default=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-finished_at"]

    @property
    def duration_seconds(self):
        if not self.started_at or not self.finished_at:
            return None

        return round(
            (self.finished_at - self.started_at).total_seconds(),
            1,
        )

    def __str__(self):
        return f"Signbank sync {self.finished_at:%Y-%m-%d %H:%M}"

class SignbankUser(models.Model):
    signbank_id = models.PositiveIntegerField(
        unique=True,
        db_index=True,
    )

    username = models.CharField(
        max_length=150,
    )

    email = models.EmailField(
        blank=True,
        db_index=True,
    )

    first_name = models.CharField(
        max_length=150,
        blank=True,
    )

    last_name = models.CharField(
        max_length=150,
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    studio_user = models.OneToOneField(
        "auth.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="signbank_identity",
    )

    class Meta:
        ordering = ["username"]
        verbose_name = "Signbank-gebruiker"
        verbose_name_plural = "Signbank-gebruikers"

    def __str__(self):
        return f"{self.username} ({self.signbank_id})"

class EtymologyPairWorkflow(models.Model):
    class Status(models.TextChoices):
        ADDED = "ADDED", "Pas toegevoegd"
        DISCUSS = "DISCUSS", "Te bespreken"
        APPROVED = "APPROVED", "Goedgekeurd"
        QUEUED = "QUEUED", "In opnamelijst"
        RECORDED = "RECORDED", "Opgenomen"
        PUBLISHED = "PUBLISHED", "Op woordenboek"

    signbank_entry = models.ForeignKey(
        SignbankEntry,
        on_delete=models.PROTECT,
        related_name="etymology_workflows",
    )

    pair_number = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text=(
            "Paarnummer in Signbank. "
            "Leeg zolang een nieuw paar nog niet is opgeslagen."
        ),
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ADDED,
        db_index=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["signbank_entry__gloss", "pair_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["signbank_entry", "pair_number"],
                name="unique_etymology_pair_workflow",
            ),
        ]
        verbose_name = "Etymologiepaarstatus"
        verbose_name_plural = "Etymologiepaarstatussen"

    def __str__(self):
        pair = (
            f"paar {self.pair_number}"
            if self.pair_number is not None
            else "nieuw paar"
        )
        return (
            f"{self.signbank_entry.gloss} — {pair} "
            f"— {self.get_status_display()}"
        )

class EtymologyRecording(models.Model):
    removed_from_list = models.BooleanField(default=False)

    class Status(models.TextChoices):
        UNPLANNED = "UNPLANNED", "Ongepland"
        PLANNED = "PLANNED", "Gepland"
        CAPTURED = "CAPTURED", "Opname gemaakt / wacht op upload"
        REVIEW = "REVIEW", "Wacht op videocontrole"
        COMPLETED = "COMPLETED", "Voltooid"

    workflow = models.ForeignKey(
        EtymologyPairWorkflow,
        on_delete=models.PROTECT,
        related_name="recordings",
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.UNPLANNED,
        db_index=True,
    )

    recording_by = models.CharField(
        max_length=255,
        blank=True,
    )

    recording_date = models.DateField(
        null=True,
        blank=True,
    )

    text = models.TextField(
        blank=True,
        help_text="Voorbereidende tekst voor de etymologieopname.",
    )

    remarks = models.TextField(
        blank=True,
    )

    capture_approved_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    capture_pair_revision = models.CharField(
        max_length=64,
        blank=True,
        help_text="Versie van het etymologiepaar bij de opname.",
    )

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["workflow"],
                condition=models.Q(
                    status__in=[
                        "UNPLANNED",
                        "PLANNED",
                        "CAPTURED",
                        "REVIEW",
                    ],
                ),
                name="unique_active_etymology_recording",
            ),
        ]
        verbose_name = "Etymologieopname"
        verbose_name_plural = "Etymologieopnames"

    def __str__(self):
        return (
            f"{self.workflow} — {self.get_status_display()}"
        )

class StudioNotification(models.Model):
    recipient_email = models.EmailField(
        db_index=True,
    )

    event_key = models.CharField(
        max_length=160,
    )

    signbank_entry = models.ForeignKey(
        SignbankEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="notifications",
    )

    gloss = models.CharField(
        max_length=255,
    )

    pair_number = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    message = models.CharField(
        max_length=500,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
    )

    read_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient_email", "event_key"],
                name="unique_studio_notification_event",
            ),
        ]
        verbose_name = "Melding"
        verbose_name_plural = "Meldingen"

    def __str__(self):
        return f"{self.recipient_email}: {self.message}"

class EtymologyPairSeen(models.Model):
    signbank_id = models.PositiveIntegerField()
    pair_number = models.PositiveIntegerField()

    first_seen_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["signbank_id", "pair_number"],
                name="unique_seen_etymology_pair",
            ),
        ]


class EtymologyNotificationScanState(models.Model):
    key = models.CharField(
        max_length=50,
        unique=True,
        default="default",
    )

    initialized_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_scanned_at = models.DateTimeField(
        null=True,
        blank=True,
    )
class EtymologyVideoAttempt(models.Model):
    class SourceType(models.TextChoices):
        WEBCAM = "WEBCAM", "Cameraopname"
        UPLOAD = "UPLOAD", "Bestand geüpload"

    class ReviewStatus(models.TextChoices):
        PENDING = "PENDING", "Wacht op videocontrole"
        PROCESSING = "PROCESSING", "Goedkeuring wordt verwerkt"
        APPROVED = "APPROVED", "Goedgekeurd"
        REJECTED = "REJECTED", "Afgekeurd"
        CHECK_REQUIRED = "CHECK_REQUIRED", "Resultaat moet worden gecontroleerd"

    recording = models.ForeignKey(
        EtymologyRecording,
        on_delete=models.PROTECT,
        related_name="video_attempts",
    )

    video = models.FileField(
        upload_to="etymology/recordings/%Y/%m/%d/",
        max_length=500,
    )

    source_type = models.CharField(
        max_length=20,
        choices=SourceType.choices,
    )

    target_signbank_id = models.PositiveIntegerField()

    target_pair_number = models.PositiveIntegerField(
        null=True,
        blank=True,
    )

    expected_pair_revision = models.CharField(
        max_length=64,
        blank=True,
        help_text=(
            "Versie van het Signbank-paar bij het indienen. "
            "Voorkomt het overschrijven van latere wijzigingen."
        ),
    )

    review_status = models.CharField(
        max_length=20,
        choices=ReviewStatus.choices,
        default=ReviewStatus.PENDING,
        db_index=True,
    )

    review_remarks = models.TextField(
        blank=True,
    )

    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_etymology_videos",
    )

    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_etymology_videos",
    )

    uploaded_at = models.DateTimeField(
        auto_now_add=True,
    )

    review_started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    reviewed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    applied_video_url = models.URLField(
        max_length=1000,
        blank=True,
        help_text="Bevestigde Signbank-videolink na goedkeuring.",
    )

    previous_video_url = models.URLField(
        max_length=2000,
        blank=True,
        help_text="Videolink vóór de goedkeuring.",
    )

    replacement_video_url = models.URLField(
        max_length=2000,
        blank=True,
        help_text="Videolink voorbereid voor vervanging in Signbank.",
    )

    archived_video_path = models.CharField(
        max_length=1000,
        blank=True,
        help_text="Archieflocatie van de vorige lokale video.",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    class Meta:
        ordering = ["-uploaded_at", "-pk"]
        constraints = [
            models.UniqueConstraint(
                fields=["recording"],
                condition=models.Q(
                    review_status__in=[
                        "PENDING",
                        "PROCESSING",
                        "CHECK_REQUIRED",
                    ],
                ),
                name="unique_pending_etymology_video",
            ),
        ]
        verbose_name = "Etymologievideopoging"
        verbose_name_plural = "Etymologievideopogingen"

    def __str__(self):
        return (
            f"Opname {self.recording_id} — "
            f"{self.get_review_status_display()}"
        )

# Gedeelde werkvoorraad voor video-tekstparen. Signbank blijft de bron na goedkeuring.
class PairedRecording(models.Model):
    removed_from_list = models.BooleanField(default=False)

    class State(models.TextChoices):
        CAPTURED = "captured", "Opname gemaakt / wacht op upload"
        PLANNED = "planned", "Te filmen"
        REVIEW = "review", "Te controleren"
        REJECTED = "rejected", "Afgekeurd"
        SAVING = "saving", "Opslag controleren"
        APPROVED = "approved", "Goedgekeurd"

    recording_by = models.CharField(max_length=150, blank=True)
    recording_date = models.DateField(null=True, blank=True)
    captured_at = models.DateTimeField(null=True, blank=True)
    kind = models.CharField(max_length=40, db_index=True)
    signbank_id = models.PositiveIntegerField(db_index=True)
    gloss = models.CharField(max_length=255)
    text = models.TextField()
    pair_number = models.PositiveIntegerField(null=True, blank=True)
    # Publicatiestatus bij planning, beschermd door de revisiecontrole.
    published = models.BooleanField(default=False)
    revision = models.CharField(max_length=64, blank=True)
    state = models.CharField(max_length=16, choices=State, default=State.PLANNED)
    version = models.PositiveIntegerField(default=1)
    video = models.CharField(max_length=80, blank=True)
    remarks = models.TextField(blank=True)
    created_by = models.PositiveIntegerField()
    reviewed_by = models.PositiveIntegerField(null=True)
    updated_at = models.DateTimeField(auto_now=True)


class PairedAttempt(models.Model):
    """Eén beoordeling per ingediende video. Een nieuwe poging bewaart de vorige."""
    job = models.ForeignKey(PairedRecording, related_name="attempts", on_delete=models.PROTECT)
    video = models.CharField(max_length=80, blank=True)
    text = models.TextField()
    status = models.CharField(max_length=20, choices=EtymologyVideoAttempt.ReviewStatus.choices,
                              default="PENDING", db_index=True)
    remarks = models.TextField(blank=True)
    uploaded_by = models.CharField(max_length=254, blank=True)
    reviewed_by = models.CharField(max_length=254, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["job"], condition=models.Q(status="PENDING"),
                                    name="one_pending_paired_attempt")
        ]


class PairEditorialStatus(models.Model):
    """Redactionele status per inhoudstype, onafhankelijk van publicatie en opname."""
    kind = models.CharField(max_length=32)
    signbank_id = models.PositiveIntegerField()
    pair_number = models.PositiveIntegerField()
    revision = models.CharField(max_length=64)
    status = models.CharField(max_length=20, choices=EtymologyPairWorkflow.Status.choices)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["kind", "signbank_id", "pair_number"],
                                               name="unique_pair_editorial_status")]


class CaptureUpload(models.Model):
    """Een ontvangstbewijs voor een opname die vanuit de Mac is ingediend."""
    id = models.UUIDField(primary_key=True, editable=False)
    member = models.ForeignKey(RecordingSeriesItem, on_delete=models.CASCADE)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    filename = models.CharField(max_length=200)
