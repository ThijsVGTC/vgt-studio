# verwijderd stukje + waarom: de gedeelde PairedVideoStorage verwerkt alle opslag rechtstreeks.
# from .paired_content_types import EXAMPLE_SENTENCE
# from .paired_video_storage import PairedVideoStorage
#
#
# def store_example_sentence_video(
#     prepared_video_path,
#     signbank_id,
#     gloss,
#     pair_number,
# ):
#     return PairedVideoStorage(EXAMPLE_SENTENCE).store(
#         prepared_video_path=prepared_video_path,
#         signbank_id=signbank_id,
#         gloss=gloss,
#         pair_number=pair_number,
#     )
#
#
# def archive_example_sentence_video(video_url):
#     return PairedVideoStorage(EXAMPLE_SENTENCE).archive(video_url)
#
#
# def discard_unused_example_sentence_video(stored):
#     return PairedVideoStorage(EXAMPLE_SENTENCE).discard_unused(stored)
#
#
# def discard_archived_example_sentence_video(archived):
#     return PairedVideoStorage(EXAMPLE_SENTENCE).discard_archived(archived)
