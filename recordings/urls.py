from django.urls import path
from . import views
from django.views.generic import RedirectView
from .signbank_deletion import delete_signbank_entry
from .etymology_views import (save_etymology,delete_etymology,vimeo_preview,)
from .etymology_pair_views import (etymology_pairs,save_etymology_pair_view,delete_etymology_pair_view)
from .recording_list_views import recording_list_data
from .recording_removal import remove_from_recording_list, remove_selected_gloss_recordings
from .signbank_list_export import signbank_list_export
from .etymology_list_views import etymology_list, etymology_page
from .notification_views import (notification_list,notification_mark_read,)
from .etymology_status_views import etymology_update_status
from .etymology_recording_views import (add_etymology_recordings,update_etymology_recording_plan,)
from .etymology_recording_list_views import (etymology_recording_list,etymology_recording_data,)
from .etymology_recording_upload_views import (submit_etymology_recording_video,)
from .etymology_recording_screen_views import (etymology_recording_screen, etymology_recording_screen_data,)
from .etymology_series_views import (start_etymology_series,etymology_series_report,etymology_series_report_data,etymology_series_resume,etymology_series_restart,etymology_series_stop,)
from .etymology_capture_views import (approve_etymology_capture,skip_etymology_capture,)
from .etymology_status_views import example_update_status
from .etymology_bulk_upload_views import (etymology_bulk_upload_config,etymology_bulk_upload_page,etymology_bulk_upload_file)
from .etymology_video_review_views import (etymology_video_review,etymology_video_review_data,)
from .etymology_video_review_actions import (etymology_video_reject,etymology_video_approve,)
# verwijderd stukje + waarom: beide functies zijn vervangen door paired_views.
# from .example_sentence_pair_views import (example_sentence_pairs,create_example_sentence_pair_view,)


from . import paired_views

from . import gloss_review
from . import example_editor

from . import paired_recordings as paired

from . import capture_api

