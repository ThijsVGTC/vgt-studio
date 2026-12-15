# VGT Studio · Voorbeeldzinnen

Testbranch `feature/voorbeeldzinnen-react`. Vertrekt van main a8e3e60 en bevat ook de lokale voorbereiding 92c23ef. Geen productie-installatie of push uitgevoerd.

## Branch importeren op de Mac

Pak het zipbestand uit. Start Terminal in de uitgepakte map en voer uit

```sh
bundle="$PWD/voorbeeldzinnen.bundle"
cd ~/vgt_studio_current
git bundle verify "$bundle"
git fetch "$bundle" refs/heads/feature/voorbeeldzinnen-react:refs/heads/feature/voorbeeldzinnen-react
git worktree add ../vgt-voorbeeldzinnen-test feature/voorbeeldzinnen-react
cd ../vgt-voorbeeldzinnen-test
mkdir -p data
source ../vgt_studio_current/.venv/bin/activate
python manage.py check
python manage.py test recordings.test_paired
```

De nieuwe werkmap heeft een eigen database nodig. Gebruik voor handmatige tests een kopie van de Studio-database in data/db.sqlite3 en een aparte kopie van Signbank. Controleer de Google-loginconfiguratie van de testomgeving. De React-build is inbegrepen. Voor een nieuwe build gebruik je binnen frontend `npm ci && npm run build`. Een nieuwe build overschrijft de gegenereerde JS inclusief de commentaarversie van de oude bundle.

## Handmatig testen

Gebruik enkel testgegevens. Goedkeuren schrijft werkelijk naar de ingestelde Signbank, ook als publiceren uit staat. De standaard Docker-configuratie verwijst naar servermappen. Gebruik die niet ongewijzigd voor een test. Lokaal moet ffmpeg op het pad staan. De Dockerfile installeert dit al.

Zet een kopie van de Signbank-database in data/signbank-test.db. Kopieer voor vervanging ook de bestaande vbzvideo-map naar data/vbzvideo. Controleer dat de kopieën geen symlinks naar productie bevatten.

