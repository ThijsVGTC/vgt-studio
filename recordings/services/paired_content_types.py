from dataclasses import dataclass


@dataclass(frozen=True)
class PairedContentType:
    key: str
    video_role: str
    text_role: str
    text_required: bool
    allow_vimeo: bool
    video_root_setting: str
    video_base_url_setting: str
    archive_root_setting: str


ETYMOLOGY = PairedContentType(
    key="etymology",
    video_role="ety",
    text_role="etymology_text",
    text_required=False,
    allow_vimeo=True,
    video_root_setting="SIGNBANK_ETYMOLOGYVIDEO_ROOT",
    video_base_url_setting="SIGNBANK_ETYMOLOGYVIDEO_BASE_URL",
    archive_root_setting="SIGNBANK_ETYMOLOGY_ARCHIVE_ROOT",
)

EXAMPLE_SENTENCE = PairedContentType(
    key="example_sentence",
    video_role="vbzvideo",
    text_role="vbzvertaling",
    text_required=True,
    allow_vimeo=False,
    video_root_setting="SIGNBANK_EXAMPLESENTENCEVIDEO_ROOT",
    video_base_url_setting="SIGNBANK_EXAMPLESENTENCEVIDEO_BASE_URL",
    archive_root_setting="SIGNBANK_EXAMPLESENTENCE_ARCHIVE_ROOT",
)


PAIRED_CONTENT_TYPES = {
    ETYMOLOGY.key: ETYMOLOGY,
    EXAMPLE_SENTENCE.key: EXAMPLE_SENTENCE,
}