urlpatterns = [
    path("capture/token/", capture_api.token_page, name="capture_token"),
    path("api/capture/v1/series/", capture_api.list_series, name="capture_series"),
    path("api/capture/v1/items/<int:member_id>/video/", capture_api.upload, name="capture_upload"),
    path("signbank/voorbeeldzinnen/data/", etymology_list, {"examples": True}, name="examples_data"),
    path("signbank/voorbeeldzinnen/opnames/", example_editor.bulk, name="examples_bulk"),
    path("signbank/<int:signbank_id>/voorbeeldzinnen/<int:pair_number>/status/",
         example_update_status, name="example_update_status"),
    path("signbank/<int:signbank_id>/voorbeeldzinnen/verwijderen/", delete_etymology_pair_view,
         {"examples": True}, name="examples_delete"),
    path("video-controle/data/", gloss_review.listing, name="gloss_review_data"),
    path("video-controle/gebaar/<int:pk>/<str:decision>/", gloss_review.decide, name="gloss_decision"),
    path("signbank/<int:signbank_id>/voorbeeldzinnen/opslaan/", example_editor.save, name="examples_save"),
    path("voorbeeldzinnen/fragment/<int:signbank_id>/<int:note_id>/", example_editor.preview, name="examples_preview"),
    # De drie navigatiepunten openen dezelfde React-component.
    path("signbank/voorbeeldzinnen/", paired_views.page, {"section": "list"}, name="signbank_examples"),
    path("opnames/voorbeeldzinnen/", paired_views.page, {"section": "record"}, name="examples_record"),
    path("video-controle/voorbeeldzinnen/", paired_views.page, {"section": "review"}, name="examples_review"),
    path("voorbeeldzinnen/data/", paired_views.listing, name="paired_data"),
    path("voorbeeldzinnen/actie/", paired_views.action, name="paired_action"),
    path("voorbeeldzinnen/paren/<int:signbank_id>/", paired_views.details, name="paired_detail"),
    path("voorbeeldzinnen/video/<int:pk>/", paired_views.video, name="paired_video"),
    path("signbank/", views.signbank_list, name="signbank_list"),
    path("signbank/lijst-export/",signbank_list_export,name="signbank_list_export",),
    path("signbank/<int:signbank_id>/row/", views.signbank_list_row, name="signbank_list_row"),
    path("signbank/<int:signbank_id>/",views.signbank_detail,name="signbank_detail",),
    path("signbank/<int:signbank_id>/gloss-wijzigen/", views.signbank_update_gloss, name="signbank_update_gloss"),
    path("signbank/<int:signbank_id>/woordenboek-wijzigen/",views.signbank_update_woordenboek,name="signbank_update_woordenboek",),
    path("signbank/<int:signbank_id>/handvormen-wijzigen/",views.signbank_update_handvormen,name="signbank_update_handvormen",),
    path("signbank/<int:signbank_id>/locaties-wijzigen/",views.signbank_update_locaties,name="signbank_update_locaties",),
    path("signbank/<int:signbank_id>/categorieen/wijzigen/",views.signbank_update_categories,name="signbank_update_categories",),
    path("signbank/<int:signbank_id>/varianten/wijzigen/",views.signbank_update_variants,name="signbank_update_variants",),
    path("signbank/<int:signbank_id>/labels/wijzigen/",views.signbank_update_labels,name="signbank_update_labels",),
    path("signbank/<int:signbank_id>/vertaling/<int:translation_id>/wijzigen/",views.signbank_update_translation,name="signbank_update_translation",),
    path("signbank/<int:signbank_id>/vertaling/toevoegen/",views.signbank_add_translation,name="signbank_add_translation",),
    path("signbank/<int:signbank_id>/vertaling/<int:translation_id>/verwijderen/",views.signbank_delete_translation,name="signbank_delete_translation",),
    path("signbank/<int:signbank_id>/source/add/",views.signbank_add_source,name="signbank_add_source",),
    path("signbank/<int:signbank_id>/source/<int:source_id>/update/",views.signbank_update_source,name="signbank_update_source",),
    path("signbank/<int:signbank_id>/source/<int:source_id>/delete/",views.signbank_delete_source,name="signbank_delete_source",),
    path("signbank/<int:signbank_id>/opmerking/add/",views.signbank_add_opmerking,name="signbank_add_opmerking",),
    path("signbank/<int:signbank_id>/opmerking/<int:opmerking_id>/update/",views.signbank_update_opmerking,name="signbank_update_opmerking",),
    path("signbank/<int:signbank_id>/opmerking/<int:opmerking_id>/delete/", views.signbank_delete_opmerking, name="signbank_delete_opmerking"),
    path("signbank/nieuw/",views.signbank_create,name="signbank_create"),
    path("signbank/toevoegen-aan-opnames/",views.signbank_add_to_recordings,name="signbank_add_to_recordings",),
    path("signbank/<int:signbank_id>/verwijderen/",delete_signbank_entry,name="signbank_delete_entry",),
    path("signbank/<int:signbank_id>/etymologie/<str:note_type>/toevoegen/",save_etymology,name="signbank_add_etymology",),
    path("signbank/<int:signbank_id>/etymologie/<str:note_type>/<int:note_id>/wijzigen/",save_etymology,name="signbank_update_etymology",),
    path("signbank/<int:signbank_id>/etymologie/<str:note_type>/<int:note_id>/verwijderen/",delete_etymology,name="signbank_delete_etymology",),
    path("signbank/etymologie/vimeo-preview/",vimeo_preview,name="signbank_vimeo_preview",),
    path("signbank/<int:signbank_id>/etymologie/paren/",etymology_pairs,name="signbank_etymology_pairs",),
    path("signbank/<int:signbank_id>/etymologie/paren/opslaan/",save_etymology_pair_view,name="signbank_save_etymology_pair",),
    path("signbank/<int:signbank_id>/etymologie/paren/verwijderen/",delete_etymology_pair_view,name="signbank_delete_etymology_pair",),
    path("signbank/<int:signbank_id>/etymologie/paren/<int:pair_number>/status/",etymology_update_status,name="etymology_update_status",),
    path("signbank/etymologie/toevoegen-aan-opnames/",add_etymology_recordings,name="add_etymology_recordings",),
    # verwijderd stukje + waarom: de bestaande URL gebruikt nu dezelfde detailfunctie als React.
    #     path("signbank/<int:signbank_id>/voorbeeldzinnen/",example_sentence_pairs,name="signbank_example_sentence_pairs",),
    path("signbank/<int:signbank_id>/voorbeeldzinnen/",paired_views.details,name="signbank_example_sentence_pairs",),
    # verwijderd stukje + waarom: rechtstreeks opslaan omzeilde videocontrole.
    # path("signbank/<int:signbank_id>/voorbeeldzinnen/toevoegen/",create_example_sentence_pair_view,name="signbank_create_example_sentence_pair",),
    path("signbank/<int:signbank_id>/voorbeeldzinnen/toevoegen/",paired_views.action,name="signbank_create_example_sentence_pair",),
    # Eén bulkpagina accepteert beide typen, ook in dezelfde selectie.
    path("opnames/bulk-upload/", etymology_bulk_upload_page, name="paired_bulk"),
    path("opnames/bulk-upload/config/", etymology_bulk_upload_config, name="paired_bulk_config"),
    path("opnames/bulk-upload/bestand/", etymology_bulk_upload_file, name="paired_bulk_file"),
    path("opnames/voorbeeldzinnen/data/", paired.recordings, name="example_recordings_data"),
    path("opnames/voorbeeldzinnen/<int:pk>/planning/", paired.plan, name="example_plan"),
    path("opnames/voorbeeldzinnen/<int:pk>/opnemen/", paired.screen, name="example_screen"),
    path("opnames/voorbeeldzinnen/<int:pk>/opnemen/data/", paired.screen, {"data": True}, name="example_screen_data"),
    path("video-controle/voorbeeldzinnen/data/", paired.review, name="example_review_data"),
    path("video-controle/voorbeeldzinnen/<int:pk>/video/", paired.attempt_video, name="example_attempt"),
    path("opnamereeksen/voorbeeldzinnen/start/", paired.start, name="example_start"),
    path("opnamereeksen/voorbeeldzinnen/<int:series_id>/", paired.report, name="example_report"),
    path("opnamereeksen/voorbeeldzinnen/<int:series_id>/data/", paired.report, {"data": True}, name="example_report_data"),
    path("opnamereeksen/voorbeeldzinnen/<int:series_id>/<str:action>/", paired.series_action, name="example_series_action"),
    path("opnamereeksen/voorbeeldzinnen/<int:series_id>/<int:pk>/<str:action>/", paired.series_action, name="example_capture"),
    path("opnames/etymologie/",etymology_recording_list,name="etymology_recording_list",),
    path("opnames/etymologie/data/",etymology_recording_data,name="etymology_recording_data",),
    path("", RedirectView.as_view(pattern_name="signbank_list"), name="studio_home"),
    path("opnames/", views.recording_list, name="recording_list"),
    path("opnames/data/",recording_list_data,name="recording_list_data",),
    path("opnames/gebaar/selectie-verwijderen/", remove_selected_gloss_recordings,
         name="remove_selected_gloss_recordings"),
    path("opnames/<str:kind>/<int:pk>/uit-lijst-verwijderen/", remove_from_recording_list,
         name="remove_from_recording_list"),
    path("opnames/etymologie/<int:recording_id>/planning/",update_etymology_recording_plan,name="etymology_recording_update_plan",),
    path("opnames/etymologie/<int:recording_id>/video-indienen/",submit_etymology_recording_video,name="submit_etymology_recording_video",),
    path("opnames/etymologie/<int:recording_id>/opnemen/",etymology_recording_screen,name="etymology_recording_screen",),
    path("opnames/etymologie/<int:recording_id>/opnemen/data/",etymology_recording_screen_data,name="etymology_recording_screen_data",),
    path("bulk-update/",views.bulk_update_recordings,name="bulk_update_recordings"),
    path("bulk-video-upload/",views.bulk_video_upload,name="bulk_video_upload"),
    path("video-controle/",views.video_review_overview,name="video_review_overview",),
    path("video-controle/beoordelen/",views.video_review,name="video_review",),
    path("video-controle/bekijken/<int:signbank_id>/",views.video_review_item,name="video_review_item",),
    path("video-controle/<int:signbank_id>/signbank-info/", views.video_review_signbank_info, name="video_review_signbank_info"),
    path("video-controle/<int:signbank_id>/goedkeuren/",views.approve_new_video,name="approve_new_video",),
    path("video-controle/<int:signbank_id>/afkeuren/",views.reject_new_video,name="reject_new_video",),
    path("video-controle/<int:signbank_id>/heropenen/",views.reopen_rejected_video,name="reopen_rejected_video",),
    path("video-controle/etymologie/",etymology_video_review,name="etymology_video_review",),
    path("video-controle/etymologie/data/",etymology_video_review_data,name="etymology_video_review_data",),
    path("video-controle/etymologie/<int:attempt_id>/afkeuren/",etymology_video_reject,name="etymology_video_reject",),
    path("video-controle/etymologie/<int:attempt_id>/goedkeuren/",etymology_video_approve,name="etymology_video_approve",),
    path("signbank/export/",views.signbank_export_preview,name="signbank_export_preview",),
    path("signbank/export/<int:signbank_id>/verwerken/",views.signbank_export_item,name="signbank_export_item",),
    path("signbank/export/bulk/",views.signbank_export_bulk,name="signbank_export_bulk",),
    path("signbank/etymologie/",etymology_page,name="signbank_etymology_list",),
    path("signbank/etymologie/data/",etymology_list,name="signbank_etymology_data",),
    path("opname/<int:signbank_id>/",views.recording_detail,name="recording_detail"),
    path("import/", views.import_urls, name="import_urls"),
    path("import-google-sheet/", views.import_google_sheet, name="import_google_sheet"),
    path("sync-google-sheet/", views.sync_google_sheet,name="sync_google_sheet"),
    path("sync-to-google-sheet/", views.sync_to_google_sheet,name="sync_to_google_sheet"),
    path("review-status/<int:item_id>/",views.update_review_status,name="update_review_status"),
    path("opnamereeks/start/",views.start_recording_series,name="start_recording_series"),
    path("opname/<int:signbank_id>/goedkeuren/",views.approve_recording,name="approve_recording"),
    path("opname/<int:signbank_id>/overslaan-opmerking/",views.skip_recording_with_remark,name="skip_recording_with_remark",),
    path("opname/<int:signbank_id>/overslaan-video/",views.skip_recording_existing_video,name="skip_recording_existing_video",),
    path("opname/<int:signbank_id>/opmerkingen/",views.update_remarks,name="update_remarks",),
    path("opname/<int:signbank_id>/video-bron/",views.update_video_source,name="update_video_source",),
    path("opnames/etymologie/bulk-upload/",etymology_bulk_upload_page,name="etymology_bulk_upload",),
    path("opnames/etymologie/bulk-upload/config/",etymology_bulk_upload_config,name="etymology_bulk_upload_config",),
    path("opnames/etymologie/bulk-upload/bestand/",etymology_bulk_upload_file,name="etymology_bulk_upload_file",),
    path("opnamereeks/vorige/",views.go_to_previous_recording_item,name="previous_recording_item",),
    path("opnamereeks/voltooid/",views.recording_series_complete,name="recording_series_complete",),
    path("opnamereeks/stop/",views.stop_opnamereeks,name="stop_opnamereeks"),
    path("opnamereeksen/",views.recording_series_list,name="recording_series_list",),
    path("opnamereeksen/<int:series_id>/hervatten/",views.resume_recording_series,name="resume_recording_series",),
    path("opnamereeksen/<int:series_id>/herstarten/",views.restart_recording_series,name="restart_recording_series",),
    path("opnamereeksen/<int:series_id>/rapport/",views.recording_series_report,name="recording_series_report",),
    path("opnames/etymologie/reeksen/starten/",start_etymology_series,name="start_etymology_series",),
    path("opnamereeksen/etymologie/<int:series_id>/",etymology_series_report,name="etymology_series_report",),
    path("opnamereeksen/etymologie/<int:series_id>/data/",etymology_series_report_data,name="etymology_series_report_data",),
    path("opnamereeksen/etymologie/<int:series_id>/hervatten/",etymology_series_resume,name="etymology_series_resume",),
    path("opnamereeksen/etymologie/<int:series_id>/herstarten/",etymology_series_restart,name="etymology_series_restart",),
    path("opnamereeksen/etymologie/<int:series_id>/onderbreken/",etymology_series_stop,name="etymology_series_stop",),
    path("opnamereeksen/etymologie/<int:series_id>/opname/<int:recording_id>/overslaan/",skip_etymology_capture,name="etymology_series_skip",),
    path("opnamereeksen/etymologie/<int:series_id>/opname/<int:recording_id>/goedkeuren/",approve_etymology_capture,name="etymology_series_approve_capture",),
    path("signbank/stats/",views.signbank_stats,name="signbank_stats",),
    path("signbank/stats/sync-now/",views.signbank_sync_now,name="signbank_sync_now",),
    path("signbank/cron-sync/", views.signbank_cron_sync, name="signbank_cron_sync"),
    path("meldingen/",notification_list,name="notification_list",),
    path("meldingen/<int:notification_id>/gelezen/",notification_mark_read,name="notification_mark_read",),
]