```sh
export SIGNBANK_DB_PATH="$PWD/data/signbank-test.db"
export SIGNBANK_EXAMPLESENTENCEVIDEO_ROOT="$PWD/data/vbzvideo"
export SIGNBANK_EXAMPLESENTENCE_ARCHIVE_ROOT="$PWD/data/vbz-archief"
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

1. Meld aan als bewerker met een actieve Signbank-koppeling. Kies bij Nieuw gebaar voor Nieuw voorbeeldzinpaar. Vul de vertaling in en kies een video of opname. Het gebaar en het eerste paar worden samen opgeslagen.
2. Open Signbank en bewerk een bestaand gebaar. Voeg bij Voorbeeldzinnen een tweede paar toe of wijzig de tekst van een bestaand paar. Zonder nieuwe video blijft de oude video behouden.
3. Signbank → Voorbeeldzinnen toont alleen bestaande paren met inhoud. Controleer filters, sortering en de selectie voor heropnames. Via Bewerken bij een gebaar kun je ook alleen een vertaling invoeren en Toevoegen aan opnames kiezen.
4. Via Opnames → Voorbeeldzinnen dien je een video in. Open Videocontrole → Voorbeeldzin. Keur af met reden en dien opnieuw in. Controleer of de publicatiestatus bij heropname vooraf ingevuld en wijzigbaar is.
5. Bij ‘Opslag controleren’ moet een beheerder eerst de Signbank-gegevens vergelijken met de opname. Er is geen automatische herhaling bij een onbekende schrijfuitkomst.

## Opnames en bulk-upload

Open Opnames → Opnames en kies Gebaar, Etymologie of Voorbeeldzin. Selecteer in Voorbeeldzin een of meer opdrachten onder Ongepland of Gepland. Je kunt ook eerst de planning wijzigen. Start de reeks, kopieer de getoonde bestandsnaam en keur de opname na het stoppen goed. De reeksbediening registreert de voortgang. De externe opname zelf moet je afzonderlijk filmen en exporteren. Voor een afzonderlijke voorbeeldzin blijft rechtstreeks opnemen met de camera of uploaden via Opnemen / uploaden mogelijk.

Gebruik Opnames → Bulk-upload voor één selectie met beide typen MP4, maximaal 250 MB per bestand. Alleen opnames in de wachtlijst voor upload worden gekoppeld.

| Soort | Voorbeeld |
|---|---|
| Etymologie, paar 2 | AA-GENT-A-ety-2.mp4 |
| Bestaande voorbeeldzin, paar 2 | AA-GENT-A-vbz-2.mp4 |
| Nieuwe voorbeeldzin, opdracht 17 | AA-GENT-A-vbz-nieuw17.mp4 |

Neem de getoonde naam letterlijk over. Bij een nieuw paar kent Signbank het definitieve nummer pas toe na de beoordeling. Ga naar Videocontrole → Voorbeeldzin. Controleer de huidige en de nieuwe video, de tekst en publicatiekeuze. Na afkeuring blijft de poging met reden terug te vinden en verschijnt de opdracht opnieuw onder Gepland of Ongepland.

De migratie 0015_paired_series_attempts voegt planning, koppelingen met reeksen en afzonderlijke videopogingen toe. De eerdere bekende status wordt meegenomen. Videobestanden die eerdere versies al hadden verwijderd, zijn niet terug te halen. Vanaf deze versie blijven gecontroleerde videopogingen bewaard onder data/paired. Houd rekening met extra opslag.

## Lokale Docker-test op de voorbereide Mac

Stop de bestaande test met Ctrl+C. Start opnieuw met `~/Documents/Codex/2026-12-14/new-chat/Start-VGT-Test.command`. De map testomgeving in het archief bevat een kopie van het startscript en de testconfiguratie, zonder databases of inloggegevens. Het script verwacht de code in app en de testbestanden in work naast het script. Gebruik deze configuratie uitsluitend met kopieën. Bij de oude verwijzing naar dictionary_gloss_tmp maakt prepare_test.py eerst een lokale back-up en controleert het of alle gegevens behouden zijn. Productie is niet gewijzigd. Controleer de verwijzing vóór een productie-installatie afzonderlijk.

## Meldingen en mail

De lokale configuratie houdt EXAMPLE_TEST_MODE op 1. Alleen thijs.vandamme@vgtc.be krijgt een Studio-melding en testmail bij een nieuw paar, rechtstreeks of na goedkeuring. Een heropname of wijziging veroorzaakt geen nieuwe melding. De mail verschijnt zonder SMTP in de Docker-log. Voor bezorging via STARTTLS zijn EXAMPLE_SMTP_HOST, EXAMPLE_SMTP_PORT (standaard 587), EXAMPLE_SMTP_USER, EXAMPLE_SMTP_PASSWORD en EXAMPLE_FROM voorzien. Gebruik de lokale omgeving voor die waarden. Bij productie EXAMPLE_STUDIO_URL instellen en EXAMPLE_TEST_MODE expliciet op 0 zetten voor caro.brosens@vgtc.be.

## Uitbreiding van 15 december

- frontend/example-pairs.jsx, signbank-create-dialog.jsx en signbank-edit-dialog.jsx delen de camera, preview en invoer van de vertaling.
- frontend/studio-header.jsx toont één link met drie tabs. frontend/etymology-list.jsx en recordings/etymology_list_data.py en etymology_list_views.py delen de tabel en filters.
- recordings/views.py en services/signbank_creation.py slaan gebaar en eerste paar samen op. recordings/example_editor.py verzorgt bewerken, afspelen en selectie van heropnames.
- recordings/services/example_notifications.py, notification_views.py en studio/settings.py verzorgen ontvanger, e-mail en doorklikken vanuit meldingen.

## Aanpassingen voor gedeelde opnames en videocontrole

- frontend/studio-header.jsx en recordings/templates/recordings/base.html bevatten de navigatie en tabs.
- frontend/etymology-recording-list.jsx, etymology-recording-screen.jsx, etymology-series-controls.jsx en etymology-series-report.jsx tonen beide soorten. frontend/paired-workspace.jsx verzorgt de rechtstreekse camera en upload.
- frontend/etymology-video-review.jsx en etymology-video-review-actions.jsx delen de controletabel en beoordeling. frontend/etymology-bulk-upload.jsx en recordings/etymology_bulk_upload_views.py verwerken gemengde selecties.
- recordings/paired_recordings.py, paired_views.py, urls.py, views.py en de templates koppelen planning, opnamereeksen, bestanden en beoordelingen. recordings/models.py en migratie 0015 bewaren de afzonderlijke pogingen. De lokale datamap is uitgesloten van Git en Docker-builds.

## Waar en wat

| Bestand | Wijziging |
|---|---|
| frontend/paired-workspace.jsx | React-lijst, zoeken, tabs, opnamedialoog, bestaande camera, upload, afkeuren, goedkeuren en feedback. |
| frontend/studio-header.jsx | Drie menulinks en één React-portal. |
| recordings/templates/recordings/base.html en paired.html | Routes en koppelpunt voor React, cacheversie bijgewerkt. |
| recordings/static/recordings/js/studio-header.js | Gebouwde frontend inclusief oude versie in commentaar. |
| recordings/urls.py | Nieuwe routes. Rechtstreeks toevoegen geblokkeerd om controle te behouden. |
| recordings/models.py en migrations/0014_paired_recording.py | PairedRecording voor planning, versie, aanvrager, beoordelaar, reden en status. |
| recordings/paired_views.py | PairedWorkflow, afgeschermde videobestanden en overdracht naar Signbank na goedkeuring. |
| recordings/test_paired.py | Dertien geïsoleerde tests met echte SQLite-paaropslag. Video-omzetting, identiteit en nasynchronisatie zijn gesimuleerd. |
| recordings/services/etymology_video_storage.py | Eerdere code in commentaar bewaard bij de gedeelde opslag uit de voorlopige commit. |

De voorbereiding van 10 december omvat ook recordings/example_sentence_forms.py, example_sentence_pair_views.py, services/example_sentence_video_storage.py, signbank_example_sentence_pairs.py, paired_content_types.py, paired_content_pairs.py, paired_video_storage.py en studio/settings.py. Formulier, rollen, opslag en archiefpaden blijven actief. De drie overbodige modules example_sentence_pair_views.py, example_sentence_video_storage.py en signbank_example_sentence_pairs.py zijn volledig bewaard als commentaar. De nieuwe werkstroom gebruikt de gedeelde get_pairs en save_pair. De oorspronkelijke directe schrijffunctie blijft bewaard en is niet aan een actieve route gekoppeld.

Voor een volgend type zoals betekenis zijn een typeconfiguratie, formulier, routes, labels en een eigen workflow-instantie nodig. De opnamelijst, planning, reeksbediening, rapporten en videocontrole delen React-componenten met etymologie.

## Naar GitHub

Na import vanuit de nieuwe werkmap, met schrijfrechten op de repository

```sh
git push -u origin feature/voorbeeldzinnen-react
```


## Optimalisaties

- frontend/etymology-camera.jsx exporteert RecordingCamera met een instelbare bestandsnaam. De bestaande export blijft beschikbaar voor de twee oude formulieren.
- recordings/paired_views.py beperkt de zoekopdracht tot ID en gloss en vermijdt opnieuw ophalen na het reserveren van een opname. Beide detailroutes gebruiken dezelfde functie. De voorlopige POST-route geeft HTTP 409 om rechtstreeks schrijven buiten de videocontrole te voorkomen.
- recordings/services/paired_content_pairs.py bewaart de ongebruikte functie delete_pair in commentaar. De functies voor etymologie met actieve aanroepers blijven behouden.
- De controle op ongebruikte code is beperkt tot de aangepaste werkstroom en de betrokken etymologiemodules. Dynamisch aangeroepen Django-code elders in Studio is ongemoeid gelaten.
- De map wijzigingen bevat leesbare bestanden. Alleen de toevoegingen in studio/settings.py staan als patch om de bestaande toegangsgegevens buiten deze map te houden. De Git-bundle bevat de volledige wijzigingen.

## Update van 15 december – gedeelde schermen

- frontend/etymology-bulk-upload.jsx en recordings/etymology_bulk_upload_views.py gebruiken één knop Opnames. Kies daarna Gebaar, Etymologie of Voorbeeldzin.
- frontend/recording-layout.jsx deelt de titel, tellers en statustabs. De onderdelen in frontend/recording-list*.jsx behouden de specifieke gebaarfilters, kolommen en reeksacties. De klasse studio-filters in recordings/static/recordings/css/style.css lijnt invoervelden, keuzelijsten en knoppen uit op Signbank, Opnames en Videocontrole.
- frontend/etymology-video-review.jsx en recordings/gloss_review.py gebruiken één controlevenster voor de drie soorten. Zoek eerst en klik op Videocontrole starten. Na goed- of afkeuring opent de volgende beschikbare video binnen dezelfde zoekopdracht. Ontbrekende bestanden worden overgeslagen. Sluit het venster om te stoppen.
- Kies in Signbank bij de juiste rij Bewerken en daarna Paar verwijderen. frontend/example-pairs.jsx en frontend/etymology-list.jsx vragen bevestiging via hun paar-editor. recordings/etymology_pair_views.py en recordings/services/paired_content_pairs.py controleren rechten, openstaande opnames, koppeling en versie. De tekst en videokoppeling van het geselecteerde paar verdwijnen. Lokale video’s gaan naar het archief. Een externe Vimeo-video blijft op Vimeo staan.
- recordings/test_paired.py controleert ook verouderde beslissingen, doorstroming, heropening en het verwijderen van paren met hetzelfde nummer. De test gebruikt afzonderlijke tijdelijke gegevens.

## Versie 5 – gemengde bulk-upload en gedeelde verwijderknop

- frontend/etymology-bulk-upload.jsx en recordings/etymology_bulk_upload_views.py accepteren nu ook gewone gebaren uit Opnames. Combineer GLOSS.mp4, GLOSS-ID.mp4 of ID.mp4 met de bestaande bestandsnamen voor paren. Kies per opname één bestand. De markeringen -ety- en -vbz- zijn gereserveerd voor paren. Bij dubbele glossen gebruik je het Signbank-ID. Een al gekoppelde nieuwe video blijft behouden.
- frontend/recording-list.jsx en recordings/recording_list_views.py openen de gezamenlijke upload. Na verwerking controleer je de video onder Videocontrole → Gebaar.
- frontend/pair-delete-button.jsx geeft de beide editors dezelfde rode tekstknop zonder rand. De bevestiging en controle op openstaande opnames blijven actief.

## Versie 6 – gedeelde videokaart, werkstatus en videocontrole

- frontend/pair-card.jsx wordt door beide editors gebruikt. Video’s zijn maximaal 300 px hoog en gebruiken de beschikbare breedte. frontend/etymology-video-field.jsx verbergt het URL-veld in het overzicht. Vimeo houdt de eigen afspeelknoppen.
- frontend/etymology-list.jsx en etymology-status-editor.jsx tonen de werkstatus boven beide kaarten. In de kaart staat Gepubliceerd of Intern. Publicatie wijzig je via Paar bewerken. Status opslaan beïnvloedt de publicatie niet.
- recordings/etymology_status_views.py en etymology_list_data.py houden de redactionele status per voorbeeldzin apart bij. Een lopende opname heeft voorrang. Na een inhoudswijziging geldt de handmatige status van de vorige tekst of video niet meer.
- recordings/views.py stuurt oude controlelinks naar dezelfde React-pagina. recordings/gloss_review.py levert indiener en tijd voor nieuwe uploads. Historische indiengegevens blijven leeg. frontend/etymology-video-review.jsx plaatst de gebaarinformatie onder de video’s. De knoppen blijven tijdens het opslaan zichtbaar en tijdelijk uitgeschakeld.
- Migraties 0016 en 0017 worden automatisch uitgevoerd door Start-VGT-Test.command. Ze voegen indiengegevens en een tabel voor werkstatussen toe aan de Studio-database. Geen wijziging aan het Signbank-schema.

## Versie 7 – Google Drive voor het archief van voorbeeldzinnen

Bij het vervangen of verwijderen van een lokaal voorbeeldzinpaar bewaart Studio de vorige video in mov/vbzvideo. De actieve bestanden in signbank/writable/vbzvideo vallen buiten deze taak. De overdracht naar Google Drive gebeurt bij de volgende geplande uitvoering van scripts/upload_signbank_archives.py op de host. Het doel is vgtc:signbank/vbzvideo met dezelfde submappen en unieke bestandsnamen.

### Activering in Plesk

Werk het script op de server bij. Controleer het commando van de bestaande taak en gebruik hetzelfde Python-pad, dezelfde gebruiker en dezelfde rclone-configuratie.

- Draait het script al met --apply zonder --root of --remote? De standaardtaak neemt nu ook het voorbeeldzinarchief mee zodra de map bestaat. Voeg geen tweede taak toe.
- Gebruikt de taak --root of --remote? Laat die bestaande taak staan. Maak een kopie voor voorbeeldzinnen, vervang de bron- en doelargumenten door --voorbeeldzinnen en behoud een eventuele --rclone optie. De afzonderlijke etymologietaak blijft ongewijzigd.

Draai vanuit de projectmap eerst de voorvertoning nadat er een archiefbestand bestaat.

```sh
python3 scripts/upload_signbank_archives.py --voorbeeldzinnen
```

Controleer of de bron /var/www/vhosts/vlaamsegebarentaal.be/mov/vbzvideo is en de bestemming vgtc:signbank/vbzvideo. Gebruik voor de afzonderlijke geplande taak het absolute pad naar het script en voeg --apply toe.

```sh
python3 scripts/upload_signbank_archives.py --voorbeeldzinnen --apply
```

Met --apply verwijdert het script de lokale archiefkopie pas na controle van grootte, MD5, Drive-ID en de ongewijzigde lokale inhoud. Het bewijs staat in mov/signbank-drive-backup.jsonl. Bij mislukte verificatie blijft de lokale kopie behouden voor een volgende poging. Zonder --apply worden geen video's geüpload of verwijderd.

Vijf tests met tijdelijke bestanden en een gesimuleerde Drive zijn beschikbaar via `python3 -m unittest scripts.test_upload_signbank_archives`.

## Ontvanger na de testfase

De productieconfiguratie in compose.yaml geeft standaard EXAMPLE_TEST_MODE=0 door voor Caro Brosens (caro.brosens@vgtc.be). Een expliciete waarde 1 in de omgeving activeert de testmodus voor Thijs. De aparte testomgeving work/test.yaml blijft in testmodus. Stel voor echte bezorging de SMTP-variabelen uit de sectie over meldingen in en maak de webcontainer opnieuw aan.

## Gedeelde mail voor nieuwe paren

De productieconfiguratie in compose.yaml gebruikt standaard smtp-relay.gmail.com op poort 587 met STARTTLS en IP-verificatie. Laat EXAMPLE_SMTP_USER en EXAMPLE_SMTP_PASSWORD leeg. Afzender is VGT Studio <studio@vgtc.be>. De standaardconsole voor andere Django-berichten blijft behouden.

recordings/services/notification_mail.py verzorgt de mail voor nieuwe voorbeeldzinparen en nieuwe etymologieparen. Bij etymologie start de mail na opslag van een nieuwe melding door de scan. De eerste inventarisatie en herhaalde scans sturen geen berichten. Mislukte bezorging wordt gelogd en niet automatisch herhaald.

Controleer op de server EXAMPLE_TEST_MODE=0, ETYMOLOGY_NOTIFICATION_RECIPIENT=sam.vertraete@vgtc.be en EXAMPLE_STUDIO_URL. De ontvanger voor voorbeeldzinnen is caro.brosens@vgtc.be. Een bestaande omgevingsvariabele voor etymologie heeft voorrang. Na de update moet de webcontainer opnieuw worden aangemaakt met de actuele Compose-configuratie. De aparte testomgeving work/test.yaml blijft in testmodus.
