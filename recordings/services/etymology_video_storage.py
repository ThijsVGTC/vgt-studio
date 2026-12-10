from .paired_content_types import ETYMOLOGY
from .paired_video_storage import PairedVideoStorage


def store_etymology_video(
    prepared_video_path,
    signbank_id,
    gloss,
    pair_number,
):
    return PairedVideoStorage(ETYMOLOGY).store(
        prepared_video_path=prepared_video_path,
        signbank_id=signbank_id,
        gloss=gloss,
        pair_number=pair_number,
    )


def archive_etymology_video(video_url):
    return PairedVideoStorage(ETYMOLOGY).archive(video_url)


def discard_unused_etymology_video(stored):
    return PairedVideoStorage(ETYMOLOGY).discard_unused(stored)


def discard_archived_etymology_video(archived):
    return PairedVideoStorage(ETYMOLOGY).discard_archived(archived)